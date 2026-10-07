"""Synthetic durable recovery: real restricted SQL, no provider requests."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import partial
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    check_response,
)
from game_market_intel.research_reports.model_execution import (
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.storage.postgresql.automatic_recovery import (
    PostgresqlRecoveryStore,
)
from game_market_intel.storage.postgresql.automatic_recovery_catalog import (
    admit_automatic_recovery,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.strategy_cases import prepare

CONFIGURE = text("SELECT gmi.configure_model_recovery(:r,:expected,:enabled)")


def prepare_before_migration(resources):
    _, retained, plan, _ = prepare(resources)
    from tools.verification.report_translation_cases import prepare as translations

    proofs, originals = translations(resources)
    admin, runtime, *_ = resources
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.strategy_control SET enabled=false"))
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    with runtime.operator_engine.begin() as c:
        prior = c.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        c.scalar(
            text("SELECT gmi.configure_model_risk(:h,true,2,3,1000000)"), {"h": prior}
        )
    return proofs, retained, plan, originals


def denied(engine, statement, parameters=None):
    try:
        with engine.begin() as c:
            c.execute(statement, parameters or {})
    except DBAPIError:
        return
    raise AssertionError("Restricted automatic recovery accepted an invalid request.")


class SyntheticLookup:
    def __init__(self, binding, response_id, status="completed"):
        self.value = {
            "id": response_id,
            "model": binding.model,
            "status": status,
            "service_tier": "default",
            "metadata": {
                "gml_operation_id": str(binding.operation_id),
                "gml_stage": binding.stage,
                "gml_request_sha256": binding.request_sha256,
            },
            "usage": {
                "input_tokens": 100,
                "output_tokens": 20,
                "total_tokens": 120,
                "input_tokens_details": {"cached_tokens": 5, "cache_write_tokens": 0},
                "output_tokens_details": {"reasoning_tokens": 0},
            },
        }
        self.calls = 0

    def retrieve(self, response_id, request_id, timeout):
        assert response_id == self.value["id"]
        assert request_id.startswith("gml-recovery-")
        assert 0 < timeout <= 20
        self.calls += 1
        return self.value


def verify(resources, output, setup):
    admin, runtime, _, _, receiver, checker, owners = resources
    proofs, _, _, _ = setup
    store = PostgresqlRecoveryStore(runtime.authenticated_engine)
    assert store.claim() is None
    assert store.next_delay() == 21600
    request = {"r": uuid4(), "expected": False, "enabled": True}
    for engine in (
        runtime.authenticated_engine,
        runtime.auth_engine,
        runtime.pre_auth_engine,
        receiver,
        checker,
        admin,
    ):
        denied(engine, CONFIGURE, request)
    for engine in (
        runtime.authenticated_engine,
        runtime.operator_engine,
        receiver,
        checker,
    ):
        denied(
            engine,
            text("SELECT gmi.enqueue_model_recovery('research',:o)"),
            {"o": uuid4()},
        )
        denied(
            engine,
            text(
                "SELECT gmi.reconcile_bound_model_cost("
                "'research',:o,'extraction',:h,'{}')"
            ),
            {"o": uuid4(), "h": "a" * 64},
        )
    with runtime.operator_engine.connect() as c:
        transaction = c.begin()
        c.scalar(CONFIGURE, request)
        transaction.rollback()
    assert store.claim() is None
    with runtime.operator_engine.begin() as c:
        receipt = c.scalar(CONFIGURE, request)
        assert c.scalar(CONFIGURE, request) == receipt
    denied(runtime.operator_engine, CONFIGURE, {**request, "enabled": False})
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
    factory = partial(
        PostgresqlAuthenticatedPersistenceUnitOfWork, runtime.factories.authenticated
    )

    def uow(owner):
        return factory(owner_user_id=owner)

    admission = ResearchCostAdmission(
        uow,
        queue=PostgresqlModelQueue(uow),
        execution_factory=lambda operation, owner, proof: BoundModelExecution(
            uow, "research", operation, owner, proof
        ),
    )

    def start(index, *, response=True, close=True):
        with authorization_scope(proofs[index]):
            operation = admission.reserve(owners[index], "synthetic-model")
            admission.dispatch(operation, "extraction")
            binding = ModelRequestBinding(
                operation_id=operation.operation_id,
                stage="extraction",
                model="synthetic-model",
                request_sha256="a" * 64,
            )
            operation.execution.register(binding)
            lookup = SyntheticLookup(
                binding, "resp_synthetic_" + operation.operation_id.hex
            )
            if response:
                raw = {**lookup.value, "status": "in_progress"}
                observation = bound_observation(binding, raw)
                assert observation is not None
                operation.execution.observe(observation)
            if close:
                admission.close(operation)
        return operation, lookup

    def row(table, operation):
        with admin.connect() as c:
            return (
                c.execute(
                    text(f"SELECT * FROM gmi.{table} WHERE operation_id=:o"),
                    {"o": operation.operation_id},
                )
                .mappings()
                .one()
            )

    def due(operation, *, deadline=False):
        # Disposable fixture clock movement only; runtime cannot write these tables.
        with admin.begin() as c:
            if deadline:
                c.execute(
                    text(
                        "UPDATE gmi.model_recovery_jobs "
                        "SET isolated_at=statement_timestamp()-interval '25 hours',"
                        "deadline=statement_timestamp()-interval '1 hour',"
                        "next_at=statement_timestamp()-interval '1 hour' "
                        "WHERE operation_id=:o"
                    ),
                    {"o": operation.operation_id},
                )
            else:
                c.execute(
                    text(
                        "UPDATE gmi.model_recovery_jobs SET next_at=clock_timestamp() "
                        "WHERE operation_id=:o"
                    ),
                    {"o": operation.operation_id},
                )

    first, first_lookup = start(0)
    assert store.claim() is None  # Enrolled, initial 60-second delay.
    first_job = row("model_recovery_jobs", first)
    assert first_job["attempts"] == 0 and first_job["state"] == "waiting"
    with admin.connect() as c:
        assert c.scalar(text("SELECT active_count FROM gmi.research_cost_control")) == 0
    due(first)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: store.claim(), range(2)))
    lease = next(value for value in results if value is not None)
    assert sum(value is not None for value in results) == 1
    assert lease.attempt == 1
    assert PostgresqlRecoveryStore(runtime.authenticated_engine).claim() is None
    # Unrelated admitted work stays active while this old task settles.
    active, _ = start(1, close=False)
    result = check_response(lease, first_lookup, clock=lambda: datetime.now(UTC))
    assert result.result == "terminal_usage" and first_lookup.calls == 1
    with admin.connect() as c:
        before = c.execute(
            text(
                "SELECT held_units,spent_units,active_count "
                "FROM gmi.research_cost_control"
            )
        ).one()
    assert store.finish(lease, result)
    assert store.finish(lease, result)  # Exact replay cannot settle twice.
    denied(
        runtime.authenticated_engine,
        text("SELECT gmi.finish_model_recovery(:l,CAST(:r AS jsonb))"),
        {"l": lease.lease_id, "r": RecoveryCheck(result="not_found").model_dump_json()},
    )
    with admin.connect() as c:
        after = c.execute(
            text(
                "SELECT held_units,spent_units,active_count "
                "FROM gmi.research_cost_control"
            )
        ).one()
    assert after.active_count == before.active_count == 1
    assert after.held_units == before.held_units - first_job["held_units"]
    assert after.spent_units == before.spent_units + result.evidence.amount_usd_nano
    assert row("model_recovery_jobs", first)["state"] == "settled"
    with authorization_scope(proofs[1]):
        admission.settle(active, "extraction", 0)
        admission.close(active)
    # Exhausted checks survive new store instances; no fifth lookup is permitted.
    second, second_lookup = start(1)
    assert store.claim() is None
    for attempt in range(1, 5):
        due(second)
        lease = PostgresqlRecoveryStore(runtime.authenticated_engine).claim()
        assert lease is not None and lease.attempt == attempt
        assert store.finish(lease, RecoveryCheck(result="transport_unavailable"))
    due(second)
    assert store.claim() is None
    assert row("model_recovery_jobs", second)["attempts"] == 4
    due(second, deadline=True)
    assert store.claim() is None
    provision = row("model_recovery_jobs", second)
    assert provision["state"] == "provisioned"
    assert provision["provisioned_units"] == provision["held_units"] > 0
    frozen_operation = row("research_cost_operations", second)
    assert frozen_operation["extraction_state"] == "dispatched"
    # Missing response ID never creates a GET lease and still reaches a deadline.
    third, _ = start(2, response=False)
    assert store.claim() is None
    due(third)
    assert store.claim() is None
    assert row("model_recovery_jobs", third)["attempts"] == 0
    due(third, deadline=True)
    assert store.claim() is None
    assert row("model_recovery_jobs", third)["state"] == "provisioned"
    with admin.connect() as c:
        admit_automatic_recovery(c)
        assert c.scalar(text("SELECT active_count FROM gmi.research_cost_control")) == 0
        assert c.scalar(text("SELECT held_units FROM gmi.research_cost_control")) == (
            provision["held_units"] + row("model_recovery_jobs", third)["held_units"]
        )
    from tools.verification.automatic_recovery_children import verify as children

    children(resources, store, setup)
    from tools.verification.automatic_recovery_late import verify as late

    late(resources, store, admission, proofs, second, second_lookup, third)
    result_record = {
        "restricted_runtime": True,
        "single_flight": True,
        "restart_bound": True,
        "settlement_with_other_active_owner": True,
        "duplicate_settlement": False,
        "maximum_checks": 4,
        "missing_response_checks": 0,
        "full_hold_provision": True,
        "production_sql": 0,
        "provider_calls": 0,
    }
    (output / "acceptance.json").write_text(
        json.dumps(result_record, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result_record), flush=True)
