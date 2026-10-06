"""Unknown remote A cannot consume B's execution slot or erase its own money."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import partial
from threading import Barrier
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
from game_market_intel.research_reports.model_recovery import reviewed_usage
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_risk_catalog import (
    admit_model_risk_catalog,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.model_recovery_cases import INSPECT, RECONCILE, response
from tools.verification.report_translation_cases import prepare as prepare_translation
from tools.verification.strategy_cases import prepare
from tools.verification.strategy_fixtures import request_for

CONFIGURE = text(
    "SELECT gmi.configure_model_risk(:digest,true,:active,:unresolved,:held)"
)


def verify(resources, output):
    admin, runtime, _, _, receiver, checker, owners = resources
    _, retained, plan, _ = prepare(resources)
    proofs, originals = prepare_translation(resources)
    owner = owners[0]
    factory = partial(
        PostgresqlAuthenticatedPersistenceUnitOfWork, runtime.factories.authenticated
    )

    def uow(target):
        return factory(owner_user_id=target)

    def recorder(kind, identifier, index=0):
        return BoundModelExecution(uow, kind, identifier, owners[index], proofs[index])

    admission = ResearchCostAdmission(
        uow,
        availability=True,
        execution_factory=lambda identifier, target, proof: BoundModelExecution(
            uow, "research", identifier, target, proof
        ),
    )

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

    def configure(active, unresolved, held):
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
                dict(digest=digest, active=active, unresolved=unresolved, held=held),
            )
        with admin.begin() as c:
            c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
            c.execute(text("UPDATE gmi.research_cost_owners SET eligible=true"))

    def reserve(index=0):
        with authorization_scope(proofs[index]):
            return admission.reserve(owners[index], plan.cost.model)

    def rejected(callback, reason):
        before = counters()
        try:
            callback()
        except ResearchCostUnavailable as error:
            assert error.reason == reason, error.reason
        else:
            raise AssertionError("Risk admission unexpectedly accepted.")
        assert counters() == before

    def register(kind, identifier, stage, policy, index=0):
        binding = ModelRequestBinding(
            operation_id=identifier,
            stage=stage,
            model=policy.model,
            request_sha256="a" * 64,
        )
        bound = recorder(kind, identifier, index)
        bound.register(binding)
        return bound, binding

    def observe(bound, binding, policy, status):
        raw = response(policy, "resp_" + binding.operation_id.hex)
        raw["status"] = status
        raw["usage"] = None
        raw["metadata"] = {
            "gml_operation_id": str(binding.operation_id),
            "gml_stage": binding.stage,
            "gml_request_sha256": binding.request_sha256,
        }
        observation = bound_observation(binding, raw)
        assert observation is not None
        bound.observe(observation)

    def open_risks():
        with admin.connect() as c:
            return c.scalar(
                text(
                    "SELECT count(*) FROM gmi.model_risk_isolations "
                    "WHERE resolved_at IS NULL"
                )
            )

    def reconcile(kind, identifier, stage, policy):
        with admin.begin() as c:
            c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
        with runtime.operator_engine.connect() as c:
            before = c.scalar(INSPECT, dict(k=kind, o=identifier))
        evidence = reviewed_usage(
            policy,
            stage,
            response(policy, "resp_" + identifier.hex),
            request_sha256="a" * 64,
            binding_review_sha256="b" * 64,
        )
        params = dict(
            k=kind,
            o=identifier,
            s=stage,
            h=before["sha256"],
            e=evidence.model_dump_json(),
        )
        with runtime.operator_engine.begin() as c:
            receipt = c.scalar(RECONCILE, params)
        settled = counters()
        with runtime.operator_engine.begin() as c:
            assert c.scalar(RECONCILE, params) == receipt
        assert counters() == settled
        with admin.begin() as c:
            c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
        return evidence.amount_usd_nano

    # No implicit production configuration or bypass through the old cost command.
    rejected(reserve, "disabled")
    configure(1, 1, 1_000_000)
    first = reserve()
    admission.dispatch(first, "extraction")
    bound, binding = register(
        "research", first.operation_id, "extraction", first.policy
    )
    held_before = counters()
    bound.finish()
    assert counters() == held_before  # Still-local-running work cannot be isolated.
    admission.close(first)
    held = counters()
    assert held[2] == 0 and held[1] == first.policy.reserve("extraction")
    assert open_risks() == 1
    rejected(reserve, "owner_risk_pending")
    rejected(lambda: reserve(1), "risk_capacity")
    # Waiting until an arbitrary age changes neither liability nor remote evidence.
    bound.finish()
    assert counters() == held and open_risks() == 1
    observe(bound, binding, first.policy, "queued")
    assert counters() == held and open_risks() == 1

    # The operator can review finite headroom without writing off the unknown cost.
    configure(
        1,
        2,
        held[1]
        + first.policy.reserve("extraction")
        + first.policy.reserve("synthesis")
        - 1,
    )
    rejected(lambda: reserve(1), "risk_capacity")  # Full reservation, no estimates.
    configure(1, 2, 1_000_000)
    second = reserve(1)
    assert counters()[2] == 1 and open_risks() == 1
    # Cross-owner observation/isolation and direct internal calls remain forbidden.
    try:
        recorder("research", first.operation_id, 1).finish()
    except ResearchCostUncertain:
        pass
    else:
        raise AssertionError("Cross-owner risk completion accepted.")
    before_terminal = counters()
    observe(bound, binding, first.policy, "completed")
    assert open_risks() == 0 and counters() == before_terminal
    # Concurrent repeat completion cannot decrement B's occupancy.
    barrier = Barrier(3)

    def finish():
        barrier.wait()
        bound.finish()

    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = [pool.submit(finish) for _ in range(2)]
        barrier.wait()
        for future in pending:
            future.result(timeout=10)
    assert counters() == before_terminal
    amount = reconcile("research", first.operation_id, "extraction", first.policy)
    assert counters() == (
        before_terminal[0] + amount,
        before_terminal[1] - first.policy.reserve("extraction"),
        1,
    )
    admission.close(second)
    assert counters()[1:] == (0, 0)

    # Two real restricted owners may reserve; one owner cannot monopolize both.
    configure(2, 3, 1_000_000)
    first, second = reserve(), reserve(1)
    assert counters()[2] == 2
    rejected(reserve, "busy")
    admission.close(first)
    admission.close(second)
    assert counters()[1:] == (0, 0)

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
        owner, originals[0], version="joint-report-translation-v1"
    )
    translation_id = uuid4()

    def translation(action):
        with authorization_scope(proofs[0]), uow(owner) as transaction:
            receipt = transaction.report_translation.command(
                translation_binding.report_id,
                translation_id,
                action,
                binding=translation_binding,
                policy=translation_policy,
            )
            transaction.commit()
            return receipt

    translation("reserve")
    translation("dispatch")
    bound, binding = register(
        "translation", translation_id, "translation", translation_policy
    )
    translation("fail")
    bound.finish()
    assert counters()[2] == 0 and open_risks() == 1
    rejected(reserve, "owner_risk_pending")
    second = reserve(1)
    with runtime.operator_engine.begin() as c:
        c.scalar(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),false)"),
            dict(p=translation_policy.model_dump_json()),
        )
    reconcile("translation", translation_id, "translation", translation_policy)
    assert counters()[2] == 1 and open_risks() == 0
    admission.close(second)

    request = request_for(retained, datetime.now(UTC))
    report_id = request.selections[0].report_id
    run_id = uuid4()
    request_hash = fingerprint([str(owner), request.model_dump(mode="json")])

    def strategy(action, stage=None, amount=None):
        with authorization_scope(proofs[0]), uow(owner) as transaction:
            receipt = transaction.strategy.command(
                report_id,
                run_id,
                action,
                binding=request_hash,
                plan=plan,
                request=request if action == "reserve" else None,
                stage=stage,
                amount=amount,
            )
            transaction.commit()
            return receipt

    strategy("reserve")
    strategy("dispatch", "synthesis")
    bound, binding = register("strategy", run_id, "extraction", plan.cost)
    strategy("fail")
    bound.finish()
    assert counters()[2] == 0 and open_risks() == 1
    second = reserve(1)
    before_late = counters()
    strategy("fail")
    try:
        strategy("settle", "synthesis", 440)
    except DBAPIError:
        pass
    else:
        raise AssertionError("Late strategy bypassed operator reconciliation.")
    assert counters() == before_late
    with runtime.operator_engine.begin() as c:
        c.scalar(
            text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),false)"),
            dict(o=owner, p=plan.model_dump_json()),
        )
    reconcile("strategy", run_id, "extraction", plan.cost)
    assert counters()[2] == 1 and open_risks() == 0
    admission.close(second)

    for engine in (
        runtime.authenticated_engine,
        runtime.auth_engine,
        runtime.pre_auth_engine,
        runtime.operator_engine,
        receiver,
        checker,
    ):
        with engine.connect() as c:
            for signature in (
                "model_risk_availability(uuid,bigint)",
                "guard_model_risk_reservation()",
                "refresh_model_risk(text,uuid)",
            ):
                assert not c.scalar(
                    text("SELECT has_function_privilege(current_user,:s,'EXECUTE')"),
                    dict(s="gmi." + signature),
                )
    with admin.begin() as c:
        c.execute(text("GRANT SELECT ON gmi.model_risk_isolations TO PUBLIC"))
        try:
            admit_model_risk_catalog(c)
        except ValueError:
            pass
        else:
            raise AssertionError("Broadened risk evidence access admitted.")
        c.rollback()
    with admin.begin() as c:
        c.execute(
            text(
                "ALTER TABLE gmi.research_cost_operations "
                "DISABLE TRIGGER model_risk_reservation"
            )
        )
        try:
            admit_model_risk_catalog(c)
        except ValueError:
            pass
        else:
            raise AssertionError("Disabled reservation guard admitted.")
        c.rollback()
    with authorization_scope(proofs[0]), uow(owner) as transaction:
        for original in originals:
            identifier = json.loads(original)["report"]["report_id"]
            assert (
                transaction.automatic_reports.read_active(identifier).report_json_bytes
                == original
            )
    assert counters()[1:] == (0, 0) and open_risks() == 0
    result = dict(
        unknown_isolated_money_retained=True,
        independent_owner_runs=True,
        owner_cannot_monopolize=True,
        count_and_money_headroom_enforced=True,
        late_completion_and_reconciliation_idempotent=True,
        translation_and_strategy_isolation=True,
        exact_catalog_and_acl=True,
        originals_unchanged=True,
        real_provider_calls=0,
        production_sql=0,
        two_owner_database_concurrency=True,
        fair_queue_and_hosted_capacity="NOT_YET_TESTED",
    )
    (output / "risk-results.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
