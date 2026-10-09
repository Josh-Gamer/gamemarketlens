"""Worker loss before request registration; real isolated PostgreSQL only."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import PRODUCT_LEASE, StageCharge
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.storage.persistence_errors import PersistenceError
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.native_identity_pg import snapshot_data


def verify(resources, proofs, output):
    admin, runtime, *_, owners = resources
    owner, proof = owners[2], proofs[2]
    passed = []
    admission_clock = None

    class SyntheticClockUnitOfWork(PostgresqlAuthenticatedPersistenceUnitOfWork):
        @property
        def daily_products(self):
            repository = super().daily_products
            if admission_clock is not None:
                repository._now = lambda: admission_clock
            return repository

    def factory(target):
        return SyntheticClockUnitOfWork(
            runtime.factories.authenticated, owner_user_id=target
        )

    queue = PostgresqlModelQueue(factory)
    with authorization_scope(proof), factory(owner) as u:
        policy = u.research_cost.policy()
    plan = tuple(
        StageCharge(
            stage=stage,
            cost_policy=policy,
            reserved_units=policy.reserve(stage),
            state="planned",
        )
        for stage in ("extraction", "synthesis")
    )

    def counters():
        with admin.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count "
                        "FROM gmi.research_cost_control"
                    )
                ).one()
            )

    def maintain():
        with authorization_scope(proof), factory(owner) as u:
            result = u._session.scalar(
                text("SELECT gmi.maintain_owned_daily_products(:owner)"),
                {"owner": owner},
            )
            u.commit()
            return result

    for point in ("bound", "queued", "reserved"):
        context = ProductExecutionContext(owner, uuid4(), uuid4().hex * 2)
        operation = uuid4()
        start = datetime.now(UTC) - PRODUCT_LEASE + timedelta(seconds=12)
        # Simulate valid admission at creation, then resume the wall clock for
        # actual SQL expiry/cleanup. Never weaken the remaining-budget guard.
        admission_clock = start
        baseline = counters()
        with authorization_scope(proof), factory(owner) as u:
            repository = u.daily_products
            reserved = repository.reserve(
                context.attempt_id, context.request_sha256, "report", plan
            ).attempt
            u.commit()
        with authorization_scope(proof), factory(owner) as u:
            u.daily_products.operation(context, "research", operation, bind=True)
            u.commit()
        bound_snapshot = snapshot_data(admin)
        # A replay cannot supply a second scheduling permit, even before a queue.
        try:
            with authorization_scope(proof), factory(owner) as u:
                u.daily_products.operation(context, "research", operation, bind=True)
                u.commit()
        except PersistenceError:
            pass
        else:
            raise AssertionError("A repeated operation binding was admitted.")
        assert snapshot_data(admin) == bound_snapshot
        if point != "bound":
            with authorization_scope(proof), product_execution_scope(context):
                queue.acquire(owner, "research", operation)
            if point == "reserved":
                with authorization_scope(proof), factory(owner) as u:
                    assert u.research_cost.command(
                        operation, "reserve", policy=policy
                    ) == {
                        "outcome": "reserved",
                        "policy": policy.model_dump(mode="json"),
                    }
                    u.daily_products.operation(context, "research", operation)
                    u.commit()
                assert counters() == (
                    baseline[0],
                    baseline[1] + sum(s.reserved_units for s in plan),
                    baseline[2] + 1,
                )
            before = snapshot_data(admin)
            try:
                with authorization_scope(proof), factory(owner) as u:
                    u.daily_products.fail_after_fencing(context.attempt_id)
                    u.commit()
            except PersistenceError:
                pass
            else:
                raise AssertionError("A live linked queue was falsely fenced.")
            assert snapshot_data(admin) == before
            with admin.begin() as c:
                # Task-owned synthetic queue clock, never an application operation.
                c.execute(
                    text(
                        "UPDATE gmi.model_queue SET "
                        "created_at=clock_timestamp()-interval '301 seconds',"
                        "deadline=clock_timestamp()-interval '1 second' "
                        "WHERE kind='research' AND operation_id=:o"
                    ),
                    {"o": operation},
                )
        admission_clock = None
        remaining = (reserved.expires_at - datetime.now(UTC)).total_seconds()
        assert 0 < remaining <= 12, "Binding fixture must finish inside its lease."
        sleep(remaining + 0.05)
        before = snapshot_data(admin)

        def fail_after_cleanup(connection, cursor, statement, parameters, ctx, many):
            if statement.startswith("SELECT gmi.maintain_owned_daily_products("):
                connection.exec_driver_sql("SELECT 1/0")

        event.listen(
            runtime.authenticated_engine, "after_cursor_execute", fail_after_cleanup
        )
        try:
            try:
                maintain()
            except DBAPIError:
                pass
            else:
                raise AssertionError("Faulted cleanup committed.")
        finally:
            event.remove(
                runtime.authenticated_engine, "after_cursor_execute", fail_after_cleanup
            )
        assert snapshot_data(admin) == before
        assert maintain() == 1
        assert counters() == baseline
        with authorization_scope(proof), factory(owner) as u:
            closed = u.daily_products.read(context.attempt_id)
            assert closed.closed_at is not None and closed.result is None
            assert closed.spent_units == closed.held_units == 0
            assert all(s.state == "cancelled" for s in closed.stages)
        terminal = snapshot_data(admin)
        assert maintain() == 0
        assert snapshot_data(admin) == terminal
        assert terminal["model_executions"] == before["model_executions"]
        assert (
            terminal["daily_product_operations"] == before["daily_product_operations"]
        )
        for table in (
            "daily_product_attempts",
            "daily_product_days",
            "daily_product_events",
        ):
            assert [r for r in terminal[table] if r["owner_user_id"] != str(owner)] == [
                r for r in before[table] if r["owner_user_id"] != str(owner)
            ]
        # The entire attempted queue transaction rolls back on a closed product.
        try:
            with authorization_scope(proof), product_execution_scope(context):
                denied = queue._command(owner, "research", operation, "enter")
        except PersistenceError:
            pass
        else:
            assert denied in {"queue_duplicate", "queue_expired"}
        assert snapshot_data(admin) == terminal
        # A paused pre-reservation worker must not commit fees after closure.
        if point == "bound":
            try:
                with authorization_scope(proof), factory(owner) as u:
                    u.research_cost.command(operation, "reserve", policy=policy)
                    u.daily_products.operation(context, "research", operation)
                    u.commit()
            except PersistenceError:
                pass
            except DBAPIError as error:
                assert "Model queue permit unavailable." in str(error.orig)
            else:
                raise AssertionError("Closed product regained fee admission.")
            assert snapshot_data(admin) == terminal
        passed.append(point + "_loss_atomic_cleanup_no_fee_no_replay")

    # A closing worker must wait on the shared fee row before taking the owner
    # row. Holding that row in another real transaction makes an inversion fail
    # at PostgreSQL's lock timeout, instead of relying on a scheduling sleep.
    context = ProductExecutionContext(owner, uuid4(), uuid4().hex * 2)
    with authorization_scope(proof), factory(owner) as u:
        u.daily_products.reserve(
            context.attempt_id, context.request_sha256, "report", plan
        )
        u.commit()
    at_shared_lock = Event()
    worker_pid = []

    def closing(connection, cursor, statement, parameters, ctx, many):
        if statement.startswith("SELECT gmi.lock_daily_product_execution("):
            worker_pid.append(
                connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
            )
            at_shared_lock.set()

    def close_product():
        with authorization_scope(proof), factory(owner) as u:
            closed = u.daily_products.fail_after_fencing(context.attempt_id)
            u.commit()
            return closed

    event.listen(runtime.authenticated_engine, "before_cursor_execute", closing)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            with admin.begin() as c:
                c.execute(
                    text("SELECT singleton FROM gmi.research_cost_control FOR UPDATE")
                )
                future = pool.submit(close_product)
                assert at_shared_lock.wait(5), "Close did not reach its shared lock."
                deadline = monotonic() + 0.75
                while not c.scalar(
                    text("SELECT pg_backend_pid()=ANY(pg_blocking_pids(:pid))"),
                    {"pid": worker_pid[0]},
                ):
                    assert monotonic() < deadline, (
                        "No real blocked worker was observed."
                    )
                    sleep(0.01)
                c.execute(text("SET LOCAL lock_timeout='1s'"))
                c.execute(
                    text("SELECT user_id FROM gmi.users WHERE user_id=:o FOR UPDATE"),
                    {"o": owner},
                )
            closed = future.result(timeout=5)
            assert closed.closed_at is not None and closed.held_units == 0
    finally:
        event.remove(runtime.authenticated_engine, "before_cursor_execute", closing)
    before = snapshot_data(admin)
    try:
        with authorization_scope(proof), factory(owner) as u:
            u.daily_products.operation(context, "research", uuid4(), bind=True)
            u.commit()
    except PersistenceError:
        pass
    else:
        raise AssertionError("Closure raced into a new operation binding.")
    assert snapshot_data(admin) == before
    passed.append(
        "concurrent_closure_takes_shared_lock_before_owner_and_rejects_late_bind"
    )

    # The immutable link is readable by its owner, never freely mutable.
    for action in (
        "UPDATE gmi.daily_product_operations SET kind=kind",
        "DELETE FROM gmi.daily_product_operations",
    ):
        try:
            with authorization_scope(proof), factory(owner) as u:
                u._session.execute(text(action))
        except DBAPIError:
            pass
        else:
            raise AssertionError("Runtime could mutate immutable operation mapping.")
    result = dict(checks=passed, production_sql=0, provider_calls=0)
    (output / "daily-operation-cases.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
