"""Native late-response accounting and recovery; synthetic responses only."""

import json
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import ProductExecutionBinding
from game_market_intel.research_reports.automatic_model_recovery import check_response
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.model_execution import bound_observation
from game_market_intel.storage.postgresql.automatic_recovery import (
    PostgresqlRecoveryStore,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.automatic_recovery_cases import CONFIGURE, SyntheticLookup
from tools.verification.model_queue_settlement_cases import verify_fenced
from tools.verification.native_identity_pg import snapshot_data


def verify(resources, closed_cases, output, *, scope="research", configure=True):
    admin, runtime, *_ = resources
    store = PostgresqlRecoveryStore(runtime.authenticated_engine)
    passed = []

    def read(context, proof):
        with authorization_scope(proof):
            with PostgresqlAuthenticatedPersistenceUnitOfWork(
                runtime.factories.authenticated, owner_user_id=context.owner_user_id
            ) as u:
                return u.daily_products.read(context.attempt_id)

    def counters(context, window):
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
                        {"o": context.owner_user_id},
                    )
                    .mappings()
                    .one()
                ),
                "day": c.scalar(
                    text(
                        "SELECT usage FROM gmi.daily_product_days "
                        "WHERE owner_user_id=:o AND day=:d"
                    ),
                    {"o": context.owner_user_id, "d": window.day},
                ),
            }

    def job(kind, request):
        with admin.connect() as c:
            return c.scalar(
                text(
                    "SELECT to_jsonb(j) FROM gmi.model_recovery_jobs j "
                    "WHERE kind=:k AND operation_id=:o AND stage=:s"
                ),
                {"k": kind, "o": request.operation_id, "s": request.stage},
            )

    for engine in (runtime.authenticated_engine, runtime.operator_engine):
        try:
            with engine.begin() as c:
                c.scalar(
                    text(
                        "SELECT gmi.reconcile_daily_product('research',:o,'extraction')"
                    ),
                    {"o": uuid4()},
                )
        except DBAPIError:
            pass
        else:
            raise AssertionError("Internal late reconciliation was exposed.")
    passed.append("internal_reconciliation_not_callable_by_app_or_operator")
    with admin.begin() as c:
        admission_enabled = c.scalar(
            text("SELECT enabled FROM gmi.research_cost_control WHERE singleton=1")
        )
        assert (
            c.scalar(
                text(
                    "SELECT active_count FROM gmi.research_cost_control "
                    "WHERE singleton=1"
                )
            )
            == 0
        )
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    if configure:
        with runtime.operator_engine.begin() as c:
            c.scalar(CONFIGURE, {"r": uuid4(), "expected": False, "enabled": True})
    with admin.begin() as c:
        c.execute(
            text("UPDATE gmi.research_cost_control SET enabled=:value"),
            {"value": admission_enabled},
        )
    assert store.claim() is None  # Enroll isolated jobs; no response ID exists.

    for context, proof, execution, request, closed in closed_cases:
        kind = execution._kind
        binding = ProductExecutionBinding(kind=kind, request=request)
        selected_index = next(
            i for i, stage in enumerate(closed.stages) if stage.execution == binding
        )
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.model_recovery_jobs SET next_at=clock_timestamp() "
                    "WHERE kind=:k AND operation_id=:o AND stage=:s"
                ),
                {"k": kind, "o": request.operation_id, "s": request.stage},
            )
        assert store.claim() is None  # Missing response is not a zero-cost result.
        missing = job(kind, request)
        assert missing["attempts"] == 0 and missing["next_at"] == missing["deadline"]
        lookup = SyntheticLookup(request, "resp_late_" + uuid4().hex)
        observation = bound_observation(request, lookup.value)
        assert observation is not None

        # Failure after the SQL hook must undo BOTH observed response and day.
        before = snapshot_data(admin)
        injected = []

        def fail_observation(connection, cursor, statement, parameters, ctx, many):
            if statement.startswith("SELECT gmi.record_model_execution("):
                injected.append(True)
                connection.exec_driver_sql("SELECT 1/0")

        event.listen(
            runtime.authenticated_engine, "after_cursor_execute", fail_observation
        )
        try:
            try:
                execution.observe(observation)
            except ResearchCostUncertain:
                assert injected
            else:
                raise AssertionError("Faulted response receipt committed.")
        finally:
            event.remove(
                runtime.authenticated_engine, "after_cursor_execute", fail_observation
            )
        assert snapshot_data(admin) == before
        counts_before = counters(context, closed.window)
        verify_fenced(resources, kind, request.operation_id)
        execution.observe(observation)
        observed = read(context, proof)
        observed_stage = observed.stages[selected_index]
        stamp = observed_stage.late_invocation_observed_at or datetime.now(UTC)
        assert observed == closed.confirm_invocation(binding, stamp)
        counts_observed = counters(context, closed.window)
        assert counts_observed == {
            **counts_before,
            "day": {
                **counts_before["day"],
                "paid_attempts": counts_before["day"]["paid_attempts"]
                + int(not closed.dispatched),
            },
        }
        scheduled = job(kind, request)
        assert scheduled["attempts"] == 0
        assert scheduled["deadline"] == missing["deadline"]
        assert scheduled["next_at"] < scheduled["deadline"]
        before = snapshot_data(admin)
        execution.observe(observation)
        execution.invoked(request)
        assert snapshot_data(admin) == before
        passed.append(
            "late_response_keeps_closure_and_resumes_only_existing_lookup_budget"
        )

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

        before = snapshot_data(admin)
        injected = []

        def fail_settlement(connection, cursor, statement, parameters, ctx, many):
            if statement.startswith("SELECT gmi.finish_model_recovery("):
                injected.append(True)
                connection.exec_driver_sql("SELECT 1/0")

        event.listen(
            runtime.authenticated_engine, "after_cursor_execute", fail_settlement
        )
        try:
            try:
                store.finish(lease, result)
            except DBAPIError:
                assert injected
            else:
                raise AssertionError("Faulted joint fee reconciliation committed.")
        finally:
            event.remove(
                runtime.authenticated_engine, "after_cursor_execute", fail_settlement
            )
        assert snapshot_data(admin) == before
        assert store.finish(lease, result)
        settled = read(context, proof)
        units = result.evidence.amount_usd_nano
        assert settled == observed.reconcile(
            binding.stage, units, settled.stages[selected_index].reconciled_at
        )
        assert settled.closed_at == closed.closed_at and settled.result is None
        assert settled.held_units == 0
        assert settled.spent_units == observed.spent_units + units
        assert (
            settled.stages[selected_index].dispatched_at
            == closed.stages[selected_index].dispatched_at
        )
        released = closed.stages[selected_index].reserved_units
        counts_settled = counters(context, closed.window)
        for layer in ("global", "owner", "day"):
            assert counts_settled[layer] == {
                **counts_observed[layer],
                "held_units": counts_observed[layer]["held_units"] - released,
                "spent_units": counts_observed[layer]["spent_units"] + units,
            }
        with admin.connect() as c:
            day = c.scalar(
                text(
                    "SELECT usage FROM gmi.daily_product_days "
                    "WHERE owner_user_id=:o AND day=:d"
                ),
                {"o": context.owner_user_id, "d": settled.window.day},
            )
            assert day["paid_attempts"] >= 1
            assert (
                c.scalar(text("SELECT active_count FROM gmi.research_cost_control"))
                == 0
            )
            receipt = c.scalar(
                text(
                    "SELECT to_jsonb(r) FROM gmi.model_cost_recoveries r "
                    "WHERE kind=:k AND operation_id=:o AND stage=:s"
                ),
                {"k": kind, "o": request.operation_id, "s": request.stage},
            )
            assert receipt["settled_usd_nano"] == units
            assert receipt["owner_user_id"] == str(context.owner_user_id)
        before = snapshot_data(admin)
        assert store.finish(lease, result)
        execution.observe(observation)
        assert snapshot_data(admin) == before
        assert lookup.calls == 1
        verify_fenced(resources, kind, request.operation_id)
        passed.append("global_daily_usage_atomic_once_only_without_second_slot_release")
        passed.append("expired_worker_stays_fenced_before_and_after_settlement")

    result = {
        "checks": passed,
        "scope": "synthetic_native_late_" + scope + "_evidence",
        "provider_calls": 0,
        "production_sql": 0,
        "complete_product_acceptance": False,
    }
    (output / ("daily-late-" + scope + "-cases.json")).write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
