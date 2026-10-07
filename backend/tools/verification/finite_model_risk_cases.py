"""Restricted SC18 admission after unknown outcomes; synthetic PostgreSQL only."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import partial
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.model_recovery import reviewed_usage
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.postgresql.finite_model_risk_catalog import (
    admit_finite_risk_catalog,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.model_recovery_cases import INSPECT, RECONCILE, response
from tools.verification.model_risk_cases import CONFIGURE
from tools.verification.report_translation_cases import prepare as prepare_translation
from tools.verification.strategy_cases import prepare
from tools.verification.strategy_fixtures import request_for


def verify(resources, output):
    admin, runtime, _, _, receiver, checker, owners = resources
    _, retained, plan, _ = prepare(resources)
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
        execution_factory=lambda identifier, owner, proof: BoundModelExecution(
            uow, "research", identifier, owner, proof
        ),
    )

    def reserve(index=0):
        with authorization_scope(proofs[index]):
            return admission.reserve(owners[index], plan.cost.model)

    def command(index, operation, action="enter", kind="research"):
        with authorization_scope(proofs[index]), uow(owners[index]) as tx:
            result = tx.model_queue.command(kind, operation, action)
            tx.commit()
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

    def configure(held=1_000_000):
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
            c.scalar(CONFIGURE, dict(digest=digest, active=2, unresolved=3, held=held))
        with admin.begin() as c:
            c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
            c.execute(text("UPDATE gmi.research_cost_owners SET eligible=true"))

    def rejected(callback, reason):
        before = counters()
        try:
            callback()
        except ResearchCostUnavailable as error:
            assert error.reason == reason, error.reason
        else:
            raise AssertionError("Unknown work bypassed admission protection.")
        assert counters() == before

    def age(operation, seconds):
        # Only the synthetic task administrator controls fixture timestamps.
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.model_risk_isolations SET isolated_at="
                    "statement_timestamp()-:seconds*interval '1 second' "
                    "WHERE operation_id=:operation"
                ),
                dict(operation=operation, seconds=seconds),
            )

    def old_state(operation):
        with admin.connect() as c:
            return c.scalar(
                text(
                    "SELECT jsonb_build_object("
                    "'isolation',(SELECT to_jsonb(i) FROM gmi.model_risk_isolations i "
                    "WHERE operation_id=:o),"
                    "'execution',(SELECT jsonb_agg(to_jsonb(e)) "
                    "FROM gmi.model_executions e WHERE operation_id=:o))"
                ),
                dict(o=operation),
            )

    def register(kind, operation, stage, policy):
        bound = BoundModelExecution(uow, kind, operation, owners[0], proofs[0])
        bound.register(
            ModelRequestBinding(
                operation_id=operation,
                stage=stage,
                model=policy.model,
                request_sha256="a" * 64,
            )
        )
        return bound

    configure()
    first = reserve()
    admission.dispatch(first, "extraction")
    register("research", first.operation_id, "extraction", plan.cost)
    admission.close(first)
    baseline = counters()
    assert baseline[2] == 0 and baseline[1] == plan.cost.reserve("extraction")
    rejected(reserve, "owner_risk_cooldown")
    # Repeated denied clicks cannot extend quarantine or duplicate liability.
    before = old_state(first.operation_id)
    rejected(reserve, "owner_risk_cooldown")
    assert old_state(first.operation_id) == before
    unrelated = reserve(1)
    admission.close(unrelated)

    age(first.operation_id, 61)
    before = old_state(first.operation_id)
    again = reserve()
    assert again.operation_id != first.operation_id
    admission.close(again)
    assert old_state(first.operation_id) == before and counters() == baseline

    # All three model families use the same finite admission and cost protection.
    policy = plan.cost.model_copy(
        update={
            "version": plan.cost.version + ".translation-v1",
            "translation_output": 512,
        }
    )
    with runtime.operator_engine.begin() as c:
        c.scalar(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
            dict(p=policy.model_dump_json()),
        )
    binding = TranslationBinding.for_original(
        owners[0], originals[0], version="joint-report-translation-v1"
    )
    request = request_for(retained, datetime.now(UTC))
    request_hash = fingerprint([str(owners[0]), request.model_dump(mode="json")])
    isolated = [first.operation_id]
    for kind in ("translation", "strategy"):
        operation = uuid4()

        def child(action):
            with authorization_scope(proofs[0]), uow(owners[0]) as tx:
                if kind == "translation":
                    result = tx.report_translation.command(
                        binding.report_id,
                        operation,
                        action,
                        binding=binding,
                        policy=policy,
                    )
                else:
                    result = tx.strategy.command(
                        request.selections[0].report_id,
                        operation,
                        action,
                        binding=request_hash,
                        plan=plan,
                        request=request if action == "reserve" else None,
                        stage="synthesis" if action == "dispatch" else None,
                    )
                tx.commit()
                return result

        with authorization_scope(proofs[0]):
            queue.acquire(owners[0], kind, operation)
        child("reserve")
        child("dispatch")
        stage = "translation" if kind == "translation" else "extraction"
        bound = register(
            kind, operation, stage, policy if kind == "translation" else plan.cost
        )
        child("fail")
        bound.finish()
        isolated.append(operation)
        assert counters()[2] == 0
        for family in ("research", "translation", "strategy"):
            assert command(0, uuid4(), kind=family) == "owner_risk_cooldown"
        age(operation, 61)

    held = counters()
    rejected(reserve, "owner_risk_rate_limit")
    # Designation comes only from the verified database binding. Its exemption
    # never deletes old liability or weakens short quarantine/shared protection.
    with admin.connect() as c:
        designation = dict(
            c.execute(
                text(
                    "SELECT user_id AS owner,external_identity_id AS identity,"
                    "issuer,subject FROM gmi.external_identities WHERE user_id=:o"
                ),
                dict(o=owners[0]),
            )
            .mappings()
            .one()
        )
    membership = text(
        "SELECT gmi.configure_test_account(:action,1,:owner,:identity,:issuer,:subject)"
    )
    with runtime.operator_engine.begin() as c:
        c.scalar(membership, dict(designation, action="grant"))
    prior_isolations = [old_state(o) for o in isolated]
    for family in ("research", "translation", "strategy"):
        operation = uuid4()
        assert command(0, operation, kind=family) == "ready"
        assert command(0, operation, "cancel", family) == "cancelled"
    assert counters() == held
    assert [old_state(o) for o in isolated] == prior_isolations
    with runtime.operator_engine.begin() as c:
        c.scalar(membership, dict(designation, action="revoke"))
    rejected(reserve, "owner_risk_rate_limit")
    with runtime.operator_engine.begin() as c:
        c.scalar(membership, dict(designation, action="grant"))
    # The shared unknown-count breaker also expires instead of becoming a site lock.
    for operation in isolated:
        age(operation, 0)
    assert command(1, uuid4()) == "risk_cooldown"
    rejected(reserve, "owner_risk_cooldown")
    assert counters() == held
    # The ordinary limit expires even without a response ID or settlement.
    with runtime.operator_engine.begin() as c:
        c.scalar(membership, dict(designation, action="revoke"))
    for operation in isolated:
        age(operation, 3601)
    # One hour is not enough: the public cooldown lasts three hours from trigger.
    pending_before = [old_state(o) for o in isolated]
    rejected(reserve, "owner_risk_rate_limit")
    rejected(reserve, "owner_risk_rate_limit")
    assert [old_state(o) for o in isolated] == pending_before
    for operation in isolated:
        age(operation, 10801)
    previous = [old_state(o) for o in isolated]
    for family in ("research", "translation", "strategy"):
        operation = uuid4()
        assert command(0, operation, kind=family) == "ready"
        assert command(0, operation, "cancel", family) == "cancelled"
    assert counters() == held
    assert [old_state(o) for o in isolated] == previous

    # Old liabilities no longer consume all shared slots or monopolize FIFO.
    barrier = Barrier(2)

    def parallel(index):
        barrier.wait(timeout=5)
        return reserve(index)

    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = list(pool.map(parallel, (0, 1)))
    assert counters()[2] == 2
    waiting = uuid4()
    assert command(2, waiting) == "waiting"
    assert command(0, waiting, "cancel") == "authentication_required"
    admission.close(a)
    assert command(2, waiting, "claim") == "ready"
    assert command(2, waiting, "cancel") == "cancelled"
    admission.close(b)
    assert counters() == held

    # Designation never bypasses a monetary ceiling or erases unknown liability.
    with runtime.operator_engine.begin() as c:
        c.scalar(membership, dict(designation, action="grant"))
    configure(held[1])
    rejected(reserve, "risk_budget")
    assert counters() == held
    configure()
    # Late reconciliation releases only its own hold; another running owner survives.
    other = reserve(2)
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    with runtime.operator_engine.connect() as c:
        review = c.scalar(INSPECT, dict(k="research", o=first.operation_id))
    evidence = reviewed_usage(
        plan.cost,
        "extraction",
        response(plan.cost, "resp_" + first.operation_id.hex),
        request_sha256="a" * 64,
        binding_review_sha256="b" * 64,
    )
    params = dict(
        k="research",
        o=first.operation_id,
        s="extraction",
        h=review["sha256"],
        e=evidence.model_dump_json(),
    )
    with runtime.operator_engine.begin() as c:
        receipt = c.scalar(RECONCILE, params)
    reconciled = counters()
    assert reconciled[2] == 1
    with runtime.operator_engine.begin() as c:
        assert c.scalar(RECONCILE, params) == receipt
    assert counters() == reconciled
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
    admission.close(other)
    assert counters()[1] == held[1] - plan.cost.reserve("extraction")
    assert counters()[2] == 0
    assert counters()[0] == held[0] + evidence.amount_usd_nano

    # Runtime/operator roles cannot rewrite quarantine or forgive unknown amounts.
    for engine in (
        runtime.authenticated_engine,
        runtime.operator_engine,
        receiver,
        checker,
    ):
        with engine.connect() as c:
            assert not c.scalar(
                text(
                    "SELECT has_table_privilege(current_user,"
                    "'gmi.model_risk_isolations','UPDATE')"
                )
            )
    with admin.begin() as c:
        c.execute(
            text(
                "ALTER FUNCTION gmi.model_risk_availability(uuid,bigint) "
                "RENAME TO broken"
            )
        )
        try:
            admit_finite_risk_catalog(c)
        except ValueError:
            pass
        else:
            raise AssertionError("Incomplete finite risk catalog admitted.")
        c.rollback()
    with authorization_scope(proofs[0]), uow(owners[0]) as tx:
        for raw in originals:
            identifier = json.loads(raw)["report"]["report_id"]
            assert tx.automatic_reports.read_active(identifier).report_json_bytes == raw

    from tools.verification.finite_attempt_cases import verify as child_cases

    children = child_cases(
        admin, uow, queue, proofs[0], originals, retained, plan, policy, isolated
    )
    result = dict(
        **children,
        finite_owner_and_shared_quarantine=True,
        report_translation_strategy_share_admission=True,
        repeated_denials_do_not_extend_quarantine=True,
        rolling_failure_limit_expires=True,
        designated_exemption_preserves_shared_protection=True,
        old_unknowns_keep_full_liability=True,
        two_active_and_third_fifo=True,
        cost_ceiling_rejects_without_dispatch=True,
        late_reconciliation_idempotent_and_no_double_slot_release=True,
        saved_originals_unchanged=True,
        exact_catalog_and_role_boundaries=True,
        real_provider_calls=0,
        production_sql=0,
        hosted_acceptance="NOT_RUN",
    )
    (output / "finite-risk-results.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
