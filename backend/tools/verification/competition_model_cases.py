"""Actual local PostgreSQL binding/accounting checks, without model or source HTTP."""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_bundle import (
    CompetitionBundle,
)
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.storage.postgresql import competition_model_commands as model
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from tools.verification.competition_store_cases import COMMAND
from tools.verification.model_risk_cases import CONFIGURE
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.strategy_fixtures import request_for

MODEL = text(
    "SELECT gmi.strategy_command(:o,:r,:run,:action,:stage,NULL,:binding,"
    "CAST(:plan AS jsonb),CAST(:inputs AS jsonb),:amount,:payload)"
)


def verify(resources, prepared):
    admin, runtime, *_ = resources
    proof, other, factory, run, report, plan = prepared
    owner = proof.owner
    passed = []
    # Configure the existing synthetic queue through its operator entry. No
    # direct queue ticket or relaxed runtime privilege substitutes for admission.
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    with runtime.operator_engine.begin() as c:
        digest = c.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        c.scalar(CONFIGURE, dict(digest=digest, active=2, unresolved=3, held=1_000_000))
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
    cost_query = text(
        "SELECT held_units,spent_units,active_count "
        "FROM gmi.research_cost_owners WHERE owner_user_id=:o"
    )
    with admin.connect() as c:
        initial_cost = c.execute(cost_query, dict(o=owner)).one()
    with admin.connect() as c:
        predecessor = body(c, model.COMMAND_SIGNATURE)
        acl = c.scalar(
            text("SELECT proacl::text FROM pg_proc WHERE oid=to_regprocedure(:s)"),
            dict(s="gmi." + model.COMMAND_SIGNATURE),
        )

    def install(c):
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        c.execute(text(model.GUARD))
        c.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{model.GUARD_SIGNATURE} FROM PUBLIC"
        )
        c.execute(text(model.command_body(predecessor)))
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
        c.exec_driver_sql("RESET ROLE")

    initial = snapshot_data(admin)
    with admin.connect() as c:
        tx = c.begin()
        install(c)
        tx.rollback()
        assert body(c, model.COMMAND_SIGNATURE) == predecessor
        assert (
            c.scalar(
                text("SELECT to_regprocedure(:s)"),
                dict(s="gmi." + model.GUARD_SIGNATURE),
            )
            is None
        )
    assert snapshot_data(admin) == initial
    passed.append("candidate_install_rollback_preserves_predecessor")
    with admin.begin() as c:
        install(c)
        assert (
            c.scalar(
                text("SELECT proacl::text FROM pg_proc WHERE oid=to_regprocedure(:s)"),
                dict(s="gmi." + model.COMMAND_SIGNATURE),
            )
            == acl
        )

    with authorization_scope(proof), factory(owner) as u:
        raw = (u.automatic_reports.read_active(report).report_json_bytes,)
        u.rollback()
    request = request_for(raw, datetime.now(UTC))
    base = build_bundle(
        request, {report: raw[0]}, plan.model_plan.source_grants, now=datetime.now(UTC)
    )
    inputs = json.dumps(
        [dict(report_id=report, original_sha256=hashlib.sha256(raw[0]).hexdigest())]
    )

    def command(c, action, *, queued=True, **changed):
        args = dict(
            o=owner,
            r=report,
            run=run,
            action=action,
            stage=None,
            binding="c" * 64,
            plan=plan.model_plan.model_dump_json(),
            inputs=inputs if action == "reserve" else None,
            amount=None,
            payload=None,
        )
        args.update(changed)
        if action == "reserve" and queued:
            status = c.scalar(
                text("SELECT gmi.model_queue_command(:o,'strategy',:run,'enter')"),
                dict(o=args["o"], run=args["run"]),
            )
            assert status in {"ready", "queue_duplicate"}
        return c.scalar(MODEL, args)

    def collection(c, action):
        return c.scalar(
            COMMAND,
            dict(
                o=owner,
                r=report,
                run=run,
                action=action,
                stage=None,
                binding="c" * 64,
                plan=plan.model_dump_json(),
                payload=None,
            ),
        )

    def case(name, callback, *, reject=False, auth=proof):
        before = snapshot_data(admin)
        try:
            with (
                authorization_scope(auth),
                completion_scope(True),
                factory(auth.owner) as u,
            ):
                callback(u._session)
                if reject:
                    raise AssertionError(name + " accepted")
        except DBAPIError as error:
            if not reject:
                raise
            assert error.orig.sqlstate in {"P0001", "23505", "42501"}
        assert snapshot_data(admin) == before, name + " left database changes"
        passed.append(name)

    case(
        "unpublished_collection_cannot_reserve",
        lambda c: command(c, "reserve"),
        reject=True,
    )
    case(
        "internal_guard_not_runtime_callable",
        lambda c: c.scalar(
            text(
                "SELECT gmi.competition_model_guard(:o,:r,:run,'reserve',:binding,"
                "CAST(:plan AS jsonb),CAST(:inputs AS jsonb),NULL)"
            ),
            dict(
                o=owner,
                r=report,
                run=run,
                binding="c" * 64,
                plan=plan.model_plan.model_dump_json(),
                inputs=inputs,
            ),
        ),
        reject=True,
    )

    # Missing sources remain explicit gaps; releasing unused calls never invents
    # provider success. Nonempty source publication has separate existing cases.
    bundle = CompetitionBundle(
        base=base,
        collected_at=datetime.now(UTC),
        discovery=None,
        decisions=(),
        profiles=(),
        histories=(),
        collection_limitations=("Synthetic source gaps.",),
    )
    with authorization_scope(proof), factory(owner) as u:
        receipt = collection(u._session, "release_unused")
        u._session.scalar(
            text(
                "SELECT gmi.publish_competition_collection(:o,:r,:run,:binding,"
                "CAST(:plan AS jsonb),CAST(:receipts AS jsonb),:payload)"
            ),
            dict(
                o=owner,
                r=report,
                run=run,
                binding="c" * 64,
                plan=plan.model_dump_json(),
                receipts=json.dumps(receipt["collection_receipts"]),
                payload=bundle.model_dump_json().encode(),
            ),
        )
        u.commit()

    case(
        "missing_model_queue_permit_rejected",
        lambda c: command(c, "reserve", queued=False),
        reject=True,
    )
    case(
        "wrong_binding_rejected",
        lambda c: command(c, "reserve", binding="d" * 64),
        reject=True,
    )
    case(
        "cross_owner_rejected",
        lambda c: command(c, "reserve", o=other.owner),
        reject=True,
        auth=other,
    )
    case(
        "changed_original_selection_rejected",
        lambda c: command(
            c,
            "reserve",
            inputs=json.dumps([dict(report_id=report, original_sha256="0" * 64)]),
        ),
        reject=True,
    )
    case(
        "duplicate_original_selection_rejected",
        lambda c: command(c, "reserve", inputs=json.dumps(json.loads(inputs) * 2)),
        reject=True,
    )

    preserved = snapshot_data(admin)
    with admin.begin() as c:
        retained_until = c.scalar(
            text(
                "SELECT retention_until FROM gmi.competition_collection_artifacts "
                "WHERE owner_user_id=:o AND run_id=:run"
            ),
            dict(o=owner, run=run),
        )
        c.execute(
            text(
                "UPDATE gmi.competition_collection_artifacts "
                "SET retention_until=clock_timestamp()-interval '1 second' "
                "WHERE owner_user_id=:o AND run_id=:run"
            ),
            dict(o=owner, run=run),
        )
    try:
        case(
            "expired_source_bytes_block_reservation",
            lambda c: command(c, "reserve"),
            reject=True,
        )
    finally:
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.competition_collection_artifacts "
                    "SET retention_until=:retained "
                    "WHERE owner_user_id=:o AND run_id=:run"
                ),
                dict(o=owner, run=run, retained=retained_until),
            )
    assert snapshot_data(admin) == preserved

    # Time-shift only this synthetic receipt, retaining internal order and
    # restoring every timestamp after the bounded deadline rejection.
    clock_fields = (
        "created_at",
        "updated_at",
        "source_deadline_at",
        "deadline_at",
        "closed_at",
    )

    def shift_receipt(sign):
        with admin.begin() as c:
            assignment = ",".join(
                f"{field}={field}{sign}interval '1 day'" for field in clock_fields
            )
            c.execute(
                text(
                    "UPDATE gmi.competition_collection_runs SET "
                    + assignment
                    + " WHERE owner_user_id=:o AND run_id=:run"
                ),
                dict(o=owner, run=run),
            )

    shift_receipt("-")
    try:
        case(
            "total_competition_deadline_blocks_reservation",
            lambda c: command(c, "reserve"),
            reject=True,
        )
    finally:
        shift_receipt("+")
    assert snapshot_data(admin) == preserved

    def complete(c, *, changed=None, selected_run=run, v2=True, reserve=True):
        # SQL publication envelope: full artifact content validation is
        # tested separately and is not claimed by this database component.
        if reserve:
            command(c, "reserve", run=selected_run)
        for stage in ("synthesis", "review"):
            if reserve or stage == "review":
                command(c, "dispatch", run=selected_run, stage=stage)
            command(c, "settle", run=selected_run, stage=stage, amount=17)
        document = dict(
            schema_version="saved_strategic_research_v2"
            if v2
            else "saved_strategic_research_v1",
            artifact=dict(
                analysis_id="strategy-" + selected_run.hex,
                bundle=bundle.model_dump(mode="json")
                if v2
                else base.model_dump(mode="json"),
            ),
        )
        if changed:
            changed(document)
        return command(
            c, "complete", run=selected_run, payload=json.dumps(document).encode()
        )

    def completed(c):
        result = complete(c)
        assert result["synthesis_spent"] == result["review_spent"] == 17
        assert result["state"] == "completed" and result["slot_released"] is True
        saved = c.scalar(
            text("SELECT gmi.read_strategy(:o,:r,:run)"),
            dict(o=owner, r=report, run=run),
        )
        assert json.loads(bytes(saved))["artifact"]["bundle"] == bundle.model_dump(
            mode="json"
        )

    case("exact_bundle_two_roles_saved_and_model_hold_released", completed)
    case("b_cannot_publish_a_envelope", lambda c: complete(c, v2=False), reject=True)
    case(
        "a_cannot_publish_b_envelope",
        lambda c: complete(c, selected_run=uuid4()),
        reject=True,
    )
    case(
        "a_publication_preserved", lambda c: complete(c, selected_run=uuid4(), v2=False)
    )
    case(
        "changed_bundle_rejected",
        lambda c: complete(
            c,
            changed=lambda d: d["artifact"]["bundle"].update(
                collection_limitations=["Altered"]
            ),
        ),
        reject=True,
    )
    case(
        "changed_analysis_identity_rejected",
        lambda c: complete(
            c,
            changed=lambda d: d["artifact"].update(
                analysis_id="strategy-" + uuid4().hex
            ),
        ),
        reject=True,
    )

    def unknown(c):
        first = command(c, "reserve")
        command(c, "dispatch", stage="synthesis")
        result = command(c, "fail")
        assert result["state"] == "uncertain" and result["slot_released"] is False
        assert result["synthesis_reserved"] == first["synthesis_reserved"]
        assert result["synthesis_state"] == "dispatched"
        assert result["review_state"] == "released"
        again = command(c, "fail")
        for key in (
            "state",
            "slot_released",
            "synthesis_state",
            "review_state",
            "synthesis_spent",
            "review_spent",
        ):
            assert again[key] == result[key]

    case("unknown_model_call_retains_fee_and_slot", unknown)

    def duplicate(c):
        command(c, "reserve")
        command(c, "reserve")

    case("duplicate_model_reservation_rejected", duplicate, reject=True)

    # Revoke source authority after dispatch. Settlement/failure must still be
    # able to account for returned work without granting another model dispatch.
    barrier = Barrier(2)

    def concurrent_reserve():
        barrier.wait(timeout=10)
        try:
            with authorization_scope(proof), factory(owner) as u:
                command(u._session, "reserve")
                u.commit()
                return "reserved"
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
            return "refused"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: concurrent_reserve(), range(2)))
    assert sorted(results) == ["refused", "reserved"]
    passed.append("concurrent_reservation_has_one_winner")
    with authorization_scope(proof), factory(owner) as u:
        command(u._session, "dispatch", stage="synthesis")
        u.commit()
    with runtime.operator_engine.begin() as c:
        rows = [CollectionReceipt(call=x).model_dump(mode="json") for x in plan.calls]
        assert c.scalar(
            text(
                "SELECT gmi.configure_competition_collection("
                ":o,CAST(:p AS jsonb),CAST(:r AS jsonb),false)"
            ),
            dict(o=owner, p=plan.model_dump_json(), r=json.dumps(rows)),
        )
    case(
        "revoked_source_blocks_next_dispatch",
        lambda c: (
            command(c, "settle", stage="synthesis", amount=17),
            command(c, "dispatch", stage="review"),
        ),
        reject=True,
    )

    def settled_after_revocation(c):
        command(c, "settle", stage="synthesis", amount=17)
        again = command(c, "settle", stage="synthesis", amount=17)
        assert again["synthesis_spent"] == 17
        failed = command(c, "fail")
        assert failed["state"] == "failed" and failed["slot_released"] is True

    case(
        "revoked_source_keeps_idempotent_settlement_and_failure",
        settled_after_revocation,
    )

    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text(
                "SELECT gmi.configure_competition_collection("
                ":o,CAST(:p AS jsonb),CAST(:r AS jsonb),true)"
            ),
            dict(o=owner, p=plan.model_dump_json(), r=json.dumps(rows)),
        )
    with authorization_scope(proof), factory(owner) as u:
        result = complete(u._session, reserve=False)
        assert result["state"] == "completed"
        u.commit()
    with admin.connect() as c:
        final_cost = c.execute(cost_query, dict(o=owner)).one()
        assert final_cost == (initial_cost[0], initial_cost[1] + 34, initial_cost[2])
    passed.append("committed_model_fees_and_occupancy_exactly_once")
    return passed
