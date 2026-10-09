"""Actual SC21 UoWs link model registration and settlement to one product.

No source, model or image request is made. Fault injection uses PostgreSQL errors,
so rollback assertions cover real global costs, daily totals and append-only rows.
"""

from __future__ import annotations

import json
from uuid import uuid4

from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import DailyProductLimits, StageCharge
from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    configure_synthetic_cost,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.daily_product_policy_cases import configure
from tools.verification.native_identity_pg import snapshot_data


def verify(resources, proofs, output):
    admin, runtime, *_, owners = resources
    owner, proof = owners[2], proofs[2]

    def factory(target):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=target
        )

    with runtime.operator_engine.connect() as c:
        previous = c.scalar(
            text("SELECT active_version FROM gmi.daily_product_control")
        )
    limits = DailyProductLimits(
        version="synthetic-binding-v1",
        timezone="UTC",
        successful_reports=5,
        paid_attempts=7,
        risk_units=1_000_000_000,
    )
    configure(runtime.operator_engine, limits.model_dump(), expected=previous)
    # Catalog-only bootstrap intentionally creates no cost configuration rows.
    # Install this finite synthetic policy through the restricted operator API.
    cost = ResearchCostPolicy(
        version="strategic-core-synthetic-v1",
        model="synthetic-model",
        currency="USD",
        unit="usd_nano",
        synthetic=True,
        bound_method="responses-full-context-v1",
        input_ceiling=4096,
        extraction_output=512,
        synthesis_output=512,
        request_bytes=1048576,
        input_rate=4,
        cached_input_rate=1,
        output_rate=2,
        service_tier="default",
        source_policy="existing-free-sources-v1",
    )
    with Session(runtime.operator_engine) as session:
        configure_synthetic_cost(
            session, cost, limit=1000000, concurrent=2, enabled=False
        )
        configure_synthetic_cost(
            session,
            cost,
            limit=1000000,
            concurrent=2,
            enabled=False,
            owner=owner,
            owner_limit=1000000,
            owner_concurrent=1,
            eligible=True,
        )
        digest = session.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        assert session.scalar(
            text("SELECT gmi.configure_model_risk(:digest,true,2,3,1000000)"),
            {"digest": digest},
        )
        configure_synthetic_cost(
            session, cost, limit=1000000, concurrent=2, enabled=True
        )
        session.commit()

    def execution_factory(operation, target, authorization):
        return BoundModelExecution(
            factory, "research", operation, target, authorization
        )

    admission = ResearchCostAdmission(
        factory,
        execution_factory=execution_factory,
        queue=PostgresqlModelQueue(factory),
    )

    def state():
        with admin.connect() as c:
            return (
                tuple(
                    c.execute(
                        text(
                            "SELECT spent_units,held_units,active_count "
                            "FROM gmi.research_cost_control"
                        )
                    ).one()
                ),
                c.scalar(text("SELECT count(*) FROM gmi.model_executions")),
                c.scalar(text("SELECT count(*) FROM gmi.daily_product_events")),
            )

    with authorization_scope(proof), factory(owner) as u:
        policy = u.research_cost.policy()
    assert policy.synthetic
    context = ProductExecutionContext(owner, uuid4(), "a" * 64)
    with authorization_scope(proof), factory(owner) as u:
        u.daily_products.reserve(
            context.attempt_id,
            context.request_sha256,
            "report",
            tuple(
                StageCharge(
                    stage=stage,
                    reserved_units=policy.reserve(stage),
                    state="planned",
                    cost_policy=policy,
                )
                for stage in ("extraction", "synthesis")
            ),
        )
        u.commit()
    with authorization_scope(proof), product_execution_scope(context):
        operation = admission.reserve(owner, policy.model)
    passed = []
    before_cost = state()[0][0]
    for index, stage in enumerate(("extraction", "synthesis")):
        admission.dispatch(operation, stage)
        with authorization_scope(proof), factory(owner) as u:
            pending = u.daily_products.read(context.attempt_id)
        assert pending.stages[index].state == "planned"
        binding = ModelRequestBinding(
            operation_id=operation.operation_id,
            stage=stage,
            model=policy.model,
            request_sha256=("b" if index == 0 else "c") * 64,
        )
        before = state()
        wrong = ProductExecutionContext(owner, context.attempt_id, "d" * 64)
        with product_execution_scope(wrong):
            rejected = execution_factory(operation.operation_id, owner, proof)
        try:
            rejected.register(binding, policy)
        except ResearchCostUncertain:
            pass
        else:
            raise AssertionError("Mismatched product scope obtained a model request.")
        assert state() == before
        changed_policy = policy.model_copy(update={"version": "synthetic-changed-v2"})
        try:
            operation.execution.register(binding, changed_policy)
        except ResearchCostUncertain:
            pass
        else:
            raise AssertionError("Changed cost policy obtained a model permit.")
        assert state() == before
        operation.execution.register(binding, policy)
        with authorization_scope(proof), factory(owner) as u:
            claimed = u.daily_products.read(context.attempt_id)
            assert claimed.stages[index].state == "claimed"
            assert claimed.stages[index].dispatched_at is None
            assert u.daily_products.snapshot().usage.paid_attempts == int(index > 0)
        operation.execution.invoked(binding)
        before = state()
        operation.execution.invoked(binding)
        assert state() == before
        try:
            operation.execution.register(binding, policy)
        except ResearchCostUncertain:
            pass
        else:
            raise AssertionError("Registration replay yielded another POST permit.")
        assert state() == before

        injected = []

        def fail_event(connection, cursor, statement, parameters, ctx, many):
            if statement.startswith("INSERT INTO gmi.daily_product_events("):
                injected.append(True)
                connection.exec_driver_sql("SELECT 1/0")

        event.listen(runtime.authenticated_engine, "before_cursor_execute", fail_event)
        try:
            try:
                admission.settle(operation, stage, index + 3)
            except ResearchCostUncertain:
                pass
            else:
                raise AssertionError("Faulted daily settlement unexpectedly committed.")
        finally:
            event.remove(
                runtime.authenticated_engine, "before_cursor_execute", fail_event
            )
        assert injected and state() == before
        admission.settle(operation, stage, index + 3)
        with authorization_scope(proof), factory(owner) as u:
            saved = u.daily_products.read(context.attempt_id)
            assert saved.stages[index].actual_units == index + 3
            assert saved.stages[index].execution.request == binding
        passed.append(stage + "_scope_replay_and_atomic_rollback")

    admission.close(operation)
    before = state()
    for field in (
        "execution",
        "claimed_at",
        "dispatched_at",
        "actual_units",
        "cost_policy",
    ):
        try:
            with admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE gmi.daily_product_attempts SET revision=revision+1,"
                        "state=jsonb_set(state,CAST(:path AS text[]),'null'::jsonb) "
                        "WHERE owner_user_id=:owner AND attempt_id=:attempt"
                    ),
                    {
                        "path": ["stages", "0", field],
                        "owner": owner,
                        "attempt": context.attempt_id,
                    },
                )
        except DBAPIError as error:
            expected = (
                "Daily product stage conflict."
                if field == "cost_policy"
                else "Daily product evidence is immutable."
            )
            assert expected in str(error.orig)
        else:
            raise AssertionError("SQL rewrote immutable invocation evidence.")
        assert state() == before
    passed.append("claim_and_invocation_distinct_and_sql_evidence_immutable")
    with authorization_scope(proof), factory(owner) as u:
        before = u.daily_products.snapshot().usage
        assert (before.paid_attempts, before.spent_units, before.held_units) == (
            1,
            7,
            0,
        )
        assert before.successful_reports == 0
        # The execution above has closed. No saved-result proof was supplied.
        u.daily_products.fail_after_fencing(context.attempt_id)
        u.commit()
    assert state()[0] == (before_cost + 7, 0, 0)
    passed.append("two_real_cost_stages_one_product_attempt_no_false_saved_success")
    closed_snapshot = snapshot_data(admin)
    for path, expected in (
        (["original"], "Closed product cannot resume publication."),
        (["stages", "0", "native_language"], "Closed product cannot resume execution."),
    ):
        try:
            with admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE gmi.daily_product_attempts SET revision=revision+1,"
                        "state=jsonb_set(state,CAST(:path AS text[]),"
                        "jsonb_build_object('synthetic_forbidden_late_receipt',true)) "
                        "WHERE owner_user_id=:owner AND attempt_id=:attempt"
                    ),
                    {"path": path, "owner": owner, "attempt": context.attempt_id},
                )
        except DBAPIError as error:
            assert expected in str(error.orig)
        else:
            raise AssertionError("Closed product accepted new publication evidence.")
        assert snapshot_data(admin) == closed_snapshot
    passed.append("closed_product_cannot_attach_original_or_native_language_receipts")
    from tools.verification.daily_product_saved_cases import verify as saved_cases

    saved_cases(resources, proof, owner, factory, admission, policy, output)
    result = dict(
        checks=passed,
        scope="synthetic_native_model_binding",
        production_sql=0,
        provider_calls=0,
        complete_product_acceptance=False,
    )
    (output / "daily-binding-cases.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
