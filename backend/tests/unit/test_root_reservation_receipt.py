"""Reject missing or cross-bound root clocks before committing a reservation."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, context
    from test_daily_product_execution import transaction
    from test_strategy_core import NOW
    from test_strategy_wait_planning import policy
else:
    from tests.unit.test_automatic_research_planning import compile, context
    from tests.unit.test_daily_product_execution import transaction
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_wait_planning import policy


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "missing",
        "owner",
        "request",
        "request_hash",
        "operation",
        "plan_hash",
        "profile",
        "duration",
        "extra",
        "legacy_extra",
    ],
)
def test_reservation_requires_exact_persisted_root_clock(fault: str) -> None:
    values = policy(0, selected=True, ongoing=False).model_dump()
    if fault != "legacy_extra":
        values["root_wait"] = "root-role-wait-v1"
    selected = UniformResearchPolicy.model_validate(values)
    plan = compile(selected, translate=True)
    product = context()
    binding, reservation = transaction(), transaction()
    reservation.research_cost.policy.return_value = plan.root_cost
    reservation.daily_products.operation.return_value = plan.budget
    received: dict[str, Any] = {}

    def receipt(operation: UUID, action: str, **kwargs: Any) -> dict[str, Any]:
        assert action == "reserve" and kwargs["policy"] == plan.root_cost
        window: dict[str, Any] = dict(
            profile="root-role-wait-v1",
            owner_user_id=str(product.owner_user_id),
            request_id=str(product.attempt_id),
            request_sha256=product.request_sha256,
            operation_id=str(operation),
            plan_sha256=plan.budget.plan_sha256,
            started_at=NOW.isoformat(),
            deadline_at=(NOW + timedelta(seconds=1110)).isoformat(),
        )
        altered = {
            "owner": ("owner_user_id", str(UUID(int=999))),
            "request": ("request_id", str(UUID(int=999))),
            "request_hash": ("request_sha256", "9" * 64),
            "operation": ("operation_id", str(UUID(int=999))),
            "plan_hash": ("plan_sha256", "9" * 64),
            "profile": ("profile", "root-role-wait-v2"),
            "duration": ("deadline_at", (NOW + timedelta(seconds=1111)).isoformat()),
            "extra": ("renewable", True),
        }
        if fault in altered:
            key, value = altered[fault]
            window[key] = value
        result: dict[str, Any] = dict(
            outcome="reserved", policy=plan.root_cost.model_dump(mode="json")
        )
        if fault != "missing":
            result["root_window"] = window
        received.update(result)
        return result

    reservation.research_cost.command.side_effect = receipt
    factory = Mock(side_effect=[binding, reservation])
    queue, recorder = Mock(), Mock()
    admission = ResearchCostAdmission(
        factory, queue=queue, execution_factory=Mock(return_value=recorder)
    )
    with product_execution_scope(product):
        if fault == "none":
            operation = admission.reserve(product.owner_user_id, plan.root_cost.model)
            assert operation.root_window is not None
            assert operation.root_window.started_at == NOW
            assert operation.root_window.deadline_at == NOW + timedelta(seconds=1110)
            assert operation.root_window.model_dump(
                mode="json", exclude={"started_at", "deadline_at"}
            ) == {
                key: value
                for key, value in received["root_window"].items()
                if key not in {"started_at", "deadline_at"}
            }
            assert operation.product == product and operation.execution is recorder
            reservation.commit.assert_called_once_with()
            queue.cancel.assert_not_called()
        else:
            with pytest.raises(ResearchCostUnavailable):
                admission.reserve(product.owner_user_id, plan.root_cost.model)
            reservation.commit.assert_not_called()
            queue.cancel.assert_called_once()
    binding.commit.assert_called_once_with()
    queue.acquire.assert_called_once()
    recorder.record.assert_not_called()
