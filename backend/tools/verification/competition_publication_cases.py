"""Candidate publication on actual local PostgreSQL; all source data is synthetic."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.competition_bindings import collection_payload
from game_market_intel.research_reports.competition_bundle import (
    CompetitionBundle,
    SubjectHistory,
)
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.report_history_validation import (
    PROJECTION_COLUMNS,
)
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.itad_history import project_history
from game_market_intel.storage.postgresql.competition_collection_publication import (
    TABLES,
)
from tests.unit.test_igdb_competitive_profile import profile as synthetic_profile
from tools.verification.competition_store_cases import COMMAND, OBSERVATION, QUEUE
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.strategy_fixtures import request_for

PUBLISH = text(
    "SELECT gmi.publish_competition_collection(:o,:r,:run,:binding,"
    "CAST(:plan AS jsonb),CAST(:receipts AS jsonb),:payload)"
)


def verify(resources, prepared):
    admin, runtime, *_ = resources
    proof, other, factory, run, report, plan, report_ids = prepared
    owner = proof.owner
    passed = []

    def command(c, action="inspect", stage=None, payload=None):
        return c.scalar(
            COMMAND,
            dict(
                o=owner,
                r=report,
                run=run,
                action=action,
                stage=stage,
                binding="c" * 64,
                plan=plan.model_dump_json(),
                payload=payload,
            ),
        )

    # Use only the originals created for this publication fixture. Other saved
    # families and joint-report fixtures remain part of preservation snapshots.
    with authorization_scope(proof), factory(owner) as u:
        raw = tuple(
            u.automatic_reports.read_active(key).report_json_bytes
            for key in (report, *(key for key in report_ids if key != report))
        )
        initial_receipt = command(u._session)
        u.rollback()
    now = datetime.now(UTC)
    request = request_for(raw, now)
    originals = {
        row.report_id: data for row, data in zip(request.selections, raw, strict=True)
    }
    base = build_bundle(request, originals, plan.model_plan.source_grants, now=now)
    initial = snapshot_data(admin)

    def publish(c, payload, **changed):
        args = dict(
            o=owner,
            r=report,
            run=run,
            binding="c" * 64,
            plan=plan.model_dump_json(),
            receipts=json.dumps(command(c)["collection_receipts"]),
            payload=payload,
        )
        args.update(changed)
        return c.scalar(PUBLISH, args)

    def case(name, callback, *, auth=proof, reject=False):
        try:
            with (
                authorization_scope(auth),
                completion_scope(True),
                factory(auth.owner) as u,
            ):
                callback(u)
                if reject:
                    raise AssertionError(name + " accepted")
        except DBAPIError as error:
            if not reject:
                raise
            assert error.orig.sqlstate in {
                "P0001",
                "P0002",
                "23505",
                "23514",
                "42501",
                "22P02",
                "22021",
            }
        assert snapshot_data(admin) == initial, name + " left database changes"
        passed.append(name)

    empty = (
        CompetitionBundle(
            base=base,
            collected_at=now,
            discovery=None,
            decisions=(),
            profiles=(),
            histories=(),
            collection_limitations=("Synthetic source gaps.",),
        )
        .model_dump_json()
        .encode()
    )
    case(
        "reserved_sources_cannot_publish",
        lambda u: publish(u._session, empty),
        reject=True,
    )

    # Real queue/receipt transitions, with explicitly invented returned observations.
    # No HTTP transport is used and no real provider response is asserted.
    with authorization_scope(proof), factory(owner) as u:
        for provider, step, ids, remaining in (
            (
                "igdb",
                "competition-igdb-100",
                tuple(
                    f"igdb-100-{stage}"
                    for stage in ("token", "validate", "games", "revoke")
                ),
                114000,
            ),
            ("itad", "competition-history-0", ("history-0",), 102000),
        ):
            ticket = uuid4()
            args = dict(
                o=owner,
                ticket=ticket,
                run=run,
                provider=provider,
                step=step,
                action="enter",
                remaining=remaining,
            )
            assert u._session.scalar(QUEUE, args)["outcome"] == "running"
            u._session.execute(
                text("SELECT set_config('app.source_turn_id',:t,true)"),
                dict(t=str(ticket)),
            )
            for call in ids:
                command(u._session, "source_dispatch", call)
                command(u._session, "source_return", call, OBSERVATION)
                command(u._session, "source_settle", call)
            assert (
                u._session.scalar(QUEUE, args | dict(action="finish"))["outcome"]
                == "closed"
            )
        settled = command(u._session, "release_unused")
        u.commit()
    observed = CompetitionCollectionRun.model_validate_json(json.dumps(settled))
    now = datetime.now(UTC)
    profile_data = synthetic_profile() | dict(
        id=100,
        name="Orchard Relay",
        url="https://www.igdb.com/games/strategy-0",
        similar_games=[],
    )
    profile = RetainedCompetitiveProfile.retain(
        IgdbCompetitiveProfileAdapter().project([profile_data], 100, retrieved_at=now),
        plan.profiles[0],
    )
    history = project_history(
        b"[]", plan.histories[0].request, plan.histories[0].use, now
    )
    bundle = CompetitionBundle(
        base=base,
        collected_at=now,
        discovery=profile,
        decisions=(),
        profiles=(),
        histories=(SubjectHistory(subject_id="subject-0", snapshot=history),),
    )
    payload = collection_payload(
        bundle, observed, expected_base=base, originals=originals, now=datetime.now(UTC)
    )
    initial = snapshot_data(admin)

    def save_and_read(u):
        saved = u.strategy.publish_collection(observed, payload)
        assert saved.state == "collected" and saved.bundle_sha256 == bundle.sha256
        assert saved.collection_receipts == observed.collection_receipts
        assert u.strategy.read_collection_bytes(report, run) == payload
        assert u.strategy.publish_collection(observed, payload) == saved
        assert command(u._session)["bundle_sha256"] == bundle.sha256

    def expired_auth(u):
        u._session.execute(
            text("SELECT set_config('app.password_deadline',:deadline,true)"),
            dict(deadline=(datetime.now(UTC) - timedelta(seconds=1)).isoformat()),
        )
        assert publish(u._session, payload) == {"outcome": "authentication_required"}

    case("expired_observation_cannot_publish", expired_auth)
    case("save_read_and_exact_replay_in_one_transaction", save_and_read)
    for name, auth, changes in (
        ("cross_owner", other, {}),
        ("wrong_session", replace(proof, session=uuid4()), {}),
        ("wrong_binding", proof, dict(binding="d" * 64)),
        (
            "stale_receipts",
            proof,
            dict(receipts=json.dumps(initial_receipt["collection_receipts"])),
        ),
        ("wrong_report", proof, dict(r="report-" + "d" * 12)),
    ):
        case(
            name,
            lambda u, changes=changes: publish(u._session, payload, **changes),
            auth=auth,
            reject=True,
        )
    for label, value in (
        ("missing", None),
        ("empty", b""),
        ("oversize", b"x" * 1048577),
        ("invalid_utf8", b"\xff"),
        ("invalid_json", b"{"),
        ("empty_object", b"{}"),
    ):
        case(
            "reject_" + label,
            lambda u, value=value: publish(u._session, value),
            reject=True,
        )
    for label, mutate in (
        (
            "original_hash",
            lambda d: d["base"]["scope"]["subjects"][1].update(
                original_sha256="d" * 64
            ),
        ),
        (
            "unknown_original",
            lambda d: d["base"]["scope"]["subjects"][1].update(
                original_report_id="report-" + "d" * 12
            ),
        ),
        (
            "future_collection",
            lambda d: d.update(collected_at=(now + timedelta(days=1)).isoformat()),
        ),
        (
            "changed_profile_use",
            lambda d: d["discovery"]["use"].update(authorization_reference="changed"),
        ),
        (
            "changed_profile_id",
            lambda d: d["discovery"]["content"]["profile"].update(source_game_id=101),
        ),
        (
            "changed_history_use",
            lambda d: d["histories"][0]["snapshot"]["use"].update(
                authorization_reference="changed"
            ),
        ),
    ):
        altered = json.loads(payload)
        mutate(altered)
        case(
            label,
            lambda u, altered=altered: publish(
                u._session, json.dumps(altered).encode()
            ),
            reject=True,
        )

    for table in TABLES:
        case(
            "no_direct_read_" + table,
            lambda u, table=table: u._session.execute(
                text(f"SELECT * FROM gmi.{table}")
            ),
            reject=True,
        )
        case(
            "no_direct_write_" + table,
            lambda u, table=table: u._session.execute(text(f"DELETE FROM gmi.{table}")),
            reject=True,
        )

    for label, statement, values in (
        (
            "disabled_collection",
            "UPDATE gmi.competition_collection_control SET enabled=false "
            "WHERE owner_user_id=:o",
            dict(o=owner),
        ),
        (
            "disabled_strategy",
            "UPDATE gmi.strategy_control SET enabled=false WHERE owner_user_id=:o",
            dict(o=owner),
        ),
        (
            "disabled_owner",
            "UPDATE gmi.research_cost_owners SET eligible=false WHERE owner_user_id=:o",
            dict(o=owner),
        ),
        (
            "closed_parent",
            "UPDATE gmi.daily_product_attempts SET revision=revision+1,"
            "updated_at=clock_timestamp(),state=jsonb_set(state,"
            "'{closed_at}',to_jsonb(clock_timestamp())) "
            "WHERE owner_user_id=:o AND attempt_id=("
            "SELECT product_attempt_id FROM gmi.competition_collection_runs "
            "WHERE owner_user_id=:o AND run_id=:run)",
            dict(o=owner, run=run),
        ),
        (
            "publication_audit_fault",
            "ALTER TABLE gmi.competition_collection_events ADD CONSTRAINT "
            "synthetic_publication_fault CHECK(action<>'complete')",
            {},
        ),
    ):
        with admin.connect() as c:
            transaction = c.begin()
            c.execute(text(statement), values)
            # Use this same transaction's restricted role and exact request proof
            # so the injected state is visible without committing a fake history.
            bind_proof(c, proof)
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            try:
                with c.begin_nested():
                    publish(c, payload)
                    raise AssertionError(label + " accepted")
            except DBAPIError as error:
                assert error.orig.sqlstate in {"P0001", "23514"}
            transaction.rollback()
        assert snapshot_data(admin) == initial
        passed.append(label)

    # Slow input custody must not freeze the earlier timestamp into a success.
    # The delay and shortened run exist only in this rolled-back fixture.
    with admin.connect() as c:
        transaction = c.begin()
        c.exec_driver_sql(
            "CREATE FUNCTION gmi.synthetic_publication_delay() RETURNS trigger "
            "LANGUAGE plpgsql AS $$ BEGIN PERFORM pg_sleep(0.3); "
            "RETURN NEW; END $$"
        )
        c.exec_driver_sql(
            "CREATE TRIGGER synthetic_publication_delay BEFORE INSERT "
            "ON gmi.competition_collection_inputs FOR EACH ROW "
            "EXECUTE FUNCTION gmi.synthetic_publication_delay()"
        )
        c.execute(
            text(
                "WITH timing AS (SELECT clock_timestamp()+interval '150 milliseconds'"
                "-deadline_at AS shift FROM gmi.competition_collection_runs "
                "WHERE run_id=:run) UPDATE gmi.competition_collection_runs "
                "SET created_at=created_at+timing.shift,"
                "source_deadline_at=source_deadline_at+timing.shift,"
                "deadline_at=deadline_at+timing.shift FROM timing WHERE run_id=:run"
            ),
            dict(run=run),
        )
        bind_proof(c, proof)
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        try:
            with c.begin_nested():
                publish(c, payload)
                raise AssertionError("Expired publication was saved")
        except DBAPIError as error:
            assert "Collection publication authority expired." in str(error.orig)
        transaction.rollback()
    assert snapshot_data(admin) == initial
    passed.append("actual_clock_expiry_after_validation_rolls_back_inputs")

    barrier = Barrier(2)

    def commit():
        with authorization_scope(proof), factory(owner) as u:
            barrier.wait(timeout=5)
            saved = u.strategy.publish_collection(observed, payload)
            u.commit()
            return saved

    with ThreadPoolExecutor(max_workers=2) as pool:
        saved = list(pool.map(lambda _: commit(), range(2)))
    assert saved[0] == saved[1]
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.competition_collection_events "
                    "WHERE action='complete'"
                )
            )
            == 1
        )
        assert (
            c.scalar(text("SELECT count(*) FROM gmi.competition_collection_artifacts"))
            == 1
        )
    final = snapshot_data(admin)
    mutable = {*TABLES, "competition_collection_runs", "competition_collection_events"}
    assert {k: v for k, v in final.items() if k not in mutable} == {
        k: v for k, v in initial.items() if k not in mutable
    }
    initial = final
    passed.append(
        "concurrent_publication_one_artifact_and_event_no_model_or_daily_charge"
    )
    case("independent_readback", lambda u: assert_bytes(u, report, run, payload))
    case(
        "cross_owner_read_absent",
        lambda u: assert_bytes(u, report, run, None),
        auth=other,
    )
    case(
        "changed_replay_rejected",
        lambda u: publish(u._session, payload + b" "),
        reject=True,
    )
    case(
        "published_cannot_be_failed", lambda u: command(u._session, "fail"), reject=True
    )

    # Post-publication reads use fresh current authorization, not a stale permit.
    # Retiring any input removes only retained content; source/audit rows survive.
    comparator = base.scope.subjects[1].original_report_id
    for label, statement, values in (
        (
            "retention_expired",
            "UPDATE gmi.competition_collection_artifacts "
            "SET retention_until=clock_timestamp()-interval '1 second'",
            {},
        ),
        # Comparator retirement is exercised below through the real repository.
        (
            "owner_deleted",
            "UPDATE gmi.users SET status='deleted',deleted_at=clock_timestamp() "
            "WHERE user_id=:o",
            dict(o=owner),
        ),
    ):
        with admin.connect() as c:
            transaction = c.begin()
            c.execute(text(statement), values)
            if label != "retention_expired":
                assert (
                    c.scalar(
                        text(
                            "SELECT count(*) FROM gmi.competition_collection_artifacts"
                        )
                    )
                    == 0
                )
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.competition_collection_events "
                        "WHERE action='complete'"
                    )
                )
                == 1
            )
            if label == "retention_expired":
                bind_proof(c, proof)
                c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
                assert (
                    c.scalar(
                        text("SELECT gmi.read_competition_collection(:o,:r,:run)"),
                        dict(o=owner, r=report, run=run),
                    )
                    is None
                )
            transaction.rollback()
        assert snapshot_data(admin) == initial
        passed.append(label + "_preserves_receipt_and_audit")

    # Exercise the retirement trigger with a constraint-valid synthetic update.
    # The full deletion entry requires the successor catalog: candidate tables
    # deliberately do not satisfy the current SC30 product-policy fingerprint.
    with admin.begin() as c:
        c.execute(
            text(
                "DELETE FROM gmi.automatic_report_artifacts "
                "WHERE owner_user_id=:o AND report_id=:r"
            ),
            dict(o=owner, r=comparator),
        )
        projection = ",".join(f"{name}=NULL" for name in PROJECTION_COLUMNS)
        c.execute(
            text(
                "UPDATE gmi.automatic_reports SET " + projection + ","
                "research_object_title=NULL,refinement_note=NULL,"
                "lifecycle_state='user_deleted',retirement_reason='user_deleted',"
                "retired_at=clock_timestamp() WHERE owner_user_id=:o AND report_id=:r"
            ),
            dict(o=owner, r=comparator),
        )
    with authorization_scope(proof), factory(owner) as u:
        assert u.strategy.read_collection_bytes(report, run) is None
        u.rollback()
    with admin.connect() as c:
        assert (
            c.scalar(text("SELECT count(*) FROM gmi.competition_collection_artifacts"))
            == 0
        )
    retired = snapshot_data(admin)
    retirement_tables = {
        "automatic_reports",
        "automatic_report_artifacts",
        "competition_collection_artifacts",
    }
    assert {k: v for k, v in retired.items() if k not in retirement_tables} == {
        k: v for k, v in initial.items() if k not in retirement_tables
    }
    passed.append("comparator_retirement_removes_bytes_preserves_source_fee_and_audit")
    return tuple(passed)


def assert_bytes(uow, report, run, expected):
    assert uow.strategy.read_collection_bytes(report, run) == expected


def bind_proof(connection, proof):
    for key, value in (
        ("current_user_id", str(proof.owner)),
        ("password_session_id", str(proof.session)),
        ("password_credential_digest", proof.credential_digest.hex()),
        ("password_policy_version", proof.policy_version),
        ("password_deadline", proof.deadline.isoformat()),
    ):
        connection.execute(
            text("SELECT set_config(:key,:value,true)"),
            dict(key="app." + key, value=value),
        )
