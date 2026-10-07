"""Elapsed model budgets and immutable one-response observation, entirely offline."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.cost_provider import (
    CostBoundOpenAIClient,
    ModelResponseWaitExpired,
    ProviderResponseMetadata,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_research_cost_provider import OWNER, invoke
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_research_cost_provider import OWNER, invoke


@pytest.mark.parametrize(
    "case", ["late_success", "response_deadline", "shared_deadline", "clock_stall"]
)
def test_same_response_wait_uses_elapsed_shared_budget(
    monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])

    def sleep(seconds: float) -> None:
        if case != "clock_stall":
            clock[0] += seconds

    monkeypatch.setattr(time, "sleep", sleep)
    model = SyntheticModel()
    operation = model.costs.reserve(OWNER, "synthetic-model")
    observations: list[ProviderResponseMetadata] = []
    client = CostBoundOpenAIClient(
        model, model.costs, operation, on_response=observations.append
    )
    if case == "shared_deadline":
        clock[0] = 100.0  # Time already consumed by this operation.
    create = model.create
    completed: dict[str, Any] = {}
    retrieved: list[str] = []

    def start(**request: Any) -> dict[str, Any]:
        completed.update(create(**request))
        completed["id"] = "resp_wait_test"
        return dict(completed, status="in_progress", usage=None, output=[])

    def retrieve(response_id: str) -> dict[str, Any]:
        retrieved.append(response_id)
        if case == "late_success" and clock[0] >= 200:
            return completed
        return dict(completed, status="in_progress", usage=None, output=[])

    monkeypatch.setattr(model, "create", start)
    monkeypatch.setattr(model, "retrieve", retrieve, raising=False)
    if case == "late_success":
        assert invoke(client) is not None
        assert clock[0] == 200
        assert model.costs.spent == 440
        assert observations[-1].transport_outcome == "response"
    else:
        with pytest.raises(ModelResponseWaitExpired):
            invoke(client)
        assert model.costs.spent == 0
        assert observations[-1].transport_outcome == "wait_expired"
        assert observations[-1].remote_status == "in_progress"
        assert isinstance(client.failure, ModelResponseWaitExpired)
        assert clock[0] <= (270 if case == "shared_deadline" else 240)
    model.costs.close(operation)
    assert len(model.requests) == 1
    assert 60 < len(retrieved) <= 135
    assert set(retrieved) == {"resp_wait_test"}
    assert model.costs.held == (
        0 if case == "late_success" else operation.policy.reserve("extraction")
    )


def test_expired_operation_never_dispatches_a_fresh_stage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    model = SyntheticModel()
    operation = model.costs.reserve(OWNER, "synthetic-model")
    client = CostBoundOpenAIClient(model, model.costs, operation)
    clock[0] = 271.0
    with pytest.raises(ResearchCostUnavailable):
        invoke(client)
    model.costs.close(operation)
    assert not model.requests
    assert model.costs.held == model.costs.spent == 0


def test_slow_dispatch_registration_cannot_start_post_after_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    model = SyntheticModel()
    operation = model.costs.reserve(OWNER, "synthetic-model")
    client = CostBoundOpenAIClient(model, model.costs, operation)
    dispatch = model.costs.dispatch

    def delayed(*args: Any, **kwargs: Any) -> None:
        dispatch(*args, **kwargs)
        clock[0] = 271.0

    monkeypatch.setattr(model.costs, "dispatch", delayed)
    with pytest.raises(ModelResponseWaitExpired):
        invoke(client)
    model.costs.close(operation)
    assert not model.requests and model.costs.spent == 0
    # No invented settlement for an already committed dispatch receipt.
    assert model.costs.held == operation.policy.reserve("extraction")
