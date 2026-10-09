"""Native finite product expiry; no provider lookup or report content IO."""

import json
from datetime import UTC, datetime, timedelta
from time import sleep
from uuid import uuid4

from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import PRODUCT_LEASE, StageCharge
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.storage.postgresql.automatic_recovery import (
    PostgresqlRecoveryStore,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.native_identity_pg import snapshot_data


def verify(resources, proofs, output):
    admin, runtime, *_, owners = resources
    owner, proof = owners[2], proofs[2]
    passed = []
    closed_cases = []
    store = PostgresqlRecoveryStore(runtime.authenticated_engine)

    def factory(target):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=target
        )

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

    def reserve_at(stamp, index=2):
        target, auth = owners[index], proofs[index]
        context = ProductExecutionContext(target, uuid4(), uuid4().hex * 2)
        with authorization_scope(auth), factory(target) as u:
            # Synthetic server-clock input at INSERT only; no frozen row rewrites.
            repository = u.daily_products
            repository._now = lambda: stamp
            value = repository.reserve(
                context.attempt_id, context.request_sha256, "report", plan
            ).attempt
            u.commit()
        return context, value

    def read(context, index=2):
        with authorization_scope(proofs[index]), factory(context.owner_user_id) as u:
            return u.daily_products.read(context.attempt_id)

    def own_maintenance(index=2):
        with authorization_scope(proofs[index]), factory(owners[index]) as u:
            value = u._session.scalar(
                text("SELECT gmi.maintain_owned_daily_products(:owner)"),
                {"owner": owners[index]},
            )
            u.commit()
            return value

    # None of these old fixtures has an operation, model registration or response.
    old = datetime.now(UTC) - timedelta(days=2)
    foreign, foreign_before = reserve_at(old, 1)
    local, local_before = reserve_at(old)
    before = snapshot_data(admin)
    assert read(local) == local_before
    assert snapshot_data(admin) == before
    assert own_maintenance() == 1
    local_after = read(local)
    assert local_after == local_before.expire_after_fencing(local_after.closed_at)
    assert local_after.held_units == local_after.spent_units == 0
    assert read(foreign, 1) == foreign_before
    before = snapshot_data(admin)
    assert own_maintenance() == 0
    assert snapshot_data(admin) == before
    passed.append("unstarted_expiry_owner_scope_idempotency_and_reads_are_pure")

    with authorization_scope(proof), factory(owner) as u:
        try:
            u._session.scalar(
                text("SELECT gmi.maintain_owned_daily_products(:owner)"),
                {"owner": owners[1]},
            )
        except DBAPIError:
            pass
        else:
            raise AssertionError("Foreign maintenance was authorized.")
    for engine in (runtime.authenticated_engine, runtime.operator_engine):
        try:
            with engine.begin() as c:
                c.scalar(text("SELECT gmi.reap_daily_products(NULL)"))
        except DBAPIError:
            pass
        else:
            raise AssertionError("Internal product reaper was exposed.")
    passed.append("unprivileged_reaper_and_foreign_owner_rejected")

    # Even when provider lookup is disabled, the local maintenance scheduler works.
    with admin.connect() as c:
        assert c.scalar(text("SELECT enabled FROM gmi.model_recovery_control")) is False
    assert store.next_delay() == 1.0
    before = snapshot_data(admin)
    injected = []

    def fail_after_reap(connection, cursor, statement, parameters, ctx, many):
        if statement.startswith("SELECT gmi.claim_model_recovery("):
            injected.append(True)
            connection.exec_driver_sql("SELECT 1/0")

    event.listen(runtime.authenticated_engine, "after_cursor_execute", fail_after_reap)
    try:
        try:
            store.claim()
        except DBAPIError:
            assert injected
        else:
            raise AssertionError("Faulted expiry transaction committed.")
    finally:
        event.remove(
            runtime.authenticated_engine, "after_cursor_execute", fail_after_reap
        )
    assert snapshot_data(admin) == before
    assert store.claim() is None
    foreign_after = read(foreign, 1)
    assert foreign_after == foreign_before.expire_after_fencing(foreign_after.closed_at)
    passed.append("scheduled_cleanup_without_lookup_or_session_and_atomic_rollback")

    admission = ResearchCostAdmission(
        factory,
        queue=PostgresqlModelQueue(factory),
        execution_factory=lambda op, target, auth: BoundModelExecution(
            factory, "research", op, target, auth
        ),
    )
    for invoked in (False, True):
        # Independent synthetic owners avoid reusing the first owner's active
        # SC20 sixty-second isolation. That shared guard is not changed here.
        index = 0 if invoked else 2
        owner, proof = owners[index], proofs[index]
        started = datetime.now(UTC) - PRODUCT_LEASE + timedelta(seconds=12)
        context, reserved = reserve_at(started, index)
        with authorization_scope(proof), product_execution_scope(context):
            operation = admission.reserve(owner, policy.model)
        admission.dispatch(operation, "extraction")
        request = ModelRequestBinding(
            operation_id=operation.operation_id,
            stage="extraction",
            model=policy.model,
            request_sha256=uuid4().hex * 2,
        )
        operation.execution.register(request, policy)
        if invoked:
            operation.execution.invoked(request)
        pending = read(context, index)
        remaining = (reserved.expires_at - datetime.now(UTC)).total_seconds()
        assert 0 < remaining <= 12, "Fixture must register inside the real lease."
        sleep(remaining + 0.05)
        before = snapshot_data(admin)
        assert store.claim() is None
        assert read(context, index) == pending  # a running fee slot is not guessed away
        assert snapshot_data(admin) == before
        assert store.next_delay() > 1
        with admin.begin() as c:
            # Exact owned synthetic queue-clock fixture; never available to runtime.
            c.execute(
                text(
                    "UPDATE gmi.model_queue SET "
                    "created_at=clock_timestamp()-interval '301 seconds',"
                    "deadline=clock_timestamp()-interval '1 second' "
                    "WHERE kind='research' AND operation_id=:o"
                ),
                {"o": operation.operation_id},
            )
        assert store.claim() is None
        expired = read(context, index)
        assert expired == pending.expire_after_fencing(expired.closed_at)
        assert expired.held_units == policy.reserve("extraction")
        assert expired.spent_units == 0 and expired.result is None
        with admin.connect() as c:
            row = c.execute(
                text(
                    "SELECT slot_released,closed,extraction_state,synthesis_state "
                    "FROM gmi.research_cost_operations WHERE operation_id=:o"
                ),
                {"o": operation.operation_id},
            ).one()
            assert tuple(row) == (True, True, "dispatched", "released")
            assert (
                c.scalar(
                    text("SELECT state FROM gmi.model_queue WHERE operation_id=:o"),
                    {"o": operation.operation_id},
                )
                == "expired"
            )
            assert (
                c.scalar(text("SELECT active_count FROM gmi.research_cost_control"))
                == 0
            )
        before = snapshot_data(admin)
        assert store.claim() is None
        assert snapshot_data(admin) == before
        try:
            operation.execution.register(
                request.model_copy(update={"stage": "synthesis"}), policy
            )
        except ResearchCostUncertain:
            pass
        else:
            raise AssertionError("Fenced worker registered a later stage.")
        assert snapshot_data(admin) == before
        closed_cases.append((context, proof, operation.execution, request, expired))
        passed.append(
            "expired_"
            + ("invoked" if invoked else "unconfirmed")
            + "_worker_keeps_risk"
        )

    result = {
        "checks": passed,
        "scope": "synthetic_native_product_expiry",
        "provider_calls": 0,
        "production_sql": 0,
        "complete_product_acceptance": False,
    }
    (output / "daily-expiry-cases.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), end="\n", flush=True)
    return closed_cases
