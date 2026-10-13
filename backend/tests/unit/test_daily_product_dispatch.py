"""Atomic fee/registration boundary across every enabled product model stage."""

from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, call
from uuid import UUID

import pytest

from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelRequestBinding,
)
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.services.owned_report_translation import (
    _Execution as TranslationExecution,
)
from game_market_intel.services.owned_strategy import (
    StrategyModelExecution as StrategyExecution,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    ResearchCostOperation,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_daily_product_execution import binding_double, context, proof, transaction
    from test_research_cost_provider import OWNER, invoke
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_daily_product_execution import (
        binding_double,
        context,
        proof,
        transaction,
    )
    from tests.unit.test_research_cost_provider import OWNER, invoke


@pytest.mark.parametrize(
    ("kind", "stage"),
    [
        ("research", "extraction"),
        ("research", "synthesis"),
        ("translation", "translation"),
        ("strategy", "extraction"),
        ("strategy", "synthesis"),
    ],
)
@pytest.mark.parametrize("fault", ["none", "lock", "record", "journal", "commit"])
def test_fee_request_and_product_share_one_commit(
    kind: ExecutionKind, stage: CostStage, fault: str
) -> None:
    unit = transaction()
    factory = Mock(return_value=unit)
    policy = SyntheticModel().costs.policy
    unit.research_cost.command.return_value = {"outcome": "authorized"}
    receipt = SimpleNamespace(
        progress="dispatched", synthesis_state="dispatched", review_state="dispatched"
    )
    unit.report_translation.command.return_value = SimpleNamespace(receipt=receipt)
    unit.strategy.command.return_value = receipt
    changed = Mock()
    with product_execution_scope(context()):
        recorder = BoundModelExecution(
            factory, kind, UUID(int=718), OWNER, proof(), on_change=changed
        )
        operation = ResearchCostOperation(
            UUID(int=718), OWNER, policy, authorization=proof(), execution=recorder
        )
    binding = ModelRequestBinding(
        operation_id=operation.operation_id,
        stage=stage,
        model=policy.model,
        request_sha256="c" * 64,
    )
    if kind == "research":
        execution: Any = ResearchCostAdmission(factory)
    elif kind == "translation":
        execution = TranslationExecution(factory, binding_double(), operation)
    else:
        execution = StrategyExecution(
            factory, "report-000000000001", "a" * 64, Mock(), operation
        )
    if fault == "lock":
        unit.daily_products.lock_execution.side_effect = ValueError(
            "Synthetic lock fault"
        )
    elif fault == "record":
        unit.model_executions.record.side_effect = ValueError("Synthetic record fault")
    elif fault == "journal":
        unit.daily_products.claim_bound.side_effect = ValueError(
            "Synthetic event fault"
        )
    elif fault == "commit":
        unit.commit.side_effect = TimeoutError("Synthetic lost commit acknowledgement")
    if fault == "none":
        execution.dispatch_product(operation, binding)
        changed.assert_called_once_with()
        assert recorder._uncalled == binding
    else:
        expected = (
            ResearchCostUncertain
            if fault == "commit"
            else ResearchCostUnavailable
            if kind == "research"
            else ValueError
        )
        with pytest.raises(expected):
            execution.dispatch_product(operation, binding)
        changed.assert_not_called()
        before = factory.call_count
        with pytest.raises(ResearchCostUncertain):
            recorder.abandon_before_invocation(binding)
        assert factory.call_count == before  # Lost commit never grants no-call release.
    factory.assert_called_once_with(OWNER)
    unit.daily_products.lock_execution.assert_called_once_with(required=True)
    if fault == "lock":
        unit.model_executions.record.assert_not_called()
        unit.daily_products.claim_bound.assert_not_called()
        unit.research_cost.command.assert_not_called()
        unit.report_translation.command.assert_not_called()
        unit.strategy.command.assert_not_called()
        unit.commit.assert_not_called()
        return
    unit.model_executions.record.assert_called_once_with(kind, binding, None)
    if fault == "record":
        unit.daily_products.claim_bound.assert_not_called()
    else:
        unit.daily_products.claim_bound.assert_called_once_with(
            context(), kind, binding, policy
        )
    if fault in {"record", "journal"}:
        unit.commit.assert_not_called()
    else:
        unit.commit.assert_called_once_with()
        calls = unit.mock_calls
        assert (
            calls.index(call.daily_products.lock_execution(required=True))
            < calls.index(call.model_executions.record(kind, binding, None))
            < (
                calls.index(
                    call.daily_products.claim_bound(context(), kind, binding, policy)
                )
            )
            < calls.index(call.commit())
        )
    assert not any(item[0] == "model_executions.finish" for item in unit.mock_calls)


def test_product_transport_cannot_fall_back_to_separate_legacy_dispatch() -> None:
    model = SyntheticModel()
    original = model.costs.reserve(OWNER, "synthetic-model")
    recorder = Mock()
    with product_execution_scope(context()):
        operation = replace(original, execution=recorder)
    with pytest.raises(ResearchCostUnavailable):
        invoke(CostBoundOpenAIClient(model, model.costs, operation))
    assert model.requests == [] and model.costs.spent == 0
    recorder.register.assert_not_called()


@pytest.mark.parametrize("unknown", [False, True])
def test_strategy_guard_uses_committed_no_invocation_proof(unknown: bool) -> None:
    unit = transaction()
    factory = Mock(return_value=unit)
    policy = SyntheticModel().costs.policy
    unit.strategy.command.return_value = SimpleNamespace(
        synthesis_state="dispatched", review_state="reserved"
    )
    with product_execution_scope(context()):
        recorder = BoundModelExecution(
            factory, "strategy", UUID(int=718), OWNER, proof()
        )
        operation = ResearchCostOperation(
            UUID(int=718), OWNER, policy, authorization=proof(), execution=recorder
        )
    binding = ModelRequestBinding(
        operation_id=operation.operation_id,
        stage="extraction",
        model=policy.model,
        request_sha256="c" * 64,
    )
    check = Mock(side_effect=ResearchCostUnavailable())
    execution = StrategyExecution(
        factory,
        "report-000000000001",
        "a" * 64,
        Mock(),
        operation,
        before_transport=check,
    )
    if unknown:
        unit.commit.side_effect = [None, TimeoutError("Synthetic lost abandonment")]
    with pytest.raises(ResearchCostUncertain if unknown else ResearchCostUnavailable):
        execution.dispatch_product(operation, binding)
    check.assert_called_once()
    unit.model_executions.abandon_before_invocation.assert_called_once_with(
        "strategy", binding
    )
    unit.daily_products.abandon_before_invocation.assert_called_once()
    unit.daily_products.confirm_invocation.assert_not_called()
    assert unit.commit.call_count == 2
    assert recorder._uncalled is None
    assert (recorder._abandoned == binding) is (not unknown)
