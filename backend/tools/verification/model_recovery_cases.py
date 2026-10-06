"""Real restricted PostgreSQL cases; all model usage is original synthetic data."""

from __future__ import annotations

import copy
import json
from functools import partial
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.model_recovery import reviewed_usage
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.storage.postgresql.model_recovery_catalog import (
    admit_model_recovery_catalog,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.report_translation_cases import prepare

INSPECT = text("SELECT gmi.inspect_model_cost_recovery(:k,:o)")
RECONCILE = text("SELECT gmi.reconcile_model_cost(:k,:o,:s,:h,CAST(:e AS jsonb))")


def response(policy, identifier):
    return {
        "id": identifier,
        "status": "completed",
        "model": policy.model,
        "service_tier": "default",
        "usage": {
            "input_tokens": 100,
            "output_tokens": 20,
            "total_tokens": 120,
            "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        },
    }


def verify(resources, output):
    admin, runtime, _, _, receiver, checker, owners = resources
    from tools.verification.strategy_cases import prepare as prepare_strategy

    _, retained, plan, _ = prepare_strategy(resources)
    proofs, originals = prepare(resources)
    owner = owners[0]
    factory = partial(
        PostgresqlAuthenticatedPersistenceUnitOfWork, runtime.factories.authenticated
    )
    with admin.connect() as c:
        base = ResearchCostPolicy.model_validate(
            c.scalar(text("SELECT policy FROM gmi.research_cost_control"))
        )
    policy = ResearchCostPolicy.model_validate(
        {
            **base.model_dump(mode="json"),
            "version": base.version + ".translation-v1",
            "translation_output": 512,
        }
    )
    assert policy.synthetic

    def enabled(value):
        with runtime.operator_engine.begin() as c:
            assert c.scalar(
                text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),:e)"),
                dict(p=policy.model_dump_json(), e=value),
            )
        with admin.begin() as c:
            c.execute(
                text("UPDATE gmi.research_cost_control SET enabled=:e"), {"e": value}
            )

    def counters():
        with admin.connect() as c:
            global_counters = tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count "
                        "FROM gmi.research_cost_control WHERE singleton=1"
                    )
                ).one()
            )
            owner_counters = tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count "
                        "FROM gmi.research_cost_owners WHERE owner_user_id=:o"
                    ),
                    {"o": owner},
                ).one()
            )
            assert owner_counters == global_counters
            return global_counters

    def inspect(kind, operation):
        with runtime.operator_engine.connect() as c:
            result = c.scalar(INSPECT, dict(k=kind, o=operation))
            assert not {"session_id", "credential_digest", "session_policy"} & (
                result["state"].keys()
            )
            return result

    def parameters(kind, operation, stage, policy, response_id):
        observed = inspect(kind, operation)
        evidence = reviewed_usage(
            policy,
            stage,
            response(policy, response_id),
            request_sha256="a" * 64,
            binding_review_sha256="b" * 64,
        )
        return dict(
            k=kind,
            o=operation,
            s=stage,
            h=observed["sha256"],
            e=evidence.model_dump_json(),
        ), evidence.amount_usd_nano

    def rejected(params, engine=None):
        before = counters()
        with (engine or runtime.operator_engine).begin() as c:
            try:
                c.scalar(RECONCILE, params)
            except DBAPIError as error:
                assert error.orig.sqlstate in {"P0001", "42501", "23505"}
                c.rollback()
            else:
                raise AssertionError("Invalid model reconciliation was admitted.")
        assert counters() == before

    binding = TranslationBinding.for_original(
        owner, originals[0], version="joint-report-translation-v1"
    )
    attempt = uuid4()

    def translation(action):
        with authorization_scope(proofs[0]), factory(owner_user_id=owner) as uow:
            result = uow.report_translation.command(
                binding.report_id, attempt, action, binding=binding, policy=policy
            )
            assert result is not None
            uow.commit()
            return result.receipt

    admission = ResearchCostAdmission(
        lambda target: factory(owner_user_id=target), availability=True
    )

    def unavailable(reason, index=0):
        with authorization_scope(proofs[index]):
            try:
                admission.reserve(owners[index], policy.model)
            except ResearchCostUnavailable as error:
                assert error.reason == reason
            else:
                raise AssertionError("A held task did not block new execution.")

    enabled(True)
    baseline = counters()
    translation("reserve")
    unavailable("busy")
    translation("dispatch")
    assert translation("fail").progress == "uncertain"
    held = counters()
    assert held == (baseline[0], baseline[1] + policy.reserve("translation"), 1)
    unavailable("recovery_required")
    # A shared full slot returns only a reason to another admitted owner.
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET max_active=1"))
        c.execute(
            text(
                "UPDATE gmi.research_cost_owners SET eligible=true "
                "WHERE owner_user_id=:o"
            ),
            {"o": owners[1]},
        )
    unavailable("recovery_required", 1)
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET max_active=2"))
    params, amount = parameters(
        "translation", attempt, "translation", policy, "resp_synthetic_translation"
    )
    rejected(params)  # Admission must be closed first.
    enabled(False)
    unavailable("disabled")
    # None of these roles has the operator grant.
    for engine in (runtime.authenticated_engine, receiver, checker):
        rejected(params, engine)
        with engine.begin() as c:
            try:
                c.scalar(INSPECT, dict(k="translation", o=attempt))
            except DBAPIError as error:
                assert error.orig.sqlstate == "42501"
                c.rollback()
            else:
                raise AssertionError("Private recovery inspection was exposed.")
    rejected({**params, "h": "0" * 64})
    bad_evidence = []
    evidence = json.loads(params["e"])
    for value in (True, "100", 100.0, -1):
        altered = copy.deepcopy(evidence)
        altered["usage"]["input_tokens"] = value
        bad_evidence.append(altered)
    for key in ("cache_write_tokens", "cached_tokens"):
        altered = copy.deepcopy(evidence)
        del altered["usage"]["input_tokens_details"][key]
        bad_evidence.append(altered)
    for field, value in (
        ("amount_usd_nano", amount + 1),
        ("status", "in_progress"),
        ("model", "other-model"),
        ("service_tier", "priority"),
        ("request_sha256", "missing"),
        ("response_id", "unrelated"),
        ("policy", {}),
    ):
        bad_evidence.append({**evidence, field: value})
    for altered in bad_evidence:
        rejected({**params, "e": json.dumps(altered)})
    # Real frozen pricing with fictional counters: both tariff bands, cache reads,
    # cache writes and reasoning. Rollback keeps the original synthetic attempt.
    from tools.verification.model_recovery_pricing import verify_pricing

    verify_pricing(admin, attempt, policy)
    assert counters() == held
    with runtime.operator_engine.connect() as c:
        transaction = c.begin()
        receipt = c.scalar(RECONCILE, params)
        assert receipt["prior_state"]["progress"] == "uncertain"
        transaction.rollback()
    assert not inspect("translation", attempt)["receipts"]
    with runtime.operator_engine.begin() as c:
        receipt = c.scalar(RECONCILE, params)
    assert counters() == (baseline[0] + amount, baseline[1], 0)
    after = inspect("translation", attempt)
    assert after["state"]["progress"] == "failed_after_settlement"
    assert after["state"]["slot_released"] is True
    assert after["state"]["artifact_sha256"] is None
    assert len(after["receipts"]) == 1
    with runtime.operator_engine.begin() as c:
        assert c.scalar(RECONCILE, params) == receipt
    assert counters() == (baseline[0] + amount, baseline[1], 0)
    rejected(
        {**params, "e": json.dumps({**evidence, "binding_review_sha256": "c" * 64})}
    )
    with authorization_scope(proofs[0]), factory(owner_user_id=owner) as uow:
        assert (
            uow.automatic_reports.read_active(binding.report_id).report_json_bytes
            == originals[0]
        )
    # A distinct root with unknown extraction is recovered under its own frozen policy.
    enabled(True)
    with authorization_scope(proofs[0]):
        operation = admission.reserve(owner, base.model)
        admission.dispatch(operation, "extraction")
        admission.close(operation)
    root_held = counters()
    enabled(False)
    duplicate, _ = parameters(
        "research",
        operation.operation_id,
        "extraction",
        base,
        "resp_synthetic_translation",
    )
    rejected(duplicate)  # Same provider response cannot be charged to two tasks.
    root, root_amount = parameters(
        "research", operation.operation_id, "extraction", base, "resp_synthetic_root"
    )
    with runtime.operator_engine.begin() as c:
        c.scalar(RECONCILE, root)
    assert counters() == (
        root_held[0] + root_amount,
        root_held[1] - base.reserve("extraction"),
        0,
    )
    assert inspect("research", operation.operation_id)["state"]["slot_released"]
    with admin.connect() as c:
        admit_model_recovery_catalog(c)
        c.execute(text("GRANT SELECT ON gmi.model_cost_recoveries TO PUBLIC"))
        try:
            admit_model_recovery_catalog(c)
        except ValueError:
            pass
        else:
            raise AssertionError("Expanded recovery table access was admitted.")
        c.rollback()
        admit_model_recovery_catalog(c)
    enabled(True)
    with authorization_scope(proofs[0]):
        available = admission.reserve(owner, base.model)
        admission.close(available)
    assert counters()[1:] == (0, 0)
    from datetime import UTC, datetime

    from game_market_intel.services.owned_strategy import (
        OwnedStrategyService,
        StrategyExecutionFailed,
    )
    from tools.verification.strategy_fixtures import request_for
    from tools.verification.strategy_wire import Wire

    service = OwnedStrategyService(lambda target: factory(owner_user_id=target))
    request = request_for(retained, datetime.now(UTC))
    with authorization_scope(proofs[0]):
        try:
            service.execute(
                owner,
                request.selections[0].report_id,
                request,
                client=Wire(admin, "transport"),
            )
        except StrategyExecutionFailed as error:
            held_strategy = error.receipt
        else:
            raise AssertionError("Unknown strategic execution was not retained.")
    strategy_before = counters()
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),false)"),
            dict(o=owner, p=plan.model_dump_json()),
        )
    enabled(False)
    strategic, strategic_amount = parameters(
        "strategy",
        held_strategy.run_id,
        "extraction",
        plan.cost,
        "resp_synthetic_strategy",
    )
    with runtime.operator_engine.begin() as c:
        c.scalar(RECONCILE, strategic)
    assert counters() == (strategy_before[0] + strategic_amount, 0, 0)
    strategic_after = inspect("strategy", held_strategy.run_id)["state"]
    assert strategic_after["state"] == "failed"
    assert strategic_after["slot_released"] is True
    with authorization_scope(proofs[0]):
        assert (
            service.read(owner, request.selections[0].report_id).original == retained[0]
        )
    (output / "acceptance.json").write_text(
        json.dumps(
            {
                "translation_reconciled_once": True,
                "root_reconciled_once": True,
                "strategy_reconciled_once": True,
                "global_and_owner_slots_released": True,
                "original_report_bytes_preserved": True,
                "invalid_evidence_cases": len(bad_evidence),
                "frozen_luna_pricing_vectors": 3,
                "busy_disabled_and_shared_recovery_reasons": True,
                "rollback_and_stale_review_rejected": True,
                "cross_operation_response_reuse_rejected": True,
                "unauthorized_read_write_rejected": True,
                "catalog_extra_grant_rejected": True,
                "production_sql": 0,
                "real_provider_calls": 0,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        "SC14 restricted reconciliation, counters, rollback "
        "and unchanged original PASS",
        flush=True,
    )
