"""Observed create calls and settlement, independent of successful report counts."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from openai.lib._parsing._responses import type_to_text_format_param

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAISelectedIgdbProfileFactExtractionContent as Schema,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel

OWNER = UUID(int=9876)


def invoke(client: CostBoundOpenAIClient) -> object:
    return client.parse(
        model="synthetic-model",
        instructions="synthetic",
        input='header\n{"sources":[]}\nfooter',
        text_format=Schema,
        store=False,
    )


def test_usage_settles_before_structured_parse_and_no_permit_reuse() -> None:
    model = SyntheticModel()
    operation = model.costs.reserve(OWNER, "synthetic-model")
    client = CostBoundOpenAIClient(model, model.costs, operation)
    assert invoke(client) is not None
    assert model.costs.spent == 440
    assert len(model.requests) == 1
    request = model.requests[0]
    assert request["max_output_tokens"] == 256
    assert request["truncation"] == "disabled" and request["tools"] == []
    assert request["service_tier"] == "default" and request["background"] is True
    with pytest.raises(ResearchCostUnavailable):
        invoke(client)
    assert len(model.requests) == 1
    model.costs.close(operation)
    assert model.costs.held == 0 and model.costs.spent == 440


@pytest.mark.parametrize(
    "fault",
    [
        "timeout",
        "missing_usage",
        "wrong_usage",
        "wrong_model",
        "wrong_tier",
        "incomplete",
        "invalid_json",
        "invalid_schema",
    ],
)
def test_attempt_failure_never_means_zero_cost(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    model = SyntheticModel()
    create = model.create

    def faulty(**request: Any) -> dict[str, Any]:
        if fault == "timeout":
            model.requests.append(request)
            raise TimeoutError("Synthetic only")
        raw = create(**request)
        if fault == "missing_usage":
            raw["usage"] = None
        elif fault == "wrong_usage":
            raw["usage"]["total_tokens"] = 121
        elif fault == "wrong_model":
            raw["model"] = "different-model"
        elif fault == "wrong_tier":
            raw["service_tier"] = "priority"
        elif fault == "incomplete":
            raw["status"] = "incomplete"
        elif fault == "invalid_json":
            raw["output"][0]["content"][0]["text"] = "{"
        elif fault == "invalid_schema":
            raw["output"][0]["content"][0]["text"] = '{"unexpected":true}'
        return raw

    monkeypatch.setattr(model, "create", faulty)
    operation = model.costs.reserve(OWNER, "synthetic-model")
    client = CostBoundOpenAIClient(model, model.costs, operation)
    with pytest.raises(ResearchCostUncertain):
        invoke(client)
    model.costs.close(operation)
    assert len(model.requests) == 1
    if fault in ("incomplete", "invalid_json", "invalid_schema"):
        assert model.costs.spent == 440 and model.costs.held == 0
    else:
        assert model.costs.spent == 0
        assert model.costs.held == model.costs.policy.reserve("extraction")
    assert client.failure is not None


@pytest.mark.parametrize("stage", ["dispatch", "settle"])
def test_commit_uncertainty_does_not_retry_provider(
    monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    model = SyntheticModel()
    operation = model.costs.reserve(OWNER, "synthetic-model")

    def unknown(*args: object, **kwargs: object) -> None:
        raise ResearchCostUncertain()

    monkeypatch.setattr(model.costs, stage, unknown)
    client = CostBoundOpenAIClient(model, model.costs, operation)
    with pytest.raises(ResearchCostUncertain):
        invoke(client)
    assert len(model.requests) == (0 if stage == "dispatch" else 1)
    assert model.costs.spent == 0


def request() -> dict[str, Any]:
    return {
        "model": "synthetic-model",
        "instructions": "synthetic",
        "input": "synthetic",
        "text": {"format": type_to_text_format_param(Schema)},
        "store": True,
        "stream": False,
        "background": True,
        "truncation": "disabled",
        "service_tier": "default",
        "max_output_tokens": 256,
        "tools": [],
        "tool_choice": "none",
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("model", "other"),
        ("max_output_tokens", 512),
        ("max_output_tokens", True),
        ("store", False),
        ("store", 1),
        ("stream", True),
        ("background", False),
        ("truncation", "auto"),
        ("service_tier", "auto"),
        ("tools", [{}]),
        ("extra", 1),
    ],
)
def test_unsupported_request_mode_denied_before_dispatch(
    field: str, value: object
) -> None:
    model = SyntheticModel()
    value_request = request()
    value_request[field] = value
    with pytest.raises(ResearchCostUnavailable):
        model.costs.policy.check_request("extraction", value_request)
    assert not model.requests


@pytest.mark.parametrize("component", ["instructions", "input", "schema"])
def test_complete_request_size_includes_every_component(component: str) -> None:
    policy = SyntheticModel().costs.policy
    value = request()
    policy.check_request("extraction", value)
    if component == "schema":
        value["text"]["format"]["schema"]["description"] = "x" * policy.request_bytes
    else:
        value[component] = "x" * policy.request_bytes
    with pytest.raises(ResearchCostUnavailable):
        policy.check_request("extraction", value)
