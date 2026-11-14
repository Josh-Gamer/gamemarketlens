"""One POST, correlated background GETs, no free settlement after uncertainty."""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.cost_provider import (
    CostBoundOpenAIClient,
    ProviderResponseMetadata,
)
from game_market_intel.research_reports.model_recovery import (
    canonical_sha256,
    reviewed_usage,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_research_cost_provider import OWNER, invoke
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_research_cost_provider import OWNER, invoke


@pytest.mark.parametrize("fault", ["none", "timeout", "wrong_id", "never", "deadline"])
def test_bounded_background_result_keeps_one_creation(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    model = SyntheticModel()
    create = model.create
    finished: dict[str, Any] = {}
    gets: list[str] = []
    observations: list[ProviderResponseMetadata] = []
    clock = [0.0]

    def queued(**request: Any) -> dict[str, Any]:
        finished.update(create(**request))
        return {**finished, "status": "queued", "output": [], "usage": None}

    def retrieve(response_id: str) -> dict[str, Any]:
        gets.append(response_id)
        if fault == "timeout":
            raise TimeoutError("Synthetic GET failure")
        if fault == "wrong_id":
            return {**finished, "id": "resp_other"}
        if fault == "deadline":
            clock[0] += 100.0
        if fault in {"never", "deadline"} or len(gets) == 1:
            return {**finished, "status": "in_progress", "usage": None}
        return finished

    def sleep(seconds: float) -> None:
        clock[0] += seconds

    monkeypatch.setattr(model, "create", queued)
    monkeypatch.setattr(model, "retrieve", retrieve, raising=False)
    monkeypatch.setattr(
        "game_market_intel.research_reports.cost_provider.time.sleep", sleep
    )
    monkeypatch.setattr(
        "game_market_intel.research_reports.cost_provider.time.monotonic",
        lambda: clock[0],
    )
    operation = model.costs.reserve(OWNER, "synthetic-model")
    client = CostBoundOpenAIClient(
        model, model.costs, operation, on_response=observations.append
    )
    if fault == "none":
        assert invoke(client) is not None
        assert model.costs.spent == 440 and len(gets) == 2
    else:
        with pytest.raises(ResearchCostUncertain):
            invoke(client)
        assert model.costs.spent == 0
        assert (
            len(gets)
            == {"timeout": 1, "wrong_id": 1, "never": 119, "deadline": 3}[fault]
        )
    model.costs.close(operation)
    assert model.costs.held == (
        0 if fault == "none" else operation.policy.reserve("extraction")
    )
    assert len(model.requests) == 1 and set(gets) == {"resp_synthetic"}
    sent = model.requests[0]
    correlation = sent["metadata"]
    assert correlation == {
        "gml_operation_id": str(operation.operation_id),
        "gml_stage": "extraction",
        "gml_request_sha256": canonical_sha256(
            {key: value for key, value in sent.items() if key != "metadata"}
        ),
    }
    expected = [("queued", "response", "create", 0)]
    if fault in {"none", "never", "deadline"}:
        expected.append(("in_progress", "response", "retrieve", 1))
    if fault == "none":
        expected.append(("completed", "response", "retrieve", 2))
    elif fault in {"never", "deadline"}:
        expected.append(("in_progress", "wait_expired", "retrieve", len(gets)))
    else:
        expected.append(("queued", "unknown", "retrieve", 1))
    assert [
        (
            row.remote_status,
            row.transport_outcome,
            row.transport_operation,
            row.poll_count,
        )
        for row in observations
    ] == expected
    assert all(row.response_id == "resp_synthetic" for row in observations)
    assert all(
        row.client_request_id == f"gml.{operation.operation_id}.extraction"
        for row in observations
    )
    assert all(
        row.request_sha256 == correlation["gml_request_sha256"] for row in observations
    )


def test_reviewed_usage_retains_only_hash_and_exact_counters() -> None:
    policy = SyntheticModel().costs.policy
    raw = {
        "id": "resp_synthetic_review",
        "status": "completed",
        "model": policy.model,
        "service_tier": "default",
        "output": "PRIVATE SYNTHETIC CONTENT",
        "usage": {
            "input_tokens": 100,
            "output_tokens": 20,
            "total_tokens": 120,
            "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        },
    }
    evidence = reviewed_usage(
        policy,
        "extraction",
        raw,
        request_sha256="a" * 64,
        binding_review_sha256="b" * 64,
    )
    assert evidence.amount_usd_nano == 440
    assert evidence.response_sha256 == canonical_sha256(raw)
    assert "PRIVATE" not in evidence.model_dump_json()
    assert evidence.policy == policy.model_dump(mode="json")
    incomplete = copy.deepcopy(raw)
    incomplete["status"] = "in_progress"
    with pytest.raises(ValidationError):
        reviewed_usage(
            policy,
            "extraction",
            incomplete,
            request_sha256="a" * 64,
            binding_review_sha256="b" * 64,
        )
