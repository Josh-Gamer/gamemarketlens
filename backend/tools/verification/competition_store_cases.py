"""Actual SC30 guards, candidate source queue and atomic receipt transitions."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.storage.postgresql.competition_collection_store import TABLES
from tools.verification.native_identity_pg import snapshot_data

OBSERVATION = json.dumps(
    dict(status_code=200, received_bytes=0, body_complete=True, elapsed_ms=1)
).encode()
COMMAND = text(
    "SELECT gmi.competition_collection_command(:o,:r,:run,:action,:stage,"
    ":binding,CAST(:plan AS jsonb),:payload)"
)
QUEUE = text(
    "SELECT gmi.source_turn_command(:o,:ticket,:run,:provider,'report',"
    ":step,:action,:remaining)"
)


def verify(resources, prepared):
    admin, runtime, *_ = resources
    proof, other, factory, run, report, plan = prepared
    owner, ticket = proof.owner, uuid4()
    profile = plan.profiles[0].igdb_id
    token = f"igdb-{profile}-token"
    step = f"competition-igdb-{profile}"
    passed = []
    initial = snapshot_data(admin)

    def command(c, action="inspect", stage=None, **changed):
        args = dict(
            o=owner,
            r=report,
            run=run,
            action=action,
            stage=stage,
            binding="c" * 64,
            plan=plan.model_dump_json(),
            payload=None,
        )
        args.update(changed)
        return c.scalar(COMMAND, args)

    def queue(c, action="enter", **changed):
        args = dict(
            o=owner,
            ticket=ticket,
            run=run,
            provider="igdb",
            step=step,
            action=action,
            remaining=114000,
        )
        args.update(changed)
        return c.scalar(QUEUE, args)

    def permit(c):
        assert queue(c)["outcome"] == "running"
        c.execute(
            text("SELECT set_config('app.source_turn_id',:t,true)"), dict(t=str(ticket))
        )

    def run_case(name, callback, *, auth=proof, reject=False, message=None):
        try:
            with (
                authorization_scope(auth),
                completion_scope(True),
                factory(auth.owner) as u,
            ):
                callback(u._session)
                if reject:
                    raise AssertionError(name + " was accepted")
        except DBAPIError as error:
            if not reject:
                raise
            if message is not None:
                assert message in str(error.orig)
        assert snapshot_data(admin) == initial, name + " left changes"
        passed.append(name)

    def inspect(c):
        parsed = CompetitionCollectionRun.model_validate_json(json.dumps(command(c)))
        assert parsed.plan == plan and parsed.run_id == run
        assert all(x.state == "reserved" for x in parsed.collection_receipts)

    run_case("exact_registered_receipt", inspect)
    run_case("cross_owner_rejected", lambda c: command(c), auth=other, reject=True)
    run_case(
        "wrong_session_rejected",
        lambda c: command(c),
        auth=replace(proof, session=uuid4()),
        reject=True,
    )
    run_case(
        "wrong_credential_rejected",
        lambda c: command(c),
        auth=replace(proof, credential_digest=b"z" * 32),
        reject=True,
    )
    run_case(
        "wrong_binding_rejected", lambda c: command(c, binding="e" * 64), reject=True
    )
    run_case("different_plan_rejected", lambda c: command(c, plan="{}"), reject=True)
    run_case(
        "unregistered_run_rejected", lambda c: command(c, run=uuid4()), reject=True
    )
    run_case(
        "payload_scope_rejected", lambda c: command(c, payload=OBSERVATION), reject=True
    )
    run_case(
        "dispatch_without_turn_rejected",
        lambda c: command(c, "source_dispatch", token),
        reject=True,
    )
    for name, changes in (
        ("unplanned_profile", dict(step="competition-igdb-9999999999")),
        ("unplanned_history", dict(provider="itad", step="competition-history-5")),
        ("wrong_provider", dict(provider="itad")),
        ("ordinary_step_on_competition_run", dict(step="igdb")),
        ("unregistered_parent", dict(run=uuid4())),
        ("per_turn_bound_preserved", dict(remaining=120001)),
    ):
        run_case(name, lambda c, changes=changes: queue(c, **changes), reject=True)

    def correct_turn_wrong_call(c):
        permit(c)
        command(c, "source_dispatch", "history-0")

    run_case("turn_cannot_cross_source", correct_turn_wrong_call, reject=True)

    def transition(c):
        permit(c)
        for stage in ("token", "validate", "games", "revoke"):
            call = f"igdb-{profile}-{stage}"
            command(c, "source_dispatch", call)
            command(c, "source_return", call, payload=OBSERVATION)
            command(c, "source_settle", call)
        assert queue(c, "finish")["outcome"] == "closed"
        h = uuid4()
        assert (
            queue(
                c,
                ticket=h,
                provider="itad",
                step="competition-history-0",
                remaining=102000,
            )["remaining_ms"]
            == 12000
        )
        c.execute(
            text("SELECT set_config('app.source_turn_id',:t,true)"), dict(t=str(h))
        )
        command(c, "source_dispatch", "history-0")
        command(c, "source_return", "history-0", payload=OBSERVATION)
        result = command(c, "source_settle", "history-0")
        parsed = CompetitionCollectionRun.model_validate_json(json.dumps(result))
        assert all(row.state == "settled" for row in parsed.collection_receipts)

    run_case("profile_and_history_full_receipts", transition)

    def release(c):
        permit(c)
        command(c, "source_dispatch", token)
        result = command(c, "release_unused")
        assert result["collection_receipts"][0]["state"] == "dispatched"
        assert all(
            row["state"] == "released" for row in result["collection_receipts"][1:]
        )
        assert command(c, "release_unused") == result

    run_case("bulk_release_preserves_unknown_and_is_idempotent", release)

    def close_known(c):
        result = command(c, "fail")
        parsed = CompetitionCollectionRun.model_validate_json(json.dumps(result))
        assert parsed.state == "failed" and parsed.closed_at is not None
        assert parsed.bundle_sha256 is None
        assert all(row.state == "released" for row in parsed.collection_receipts)
        assert all(row.spent_usd_nano is None for row in parsed.collection_receipts)
        assert command(c, "fail") == command(c, "expire") == result

    run_case("close_known_failure_and_exact_replay", close_known)
    run_case(
        "close_early_expiry_refused",
        lambda c: command(c, "expire"),
        reject=True,
        message="Collection deadline has not elapsed.",
    )
    for name, changes, auth in (
        ("owner", {}, other),
        ("session", {}, replace(proof, session=uuid4())),
        ("credential", {}, replace(proof, credential_digest=b"z" * 32)),
        ("binding", {"binding": "d" * 64}, proof),
        ("plan", {"plan": "{}"}, proof),
    ):
        run_case(
            "close_wrong_" + name,
            lambda c, changes=changes: command(c, "fail", **changes),
            auth=auth,
            reject=True,
        )

    def closed_fence(c, *, new_turn=False):
        command(c, "fail")
        if new_turn:
            queue(c)
        else:
            command(c, "source_dispatch", token)

    run_case(
        "close_denies_new_dispatch",
        closed_fence,
        reject=True,
        message="Collection is closed.",
    )
    run_case(
        "close_denies_new_source_turn",
        lambda c: closed_fence(c, new_turn=True),
        reject=True,
        message="Source parent unavailable.",
    )

    def history_close(c, *, returned=False):
        assert (
            queue(c, provider="itad", step="competition-history-0", remaining=102000)[
                "outcome"
            ]
            == "running"
        )
        c.execute(
            text("SELECT set_config('app.source_turn_id',:t,true)"), dict(t=str(ticket))
        )
        command(c, "source_dispatch", "history-0")
        if returned:
            command(c, "source_return", "history-0", payload=OBSERVATION)
        closed = command(c, "fail")
        assert closed["state"] == "uncertain" and closed["bundle_sha256"] is None
        assert closed["collection_receipts"][-1]["spent_usd_nano"] is None
        assert command(c, "fail") == closed
        if not returned:
            command(c, "source_return", "history-0", payload=OBSERVATION)
        final = command(c, "source_settle", "history-0")
        parsed = CompetitionCollectionRun.model_validate_json(json.dumps(final))
        assert parsed.state == "failed" and parsed.bundle_sha256 is None
        assert final["closed_at"] == closed["closed_at"]
        assert parsed.collection_receipts[-1].spent_usd_nano == 0
        assert all(row.state == "released" for row in parsed.collection_receipts[:-1])
        assert (
            queue(c, "finish", provider="itad", step="competition-history-0")["outcome"]
            == "closed"
        )
        assert command(c, "fail") == final

    run_case("close_preserves_dispatched_and_late_known_return", history_close)
    run_case(
        "close_preserves_returned_and_late_settlement",
        lambda c: history_close(c, returned=True),
    )

    def known_token_unknown_cleanup(c):
        permit(c)
        command(c, "source_dispatch", token)
        command(c, "source_return", token, payload=OBSERVATION)
        command(c, "source_settle", token)
        result = command(c, "fail")
        parsed = CompetitionCollectionRun.model_validate_json(json.dumps(result))
        assert parsed.state == "uncertain"
        assert parsed.collection_receipts[0].spent_usd_nano == 0
        assert parsed.collection_receipts[3].state == "released"
        assert parsed.collection_receipts[3].spent_usd_nano is None

    run_case("close_does_not_forge_token_cleanup", known_token_unknown_cleanup)

    # Only this synthetic source row is aged; sessions, permissions and product
    # creation are unchanged. Real SQL time then crosses the stored deadline.
    with admin.begin() as c:
        timestamps = c.execute(
            text(
                "SELECT created_at,updated_at,source_deadline_at,deadline_at "
                "FROM gmi.competition_collection_runs WHERE run_id=:r"
            ),
            dict(r=run),
        ).one()
        c.execute(
            text(
                "UPDATE gmi.competition_collection_runs SET "
                "created_at=statement_timestamp()-interval '40 seconds',"
                "updated_at=statement_timestamp()-interval '40 seconds',"
                "source_deadline_at=statement_timestamp()-interval '27 seconds',"
                "deadline_at=statement_timestamp()+interval '3 seconds' "
                "WHERE run_id=:r"
            ),
            dict(r=run),
        )
    try:
        with authorization_scope(proof), completion_scope(True), factory(owner) as u:
            c = u._session
            early = command(c)
            early_receipt = CompetitionCollectionRun.model_validate_json(
                json.dumps(early)
            )
            observed = c.scalar(text("SELECT clock_timestamp()"))
            assert observed < early_receipt.deadline_at
            try:
                with c.begin_nested():
                    command(c, "expire")
                    raise AssertionError("Premature expiry accepted")
            except DBAPIError as error:
                assert "Collection deadline has not elapsed." in str(error.orig)
            c.execute(text("SELECT pg_sleep(3.1)"))
            final = command(c, "expire")
            assert final["state"] == "failed"
            assert command(c, "expire") == final
            assert final["deadline_at"] == early["deadline_at"]
            assert all(
                row["state"] == "released" for row in final["collection_receipts"]
            )
    finally:
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.competition_collection_runs SET created_at=:a,"
                    "updated_at=:b,source_deadline_at=:c,deadline_at=:d WHERE run_id=:r"
                ),
                dict(
                    r=run,
                    a=timestamps[0],
                    b=timestamps[1],
                    c=timestamps[2],
                    d=timestamps[3],
                ),
            )
    assert snapshot_data(admin) == initial
    passed.append("close_real_clock_expiry_preserves_deadline_and_originals")

    for table in TABLES:
        run_case(
            "no_direct_table_read_" + table,
            lambda c, table=table: c.execute(text(f"SELECT * FROM gmi.{table}")),
            reject=True,
        )
        run_case(
            "no_direct_table_write_" + table,
            lambda c, table=table: c.execute(text(f"DELETE FROM gmi.{table}")),
            reject=True,
        )

    # This conflict is injected into the synthetic audit table to prove that a
    # receipt mutation cannot commit without its event. It is not a production edit.
    with admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO gmi.competition_collection_events "
                "SELECT owner_user_id,run_id,2,'register',NULL,"
                "created_at,collection_receipts "
                "FROM gmi.competition_collection_runs WHERE run_id=:r"
            ),
            dict(r=run),
        )
    fault_snapshot = snapshot_data(admin)
    for action in ("source_dispatch", "fail"):
        try:
            with (
                authorization_scope(proof),
                completion_scope(True),
                factory(owner) as u,
            ):
                if action == "source_dispatch":
                    permit(u._session)
                command(
                    u._session, action, token if action == "source_dispatch" else None
                )
                raise AssertionError("Audit conflict did not abort command")
        except DBAPIError as error:
            assert error.orig.sqlstate == "23505"
        assert snapshot_data(admin) == fault_snapshot
    passed.append("close_audit_failure_rolls_back_state_and_release")
    with admin.begin() as c:
        c.execute(
            text(
                "DELETE FROM gmi.competition_collection_events "
                "WHERE run_id=:r AND revision=2"
            ),
            dict(r=run),
        )
    assert snapshot_data(admin) == initial
    passed.append("audit_failure_rolls_back_receipt_and_turn")

    # Commit the grant first, then race two separately owned short transactions.
    with authorization_scope(proof), completion_scope(True), factory(owner) as u:
        assert queue(u._session)["outcome"] == "running"
        u.commit()
    barrier = Barrier(2)

    def dispatch():
        with authorization_scope(proof), completion_scope(True), factory(owner) as u:
            u._session.execute(text("SET LOCAL statement_timeout='5s'"))
            u._session.execute(
                text("SELECT set_config('app.source_turn_id',:t,true)"),
                dict(t=str(ticket)),
            )
            barrier.wait(timeout=5)
            try:
                command(u._session, "source_dispatch", token)
            except DBAPIError:
                return "rejected"
            u.commit()
            return "dispatched"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: dispatch(), range(2)))
    assert sorted(outcomes) == ["dispatched", "rejected"]
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.competition_collection_events "
                    "WHERE action='source_dispatch'"
                )
            )
            == 1
        )
    passed.append("concurrent_dispatch_at_most_once")

    # Withdraw the finite source grant after actual dispatch. New requests stop;
    # the existing token can still be accounted and revoked without new research.
    configure = text(
        "SELECT gmi.configure_competition_collection("
        ":o,CAST(:p AS jsonb),CAST(:r AS jsonb),:enabled)"
    )
    with admin.connect() as c:
        receipt_template = c.scalar(
            text(
                "SELECT receipts FROM gmi.competition_collection_control "
                "WHERE owner_user_id=:o"
            ),
            dict(o=owner),
        )
    config = dict(o=owner, p=plan.model_dump_json(), r=json.dumps(receipt_template))
    with runtime.operator_engine.begin() as c:
        assert c.scalar(configure, config | dict(enabled=False))
    revoked = snapshot_data(admin)
    with authorization_scope(proof), completion_scope(True), factory(owner) as u:
        c = u._session
        c.execute(
            text("SELECT set_config('app.source_turn_id',:t,true)"), dict(t=str(ticket))
        )
        command(c, "source_return", token, payload=OBSERVATION)
        command(c, "source_settle", token)
        before_denial = command(c)
        for callback, message in (
            (
                lambda: command(c, "source_dispatch", f"igdb-{profile}-validate"),
                "Collection parent is no longer available.",
            ),
            (
                lambda: queue(
                    c, ticket=uuid4(), provider="itad", step="competition-history-0"
                ),
                "Competition source step unavailable.",
            ),
        ):
            try:
                with c.begin_nested():
                    callback()
                    raise AssertionError("Revoked source grant admitted new work")
            except DBAPIError as error:
                assert message in str(error.orig)
            assert command(c) == before_denial
        cleanup = f"igdb-{profile}-revoke"
        command(c, "source_dispatch", cleanup)
        command(c, "source_return", cleanup, payload=OBSERVATION)
        result = command(c, "source_settle", cleanup)
        assert result["collection_receipts"][3]["state"] == "settled"
        # Roll back these synthetic transitions so the independent stale-proof
        # case below starts from the same committed dispatched token.
    assert snapshot_data(admin) == revoked
    with runtime.operator_engine.begin() as c:
        assert c.scalar(configure, config | dict(enabled=True))
    restored = snapshot_data(admin)
    grant_tables = {
        "competition_collection_control",
        "competition_collection_control_events",
    }
    assert {k: v for k, v in restored.items() if k not in grant_tables} == {
        k: v for k, v in revoked.items() if k not in grant_tables
    }
    passed.append("revoked_grant_denies_work_preserves_bound_return_cleanup")

    # Expire the trusted observation in the isolated fixture; leave the original
    # session unchanged. New work fails, but bound return and token cleanup work.
    with admin.begin() as c:
        c.exec_driver_sql(
            "UPDATE gmi.password_revalidation_requests SET "
            "started_at=started_at-interval '601 seconds',"
            "deadline=deadline-interval '601 seconds',"
            "valid_until=valid_until-interval '601 seconds',"
            "received_at=received_at-interval '601 seconds',"
            "decision_at=decision_at-interval '601 seconds',"
            "confirmed_at=confirmed_at-interval '601 seconds'"
        )
        c.exec_driver_sql(
            "UPDATE gmi.password_revalidation_observations "
            "SET valid_until=valid_until-interval '601 seconds'"
        )
    with authorization_scope(proof), completion_scope(True), factory(owner) as u:
        c = u._session
        command(c, "source_return", token, payload=OBSERVATION)
        command(c, "source_settle", token)
        bound_before = command(c)
        for callback in (
            lambda: c.scalar(
                text("SELECT gmi.password_business_guard(:o)"), dict(o=owner)
            ),
            lambda: command(c, "source_dispatch", f"igdb-{profile}-validate"),
            lambda: queue(
                c, ticket=uuid4(), provider="itad", step="competition-history-0"
            ),
        ):
            try:
                with c.begin_nested():
                    callback()
                    raise AssertionError("Expired password observation granted work")
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0002"
            assert command(c) == bound_before
        c.execute(
            text("SELECT set_config('app.source_turn_id',:t,true)"), dict(t=str(ticket))
        )
        revoke = f"igdb-{profile}-revoke"
        command(c, "source_dispatch", revoke)
        command(c, "source_return", revoke, payload=OBSERVATION)
        command(c, "source_settle", revoke)
        result = command(c, "release_unused")
        parsed = CompetitionCollectionRun.model_validate_json(json.dumps(result))
        assert all(
            row.state in {"settled", "released"} for row in parsed.collection_receipts
        )
        assert queue(c, "finish")["outcome"] == "closed"
        u.commit()
    passed.append("stale_auth_denies_work_preserves_bound_return_cleanup")

    barrier = Barrier(2)

    def close_concurrently():
        with authorization_scope(proof), completion_scope(True), factory(owner) as u:
            barrier.wait(timeout=5)
            result = u.strategy.collection_command(
                report, run, "fail", binding="c" * 64, plan=plan
            )
            u.commit()
            return result

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(close_concurrently) for _ in range(2)]
        closed = [future.result(timeout=10) for future in futures]
    assert closed[0] == closed[1]
    assert closed[0].state == "failed" and closed[0].closed_at is not None
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.competition_collection_events "
                    "WHERE run_id=:r AND action='fail'"
                ),
                dict(r=run),
            )
            == 1
        )
    passed.append("close_concurrent_stale_proof_replay_one_audit_event")

    final = snapshot_data(admin)
    for name in (
        "research_cost_control",
        "research_cost_owners",
        "research_cost_operations",
        "model_executions",
        "model_queue",
        "daily_product_attempts",
        "daily_product_days",
        "daily_product_events",
        "automatic_reports",
        "automatic_report_artifacts",
    ):
        assert final[name] == initial[name], name + " changed through source command"
    passed.append("model_fee_daily_and_original_records_unchanged")
    return passed
