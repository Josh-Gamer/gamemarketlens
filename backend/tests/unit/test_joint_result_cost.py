"""Known joint-output failures retain actual costs without an unknown-cost message."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.api.bff_direct_research_http import _service_failure
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.research_reports.joint_contract import (
    JointResultInvalid,
    JointStop,
)
from game_market_intel.research_reports.joint_synthesis import (
    _bound_extraction,
    _bound_synthesis,
)

if TYPE_CHECKING:
    from test_joint_game_evidence import Model
    from test_research_cost_policy import response
    from test_research_cost_support import SyntheticCostAdmission
else:
    from tests.unit.test_joint_game_evidence import Model
    from tests.unit.test_research_cost_policy import response
    from tests.unit.test_research_cost_support import SyntheticCostAdmission

FACT = "fact-000000000001"
FOREIGN = "fact-000000000099"


class WireModel(Model):
    def __init__(self, fault: str, stage: str) -> None:
        super().__init__()
        self.fault = fault
        self.stage = stage
        self.requests: list[dict[str, Any]] = []

    def create(self, **request: Any) -> dict[str, Any]:
        self.requests.append(request)
        extraction = request["text"]["format"]["name"] == "JointExtractionContent"
        stage = "extraction" if extraction else "synthesis"
        ids = {
            FOREIGN if self.fault == "foreign" and stage == self.stage else FACT: True
        }
        content = (
            {
                "selected_fact_ids": ids,
                "critic_selection": {
                    "high": {},
                    "low": {},
                    "opinion": None,
                    "opinion_fact_ids": {},
                },
            }
            if extraction
            else {"primary_fact_ids": ids}
        )
        value = {
            **response(),
            "id": "resp_synthetic_joint",
            "created_at": 0,
            "object": "response",
            "parallel_tool_calls": False,
            "tools": [],
            "tool_choice": "none",
            "output": [
                {
                    "id": "msg_synthetic_joint",
                    "type": "message",
                    "role": "assistant",
                    "status": "completed",
                    "content": [
                        {
                            "type": "output_text",
                            "text": json.dumps(content),
                            "annotations": [],
                        }
                    ],
                }
            ],
        }
        value["usage"]["input_tokens_details"]["cache_write_tokens"] = 0
        if stage == self.stage:
            if self.fault == "json":
                value["output"][0]["content"][0]["text"] = "{"
            elif self.fault == "refusal":
                value["output"][0]["content"] = [
                    {"type": "refusal", "refusal": "Synthetic refusal."}
                ]
            elif self.fault == "usage":
                value["usage"] = None
        return value


def invoke(client: CostBoundOpenAIClient, stage: str) -> object:
    return client.parse(
        model="synthetic-model",
        instructions="Only use supplied synthetic facts.",
        input=json.dumps({"facts": [{"fact_id": FACT}]}),
        text_format=(
            _bound_extraction((FACT,), {"high": (), "low": ()})
            if stage == "extraction"
            else _bound_synthesis((FACT,))
        ),
        store=False,
    )


@pytest.mark.parametrize("stage", ["extraction", "synthesis"])
@pytest.mark.parametrize("fault", ["foreign", "json", "refusal"])
def test_settled_invalid_joint_output_is_not_unknown_cost(
    stage: str, fault: str
) -> None:
    costs = SyntheticCostAdmission()
    model = WireModel(fault, stage)
    operation = costs.reserve(UUID(int=9876), "synthetic-model")
    client = CostBoundOpenAIClient(model, costs, operation)
    if stage == "synthesis":
        assert invoke(client, "extraction") is not None
    with pytest.raises(JointResultInvalid) as caught:
        invoke(client, stage)
    costs.close(operation)
    expected_calls = 2 if stage == "synthesis" else 1
    assert len(model.requests) == expected_calls
    assert costs.spent == 420 * expected_calls and costs.held == 0
    assert client.failure is caught.value
    result = _service_failure(client.failure, operation="joint_game_evidence")
    assert result.status_code == 503
    assert json.loads(bytes(result.body))["errors"][0]["code"] == (
        "report_result_unavailable"
    )
    assert FOREIGN not in bytes(result.body).decode()


def test_missing_usage_keeps_unknown_cost_protection() -> None:
    costs = SyntheticCostAdmission()
    model = WireModel("usage", "extraction")
    operation = costs.reserve(UUID(int=9876), "synthetic-model")
    client = CostBoundOpenAIClient(model, costs, operation)
    with pytest.raises(ResearchCostUncertain):
        invoke(client, "extraction")
    costs.close(operation)
    assert costs.spent == 0 and costs.held == costs.policy.reserve("extraction")
    assert len(model.requests) == 1
    assert isinstance(client.failure, ResearchCostUncertain)


def test_valid_joint_stages_use_two_dispatches_and_original_cost_limits() -> None:
    costs = SyntheticCostAdmission()
    model = WireModel("none", "extraction")
    operation = costs.reserve(UUID(int=9876), "synthetic-model")
    client = CostBoundOpenAIClient(model, costs, operation)
    for stage in ("extraction", "synthesis"):
        assert invoke(client, stage) is not None
    costs.close(operation)
    assert costs.spent == 840 and costs.held == 0
    assert client.failure is None and len(model.requests) == 2
    for stage, request in zip(costs.policy.stages, model.requests, strict=True):
        assert request["max_output_tokens"] == costs.policy.output_limit(stage)
        assert request["tools"] == [] and request["background"] is True
        costs.policy.check_request(stage, request)
        field = "selected_fact_ids" if stage == "extraction" else "primary_fact_ids"
        choices = request["text"]["format"]["schema"]["properties"][field]
        assert choices["type"] == "object" and choices["additionalProperties"] is False
        assert choices["required"] == [FACT] and set(choices["properties"]) == {FACT}
        assert choices["properties"][FACT]["type"] == "boolean"


def test_non_result_contract_failure_does_not_claim_generated_report() -> None:
    result = _service_failure(JointStop("internal_contract"), operation="prepare_trial")
    assert json.loads(bytes(result.body))["errors"][0]["code"] == "service_unavailable"
