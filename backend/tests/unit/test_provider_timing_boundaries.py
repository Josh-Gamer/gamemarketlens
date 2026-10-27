"""Provider boundaries exclude local receipt writes; synthetic clocks only."""

from __future__ import annotations

import time
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.cost_provider import (
    CostBoundOpenAIClient,
    ProviderResponseMetadata,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_model_execution_transport import Recorder
    from test_research_cost_provider import OWNER, invoke
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_model_execution_transport import Recorder
    from tests.unit.test_research_cost_provider import OWNER, invoke


@pytest.mark.parametrize(
    "mode", ["direct", "polled", "post_timeout", "get_timeout", "foreign_response"]
)
def test_response_boundary_precedes_execution_receipts(
    monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(
        time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds)
    )
    model = SyntheticModel()
    recorder = Recorder("none")
    original = model.costs.reserve(OWNER, "synthetic-model")
    operation = replace(original, execution=recorder)
    _, stages = model.costs.operations[operation.operation_id]
    model.costs.operations[operation.operation_id] = operation, stages
    create = model.create
    completed: dict[str, Any] = {}

    def produce(**request: Any) -> dict[str, Any]:
        clock[0] += 3
        completed.update(create(**request))
        completed["metadata"] = request["metadata"]
        if mode == "post_timeout":
            raise TimeoutError("synthetic transport failure")
        if mode != "direct":
            return dict(completed, status="in_progress", output=[], usage=None)
        return completed

    def retrieve(response_id: str) -> dict[str, Any]:
        assert response_id == completed["id"]
        clock[0] += 5
        if mode == "get_timeout":
            raise TimeoutError("synthetic retrieval failure")
        if mode == "foreign_response":
            return dict(completed, id="resp_foreign")
        return completed

    invoked = recorder.invoked
    observe = recorder.observe

    def slow_invoked(*args: Any) -> None:
        clock[0] += 7
        invoked(*args)

    def slow_observe(*args: Any) -> None:
        clock[0] += 11
        observe(*args)

    monkeypatch.setattr(model, "create", produce)
    monkeypatch.setattr(model, "retrieve", retrieve, raising=False)
    monkeypatch.setattr(recorder, "invoked", slow_invoked)
    monkeypatch.setattr(recorder, "observe", slow_observe)
    rows: list[ProviderResponseMetadata] = []
    client = CostBoundOpenAIClient(
        model, model.costs, operation, on_response=rows.append
    )
    uncertain = mode in {"post_timeout", "get_timeout", "foreign_response"}
    if uncertain:
        with pytest.raises(ResearchCostUncertain):
            invoke(client)
    else:
        assert invoke(client) is not None
    assert len(model.requests) == 1
    final = rows[-1]
    assert final.transport_elapsed_ms == (
        3000 if mode in {"direct", "post_timeout"} else 5000
    )
    assert final.transport_total_ms == (
        3000 if mode in {"direct", "post_timeout"} else 8000
    )
    assert final.transport_started_at is not None
    assert final.transport_finished_at is not None
    if mode == "direct":
        assert final.response_received_elapsed_ms == 3000
        assert final.elapsed_ms == 21000
    elif mode == "polled":
        assert final.response_received_elapsed_ms == 28000
        assert final.elapsed_ms == 39000
    elif mode == "post_timeout":
        assert final.response_received_at is None
        assert final.response_received_elapsed_ms is None
    else:
        # A failed GET retains the earlier nonterminal observation, never a new end.
        assert final.response_received_elapsed_ms == 3000
        assert final.remote_status == "in_progress"
        assert final.transport_outcome == "unknown"
    model.costs.close(operation)
    assert model.costs.spent == (0 if uncertain else 440)
    assert model.costs.held == (
        operation.policy.reserve("extraction") if uncertain else 0
    )
