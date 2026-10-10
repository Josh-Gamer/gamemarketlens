"""Dispatch accounting at the actual client boundary, using only synthetic IO."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import (
    ProductExecutionBinding,
    ProductStage,
    StageCharge,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_daily_product_execution import (
        context,
        proof,
        research_admission,
        transaction,
    )
    from test_daily_product_usage import NOW, attempt, usage
    from test_research_cost_provider import OWNER, invoke
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_daily_product_execution import (
        context,
        proof,
        research_admission,
        transaction,
    )
    from tests.unit.test_daily_product_usage import NOW, attempt, usage
    from tests.unit.test_research_cost_provider import OWNER, invoke


def binding() -> ProductExecutionBinding:
    return ProductExecutionBinding(
        kind="research",
        request=ModelRequestBinding(
            operation_id=UUID(int=81),
            stage="extraction",
            model="synthetic-model",
            request_sha256="a" * 64,
        ),
    )


def test_lost_claim_preserves_risk_without_paid_attempt_or_next_day_use() -> None:
    planned = attempt()
    claimed = planned.claim_bound(binding(), NOW)
    before = usage(claimed)
    assert (before.paid_attempts, before.reserved_attempts, before.held_units) == (
        0,
        1,
        30,
    )
    closed = claimed.fail_after_fencing(NOW + timedelta(seconds=1))
    after = usage(closed)
    assert [s.state for s in closed.stages] == ["unconfirmed", "cancelled", "cancelled"]
    assert (
        after.paid_attempts,
        after.reserved_attempts,
        after.reserved_reports,
        after.spent_units,
        after.held_units,
    ) == (0, 0, 0, 0, 10)
    tomorrow = usage(closed, now=NOW + timedelta(days=1))
    assert tomorrow.paid_attempts == tomorrow.held_units == 0
    assert closed.held_units == 10
    observed = closed.confirm_invocation(binding(), NOW + timedelta(seconds=2))
    assert observed.closed_at == closed.closed_at
    assert observed.stages[0].dispatched_at is None
    assert observed.stages[0].late_invocation_observed_at == NOW + timedelta(seconds=2)
    assert usage(observed).paid_attempts == 1
    assert usage(observed).held_units == 10


def test_verified_cost_independently_establishes_invocation_and_never_replays() -> None:
    claimed = attempt().claim_bound(binding(), NOW)
    settled = claimed.settle_bound("research", UUID(int=81), "extraction", 3, NOW)
    assert usage(settled).paid_attempts == 1
    assert settled.stages[0].spent_units == 3
    assert settled.confirm_invocation(binding(), NOW) == settled
    assert (
        settled.settle_bound("research", UUID(int=81), "extraction", 3, NOW) == settled
    )
    with pytest.raises(ValueError):
        settled.claim_bound(binding(), NOW)
    with pytest.raises(ValueError):
        settled.settle_bound("research", UUID(int=81), "extraction", 0, NOW)


def test_claim_cannot_skip_a_required_predecessor() -> None:
    later = ProductExecutionBinding(
        kind="research",
        request=binding().request.model_copy(update={"stage": "synthesis"}),
    )
    with pytest.raises(ValueError, match="order"):
        attempt().claim_bound(later, NOW)


@pytest.mark.parametrize("remaining", [-1.0, 29.999])
def test_deadline_after_registration_never_records_transport_invocation(
    monkeypatch: pytest.MonkeyPatch,
    remaining: float,
) -> None:
    monkeypatch.setattr("time.monotonic", lambda: 1000.0)
    model = SyntheticModel()
    original = model.costs.reserve(OWNER, "synthetic-model")
    unit = transaction()
    with product_execution_scope(context()):
        recorder = BoundModelExecution(
            Mock(return_value=unit), "research", original.operation_id, OWNER, proof()
        )
        operation = replace(original, execution=recorder)
    client = CostBoundOpenAIClient(model, research_admission(unit), operation)

    def expire() -> None:
        client._deadline = 1000.0 + remaining

    unit.commit.side_effect = expire
    with pytest.raises(ResearchCostUnavailable):
        invoke(client)
    unit.daily_products.claim_bound.assert_called_once()
    unit.daily_products.confirm_invocation.assert_not_called()
    unit.model_executions.abandon_before_invocation.assert_called_once()
    unit.daily_products.abandon_before_invocation.assert_called_once_with(
        context(), unit.model_executions.abandon_before_invocation.return_value
    )
    assert model.requests == []


@pytest.mark.parametrize("raised", [False, True])
def test_invocation_receipt_is_after_create_even_when_transport_raises(
    monkeypatch: pytest.MonkeyPatch, raised: bool
) -> None:
    model = SyntheticModel()
    recorder = Mock()
    original = model.costs.reserve(OWNER, "synthetic-model")
    operation = replace(original, execution=recorder)
    _, states = model.costs.operations[operation.operation_id]
    model.costs.operations[operation.operation_id] = operation, states
    create = model.create

    def produce(**request: Any) -> dict[str, Any]:
        recorder.register.assert_called_once()
        recorder.invoked.assert_not_called()
        if raised:
            model.requests.append(request)
            raise TimeoutError("Synthetic transport timeout")
        return create(**request)

    monkeypatch.setattr(model, "create", produce)
    client = CostBoundOpenAIClient(model, model.costs, operation)
    if raised:
        from game_market_intel.research_reports.cost_policy import ResearchCostUncertain

        with pytest.raises(ResearchCostUncertain):
            invoke(client)
    else:
        invoke(client)
    assert len(model.requests) == 1
    recorder.invoked.assert_called_once_with(recorder.register.call_args.args[0])


def test_operation_copy_keeps_product_after_request_scope_exits() -> None:
    model = SyntheticModel()
    with product_execution_scope(context()):
        operation = ResearchCostOperation(
            UUID(int=82), OWNER, model.costs.policy, execution=Mock()
        )
    assert replace(operation).product == context()
    with pytest.raises(ResearchCostUnavailable):
        replace(operation, owner=UUID(int=83))
    with pytest.raises(ResearchCostUnavailable):
        replace(operation, execution=None, product=context())


@pytest.mark.parametrize(
    "stage",
    ["extraction", "synthesis", "strategic_synthesis", "strategic_review", "language"],
)
def test_frozen_cost_policy_rejects_understated_stage_reservation(
    stage: ProductStage,
) -> None:
    policy = SyntheticModel().costs.policy.model_copy(
        update={"translation_output": 128}
    )
    selected = (
        "translation"
        if stage == "language"
        else "extraction"
        if stage in {"extraction", "strategic_synthesis"}
        else "synthesis"
    )
    units = policy.reserve(selected)
    charge = StageCharge(
        stage=stage, cost_policy=policy, reserved_units=units, state="planned"
    )
    assert charge.held_units == units
    with pytest.raises(ValueError, match="frozen policy"):
        charge.changed(reserved_units=units - 1)
