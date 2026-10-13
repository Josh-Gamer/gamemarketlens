"""Synthetic product/model binding tests; no provider, database or account IO."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, call
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.daily_product_usage import (
    ProductExecutionBinding,
    product_stage,
)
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
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    current_product_execution,
    product_execution_scope,
)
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
    from test_daily_product_usage import NOW, attempt
    from test_research_cost_provider import OWNER, invoke
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_daily_product_usage import NOW, attempt
    from tests.unit.test_research_cost_provider import OWNER, invoke


def context(owner: UUID = OWNER) -> ProductExecutionContext:
    return ProductExecutionContext(owner, UUID(int=551), "b" * 64)


def proof() -> BusinessSessionAuthorization:
    return BusinessSessionAuthorization(
        OWNER, UUID(int=552), bytes(32), NOW + timedelta(hours=1)
    )


def transaction() -> Any:
    unit = Mock()
    unit.__enter__ = Mock(return_value=unit)
    unit.__exit__ = Mock(return_value=False)
    return unit


@pytest.mark.parametrize(
    ("kind", "stage", "selected"),
    [
        ("research", "extraction", "extraction"),
        ("research", "synthesis", "synthesis"),
        ("translation", "translation", "language"),
        ("strategy", "extraction", "strategic_synthesis"),
        ("strategy", "synthesis", "strategic_review"),
    ],
)
def test_exact_kind_stage_mapping(
    kind: ExecutionKind, stage: CostStage, selected: str
) -> None:
    assert product_stage(kind, stage) == selected


@pytest.mark.parametrize(
    ("kind", "stage"),
    [
        ("research", "translation"),
        ("translation", "extraction"),
        ("translation", "synthesis"),
        ("strategy", "translation"),
    ],
)
def test_stage_from_another_operation_is_rejected(
    kind: ExecutionKind, stage: CostStage
) -> None:
    with pytest.raises(ValueError):
        product_stage(kind, stage)


def test_fresh_claim_cannot_replay_or_substitute_later_operation() -> None:
    value = attempt()
    binding = ModelRequestBinding(
        operation_id=UUID(int=81),
        stage="extraction",
        model="synthetic-model",
        request_sha256="a" * 64,
    )
    execution = ProductExecutionBinding(kind="research", request=binding)
    claimed = value.claim_bound(execution, NOW)
    assert not claimed.dispatched and claimed.held_units == value.held_units
    with pytest.raises(ValueError, match="fresh"):
        claimed.claim_bound(execution, NOW)
    with pytest.raises(ValueError, match="match"):
        claimed.settle_bound("research", UUID(int=82), "extraction", 1, NOW)
    dispatched = claimed.confirm_invocation(execution, NOW)
    assert dispatched.dispatched
    assert dispatched.confirm_invocation(execution, NOW) == dispatched
    settled = dispatched.settle_bound("research", UUID(int=81), "extraction", 1, NOW)
    assert settled.stages[0].execution == execution
    wrong = ProductExecutionBinding(
        kind="research",
        request=binding.model_copy(
            update={"operation_id": UUID(int=82), "stage": "synthesis"}
        ),
    )
    with pytest.raises(ValueError, match="substitute"):
        settled.claim_bound(wrong, NOW)


def test_context_cannot_cross_accounts_or_replace_an_active_product() -> None:
    assert current_product_execution(OWNER) is None
    with product_execution_scope(context()):
        assert current_product_execution(OWNER) == context()
        with pytest.raises(ResearchCostUnavailable):
            current_product_execution(UUID(int=999))
        with pytest.raises(ResearchCostUnavailable):
            with product_execution_scope(
                ProductExecutionContext(OWNER, UUID(int=553), "b" * 64)
            ):
                raise AssertionError("Conflicting product entered.")
        with product_execution_scope(context()):
            assert current_product_execution(OWNER) == context()
    assert current_product_execution(OWNER) is None


def research_admission(unit: Any) -> ResearchCostAdmission:
    """Mock fee storage only; use the real product dispatch transaction owner."""
    dispatched: set[CostStage] = set()

    def command(operation: UUID, action: str, **kwargs: Any) -> dict[str, str]:
        if action == "dispatch":
            stage = kwargs["stage"]
            if stage in dispatched:
                return {"outcome": "rejected"}
            dispatched.add(stage)
            return {"outcome": "authorized"}
        assert action == "settle"
        return {"outcome": "settled"}

    unit.research_cost.command.side_effect = command
    return ResearchCostAdmission(Mock(return_value=unit))


@pytest.mark.parametrize("fault", ["none", "record", "journal", "commit"])
def test_actual_transport_waits_for_joint_registration_commit(fault: str) -> None:
    model = SyntheticModel()
    original = model.costs.reserve(OWNER, "synthetic-model")
    unit = transaction()
    admission = research_admission(unit)
    factory = Mock(return_value=unit)
    if fault == "record":
        unit.model_executions.record.side_effect = ValueError("Synthetic record fault")
    elif fault == "journal":
        unit.daily_products.claim_bound.side_effect = ValueError("Synthetic fault")
    elif fault == "commit":
        unit.commit.side_effect = TimeoutError("Synthetic unknown commit")
    with product_execution_scope(context()):
        recorder = BoundModelExecution(
            factory, "research", original.operation_id, OWNER, proof()
        )
        operation = replace(original, execution=recorder)
    assert operation.product == context()
    client = CostBoundOpenAIClient(model, admission, operation)
    if fault == "none":
        assert invoke(client) is not None
    else:
        expected = (
            ResearchCostUncertain if fault == "commit" else ResearchCostUnavailable
        )
        with pytest.raises(expected):
            invoke(client)
    assert len(model.requests) == (1 if fault == "none" else 0)
    binding = unit.model_executions.record.call_args_list[0].args[1]
    assert binding.operation_id == original.operation_id
    if fault == "record":
        unit.daily_products.claim_bound.assert_not_called()
    else:
        unit.daily_products.claim_bound.assert_called_once_with(
            context(), "research", binding, operation.policy
        )
    if fault == "none":
        unit.daily_products.confirm_invocation.assert_called_with(
            context(), "research", binding
        )
    else:
        unit.daily_products.confirm_invocation.assert_not_called()
    if fault in {"record", "journal"}:
        unit.commit.assert_not_called()
    else:
        unit.commit.assert_called()
    if fault == "none":
        with pytest.raises(ResearchCostUnavailable):
            invoke(client)
        assert len(model.requests) == 1


@pytest.mark.parametrize("kind", ["research", "translation", "strategy"])
@pytest.mark.parametrize("fault", ["none", "journal", "commit"])
def test_cost_and_daily_settlement_share_the_outer_transaction(
    kind: ExecutionKind, fault: str
) -> None:
    model = SyntheticModel()
    unit = transaction()
    unit.research_cost.command.return_value = {"outcome": "settled"}
    receipt = SimpleNamespace(progress="settled", settled_usd_nano=3, synthesis_spent=3)
    unit.report_translation.command.return_value = SimpleNamespace(receipt=receipt)
    unit.strategy.command.return_value = receipt
    factory = Mock(return_value=unit)
    with product_execution_scope(context()):
        operation = ResearchCostOperation(
            UUID(int=556), OWNER, model.costs.policy, execution=Mock()
        )
    stage: CostStage = "translation" if kind == "translation" else "extraction"
    if kind == "research":
        execution: Any = ResearchCostAdmission(factory)
    elif kind == "translation":
        execution = TranslationExecution(factory, binding_double(), operation)
    else:
        execution = StrategyExecution(
            factory, "report-000000000001", "a" * 64, Mock(), operation
        )
    if fault == "journal":
        unit.daily_products.settle_bound.side_effect = ValueError("Synthetic fault")
    elif fault == "commit":
        unit.commit.side_effect = TimeoutError("Synthetic unknown commit")
    if fault == "none":
        execution.settle(operation, stage, 3)
    else:
        with pytest.raises((ValueError, ResearchCostUncertain)):
            execution.settle(operation, stage, 3)
    unit.daily_products.settle_bound.assert_called_once_with(
        context(), kind, operation.operation_id, stage, 3
    )
    if fault == "journal":
        unit.commit.assert_not_called()
        assert unit.__exit__.call_args.args[0] is ValueError
    else:
        unit.commit.assert_called_once()
        calls = unit.mock_calls
        assert calls.index(
            call.daily_products.settle_bound(
                context(), kind, operation.operation_id, stage, 3
            )
        ) < calls.index(call.commit())


def binding_double() -> Any:
    return SimpleNamespace(report_id="report-000000000001")
