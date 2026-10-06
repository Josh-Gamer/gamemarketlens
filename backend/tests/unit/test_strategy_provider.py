"""Strategic calls use real request construction with offline synthetic transport."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_contract import (
    StrategyReviewContent,
    StrategySynthesisContent,
)
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_provider import StrategyCostClient
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_strategy_core import NOW, FakeResponses, bundle
else:
    from tests.unit.test_strategy_core import NOW, FakeResponses, bundle

OWNER = UUID(int=151)


def plan() -> StrategyPlan:
    return StrategyPlan(
        owner_user_id=OWNER,
        authorization_reference="original-synthetic-test",
        expires_at=NOW + timedelta(hours=1),
        cost=ResearchCostPolicy(
            version="strategic-core-synthetic-v1",
            model="synthetic-model",
            currency="USD",
            unit="usd_nano",
            synthetic=True,
            bound_method="responses-full-context-v1",
            input_ceiling=4096,
            extraction_output=512,
            synthesis_output=512,
            request_bytes=1_048_576,
            input_rate=4,
            cached_input_rate=1,
            output_rate=2,
            service_tier="default",
            source_policy="existing-free-sources-v1",
        ),
        source_grants=(
            StrategySourceGrant(
                stream="igdb",
                original_use_version="synthetic-use",
                authorization_reference="original-synthetic-test",
                model_text=True,
                model_metrics=True,
                display=True,
                export=True,
                storage=True,
                synthetic=True,
                expires_at=NOW + timedelta(minutes=30),
            ),
        ),
    )


class Ledger:
    """Only a transport unit double; not claimed as PostgreSQL acceptance."""

    def __init__(self) -> None:
        self.states = {"extraction": "reserved", "synthesis": "reserved"}
        self.spent = 0
        self.events: list[str] = []

    def dispatch(self, operation: ResearchCostOperation, stage: CostStage) -> None:
        assert operation.owner == OWNER
        assert self.states[stage] == "reserved"
        if stage == "synthesis":
            assert self.states["extraction"] == "settled"
        self.states[stage] = "dispatched"
        self.events.append("dispatch:" + stage)

    def settle(
        self, operation: ResearchCostOperation, stage: CostStage, amount: int
    ) -> None:
        assert self.states[stage] == "dispatched"
        assert 0 <= amount <= operation.policy.reserve(stage)
        self.states[stage] = "settled"
        self.spent += amount
        self.events.append("settle:" + stage)


class Transport:
    def __init__(self, ledger: Ledger, fault: str | None = None) -> None:
        self.responses = self
        self.ledger = ledger
        self.fault = fault
        self.requests: list[dict[str, Any]] = []
        self.fake = FakeResponses()

    def create(self, **request: Any) -> dict[str, Any]:
        self.requests.append(request)
        name = request["text"]["format"]["name"]
        schema = {
            "StrategySynthesisContent": StrategySynthesisContent,
            "StrategyReviewContent": StrategyReviewContent,
        }[name]
        stage = "extraction" if schema is StrategySynthesisContent else "synthesis"
        assert self.ledger.events[-1] == "dispatch:" + stage
        self.ledger.events.append("create:" + stage)
        if self.fault == "transport":
            raise TimeoutError("Synthetic timeout")
        parsed = self.fake.parse(
            text_format=schema, input=request["input"]
        ).output_parsed
        raw: dict[str, Any] = {
            "id": "resp_synthetic",
            "created_at": 0,
            "object": "response",
            "model": request["model"],
            "status": "completed",
            "service_tier": "default",
            "parallel_tool_calls": False,
            "tools": [],
            "tool_choice": "none",
            "store": request["store"],
            "output": [
                {
                    "id": "msg_synthetic",
                    "type": "message",
                    "role": "assistant",
                    "status": "completed",
                    "content": [
                        {
                            "type": "output_text",
                            "text": parsed.model_dump_json(),
                            "annotations": [],
                        }
                    ],
                }
            ],
            "usage": {
                "input_tokens": 100,
                "output_tokens": 20,
                "total_tokens": 120,
                "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                "output_tokens_details": {"reasoning_tokens": 0},
            },
        }
        if self.fault == "usage":
            raw["usage"] = None
        if self.fault == "schema":
            raw["output"][0]["content"][0]["text"] = "{}"
        return raw


def execute(fault: str | None = None) -> tuple[StrategyCostClient, Transport, Ledger]:
    policy = plan()
    ledger = Ledger()
    transport = Transport(ledger, fault)
    client = StrategyCostClient(
        cast(OpenAIClient, transport),
        ledger,
        ResearchCostOperation(UUID(int=152), OWNER, policy.cost),
        policy,
        check=lambda: policy.require_current(OWNER, NOW),
    )
    return client, transport, ledger


def test_bounded_roles_share_one_plan_and_settle_before_parsing() -> None:
    client, transport, ledger = execute()
    result = generate_strategy(
        bundle(),
        client=client,
        model="synthetic-model",
        run_id=UUID(int=152),
        clock=lambda: NOW,
        check=lambda: None,
    )
    assert len(result.figures) == 2
    assert ledger.events == [
        "dispatch:extraction",
        "create:extraction",
        "settle:extraction",
        "dispatch:synthesis",
        "create:synthesis",
        "settle:synthesis",
    ]
    assert ledger.spent == 880
    assert plan().reservation_usd_nano == 34816
    assert all(
        request["store"] is True
        and request["tools"] == []
        and request["tool_choice"] == "none"
        and request["max_output_tokens"] == 512
        and request["truncation"] == "disabled"
        for request in transport.requests
    )
    with pytest.raises(ResearchCostUnavailable):
        client.parse(
            model="synthetic-model",
            instructions="repeat",
            input="repeat",
            text_format=StrategySynthesisContent,
            store=False,
        )
    assert len(transport.requests) == 2


@pytest.mark.parametrize("fault", ["transport", "usage", "schema"])
def test_failure_never_replays_or_erases_known_usage(fault: str) -> None:
    client, transport, ledger = execute(fault)
    with pytest.raises(ProviderExecutionError):
        generate_strategy(
            bundle(),
            client=client,
            model="synthetic-model",
            run_id=UUID(int=152),
            clock=lambda: NOW,
            check=lambda: None,
        )
    assert len(transport.requests) == 1
    assert ledger.spent == (440 if fault == "schema" else 0)
    assert ledger.states["extraction"] == (
        "settled" if fault == "schema" else "dispatched"
    )
    assert ledger.states["synthesis"] == "reserved"
    assert client.failure is not None
