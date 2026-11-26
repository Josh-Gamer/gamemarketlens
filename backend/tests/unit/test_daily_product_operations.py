"""Operation binding is committed before queue and fees; no live IO."""

from typing import TYPE_CHECKING
from unittest.mock import Mock, call
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_execution import ExecutionKind
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.product_request_registration import (
    bind_product_operation,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission

if TYPE_CHECKING:
    from test_daily_product_execution import context, transaction
else:
    from tests.unit.test_daily_product_execution import context, transaction


@pytest.mark.parametrize("kind", ["research", "translation", "strategy"])
@pytest.mark.parametrize("fault", ["none", "binding", "commit"])
def test_binding_requires_confirmed_commit(kind: ExecutionKind, fault: str) -> None:
    unit = transaction()
    factory = Mock(return_value=unit)
    product = context()
    operation = UUID(int=979)
    if fault == "binding":
        unit.daily_products.operation.side_effect = ValueError(
            "Synthetic binding fault"
        )
    elif fault == "commit":
        unit.commit.side_effect = TimeoutError("Synthetic commit acknowledgement lost")
    with product_execution_scope(product):
        if fault == "none":
            assert (
                bind_product_operation(factory, product.owner_user_id, kind, operation)
                == product
            )
        else:
            with pytest.raises(
                ResearchCostUncertain if fault == "commit" else ValueError
            ):
                bind_product_operation(factory, product.owner_user_id, kind, operation)
    unit.daily_products.operation.assert_called_once_with(
        product, kind, operation, bind=True
    )
    unit.model_queue.command.assert_not_called()
    unit.research_cost.command.assert_not_called()
    if fault == "binding":
        unit.commit.assert_not_called()
    else:
        assert unit.mock_calls.index(
            call.daily_products.operation(product, kind, operation, bind=True)
        ) < unit.mock_calls.index(call.commit())


@pytest.mark.parametrize("fault", ["binding", "commit"])
def test_research_cannot_reach_queue_or_fees_after_failed_binding(fault: str) -> None:
    unit = transaction()
    factory, queue = Mock(return_value=unit), Mock()
    if fault == "binding":
        unit.daily_products.operation.side_effect = ValueError(
            "Synthetic binding fault"
        )
    else:
        unit.commit.side_effect = TimeoutError("Synthetic commit acknowledgement lost")
    admission = ResearchCostAdmission(factory, queue=queue, execution_factory=Mock())
    with (
        product_execution_scope(context()),
        pytest.raises(ResearchCostUncertain if fault == "commit" else ValueError),
    ):
        admission.reserve(context().owner_user_id, "synthetic-model")
    queue.acquire.assert_not_called()
    unit.research_cost.policy.assert_not_called()
    unit.research_cost.command.assert_not_called()
    factory.assert_called_once_with(context().owner_user_id)


@pytest.mark.parametrize("action", ["enter", "claim"])
@pytest.mark.parametrize("result", ["ready", "waiting"])
def test_news_queue_requires_execution_budget_before_commit(
    action: str, result: str
) -> None:
    unit = transaction()
    unit.model_queue.command.return_value = result
    budget = unit.daily_products.validate_news_execution_budget
    budget.side_effect = ResearchCostUnavailable()
    queue = PostgresqlModelQueue(Mock(return_value=unit))
    with product_execution_scope(context()), pytest.raises(ResearchCostUnavailable):
        queue._command(context().owner_user_id, "news", UUID(int=979), action)
    unit.model_queue.command.assert_called_once_with("news", UUID(int=979), action)
    budget.assert_called_once_with(context())
    unit.daily_products.operation.assert_not_called()
    unit.commit.assert_not_called()


@pytest.mark.parametrize("action", ["enter", "claim"])
@pytest.mark.parametrize("kind", ["research", "translation", "strategy"])
def test_closed_product_rolls_back_queue_admission(
    kind: ExecutionKind, action: str
) -> None:
    unit = transaction()
    unit.model_queue.command.return_value = "ready"
    unit.daily_products.operation.side_effect = ResearchCostUnavailable()
    queue = PostgresqlModelQueue(Mock(return_value=unit))
    with product_execution_scope(context()), pytest.raises(ResearchCostUnavailable):
        queue._command(context().owner_user_id, kind, UUID(int=979), action)
    unit.commit.assert_not_called()
    unit.__exit__.assert_called_once()
    assert unit.__exit__.call_args.args[0] is ResearchCostUnavailable


def test_expired_session_keeps_authentication_failure_with_product_context() -> None:
    unit = transaction()
    unit.model_queue.command.side_effect = ["authentication_required", "cancelled"]
    queue = PostgresqlModelQueue(Mock(return_value=unit))
    with (
        product_execution_scope(context()),
        pytest.raises(SessionAuthorizationRequired),
    ):
        queue.acquire(context().owner_user_id, "research", UUID(int=979))
    unit.daily_products.operation.assert_not_called()
    assert unit.model_queue.command.call_count == 2


def test_legacy_queue_and_binding_do_not_require_daily_schema() -> None:
    """Unadopted SC20 behavior retains its existing queue contract."""
    factory = Mock()
    assert (
        bind_product_operation(
            factory, context().owner_user_id, "research", UUID(int=979)
        )
        is None
    )
    factory.assert_not_called()
    unit = transaction()
    unit.model_queue.command.return_value = "ready"
    queue = PostgresqlModelQueue(Mock(return_value=unit))
    assert (
        queue._command(context().owner_user_id, "research", UUID(int=979), "enter")
        == "ready"
    )
    unit.daily_products.operation.assert_not_called()
    unit.commit.assert_called_once_with()
