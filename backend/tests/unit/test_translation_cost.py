"""Translation is a distinct finite permit; old operations retain their shape."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.controlled_research import (
    current_cost_policy,
    r3_cost_policy,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.research_reports.joint_translation import (
    JointTranslationContent,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIParsedResponse,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_research_cost_policy import synthetic_policy
    from test_research_cost_provider import OWNER
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_research_cost_policy import synthetic_policy
    from tests.unit.test_research_cost_provider import OWNER


def invoke_translation(client: CostBoundOpenAIClient) -> OpenAIParsedResponse:
    return client.parse(
        model="synthetic-model",
        instructions="Synthetic translation only",
        input='{"translation_units":[]}',
        text_format=JointTranslationContent,
        store=False,
    )


def test_historical_policy_shape_and_two_permits_are_preserved() -> None:
    for policy in (synthetic_policy(), r3_cost_policy(), current_cost_policy()):
        assert policy.stages == ("extraction", "synthesis")
        assert "translation_output" not in policy.model_dump(mode="json")
        assert (
            ResearchCostPolicy.model_validate_json(policy.model_dump_json()) == policy
        )
        with pytest.raises(ResearchCostUnavailable):
            policy.output_limit("translation")
    model = SyntheticModel()
    operation = model.costs.reserve(OWNER, "synthetic-model")
    client = CostBoundOpenAIClient(model, model.costs, operation)
    with pytest.raises(ResearchCostUnavailable):
        invoke_translation(client)
    assert not model.requests


@pytest.mark.parametrize("limit", [0, 15, 513, True, "128", 32_769])
def test_translation_ceiling_is_strict_and_bounded(limit: object) -> None:
    with pytest.raises(ValidationError):
        synthetic_policy(translation_output=limit)


def test_obsolete_model_cannot_gain_a_translation_permit() -> None:
    raw = r3_cost_policy().model_dump(mode="json")
    raw["translation_output"] = 128
    with pytest.raises(ValidationError, match="current execution"):
        ResearchCostPolicy.model_validate(raw)


@pytest.mark.parametrize(
    "fault", ["", "timeout", "missing_usage", "incomplete", "invalid_json", "refusal"]
)
def test_third_request_settlement_failure_and_reuse(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    model = SyntheticModel()
    model.costs.policy = synthetic_policy(translation_output=128)
    operation = model.costs.reserve(OWNER, "synthetic-model")
    client = CostBoundOpenAIClient(model, model.costs, operation)
    total_risk = sum(
        operation.policy.reserve(stage) for stage in operation.policy.stages
    )
    assert model.costs.held == total_risk
    with pytest.raises(ResearchCostUnavailable):
        invoke_translation(client)
    assert not model.requests
    for stage in operation.policy.stages[:2]:
        model.costs.dispatch(operation, stage)
        model.costs.settle(operation, stage, 11)
    assert model.costs.held == operation.policy.reserve("translation")

    def wire(**request: Any) -> dict[str, Any]:
        model.requests.append(request)
        assert request["text"]["format"]["name"] == "JointTranslationContent"
        assert request["max_output_tokens"] == 128
        assert request["store"] is True
        if fault == "timeout":
            raise TimeoutError("Synthetic only")
        content: dict[str, Any] = (
            {"type": "refusal", "refusal": "Synthetic refusal"}
            if fault == "refusal"
            else {
                "type": "output_text",
                "text": "{" if fault == "invalid_json" else '{"translations":[]}',
                "annotations": [],
            }
        )
        return {
            "id": "resp_translation",
            "object": "response",
            "created_at": 0,
            "model": "synthetic-model",
            "status": "incomplete" if fault == "incomplete" else "completed",
            "service_tier": "default",
            "parallel_tool_calls": False,
            "tools": [],
            "tool_choice": "none",
            "output": [
                {
                    "id": "msg_translation",
                    "type": "message",
                    "role": "assistant",
                    "status": "completed",
                    "content": [content],
                }
            ],
            "usage": None
            if fault == "missing_usage"
            else {
                "input_tokens": 100,
                "output_tokens": 20,
                "total_tokens": 120,
                "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                "output_tokens_details": {"reasoning_tokens": 0},
            },
        }

    monkeypatch.setattr(model, "create", wire)
    if fault in {"timeout", "missing_usage", "incomplete", "invalid_json"}:
        with pytest.raises(ResearchCostUncertain):
            invoke_translation(client)
    else:
        parsed = invoke_translation(client)
        if fault == "refusal":
            assert parsed.output_parsed is None
        else:
            assert isinstance(parsed.output_parsed, JointTranslationContent)
            assert parsed.output_parsed.translations == ()
    assert len(model.requests) == 1
    with pytest.raises(ResearchCostUnavailable):
        invoke_translation(client)
    assert len(model.requests) == 1
    model.costs.close(operation)
    if fault in {"timeout", "missing_usage"}:
        assert model.costs.held == operation.policy.reserve("translation")
        assert model.costs.spent == 22
    else:
        assert model.costs.held == 0
        assert model.costs.spent == 22 + 440
