"""Settlement-first product closure against the real restricted PostgreSQL roles.

All provider responses are original synthetic fixtures. No global receipt, day,
attempt or policy is reset to arrange the reverse ordering.
"""

import json
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import DailyUsage, ProductExecutionBinding
from game_market_intel.research_reports.automatic_model_recovery import check_response
from game_market_intel.research_reports.model_execution import bound_observation
from game_market_intel.storage.persistence_errors import PersistenceError
from game_market_intel.storage.postgresql.automatic_recovery import (
    PostgresqlRecoveryStore,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.automatic_recovery_cases import SyntheticLookup
from tools.verification.model_queue_settlement_cases import verify_fenced
from tools.verification.native_identity_pg import snapshot_data

SYNC = text("SELECT gmi.synchronize_closed_daily_product(:owner,:attempt)")


def factory_for(runtime, owner):
    return PostgresqlAuthenticatedPersistenceUnitOfWork(
        runtime.factories.authenticated, owner_user_id=owner
    )


def verify_unfenced(resources, context, proof):
    admin, runtime, *_ = resources
    before = snapshot_data(admin)
    try:
        with (
            authorization_scope(proof),
            factory_for(runtime, context.owner_user_id) as u,
        ):
            u.daily_products.fail_after_fencing(context.attempt_id)
            u.commit()
    except PersistenceError:
        pass
    else:
        raise AssertionError("A live fee worker allowed product closure.")
    assert snapshot_data(admin) == before


def verify(resources, context, proof, execution, request, output):
    admin, runtime, *_, owners = resources
    owner, kind = context.owner_user_id, execution._kind
    store = PostgresqlRecoveryStore(runtime.authenticated_engine)
    passed = []

    def read():
        with authorization_scope(proof), factory_for(runtime, owner) as u:
            return u.daily_products.read(context.attempt_id)

    def counts(window):
        with admin.connect() as c:
            return {
                "global": dict(
                    c.execute(
                        text(
                            "SELECT held_units,spent_units,active_count "
                            "FROM gmi.research_cost_control"
                        )
                    )
                    .mappings()
                    .one()
                ),
                "owner": dict(
                    c.execute(
                        text(
                            "SELECT held_units,spent_units,active_count "
                            "FROM gmi.research_cost_owners WHERE owner_user_id=:o"
                        ),
                        {"o": owner},
                    )
                    .mappings()
                    .one()
                ),
                "day": c.scalar(
                    text(
                        "SELECT usage FROM gmi.daily_product_days "
                        "WHERE owner_user_id=:o AND day=:d"
                    ),
                    {"o": owner, "d": window.day},
                ),
            }

    pending = read()
    assert pending.closed_at is None and pending.result is None
    binding = ProductExecutionBinding(kind=kind, request=request)
    index = next(i for i, s in enumerate(pending.stages) if s.execution == binding)
    parameters = {"owner": owner, "attempt": context.attempt_id}
    before = snapshot_data(admin)
    # Open products, forged owners and missing authorization cannot synchronize.
    for parameters_denied in (
        parameters,
        {**parameters, "owner": next(o for o in owners if o != owner)},
    ):
        try:
            with authorization_scope(proof), factory_for(runtime, owner) as u:
                u._session.scalar(SYNC, parameters_denied)
        except DBAPIError:
            pass
        else:
            raise AssertionError("Open or foreign synchronization was admitted.")
    for engine in (runtime.authenticated_engine, runtime.operator_engine):
        try:
            with engine.begin() as c:
                c.scalar(SYNC, parameters)
        except DBAPIError:
            pass
        else:
            raise AssertionError("Synchronization bypassed owner authorization.")
    assert snapshot_data(admin) == before
    passed.append("open_foreign_and_unauthorized_sync_rejected")

    lookup = SyntheticLookup(request, "resp_early_" + uuid4().hex)
    observation = bound_observation(request, lookup.value)
    assert observation is not None
    execution.observe(observation)
    observed = read()
    assert observed.closed_at is None
    # The recovery worker sees the retained observation independently of product close.
    assert store.claim() is None
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.model_recovery_jobs SET next_at=clock_timestamp() "
                "WHERE kind=:k AND operation_id=:o AND stage=:s"
            ),
            {"k": kind, "o": request.operation_id, "s": request.stage},
        )
    lease = store.claim()
    assert lease is not None and lease.binding == request
    result = check_response(lease, lookup, clock=lambda: datetime.now(UTC))
    assert result.result == "terminal_usage" and lookup.calls == 1
    before_counts = counts(observed.window)
    assert store.finish(lease, result)
    assert read() == observed  # Independently settled fee is not a publication.
    settled_counts = counts(observed.window)
    amount = result.evidence.amount_usd_nano
    released = observed.stages[index].reserved_units
    assert settled_counts["day"] == before_counts["day"]
    for layer in ("global", "owner"):
        assert settled_counts[layer] == {
            **before_counts[layer],
            "spent_units": before_counts[layer]["spent_units"] + amount,
            "held_units": before_counts[layer]["held_units"] - released,
        }
    passed.append("verified_fee_receipt_precedes_product_closure")

    # Both failure points must roll back the closure, totals AND appended events.
    for target in (
        "INSERT INTO gmi.daily_product_events(",
        "SELECT gmi.synchronize_closed_daily_product(",
    ):
        before = snapshot_data(admin)
        injected = []

        def fault(connection, cursor, statement, parameters, ctx, many):
            if statement.startswith(target):
                injected.append(True)
                connection.exec_driver_sql("SELECT 1/0")

        event.listen(runtime.authenticated_engine, "after_cursor_execute", fault)
        try:
            try:
                with authorization_scope(proof), factory_for(runtime, owner) as u:
                    u.daily_products.fail_after_fencing(context.attempt_id)
                    u.commit()
            except PersistenceError:
                assert injected
            else:
                raise AssertionError("Faulted closure committed.")
        finally:
            event.remove(runtime.authenticated_engine, "after_cursor_execute", fault)
        assert snapshot_data(admin) == before
    passed.append("closure_and_synchronization_faults_roll_back_atomically")

    with authorization_scope(proof), factory_for(runtime, owner) as u:
        closed = u.daily_products.fail_after_fencing(context.attempt_id)
        u.commit()
    assert read() == closed
    expected = observed.fail_after_fencing(closed.closed_at)
    expected = expected.reconcile(
        binding.stage, amount, closed.stages[index].reconciled_at
    )
    assert closed == expected
    assert closed.result is None and closed.held_units == 0
    after_counts = counts(observed.window)
    assert after_counts["global"] == settled_counts["global"]
    assert after_counts["owner"] == settled_counts["owner"]
    old_day = DailyUsage.from_attempts(owner, observed.window, (observed,))
    new_day = DailyUsage.from_attempts(owner, closed.window, (closed,))
    fields = (
        "successful_reports",
        "reserved_reports",
        "paid_attempts",
        "reserved_attempts",
        "spent_units",
        "held_units",
    )
    assert after_counts["day"] == {
        **settled_counts["day"],
        **{
            k: settled_counts["day"][k] - getattr(old_day, k) + getattr(new_day, k)
            for k in fields
        },
    }
    passed.append("original_day_reconciled_without_global_or_slot_second_release")

    before = snapshot_data(admin)
    with authorization_scope(proof), factory_for(runtime, owner) as u:
        assert u.daily_products.fail_after_fencing(context.attempt_id) == closed
        assert u._session.scalar(SYNC, parameters) is False
        u.commit()
    assert store.finish(lease, result)
    execution.observe(observation)
    assert snapshot_data(admin) == before and lookup.calls == 1
    verify_fenced(resources, kind, request.operation_id)
    passed.append("duplicate_close_receipt_and_observation_are_idempotent")
    result_record = {
        "checks": passed,
        "scope": "synthetic_native_settlement_first_" + kind + "_" + request.stage,
        "provider_calls": 0,
        "production_sql": 0,
        "complete_product_acceptance": False,
    }
    (output / ("daily-close-" + kind + "-" + request.stage + ".json")).write_text(
        json.dumps(result_record, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result_record), flush=True)


def verify_research(resources, proofs, output):
    from game_market_intel.daily_product_usage import StageCharge
    from game_market_intel.research_reports.model_execution import ModelRequestBinding
    from game_market_intel.research_reports.product_execution import (
        ProductExecutionContext,
        product_execution_scope,
    )
    from game_market_intel.storage.postgresql.model_execution_admission import (
        BoundModelExecution,
    )
    from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
    from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission

    admin, runtime, *_, owners = resources
    owner, proof = owners[2], proofs[2]

    def factory(target):
        return factory_for(runtime, target)

    admission = ResearchCostAdmission(
        factory,
        queue=PostgresqlModelQueue(factory),
        execution_factory=lambda op, target, auth: BoundModelExecution(
            factory, "research", op, target, auth
        ),
    )
    store = PostgresqlRecoveryStore(runtime.authenticated_engine)
    with authorization_scope(proof), factory(owner) as u:
        policy = u.research_cost.policy()
    for selected in ("extraction", "synthesis"):
        context = ProductExecutionContext(owner, uuid4(), uuid4().hex * 2)
        with authorization_scope(proof), factory(owner) as u:
            u.daily_products.reserve(
                context.attempt_id,
                context.request_sha256,
                "report",
                tuple(
                    StageCharge(
                        stage=stage,
                        cost_policy=policy,
                        reserved_units=policy.reserve(stage),
                        state="planned",
                    )
                    for stage in ("extraction", "synthesis")
                ),
            )
            u.commit()
        with authorization_scope(proof), product_execution_scope(context):
            operation = admission.reserve(owner, policy.model)
        admission.dispatch(operation, "extraction")
        if selected == "synthesis":
            first = ModelRequestBinding(
                operation_id=operation.operation_id,
                stage="extraction",
                model=policy.model,
                request_sha256=uuid4().hex * 2,
            )
            operation.execution.register(first, policy)
            operation.execution.invoked(first)
            admission.settle(operation, "extraction", 3)
            admission.dispatch(operation, "synthesis")
        request = ModelRequestBinding(
            operation_id=operation.operation_id,
            stage=selected,
            model=policy.model,
            request_sha256=uuid4().hex * 2,
        )
        operation.execution.register(request, policy)
        verify_unfenced(resources, context, proof)
        with admin.begin() as c:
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
        verify(resources, context, proof, operation.execution, request, output)
