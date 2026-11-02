"""Commercial phase values only: no provider, SQL custody or worker admission."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import (
    CommercialTargetPhaseReference,
    CompletedProductPhase,
    ProductJobCheckpoint,
    ProductPhaseClock,
    ProductPhaseReference,
)
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.execution_wait_budget import (
    require_product_execution_budget,
)
from game_market_intel.research_reports.model_execution import ExecutionKind
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)

if TYPE_CHECKING:
    from test_automatic_news_planning import attempt, news_policy
    from test_automatic_research_planning import compile
    from test_phase_execution_budget import authorization
    from test_product_job_checkpoint import context, frozen, receipt, root_saved
else:
    from tests.unit.test_automatic_news_planning import attempt, news_policy
    from tests.unit.test_automatic_research_planning import compile
    from tests.unit.test_phase_execution_budget import authorization
    from tests.unit.test_product_job_checkpoint import (
        context,
        frozen,
        receipt,
        root_saved,
    )


def commercial_policy(
    comparisons: int = 3, *, without_collection: bool = False
) -> UniformResearchPolicy:
    base = news_policy(version="uniform-research-policy-v7")
    assert base.profile_permission is not None and base.news is not None
    values = {
        **base.model_dump(),
        "version": "uniform-research-policy-v8",
        "maximum_comparisons": max(3, comparisons),
        "gamalytic": {
            "permission": base.profile_permission.model_dump(),
            "supplier_allowance_sha256": "d" * 64,
            "source_charge": "explicitly-included-no-incremental-charge",
            "maximum_comparison_details": comparisons,
        },
    }
    if without_collection:
        assert comparisons == 0
        values.update(
            profile_permission=None,
            history_permission=None,
            maximum_comparisons=0,
            source_charge=None,
            news={**base.news.model_dump(), "maximum_subjects": 1},
        )
    return UniformResearchPolicy.model_validate(values)


def planned(
    comparisons: int = 3, *, translate: bool = True, without_collection: bool = False
) -> AutomaticResearchPlan:
    return compile(
        commercial_policy(comparisons, without_collection=without_collection),
        translate=translate,
    )


def checkpoint(
    plan: AutomaticResearchPlan,
    *,
    prefix: int = 0,
    entered: bool = True,
) -> ProductJobCheckpoint:
    """Synthetic lookup receipts; neither hashes nor this helper prove custody."""
    quote = ProductJobQuote.automatic(plan)
    inventory = ProductJobPhaseInventory.automatic(plan)
    clocks = tuple(
        ProductPhaseClock(
            phase=row.phase,
            started_at=plan.created_at + timedelta(seconds=index * 10),
            deadline_at=plan.created_at + timedelta(seconds=index * 10 + row.seconds),
        )
        for index, row in enumerate(inventory.phases)
    )
    kinds = {
        "research": "original",
        "competition_collection": "collection",
        "commercial_comparisons": "commercial_comparisons",
        "news": "news",
        "strategy": "strategy",
        "translation": "translation",
    }
    completed = []
    for index, clock in enumerate(clocks[:prefix]):
        reference = (
            CommercialTargetPhaseReference(
                kind="commercial_target",
                content_sha256="a" * 64,
                operation_id=UUID(int=800),
            )
            if clock.phase == "commercial_target"
            else ProductPhaseReference.model_validate(
                {
                    "kind": kinds[clock.phase],
                    "report_id": "report-000000000001",
                    "content_sha256": (
                        "b" * 64 if clock.phase == "research" else "c" * 64
                    ),
                    "operation_id": UUID(int=800 + index),
                }
            )
        )
        completed.append(
            CompletedProductPhase(
                **clock.model_dump(),
                completed_at=clock.started_at + timedelta(seconds=2),
                reference=reference,
            )
        )
    return ProductJobCheckpoint(
        version=(
            "product-job-checkpoint-v3"
            if plan.version == "automatic-research-plan-v7"
            else "product-job-checkpoint-v2"
        ),
        owner_user_id=plan.owner_user_id,
        request_id=plan.attempt_id,
        request_sha256=plan.request_sha256,
        quote_sha256=quote.sha256,
        plan_sha256=plan.sha256,
        execution_started_at=plan.created_at,
        execution_deadline=plan.deadline_at,
        inventory=inventory,
        completed=tuple(completed),
        current=clocks[prefix] if entered and prefix < len(clocks) else None,
    )


@pytest.mark.parametrize("comparisons", [0, 1, 5])
@pytest.mark.parametrize("translate", [False, True])
def test_commercial_phases_add_source_time_without_model_fees_or_lost_headroom(
    comparisons: int, translate: bool
) -> None:
    plan = planned(comparisons, translate=translate)
    policy_data = plan.policy.model_dump()
    policy_data.pop("gamalytic")
    previous = compile(
        UniformResearchPolicy.model_validate(
            {**policy_data, "version": "uniform-research-policy-v7"}
        ),
        translate=translate,
    )
    quote = ProductJobQuote.automatic(plan)
    before = ProductJobQuote.automatic(previous)
    inventory = quote.phase_inventory
    assert inventory is not None and before.phase_inventory is not None
    assert quote.version == "product-job-quote-v3"
    assert inventory.version == "product-phase-inventory-v2"
    expected = [
        ("commercial_target", 150),
        ("research", 630),
        ("competition_collection", plan.budget.collection_seconds),
    ]
    if comparisons:
        expected.append(("commercial_comparisons", comparisons * 120 + 30))
    expected.extend((("news", plan.budget.news_seconds), ("strategy", 630)))
    if translate:
        expected.append(("translation", 630))
    assert [(row.phase, row.seconds) for row in inventory.phases] == expected
    extra = 150 + (comparisons * 120 + 30 if comparisons else 0)
    assert quote.execution_seconds == before.execution_seconds + extra
    assert inventory.protected_headroom_seconds == (
        before.phase_inventory.protected_headroom_seconds
    )
    assert quote.stages == before.stages
    assert quote.risk_units == before.risk_units
    assert ProductJobQuote.model_validate_json(quote.model_dump_json()) == quote
    assert attempt(plan).result is None and not attempt(plan).successful_report


def test_target_detail_does_not_require_unrelated_b_collection() -> None:
    plan = planned(0, translate=False, without_collection=True)
    value = ProductJobPhaseInventory.automatic(plan)
    assert tuple(row.phase for row in value.phases) == (
        "commercial_target",
        "research",
        "news",
        "strategy",
    )
    assert plan.budget.gamalytic_details == 1
    assert plan.budget.gamalytic_comparison_seconds == 0


@pytest.mark.parametrize("which", ["quote", "inventory", "checkpoint"])
def test_new_and_old_phase_versions_cannot_be_mixed(which: str) -> None:
    plan = planned()
    if which == "quote":
        data = ProductJobQuote.automatic(plan).model_dump()
        data["version"] = "product-job-quote-v2"
        with pytest.raises(ValidationError):
            ProductJobQuote.model_validate(data)
    elif which == "inventory":
        data = ProductJobPhaseInventory.automatic(plan).model_dump()
        data["version"] = "product-phase-inventory-v1"
        with pytest.raises(ValidationError):
            ProductJobPhaseInventory.model_validate(data)
    else:
        data = checkpoint(plan).model_dump()
        data["version"] = "product-job-checkpoint-v1"
        with pytest.raises(ValidationError):
            ProductJobCheckpoint.model_validate(data)


@pytest.mark.parametrize("mode", ["skip_target", "duplicate", "early_comparison"])
def test_commercial_phase_order_is_not_caller_selected(mode: str) -> None:
    data = ProductJobPhaseInventory.automatic(planned()).model_dump()
    phases = list(data["phases"])
    if mode == "skip_target":
        phases.pop(0)
    elif mode == "duplicate":
        phases[3] = phases[0]
    else:
        phases[1], phases[3] = phases[3], phases[1]
    with pytest.raises(ValidationError):
        ProductJobPhaseInventory.model_validate({**data, "phases": tuple(phases)})


@pytest.mark.parametrize("kind", ["commercial_target", "commercial_comparisons"])
@pytest.mark.parametrize("operation", ["missing", None, UUID(int=0)])
def test_commercial_completion_needs_an_independent_nonzero_manifest_operation(
    kind: str, operation: object
) -> None:
    data: dict[str, Any] = {"kind": kind, "content_sha256": "b" * 64}
    if kind == "commercial_comparisons":
        data["report_id"] = "report-000000000001"
    if operation != "missing":
        data["operation_id"] = operation
    model = (
        CommercialTargetPhaseReference
        if kind == "commercial_target"
        else ProductPhaseReference
    )
    with pytest.raises(ValidationError):
        model.model_validate(data)


def test_only_comparison_references_require_a_saved_report() -> None:
    data = {
        "kind": "commercial_target",
        "content_sha256": "b" * 64,
        "operation_id": UUID(int=1),
    }
    target = CommercialTargetPhaseReference.model_validate(data)
    assert "report_id" not in target.model_dump()
    with pytest.raises(ValidationError):
        CommercialTargetPhaseReference.model_validate(
            {**data, "report_id": "report-000000000001"}
        )
    with pytest.raises(ValidationError):
        ProductPhaseReference.model_validate({**data, "kind": "commercial_comparisons"})
    legacy = ProductPhaseReference(
        kind="original", report_id="report-000000000001", content_sha256="b" * 64
    )
    assert legacy.operation_id is None
    assert legacy.model_dump(mode="json") == {
        "kind": "original",
        "report_id": "report-000000000001",
        "content_sha256": "b" * 64,
        "operation_id": None,
    }


def test_target_manifest_can_precede_original_without_completing_the_product() -> None:
    plan = planned()
    value = attempt(plan)
    saved = checkpoint(plan, prefix=1, entered=False)
    before = value.model_dump_json()
    saved.require_bound(context(plan), ProductJobQuote.automatic(plan), plan, value)
    assert saved.next_phase == "research" and value.original is None
    assert all(stage.state == "planned" for stage in value.stages)
    assert not value.successful_report and value.result is None
    assert value.model_dump_json() == before
    assert ProductJobCheckpoint.model_validate_json(saved.model_dump_json()) == saved


def test_find_original_by_phase_without_new_commercial_fee_stages() -> None:
    plan = planned()
    value = root_saved(attempt(plan))
    saved = checkpoint(plan, prefix=4, entered=False)
    before = value.model_dump_json()
    saved.require_bound(context(plan), ProductJobQuote.automatic(plan), plan, value)
    assert value.original is not None
    assert saved.completed[0].reference.content_sha256 != value.original.content_sha256
    assert saved.completed[1].phase == "research"
    assert saved.next_phase == "news"
    assert all(stage.state == "planned" for stage in value.stages[2:])
    assert value.model_dump_json() == before and not value.successful_report


@pytest.mark.parametrize(
    "mode", ["missing_original", "unsettled_root", "other_report", "hash"]
)
def test_completed_comparison_must_bind_the_actual_saved_original_and_journal(
    mode: str,
) -> None:
    plan = planned()
    value = root_saved(attempt(plan))
    data = checkpoint(plan, prefix=4, entered=False).model_dump()
    if mode == "missing_original":
        value = attempt(plan)
    elif mode == "unsettled_root":
        with pytest.raises(ValidationError, match="completed root stages"):
            ProductAttempt.model_validate(
                {**attempt(plan).model_dump(), "original": value.original}
            )
        return
    elif mode == "other_report":
        data["completed"][3]["reference"]["report_id"] = "report-000000000002"
    else:
        data["completed"][1]["reference"]["content_sha256"] = "d" * 64
    saved = ProductJobCheckpoint.model_validate(data)
    with pytest.raises(ValueError, match="saved original|contradicts its journal"):
        saved.require_bound(context(plan), ProductJobQuote.automatic(plan), plan, value)


@pytest.mark.parametrize("field", ["request_sha256", "plan_sha256", "quote_sha256"])
def test_commercial_checkpoint_cannot_retarget_frozen_execution(field: str) -> None:
    plan = planned()
    data = checkpoint(plan, prefix=1).model_dump()
    changed = ProductJobCheckpoint.model_validate({**data, field: "e" * 64})
    with pytest.raises(ValueError, match="frozen product binding"):
        changed.require_bound(
            context(plan), ProductJobQuote.automatic(plan), plan, attempt(plan)
        )


@pytest.mark.parametrize("prefix", [0, 3])
def test_commercial_phase_first_entry_cannot_reset_after_pause_or_reauthentication(
    prefix: int,
) -> None:
    plan = planned()
    entered = checkpoint(plan, prefix=prefix)
    completed = checkpoint(plan, prefix=prefix + 1, entered=False)
    completed.require_continuation(entered)
    reread = ProductJobCheckpoint.model_validate_json(completed.model_dump_json())
    reread.require_continuation(completed)
    data = completed.model_dump()
    data["completed"][prefix]["deadline_at"] += timedelta(seconds=1)
    data["completed"][prefix]["started_at"] += timedelta(seconds=1)
    if prefix == 0:
        with pytest.raises(ValidationError):
            ProductJobCheckpoint.model_validate(data)
    else:
        changed = ProductJobCheckpoint.model_validate(data)
        with pytest.raises(ValueError, match="resets an entered phase"):
            changed.require_continuation(entered)


@pytest.mark.parametrize(
    "kind,prefix", [("research", 1), ("news", 4), ("strategy", 5), ("translation", 6)]
)
def test_v5_budget_uses_the_entered_model_phase_and_preserves_future_commercial_time(
    kind: ExecutionKind, prefix: int
) -> None:
    plan = planned()
    value = attempt(plan)
    saved = checkpoint(plan, prefix=prefix)
    assert saved.current is not None
    proof = authorization(saved)
    before = (value.model_dump_json(), saved.model_dump_json())
    require_product_execution_budget(
        value, kind, saved.current.started_at, proof, checkpoint=saved
    )
    renewed = replace(proof, idle_deadline=value.expires_at)
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            value, kind, saved.current.deadline_at, renewed, checkpoint=saved
        )
    assert (value.model_dump_json(), saved.model_dump_json()) == before


def test_no_legacy_fallback_or_model_execution_during_commercial_work() -> None:
    plan = planned()
    value = attempt(plan)
    saved = checkpoint(plan)
    proof = replace(authorization(saved), idle_deadline=value.expires_at)
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(value, "research", plan.created_at, proof)
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            value, "research", plan.created_at, proof, checkpoint=saved
        )


def test_model_wait_cannot_borrow_comparison_time_or_protected_headroom() -> None:
    plan = planned()
    value = attempt(plan)
    data = checkpoint(plan, prefix=1).model_dump()
    data["inventory"]["phases"][1]["seconds"] += 1
    data["inventory"]["protected_headroom_seconds"] -= 1
    data["current"]["deadline_at"] += timedelta(seconds=1)
    changed = ProductJobCheckpoint.model_validate(data)
    assert changed.current is not None
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            value,
            "research",
            changed.current.started_at,
            authorization(changed),
            checkpoint=changed,
        )


def test_existing_quote_and_checkpoint_keep_their_serialized_bytes() -> None:
    plan, quote, value = frozen()
    saved = receipt(plan, quote, prefix=1, entered=False)
    raw_quote, raw_checkpoint = quote.model_dump_json(), saved.model_dump_json()
    ProductJobCheckpoint.model_validate_json(raw_checkpoint).require_bound(
        context(plan),
        ProductJobQuote.model_validate_json(raw_quote),
        plan,
        root_saved(value),
    )
    assert ProductJobQuote.model_validate_json(raw_quote).model_dump_json() == raw_quote
    assert (
        ProductJobCheckpoint.model_validate_json(raw_checkpoint).model_dump_json()
        == raw_checkpoint
    )
    assert "commercial" not in raw_checkpoint
