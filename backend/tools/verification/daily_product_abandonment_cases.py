"""Native atomic no-create release; real SQL, synthetic requests and originals."""

import json
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import event, text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import StageCharge
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.services.owned_report_translation import (
    _Execution as TranslationExecution,
)
from game_market_intel.services.owned_strategy import (
    StrategyModelExecution as StrategyExecution,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    ResearchCostOperation,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.strategy_cases import prepare as prepare_strategy
from tools.verification.strategy_fixtures import request_for


def verify(resources, proofs, originals, output):
    admin, runtime, *_, owners = resources
    owner, proof = owners[2], proofs[2]
    passed = []

    def factory(target):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=target
        )

    queue = PostgresqlModelQueue(factory)
    admission = ResearchCostAdmission(
        factory,
        queue=queue,
        execution_factory=lambda op, target, auth: BoundModelExecution(
            factory, "research", op, target, auth
        ),
    )

    def reserve_product(target, auth, kind, stages, policy):
        context = ProductExecutionContext(target, uuid4(), uuid4().hex * 2)
        with authorization_scope(auth), factory(target) as u:
            u.daily_products.reserve(
                context.attempt_id,
                context.request_sha256,
                kind,
                tuple(
                    StageCharge(
                        stage=name,
                        cost_policy=policy,
                        reserved_units=policy.reserve(stage),
                        state="planned",
                    )
                    for name, stage in stages
                ),
            )
            u.commit()
        return context

    def binding(operation, stage, policy):
        return ModelRequestBinding(
            operation_id=operation,
            stage=stage,
            model=policy.model,
            request_sha256="e" * 64,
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

    def checked_dispatch(execution, operation, request):
        before = snapshot_data(admin)
        for prefix in (
            "SELECT gmi.record_model_execution(",
            "INSERT INTO gmi.daily_product_events(",
        ):
            injected = []

            def fail_dispatch(connection, cursor, statement, parameters, ctx, many):
                if statement.startswith(prefix):
                    injected.append(True)
                    connection.exec_driver_sql("SELECT 1/0")

            event.listen(
                runtime.authenticated_engine, "before_cursor_execute", fail_dispatch
            )
            try:
                try:
                    execution.dispatch_product(operation, request)
                except Exception:
                    assert injected
                else:
                    raise AssertionError("Faulted atomic dispatch committed.")
            finally:
                event.remove(
                    runtime.authenticated_engine, "before_cursor_execute", fail_dispatch
                )
            assert injected and snapshot_data(admin) == before
            try:
                operation.execution.abandon_before_invocation(request)
            except ResearchCostUncertain:
                pass
            else:
                raise AssertionError("Failed dispatch granted a no-call attestation.")
            assert snapshot_data(admin) == before

        execution.dispatch_product(operation, request)
        committed = snapshot_data(admin)
        try:
            execution.dispatch_product(operation, request)
        except Exception:
            pass
        else:
            raise AssertionError("Atomic dispatch replay granted a second POST permit.")
        assert snapshot_data(admin) == committed
        passed.append(
            operation.execution._kind + "_" + request.stage + "_joint_dispatch_rollback"
        )

    def assert_closed(context, auth, execution, request, *, spent=0):
        with authorization_scope(auth), factory(context.owner_user_id) as u:
            attempt = u.daily_products.read(context.attempt_id)
        assert attempt.closed_at is not None and attempt.result is None
        assert attempt.held_units == 0 and attempt.spent_units == spent
        selected = next(s for s in attempt.stages if s.abandonment is not None)
        assert selected.dispatched_at is None and selected.actual_units is None
        assert selected.abandonment.binding == request
        assert selected.abandonment.reason == "deadline_before_create"
        with admin.connect() as c:
            assert (
                c.scalar(
                    text(
                        "SELECT state FROM gmi.model_queue "
                        "WHERE kind=:k AND operation_id=:o"
                    ),
                    {"k": execution._kind, "o": request.operation_id},
                )
                == "finished"
            )
        before = snapshot_data(admin)
        execution.abandon_before_invocation(request)
        assert snapshot_data(admin) == before
        passed.append(
            execution._kind + "_" + request.stage + "_atomic_idempotent_release"
        )

    with authorization_scope(proof), factory(owner) as u:
        policy = u.research_cost.policy()
    for index in (0, 1):
        context = reserve_product(
            owner,
            proof,
            "report",
            (("extraction", "extraction"), ("synthesis", "synthesis")),
            policy,
        )
        with authorization_scope(proof), product_execution_scope(context):
            operation = admission.reserve(owner, policy.model)
        base = counters()[0]
        if index:
            previous = binding(operation.operation_id, "extraction", policy)
            admission.dispatch_product(operation, previous)
            operation.execution.invoked(previous)
            admission.settle(operation, "extraction", 3)
        stage = "synthesis" if index else "extraction"
        request = binding(operation.operation_id, stage, policy)
        checked_dispatch(admission, operation, request)
        before = snapshot_data(admin)
        try:
            operation.execution.abandon_before_invocation(
                request.model_copy(update={"request_sha256": "f" * 64})
            )
        except ResearchCostUncertain:
            pass
        else:
            raise AssertionError("Foreign request obtained release.")
        assert snapshot_data(admin) == before

        injected = []

        def fail_event(connection, cursor, statement, parameters, ctx, many):
            if statement.startswith("INSERT INTO gmi.daily_product_events("):
                injected.append(True)
                connection.exec_driver_sql("SELECT 1/0")

        event.listen(runtime.authenticated_engine, "before_cursor_execute", fail_event)
        try:
            try:
                with authorization_scope(proof), factory(owner) as u:
                    receipt = u.model_executions.abandon_before_invocation(
                        "research", request
                    )
                    u.daily_products.abandon_before_invocation(context, receipt)
                    u.commit()
            except Exception:
                assert injected
            else:
                raise AssertionError("Faulted daily event committed a fee release.")
        finally:
            event.remove(
                runtime.authenticated_engine, "before_cursor_execute", fail_event
            )
        assert injected and snapshot_data(admin) == before
        operation.execution.abandon_before_invocation(request)
        assert counters() == (base + index * 3, 0, 0)
        assert_closed(context, proof, operation.execution, request, spent=index * 3)
    passed.append("foreign_binding_and_event_fault_preserve_every_row")

    # An invoked request with no response must not use the negative attestation.
    context = reserve_product(
        owner,
        proof,
        "report",
        (("extraction", "extraction"), ("synthesis", "synthesis")),
        policy,
    )
    with authorization_scope(proof), product_execution_scope(context):
        operation = admission.reserve(owner, policy.model)
    admission.dispatch(operation, "extraction")
    request = binding(operation.operation_id, "extraction", policy)
    operation.execution.register(request, policy)
    operation.execution.invoked(request)
    before = snapshot_data(admin)
    try:
        operation.execution.abandon_before_invocation(request)
    except ResearchCostUncertain:
        pass
    else:
        raise AssertionError("Invoked request erased risk.")
    assert snapshot_data(admin) == before
    admission.settle(operation, "extraction", 2)
    admission.close(operation)
    with authorization_scope(proof), factory(owner) as u:
        u.daily_products.fail_after_fencing(context.attempt_id)
        u.commit()
    passed.append("invoked_without_response_cannot_abandon")

    # Existing fixture preparation creates only local synthetic retained reports.
    proofs, retained, plan, _ = prepare_strategy(resources)
    owner, proof = owners[0], proofs[0]
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
    prior_strategy = None
    for index in (0, 1):
        context = reserve_product(
            owner,
            proof,
            "strategy",
            (("strategic_synthesis", "extraction"), ("strategic_review", "synthesis")),
            plan.cost,
        )
        request = request_for(retained, datetime.now(UTC))
        report = request.selections[0].report_id
        operation = uuid4()
        request_hash = fingerprint([str(owner), request.model_dump(mode="json")])
        with authorization_scope(proof), factory(owner) as u:
            u.daily_products.operation(context, "strategy", operation, bind=True)
            u.commit()
        with authorization_scope(proof), product_execution_scope(context):
            recorder = BoundModelExecution(factory, "strategy", operation, owner, proof)
            queue.acquire(owner, "strategy", operation)

        def strategy(action, stage=None, amount=None):
            with authorization_scope(proof), factory(owner) as u:
                value = u.strategy.command(
                    report,
                    operation,
                    action,
                    binding=request_hash,
                    plan=plan,
                    prior=prior_strategy if action == "reserve" else None,
                    request=request if action == "reserve" else None,
                    stage=stage,
                    amount=amount,
                )
                assert value is not None
                if action == "settle":
                    u.daily_products.settle_bound(
                        context, "strategy", operation, "extraction", amount
                    )
                u.commit()

        strategy("reserve")
        cost_operation = ResearchCostOperation(
            operation,
            owner,
            plan.cost,
            authorization=proof,
            execution=recorder,
            product=context,
        )
        execution = StrategyExecution(
            factory, report, request_hash, plan, cost_operation
        )
        base = counters()[0]
        if index:
            previous = binding(operation, "extraction", plan.cost)
            execution.dispatch_product(cost_operation, previous)
            recorder.invoked(previous)
            strategy("settle", "synthesis", 3)
        selected = binding(operation, "synthesis" if index else "extraction", plan.cost)
        checked_dispatch(execution, cost_operation, selected)
        recorder.abandon_before_invocation(selected)
        assert counters() == (base + index * 3, 0, 0)
        assert_closed(context, proof, recorder, selected, spent=index * 3)
        prior_strategy = operation

    policy = plan.cost.model_copy(
        update={
            "version": plan.cost.version + ".translation-v1",
            "translation_output": 512,
        }
    )
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
            {"p": policy.model_dump_json()},
        )
    context = reserve_product(
        owner, proof, "translation", (("language", "translation"),), policy
    )
    original = TranslationBinding.for_original(
        owner, originals[0], version="joint-report-translation-v1"
    )
    operation = uuid4()
    with authorization_scope(proof), factory(owner) as u:
        u.daily_products.operation(context, "translation", operation, bind=True)
        u.commit()
    with authorization_scope(proof), product_execution_scope(context):
        recorder = BoundModelExecution(factory, "translation", operation, owner, proof)
        queue.acquire(owner, "translation", operation)
    for action in ("reserve",):
        with authorization_scope(proof), factory(owner) as u:
            assert (
                u.report_translation.command(
                    original.report_id,
                    operation,
                    action,
                    binding=original,
                    policy=policy,
                )
                is not None
            )
            u.commit()
    cost_operation = ResearchCostOperation(
        operation,
        owner,
        policy,
        authorization=proof,
        execution=recorder,
        product=context,
    )
    execution = TranslationExecution(factory, original, cost_operation)
    before = counters()[0]
    selected = binding(operation, "translation", policy)
    checked_dispatch(execution, cost_operation, selected)
    from tools.verification.daily_product_secondary_lock_cases import completion

    completion(resources, proof, factory, original, operation, policy, context, output)
    from tools.verification.daily_product_secondary_lock_cases import source

    source(resources, proofs, output)
    recorder.abandon_before_invocation(selected)
    assert counters() == (before, 0, 0)
    assert_closed(context, proof, recorder, selected)
    with admin.connect() as c:
        record = c.scalar(
            text(
                "SELECT receipt FROM gmi.model_request_abandonments "
                "WHERE kind='translation' AND operation_id=:o"
            ),
            {"o": operation},
        )
        assert record["permit_dispatched_at"] is not None
        assert c.execute(
            text(
                "SELECT progress,dispatched_at,settled_usd_nano "
                "FROM gmi.report_translation_attempts WHERE attempt_id=:o"
            ),
            {"o": operation},
        ).one() == ("failed_before_dispatch", None, None)
    result = dict(
        checks=passed,
        scope="synthetic_native_no_invocation",
        production_sql=0,
        provider_calls=0,
        complete_product_acceptance=False,
    )
    (output / "daily-abandonment-cases.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
    return proofs, retained, plan, prior_strategy
