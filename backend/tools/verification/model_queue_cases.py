"""Restricted three-owner FIFO, restart fencing and money-preserving recovery."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from functools import partial
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_execution import (
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.model_queue_catalog import (
    admit_model_queue_catalog,
)
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    ResearchCostOperation,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.model_recovery_cases import response
from tools.verification.model_risk_cases import CONFIGURE
from tools.verification.report_translation_cases import prepare as prepare_translation
from tools.verification.strategy_cases import prepare
from tools.verification.strategy_fixtures import request_for


def verify(resources, output):
    admin, runtime, _, _, receiver, checker, owners = resources
    assert len(owners) == 3
    _, retained, plan, document = prepare(resources)
    proofs, originals = prepare_translation(resources)
    factory = partial(
        PostgresqlAuthenticatedPersistenceUnitOfWork, runtime.factories.authenticated
    )

    def uow(owner):
        return factory(owner_user_id=owner)

    queue = PostgresqlModelQueue(uow)
    admission = ResearchCostAdmission(
        uow,
        availability=True,
        queue=queue,
        execution_factory=lambda identifier, target, proof: BoundModelExecution(
            uow, "research", identifier, target, proof
        ),
    )

    def command(index, operation, action="enter", kind="research"):
        with authorization_scope(proofs[index]), uow(owners[index]) as transaction:
            result = transaction.model_queue.command(kind, operation, action)
            transaction.commit()
            return result

    def counters():
        with admin.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count "
                        "FROM gmi.research_cost_control WHERE singleton=1"
                    )
                ).one()
            )

    def configure(active):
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
            c.scalar(
                CONFIGURE,
                dict(digest=digest, active=active, unresolved=3, held=1_000_000),
            )
        with admin.begin() as c:
            c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
            c.execute(text("UPDATE gmi.research_cost_owners SET eligible=true"))

    def start(index, operation):
        with authorization_scope(proofs[index]), uow(owners[index]) as transaction:
            result = transaction.research_cost.command(
                operation, "reserve", policy=plan.cost
            )
            assert result["outcome"] == "reserved"
            transaction.commit()
        return ResearchCostOperation(
            operation,
            owners[index],
            plan.cost,
            authorization=proofs[index],
            execution=BoundModelExecution(
                uow, "research", operation, owners[index], proofs[index]
            ),
        )

    def reserve(index):
        with authorization_scope(proofs[index]):
            return admission.reserve(owners[index], plan.cost.model)

    def expire(kind, operation):
        # Synthetic task-admin clock fixture only; runtime cannot edit a ticket.
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.model_queue "
                    "SET created_at=clock_timestamp()-interval '301 seconds',"
                    "deadline=clock_timestamp()-interval '1 second' "
                    "WHERE kind=:k AND operation_id=:o"
                ),
                dict(k=kind, o=operation),
            )

    def recovery(operation):
        with admin.connect() as c:
            return c.execute(
                text(
                    "SELECT released_undispatched,retained_unknown "
                    "FROM gmi.model_queue_recoveries WHERE operation_id=:o"
                ),
                dict(o=operation),
            ).one()

    def rejected(callback):
        before = counters()
        try:
            callback()
        except (DBAPIError, ResearchCostUncertain, ResearchCostUnavailable):
            pass
        else:
            raise AssertionError("Expired execution was not fenced.")
        assert counters() == before

    configure(1)
    a, a_wait, b_wait, c_wait = (uuid4() for _ in range(4))
    assert command(0, a) == "ready"
    first = start(0, a)
    held = counters()
    assert command(0, a_wait) == "waiting"
    assert command(0, uuid4()) == "queue_duplicate"
    assert command(1, b_wait) == "waiting"
    assert command(2, c_wait) == "waiting"
    assert command(1, a_wait, "cancel") == "authentication_required"
    assert counters() == held  # Waiting does not reserve money or execution.
    admission.close(first)
    assert command(2, c_wait, "claim") == "waiting"
    assert command(0, a_wait, "claim") == "ready"
    first = start(0, a_wait)
    admission.close(first)
    assert command(2, c_wait, "claim") == "waiting"
    assert command(1, b_wait, "claim") == "ready"
    second = start(1, b_wait)
    admission.close(second)
    assert command(2, c_wait, "claim") == "ready"
    assert command(2, c_wait, "cancel") == "cancelled"
    assert counters()[1:] == (0, 0)

    configure(2)
    first, second = reserve(0), reserve(1)
    assert counters()[2] == 2
    waiting = uuid4()
    assert command(2, waiting) == "waiting"
    # Saved data remains independent of queue admission.
    with authorization_scope(proofs[0]), uow(owners[0]) as transaction:
        for raw in originals:
            report_id = json.loads(raw)["report"]["report_id"]
            assert (
                transaction.automatic_reports.read_active(report_id).report_json_bytes
                == raw
            )
    expire("research", waiting)
    before = counters()
    assert command(2, waiting, "claim") == "queue_expired"
    assert recovery(waiting) == (0, 0) and counters() == before
    admission.close(first)
    third = reserve(2)
    assert counters()[2] == 2
    # Simulated process death before dispatch: fresh coordinator refunds exactly.
    expire("research", third.operation_id)
    first = reserve(0)
    total = plan.cost.reserve("extraction") + plan.cost.reserve("synthesis")
    assert recovery(third.operation_id) == (total, 0)
    assert counters()[2] == 2
    rejected(lambda: admission.dispatch(third, "extraction"))
    admission.close(first)
    # Process death after dispatch retains liability and isolates only that owner.
    admission.dispatch(second, "extraction")
    binding = ModelRequestBinding(
        operation_id=second.operation_id,
        stage="extraction",
        model=plan.cost.model,
        request_sha256="a" * 64,
    )
    second.execution.register(binding)
    expire("research", second.operation_id)
    first = reserve(0)
    assert recovery(second.operation_id) == (
        plan.cost.reserve("synthesis"),
        plan.cost.reserve("extraction"),
    )
    assert command(1, uuid4()) == "owner_risk_pending"
    before = counters()
    rejected(lambda: admission.settle(second, "extraction", 440))
    raw = response(plan.cost, "resp_" + second.operation_id.hex)
    raw["metadata"] = {
        "gml_operation_id": str(second.operation_id),
        "gml_stage": "extraction",
        "gml_request_sha256": "a" * 64,
    }
    observation = bound_observation(binding, raw)
    assert observation is not None
    second.execution.observe(observation)
    assert counters() == before
    admission.close(first)
    # A terminal status releases the risk block, never the unconfirmed money.
    first = reserve(1)
    admission.close(first)
    assert counters()[1:] == (plan.cost.reserve("extraction"), 0)

    translation_policy = plan.cost.model_copy(
        update={
            "version": plan.cost.version + ".translation-v1",
            "translation_output": 512,
        }
    )
    with runtime.operator_engine.begin() as c:
        c.scalar(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
            dict(p=translation_policy.model_dump_json()),
        )
    translation_binding = TranslationBinding.for_original(
        owners[0], originals[0], version="joint-report-translation-v1"
    )
    request = request_for(retained, datetime.now(UTC))
    request_hash = fingerprint([str(owners[0]), request.model_dump(mode="json")])

    for kind in ("translation", "strategy"):
        operation = uuid4()

        def child(action):
            with authorization_scope(proofs[0]), uow(owners[0]) as transaction:
                if kind == "translation":
                    result = transaction.report_translation.command(
                        translation_binding.report_id,
                        operation,
                        action,
                        binding=translation_binding,
                        policy=translation_policy,
                    )
                else:
                    result = transaction.strategy.command(
                        request.selections[0].report_id,
                        operation,
                        action,
                        binding=request_hash,
                        plan=plan,
                        request=request if action == "reserve" else None,
                        stage="synthesis" if action == "dispatch" else None,
                    )
                transaction.commit()
                return result

        assert command(0, operation, kind=kind) == "ready"
        child("reserve")
        child("dispatch")
        recorder = BoundModelExecution(uow, kind, operation, owners[0], proofs[0])
        policy = translation_policy if kind == "translation" else plan.cost
        stage = "translation" if kind == "translation" else "extraction"
        child_binding = ModelRequestBinding(
            operation_id=operation,
            stage=stage,
            model=policy.model,
            request_sha256="a" * 64,
        )
        recorder.register(child_binding)
        expire(kind, operation)
        first = reserve(2)
        expected = (
            (0, translation_policy.reserve("translation"))
            if kind == "translation"
            else (plan.cost.reserve("synthesis"), plan.cost.reserve("extraction"))
        )
        assert recovery(operation) == expected
        rejected(lambda: child("dispatch"))
        admission.close(first)
        assert command(0, uuid4()) == "owner_risk_pending"
        terminal = response(policy, "resp_" + operation.hex)
        terminal["metadata"] = {
            "gml_operation_id": str(operation),
            "gml_stage": stage,
            "gml_request_sha256": "a" * 64,
        }
        observed = bound_observation(child_binding, terminal)
        assert observed is not None
        retained_cost = counters()
        recorder.observe(observed)
        assert counters() == retained_cost

    for engine in (
        runtime.authenticated_engine,
        runtime.auth_engine,
        runtime.pre_auth_engine,
        runtime.operator_engine,
        receiver,
        checker,
    ):
        with engine.connect() as c:
            for signature in ("reap_model_queue()", "guard_model_queue()"):
                assert not c.scalar(
                    text("SELECT has_function_privilege(current_user,:s,'EXECUTE')"),
                    dict(s="gmi." + signature),
                )
    with admin.begin() as c:
        c.execute(text("GRANT SELECT ON gmi.model_queue TO PUBLIC"))
        try:
            admit_model_queue_catalog(c)
        except ValueError:
            pass
        else:
            raise AssertionError("Broadened queue ACL admitted.")
        c.rollback()
    result = dict(
        three_synthetic_owners=True,
        eligible_fifo=True,
        duplicate_and_cross_owner=True,
        two_active_and_third_waiting=True,
        waiting_has_no_cost=True,
        expired_waiter_has_no_cost=True,
        restart_refunds_only_undispatched=True,
        dispatched_unknown_isolated=True,
        late_worker_fenced=True,
        late_terminal_does_not_release_other_owner=True,
        translation_strategy_restart_fences=True,
        exact_queue_acl=True,
        saved_originals_unchanged=True,
        real_provider_calls=0,
        production_sql=0,
        hosted_capacity="NOT_TESTED",
    )
    (output / "queue-results.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, sort_keys=True), flush=True)
    return document, originals
