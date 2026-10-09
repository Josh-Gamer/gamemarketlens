"""Late invocation is evidence arrival, never redispatch or publication."""

from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    ProductExecutionBinding,
    ProductStage,
)
from game_market_intel.research_reports.model_execution import ModelRequestBinding

if TYPE_CHECKING:
    from test_daily_product_usage import NOW, attempt, result_for, usage
else:
    from tests.unit.test_daily_product_usage import NOW, attempt, result_for, usage


def prepared(stage: ProductStage) -> tuple[ProductAttempt, ProductExecutionBinding]:
    value = attempt(expanded=True)
    kinds = {
        "extraction": ("research", "extraction", 81),
        "synthesis": ("research", "synthesis", 81),
        "strategic_synthesis": ("strategy", "extraction", 82),
        "strategic_review": ("strategy", "synthesis", 82),
        "language": ("translation", "translation", 83),
    }
    for index, item in enumerate(value.stages):
        kind, cost_stage, operation = kinds[item.stage]
        binding = ProductExecutionBinding.model_validate(
            {
                "kind": kind,
                "request": ModelRequestBinding.model_validate(
                    {
                        "operation_id": UUID(int=operation),
                        "stage": cost_stage,
                        "model": "synthetic-model",
                        "request_sha256": str(index) * 64,
                    }
                ),
            }
        )
        value = value.claim_bound(binding, NOW + timedelta(seconds=index))
        if item.stage == stage:
            return value, binding
        value = value.confirm_invocation(binding, NOW + timedelta(seconds=index))
        value = value.settle(item.stage, 2, NOW + timedelta(seconds=index))
    raise AssertionError("Missing stage")


@pytest.mark.parametrize(
    "stage",
    [
        "extraction",
        "synthesis",
        "strategic_synthesis",
        "strategic_review",
        "language",
    ],
)
def test_late_evidence_and_fee_stay_on_original_day_without_publication(
    stage: ProductStage,
) -> None:
    claimed, binding = prepared(stage)
    closed = claimed.fail_after_fencing(NOW + timedelta(seconds=6))
    later = NOW + timedelta(days=2)
    observed = closed.confirm_invocation(binding, later)
    selected = next(s for s in observed.stages if s.stage == stage)
    assert selected.dispatched_at is None
    assert selected.claimed_at is not None
    assert selected.late_invocation_observed_at == later
    assert observed.closed_at == closed.closed_at
    assert observed.confirm_invocation(binding, later + timedelta(hours=1)) == observed
    settled = observed.reconcile(stage, 3, later + timedelta(seconds=1))
    assert settled.reconcile(stage, 3, later + timedelta(days=1)) == settled
    assert settled.result is None and settled.closed_at == closed.closed_at
    assert usage(settled).paid_attempts == 1
    assert usage(settled).successful_reports == usage(settled).reserved_reports == 0
    assert usage(settled).reserved_attempts == 0
    assert usage(settled, now=later).paid_attempts == 0
    assert usage(settled, now=later).spent_units == 0
    assert usage(settled, now=later).held_units == 0
    assert settled.spent_units == claimed.spent_units + 3
    assert settled.held_units == 0
    with pytest.raises(ValueError):
        settled.complete(result_for(settled), later)
    with pytest.raises(ValueError):
        settled.claim_bound(binding, later)
    with pytest.raises(ValueError):
        settled.reconcile(stage, 0, later)


def test_late_evidence_cannot_rewrite_dispatch_or_reopen_closed_claim() -> None:
    claimed, binding = prepared("extraction")
    closed = claimed.fail_after_fencing(NOW + timedelta(seconds=1))
    with pytest.raises(ValueError):
        closed.confirm_invocation(binding, NOW)
    other = binding.model_copy(
        update={
            "request": binding.request.model_copy(update={"request_sha256": "f" * 64}),
        }
    )
    with pytest.raises(ValueError):
        closed.confirm_invocation(other, NOW + timedelta(days=1))
    observed = closed.confirm_invocation(binding, NOW + timedelta(days=1))
    with pytest.raises(ValueError):
        observed.stages[0].changed(dispatched_at=NOW)
    with pytest.raises(ValueError):
        observed._changed(closed_at=None)
    with pytest.raises(ValueError):
        claimed._stage_changed(0, observed.stages[0])


def test_late_observation_preserves_already_known_invocation_time() -> None:
    claimed, binding = prepared("extraction")
    invoked = claimed.confirm_invocation(binding, NOW)
    closed = invoked.fail_after_fencing(NOW + timedelta(seconds=1))
    assert closed.confirm_invocation(binding, NOW + timedelta(days=1)) == closed
    assert closed.stages[0].dispatched_at == NOW
    assert closed.stages[0].late_invocation_observed_at is None
