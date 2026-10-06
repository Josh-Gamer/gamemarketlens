"""Restricted synthetic cases for terminal release and late monetary settlement."""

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
from game_market_intel.storage.postgresql.model_execution_catalog import (
    admit_model_execution_catalog,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.model_recovery_cases import INSPECT, RECONCILE, response
from tools.verification.report_translation_cases import prepare as prepare_translation
from tools.verification.strategy_cases import prepare
from tools.verification.strategy_fixtures import request_for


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

    def bound(kind, identifier, index=0):
        return BoundModelExecution(uow, kind, identifier, owners[index], proofs[index])

    def execution_factory(identifier, target, proof):
        return BoundModelExecution(uow, "research", identifier, target, proof)

    admission = ResearchCostAdmission(
        uow, availability=True, execution_factory=execution_factory
    )
    with admin.begin() as c:
        c.execute(
            text("UPDATE gmi.research_cost_control SET enabled=true,max_active=1")
        )
        c.execute(text("UPDATE gmi.research_cost_owners SET eligible=true"))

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

    def observe(kind, identifier, stage, policy, status="completed"):
        binding = ModelRequestBinding(
            operation_id=identifier,
            stage=stage,
            model=policy.model,
            request_sha256="a" * 64,
        )
        raw = response(policy, "resp_" + identifier.hex)
        raw["status"] = status
        raw["usage"] = None
        raw["metadata"] = {
            "gml_operation_id": str(identifier),
            "gml_stage": stage,
            "gml_request_sha256": "a" * 64,
        }
        observation = bound_observation(binding, raw)
        assert observation is not None
        return binding, observation

    def reconcile(kind, identifier, stage, policy):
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
        before_counters = counters()
        for key, value in (
            ("request_sha256", "c" * 64),
            ("response_id", "resp_wrong_operation"),
            ("status", "failed"),
        ):
            changed = {**evidence.model_dump(mode="json"), key: value}
            with runtime.operator_engine.begin() as c:
                try:
                    c.scalar(RECONCILE, {**params, "e": json.dumps(changed)})
                except DBAPIError as error:
                    assert error.orig.sqlstate == "P0001"
                    c.rollback()
                else:
                    raise AssertionError("Conflicting execution evidence was settled.")
            assert counters() == before_counters
        with runtime.operator_engine.begin() as c:
            receipt = c.scalar(RECONCILE, params)

        after = counters()
        with runtime.operator_engine.begin() as c:
            assert c.scalar(RECONCILE, params) == receipt
        assert counters() == after
        return evidence.amount_usd_nano

    # Terminal evidence alone cannot release while the local operation can dispatch.
    with authorization_scope(proofs[0]):
        first = admission.reserve(owner, plan.cost.model)
        admission.dispatch(first, "extraction")
    binding, terminal = observe(
        "research", first.operation_id, "extraction", first.policy
    )
    recorder = bound("research", first.operation_id)
    recorder.register(binding)
    recorder.observe(terminal)
    held = counters()
    recorder.finish()
    assert counters() == held and held[2] == 1
    admission.close(first)
    assert counters() == (held[0], first.policy.reserve("extraction"), 0)
    released = counters()
    recorder.finish()
    assert counters() == released
    # Receipt writes must not wait indefinitely behind another accounting owner.
    with admin.begin() as c:
        c.execute(
            text("SELECT 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE")
        )
        try:
            recorder.finish()
        except ResearchCostUncertain:
            pass
        else:
            raise AssertionError("Conflicting accounting lock did not time out.")
    assert counters() == released

    # B owns the only active slot when A's late usage is reconciled.
    with authorization_scope(proofs[1]):
        second = admission.reserve(owners[1], plan.cost.model)
    before_late = counters()
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    amount = reconcile("research", first.operation_id, "extraction", first.policy)
    assert counters() == (
        before_late[0] + amount,
        before_late[1] - first.policy.reserve("extraction"),
        1,
    )
    admission.close(second)
    assert counters()[1:] == (0, 0)
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))

    # A timeout/unknown and a queued response are neither terminal nor refundable.
    with authorization_scope(proofs[0]):
        uncertain = admission.reserve(owner, plan.cost.model)
        admission.dispatch(uncertain, "extraction")
    binding, queued = observe(
        "research", uncertain.operation_id, "extraction", uncertain.policy, "queued"
    )
    recorder = bound("research", uncertain.operation_id)
    recorder.register(binding)
    admission.close(uncertain)
    unknown = counters()
    assert unknown[2] == 1 and unknown[1] == uncertain.policy.reserve("extraction")
    recorder.observe(queued)
    recorder.finish()
    assert counters() == unknown
    with authorization_scope(proofs[1]):
        try:
            admission.reserve(owners[1], plan.cost.model)
        except ResearchCostUnavailable as error:
            assert error.reason == "recovery_required"
        else:
            raise AssertionError("Unknown execution must retain its current occupancy.")
    # A different owner cannot submit or finish this operation, even with valid login.
    wrong = bound("research", uncertain.operation_id, 1)
    for attempt in (lambda: wrong.observe(queued), wrong.finish):
        try:
            attempt()
        except ResearchCostUncertain:
            pass
        else:
            raise AssertionError("Cross-owner execution mutation was admitted.")
    assert counters() == unknown

    _, terminal = observe(
        "research", uncertain.operation_id, "extraction", uncertain.policy
    )
    recorder.observe(terminal)
    # Reconstruct observers, like a restarted worker, and contend for one release.
    barrier = Barrier(2)

    def finish_once():
        rebuilt = bound("research", uncertain.operation_id)
        barrier.wait(timeout=10)
        rebuilt.finish()

    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(finish_once) for _ in range(2)]
        for job in jobs:
            job.result(timeout=15)
    assert counters() == (unknown[0], unknown[1], 0)
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.model_execution_releases "
                    "WHERE kind='research' AND operation_id=:o"
                ),
                dict(o=uncertain.operation_id),
            )
            == 1
        )
    # Terminal status and response identity are immutable after observation.
    try:
        recorder.observe(queued)
    except ResearchCostUncertain:
        pass
    else:
        raise AssertionError("Terminal execution regressed to queued.")
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    reconcile("research", uncertain.operation_id, "extraction", uncertain.policy)
    assert counters()[1:] == (0, 0)

    translation_policy = plan.cost.model_copy(
        update={
            "version": plan.cost.version + ".translation-v1",
            "translation_output": 512,
        }
    )
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
            dict(p=translation_policy.model_dump_json()),
        )
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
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
            assert receipt is not None
            transaction.commit()
            return receipt.receipt

    translation("reserve")
    translation("dispatch")
    binding, terminal = observe(
        "translation", translation_id, "translation", translation_policy
    )
    recorder = bound("translation", translation_id)
    recorder.register(binding)
    recorder.observe(terminal)
    translation("fail")
    held = counters()
    recorder.finish()
    assert counters() == (held[0], held[1], 0)
    with runtime.operator_engine.begin() as c:
        c.execute(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),false)"),
            dict(p=translation_policy.model_dump_json()),
        )
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    reconcile("translation", translation_id, "translation", translation_policy)
    assert counters()[1:] == (0, 0)

    request = request_for(retained, datetime.now(UTC))
    report_id = request.selections[0].report_id
    run_id = uuid4()
    request_hash = fingerprint([str(owner), request.model_dump(mode="json")])
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))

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
            assert receipt is not None
            transaction.commit()
            return receipt

    strategy("reserve")
    strategy("dispatch", "synthesis")
    binding, terminal = observe("strategy", run_id, "extraction", plan.cost)
    recorder = bound("strategy", run_id)
    recorder.register(binding)
    recorder.observe(terminal)
    strategy("fail")
    held = counters()
    recorder.finish()
    assert counters() == (held[0], held[1], 0)
    with authorization_scope(proofs[1]):
        other = admission.reserve(owners[1], plan.cost.model)
    before_replay = counters()
    strategy("fail")
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT slot_released FROM gmi.strategy_attempts WHERE run_id=:id"
                ),
                dict(id=run_id),
            )
            is True
        )
    try:
        strategy("settle", "synthesis", 440)
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001"
    else:
        raise AssertionError("A released strategy bypassed reviewed reconciliation.")
    assert counters() == before_replay
    admission.close(other)
    with runtime.operator_engine.begin() as c:
        c.execute(
            text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),false)"),
            dict(o=owner, p=plan.model_dump_json()),
        )
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    reconcile("strategy", run_id, "extraction", plan.cost)
    assert counters()[1:] == (0, 0)

    # No runtime, auth, receiver, checker or operator can read completion secrets.
    for engine in (
        runtime.authenticated_engine,
        runtime.auth_engine,
        runtime.pre_auth_engine,
        runtime.operator_engine,
        receiver,
        checker,
    ):
        with engine.connect() as c:
            try:
                c.execute(
                    text("SELECT gmi.model_execution_item(:o,'research',:i)"),
                    dict(o=owner, i=first.operation_id),
                )
            except DBAPIError as error:
                assert error.orig.sqlstate == "42501"
                c.rollback()
            else:
                raise AssertionError("Internal completion proof became readable.")
    with admin.connect() as c:
        admit_model_execution_catalog(c)
        c.execute(text("GRANT SELECT ON gmi.model_executions TO PUBLIC"))
        try:
            admit_model_execution_catalog(c)
        except ValueError:
            pass
        else:
            raise AssertionError("Expanded execution ACL was admitted.")
        c.rollback()
        admit_model_execution_catalog(c)
    for raw in originals:
        original = TranslationBinding.for_original(
            owner, raw, version="joint-report-translation-v1"
        )
        with authorization_scope(proofs[0]), uow(owner) as transaction:
            assert (
                transaction.automatic_reports.read_active(
                    original.report_id
                ).report_json_bytes
                == raw
            )
    from tools.verification.model_execution_service_cases import verify as services

    services(
        resources,
        uow,
        proofs[0],
        originals[2],
        translation_policy,
        plan,
        request,
        run_id,
    )
    result = {
        "service_terminal_hooks": "passed",
        "terminal_release_without_refund": "passed",
        "late_settlement_does_not_release_other_owner": "passed",
        "timeout_and_queued_keep_occupancy": "passed",
        "concurrent_completion_releases_once": "passed",
        "translation_and_strategy": "passed",
        "cross_owner_and_internal_proof": "passed",
        "originals_unchanged": True,
        "production_sql": 0,
        "real_model_calls": 0,
        "independent_unknown_capacity": "NOT IMPLEMENTED IN THIS LAYER",
    }
    (output / "execution-results.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
