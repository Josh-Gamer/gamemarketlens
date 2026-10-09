"""Real PostgreSQL lock waits, with no provider, private input or production IO."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import event, text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.storage.persistence_errors import PersistenceUnavailableError
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.native_identity_pg import snapshot_data


def verify(resources, proofs, output):
    admin, runtime, *_, owners = resources
    owner, proof = owners[2], proofs[2]

    def factory():
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=owner
        )

    with admin.connect() as c:
        report_id = c.scalar(
            text(
                "SELECT report_id FROM gmi.automatic_reports "
                "WHERE owner_user_id=:owner AND lifecycle_state='active' "
                "ORDER BY report_id LIMIT 1"
            ),
            {"owner": owner},
        )
    assert report_id is not None
    before = snapshot_data(admin)
    checks = []
    blockers = {
        "configuration": "SELECT pg_advisory_xact_lock(18413,14)",
        "cost_row": "SELECT singleton FROM gmi.research_cost_control FOR UPDATE",
    }
    commands = {
        "availability": "SELECT gmi.research_cost_availability(:owner)",
        "queue_cancel": (
            "SELECT gmi.model_queue_command(:owner,'research',:operation,'cancel')"
        ),
        "legacy_model_transaction": "SELECT gmi.lock_daily_product_execution(:owner)",
    }
    for lock_name, lock_sql in blockers.items():
        for path, command in commands.items():
            started = Event()
            worker_pid = []

            def mark(connection, cursor, statement, parameters, ctx, many):
                if statement.startswith(command.split("(")[0] + "("):
                    worker_pid.append(
                        connection.exec_driver_sql(
                            "SELECT pg_backend_pid()"
                        ).scalar_one()
                    )
                    started.set()

            def mutate():
                with authorization_scope(proof), factory() as u:
                    if path == "legacy_model_transaction":
                        u.daily_products.lock_execution(required=False)
                        result = True
                    else:
                        u._session.execute(text("SET LOCAL lock_timeout='1s'"))
                        u._session.execute(text("SET LOCAL statement_timeout='5s'"))
                        result = u._session.scalar(
                            text(command), {"owner": owner, "operation": uuid4()}
                        )
                    u.commit()
                    return result

            event.listen(runtime.authenticated_engine, "before_cursor_execute", mark)
            try:
                with ThreadPoolExecutor(max_workers=1) as pool:
                    with admin.begin() as c:
                        c.execute(text(lock_sql))
                        future = pool.submit(mutate)
                        assert started.wait(5), "Worker did not reach lock boundary."
                        deadline = monotonic() + 0.75
                        while not c.scalar(
                            text("SELECT pg_backend_pid()=ANY(pg_blocking_pids(:pid))"),
                            {"pid": worker_pid[0]},
                        ):
                            assert monotonic() < deadline, "Worker was not blocked."
                            sleep(0.01)
                        # Authenticated canonical read must finish while the fee
                        # lock is still held and the model worker is still waiting.
                        with authorization_scope(proof), factory() as reading:
                            original = reading.automatic_reports.read_active(report_id)
                            assert original.report_json_bytes
                        c.execute(
                            text(
                                "SELECT user_id FROM gmi.users "
                                "WHERE user_id=:owner FOR UPDATE NOWAIT"
                            ),
                            {"owner": owner},
                        )
                        c.execute(
                            text(
                                "SELECT session_id FROM gmi.application_sessions "
                                "WHERE user_id=:owner FOR UPDATE NOWAIT"
                            ),
                            {"owner": owner},
                        )
                    assert future.result(timeout=5) in {True, "available", "cancelled"}
            finally:
                event.remove(
                    runtime.authenticated_engine, "before_cursor_execute", mark
                )
            assert snapshot_data(admin) == before
            checks.append(lock_name + "_" + path + "_no_owner_inversion_saved_read_ok")

    # A genuine lock timeout is a failed transaction, never a provider permit,
    # partial counter update, or transparent automatic retry.
    with ThreadPoolExecutor(max_workers=1) as pool:
        with admin.begin() as c:
            c.execute(text(blockers["cost_row"]))

            def time_out():
                with authorization_scope(proof), factory() as u:
                    u.daily_products.lock_execution()
                    raise AssertionError("An unavailable lock was acquired.")

            future = pool.submit(time_out)
            try:
                future.result(timeout=5)
            except PersistenceUnavailableError:
                pass
            else:
                raise AssertionError("Lock contention did not fail within its budget.")
    assert snapshot_data(admin) == before
    with authorization_scope(proof), factory() as u:
        u.daily_products.lock_execution(required=False)
        u.commit()
    assert snapshot_data(admin) == before
    checks.append("timeout_rolls_back_and_following_transaction_recovers")

    def read_saved():
        with authorization_scope(proof), factory() as u:
            assert u._session.scalar(text("SHOW lock_timeout")) == "1s"
            assert u._session.scalar(text("SHOW statement_timeout")) == "5s"
            return u.automatic_reports.read_active(report_id).report_json_bytes

    # A plain read must not depend on a mutating repository to set its limits.
    with ThreadPoolExecutor(max_workers=1) as pool:
        with admin.begin() as c:
            c.execute(
                text("SELECT user_id FROM gmi.users WHERE user_id=:o FOR UPDATE"),
                {"o": owner},
            )
            future = pool.submit(read_saved)
            try:
                future.result(timeout=5)
            except PersistenceUnavailableError:
                pass
            else:
                raise AssertionError("Saved read ignored its owner lock deadline.")
    assert snapshot_data(admin) == before
    assert read_saved()
    checks.append("ordinary_read_lock_timeout_rolls_back_and_recovers")
    result = {"checks": checks, "production_sql": 0, "provider_calls": 0}
    (output / "daily-lock-cases.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
