"""Restricted registration, operator separation and replay on synthetic SC30."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.competition_collection_registration import (
    TABLES,
)
from tools.verification.native_identity_pg import snapshot_data

REGISTER = text(
    "SELECT gmi.register_competition_collection(:o,:r,:run,:attempt,:request,"
    ":original,:binding,CAST(:plan AS jsonb),:translation)"
)
CONFIGURE = text(
    "SELECT gmi.configure_competition_collection("
    ":o,CAST(:plan AS jsonb),CAST(:rows AS jsonb),:enabled)"
)


def verify(resources, prepared):
    admin, runtime, *_ = resources
    proof, other, factory, run, report, plan = prepared
    with admin.connect() as c:
        parent = c.execute(
            text(
                "SELECT a.attempt_id,a.state->>'request_sha256' "
                "FROM gmi.daily_product_attempts a JOIN gmi.daily_product_operations d "
                "USING(owner_user_id,attempt_id) WHERE d.operation_id=:run"
            ),
            dict(run=run),
        ).one()
        original = c.scalar(
            text(
                "SELECT sha256 FROM gmi.automatic_report_artifacts "
                "WHERE owner_user_id=:o AND report_id=:r AND artifact_kind='json'"
            ),
            dict(o=proof.owner, r=report),
        )
    context = ProductExecutionContext(proof.owner, parent[0], parent[1])
    args = dict(
        o=proof.owner,
        r=report,
        run=run,
        attempt=context.attempt_id,
        request=context.request_sha256,
        original=original,
        binding="c" * 64,
        plan=plan.model_dump_json(),
        translation=False,
    )
    rows = [CollectionReceipt(call=call).model_dump(mode="json") for call in plan.calls]
    config = dict(
        o=proof.owner,
        plan=plan.model_dump_json(),
        rows=json.dumps(rows),
        enabled=True,
    )
    initial = snapshot_data(admin)
    passed = []

    def rejected(name, callback, auth=proof, operator=False):
        try:
            if operator:
                with runtime.operator_engine.begin() as c:
                    callback(c)
                    raise AssertionError(name + " was accepted")
            else:
                with (
                    authorization_scope(auth),
                    completion_scope(True),
                    factory(auth.owner) as u,
                ):
                    result = callback(u._session)
                    if result != {"outcome": "authentication_required"}:
                        raise AssertionError(name + " was accepted")
        except DBAPIError:
            pass
        assert snapshot_data(admin) == initial, name + " changed data"
        passed.append(name)

    for name, change in (
        ("registration_wrong_owner", dict(o=other.owner)),
        ("registration_wrong_product", dict(attempt=uuid4())),
        ("registration_wrong_product_hash", dict(request="f" * 64)),
        ("registration_unbound_run", dict(run=uuid4())),
        ("registration_wrong_original", dict(original="f" * 64)),
        ("registration_ungranted_plan", dict(plan="{}")),
        ("registration_wrong_translation_tail", dict(translation=True)),
        ("registration_missing_translation_tail", dict(translation=None)),
    ):
        rejected(name, lambda c, change=change: c.scalar(REGISTER, args | change))
    rejected(
        "registration_wrong_session",
        lambda c: c.scalar(REGISTER, args),
        auth=replace(proof, session=uuid4()),
    )
    rejected("runtime_cannot_grant_sources", lambda c: c.scalar(CONFIGURE, config))
    rejected(
        "operator_cannot_impersonate_registration",
        lambda c: c.scalar(REGISTER, args),
        operator=True,
    )
    for table in TABLES:
        for action in ("SELECT * FROM", "DELETE FROM"):
            rejected(
                "registration_acl_" + action.split()[0] + "_" + table,
                lambda c, table=table, action=action: c.execute(
                    text(f"{action} gmi.{table}")
                ),
            )

    # Validation calls are deliberately made through the operator function.
    bad = deepcopy(rows)
    bad[0]["state"] = "dispatched"
    rejected(
        "authority_cannot_seed_dispatched",
        lambda c: c.scalar(CONFIGURE, config | dict(rows=json.dumps(bad))),
        operator=True,
    )
    reversed_rows = list(reversed(rows))
    rejected(
        "authority_call_order_exact",
        lambda c: c.scalar(CONFIGURE, config | dict(rows=json.dumps(reversed_rows))),
        operator=True,
    )
    bad_plan = plan.model_dump(mode="json")
    bad_plan["deadline_seconds"] = 300
    rejected(
        "authority_rejects_legacy_budget",
        lambda c: c.scalar(CONFIGURE, config | dict(plan=json.dumps(bad_plan))),
        operator=True,
    )
    with runtime.operator_engine.begin() as c:
        assert c.scalar(CONFIGURE, config)
    assert snapshot_data(admin) == initial
    passed.append("authority_replay_has_no_new_revision")

    # Mutations below affect this isolated synthetic fixture only and restore
    # their exact values before the next case.
    with runtime.operator_engine.begin() as c:
        assert c.scalar(CONFIGURE, config | dict(enabled=False))
    disabled = snapshot_data(admin)
    try:
        with (
            authorization_scope(proof),
            completion_scope(True),
            factory(proof.owner) as u,
        ):
            u._session.scalar(REGISTER, args)
            raise AssertionError("Disabled source authority was admitted")
    except DBAPIError:
        pass
    assert snapshot_data(admin) == disabled
    with runtime.operator_engine.begin() as c:
        assert c.scalar(CONFIGURE, config)
    initial = snapshot_data(admin)
    passed.append("disabled_authority_blocks_registration")

    # A distinct fixture is born old; immutable existing attempt timestamps are
    # never rewritten. Its only operation link has no provider/model activity.
    aged_attempt, aged_run = uuid4(), uuid4()
    with admin.begin() as c:
        c.execute(
            text(
                """
                INSERT INTO gmi.daily_product_attempts(
                    owner_user_id,attempt_id,day,revision,state,created_at,updated_at)
                SELECT owner_user_id,:aged,day,revision,
                    jsonb_set(jsonb_set(state,'{attempt_id}',
                        to_jsonb(CAST(:aged AS text))),
                        '{created_at}',to_jsonb(created_at-interval '20 minutes')),
                    created_at-interval '20 minutes',updated_at
                FROM gmi.daily_product_attempts WHERE attempt_id=:original
            """
            ),
            dict(aged=aged_attempt, original=context.attempt_id),
        )
        c.execute(
            text(
                "INSERT INTO gmi.daily_product_operations"
                "(owner_user_id,attempt_id,kind,operation_id) "
                "VALUES(:o,:a,'strategy',:r)"
            ),
            dict(o=proof.owner, a=aged_attempt, r=aged_run),
        )
    aged_snapshot = snapshot_data(admin)
    try:
        with (
            authorization_scope(proof),
            completion_scope(True),
            factory(proof.owner) as u,
        ):
            u._session.scalar(REGISTER, args | dict(attempt=aged_attempt, run=aged_run))
            raise AssertionError("Insufficient product remainder was admitted")
    except DBAPIError as error:
        assert "Collection remaining time unavailable." in str(error.orig)
    assert snapshot_data(admin) == aged_snapshot
    with admin.begin() as c:
        c.execute(
            text("DELETE FROM gmi.daily_product_operations WHERE operation_id=:r"),
            dict(r=aged_run),
        )
        c.execute(
            text("DELETE FROM gmi.daily_product_attempts WHERE attempt_id=:a"),
            dict(a=aged_attempt),
        )
    assert snapshot_data(admin) == initial
    passed.append("insufficient_original_product_time")
    # A test-only short-idle session isolates admission's remaining-time check.
    # This is synthetic boundary data, not historical issuance acceptance.
    # Only this setup transaction suppresses issuance triggers; restricted
    # transactions retain all guards in origin mode. Existing rows are unchanged.
    short_id, evidence_id = uuid4(), uuid4()
    age = timedelta(minutes=20)
    short_proof = replace(
        proof,
        session=short_id,
        credential_digest=uuid4().bytes + uuid4().bytes,
        idle_deadline=proof.idle_deadline - age,
    )
    with admin.begin() as c:
        c.execute(text("SET LOCAL session_replication_role=replica"))
        c.execute(
            text(
                "INSERT INTO gmi.application_sessions SELECT (jsonb_populate_record("
                "NULL::gmi.application_sessions,to_jsonb(s)||jsonb_build_object("
                "'session_id',CAST(:new AS uuid),'session_token_hash',"
                "CAST(:digest AS bytea),"
                "'idle_expires_at',"
                "s.idle_expires_at-interval '20 minutes'))).* "
                "FROM gmi.application_sessions s WHERE session_id=:old"
            ),
            dict(new=short_id, digest=short_proof.credential_digest, old=proof.session),
        )
        c.execute(
            text(
                "INSERT INTO gmi.password_session_evidence "
                "SELECT :new,owner_user_id,:attempt,auth_time,issued_at,"
                "policy_version,deadline "
                "FROM gmi.password_session_evidence WHERE session_id=:old"
            ),
            dict(new=short_id, attempt=evidence_id, old=proof.session),
        )
    short_snapshot = snapshot_data(admin)
    try:
        with (
            authorization_scope(short_proof),
            completion_scope(True),
            factory(proof.owner) as u,
        ):
            assert u._session.scalar(text("SHOW session_replication_role")) == "origin"
            assert u._session.scalar(
                text("SELECT gmi.password_business_guard(:o)"), dict(o=proof.owner)
            )
            u._session.scalar(REGISTER, args)
            raise AssertionError("Insufficient session remainder was admitted")
    except DBAPIError as error:
        assert "Collection remaining time unavailable." in str(error.orig)
    assert snapshot_data(admin) == short_snapshot
    with admin.begin() as c:
        c.execute(
            text("DELETE FROM gmi.password_session_evidence WHERE session_id=:s"),
            dict(s=short_id),
        )
        c.execute(
            text("DELETE FROM gmi.application_sessions WHERE session_id=:s"),
            dict(s=short_id),
        )
    assert snapshot_data(admin) == initial
    passed.append("insufficient_session_idle_time")

    with admin.begin() as c:
        c.exec_driver_sql(
            "ALTER TABLE gmi.competition_collection_events ADD CONSTRAINT "
            "synthetic_registration_fault CHECK(action<>'register')"
        )
    rejected("registration_audit_failure_is_atomic", lambda c: c.scalar(REGISTER, args))
    with admin.begin() as c:
        c.exec_driver_sql(
            "ALTER TABLE gmi.competition_collection_events "
            "DROP CONSTRAINT synthetic_registration_fault"
        )

    barrier = Barrier(2)

    def register():
        with authorization_scope(proof), factory(proof.owner) as u:
            barrier.wait(timeout=5)
            receipt = u.strategy.register_collection(
                report,
                run,
                context,
                original_sha256=original,
                binding="c" * 64,
                plan=plan,
                translation_required=False,
            )
            assert receipt.state == "collecting"
            u.commit()
            return receipt

    with ThreadPoolExecutor(max_workers=2) as pool:
        values = list(pool.map(lambda _: register(), range(2)))
    assert values[0] == values[1]
    result = snapshot_data(admin)
    changed_tables = {"competition_collection_runs", "competition_collection_events"}
    assert {k: v for k, v in result.items() if k not in changed_tables} == {
        k: v for k, v in initial.items() if k not in changed_tables
    }
    with admin.connect() as c:
        assert (
            c.scalar(text("SELECT count(*) FROM gmi.competition_collection_runs")) == 1
        )
        assert (
            c.scalar(text("SELECT count(*) FROM gmi.competition_collection_events"))
            == 1
        )
    passed.append("concurrent_registration_one_run_one_event")
    initial = result
    for name, change in (
        ("replay_cannot_change_tail", dict(translation=True)),
        ("replay_cannot_change_binding", dict(binding="d" * 64)),
        ("replay_cannot_change_original", dict(original="d" * 64)),
        ("replay_cannot_change_product", dict(attempt=uuid4())),
    ):
        rejected(name, lambda c, change=change: c.scalar(REGISTER, args | change))
    with authorization_scope(proof), factory(proof.owner) as u:
        repeated = CompetitionCollectionRun.model_validate_json(
            json.dumps(u._session.scalar(REGISTER, args))
        )
        assert repeated == values[0]
        u.commit()
    assert snapshot_data(admin) == initial
    passed.append("replay_preserves_deadline_receipts_and_event")
    return passed
