"""Strategic calls use real request construction with offline synthetic transport."""

from __future__ import annotations

import json
import time
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostPolicy,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_contract import (
    StrategyReviewContent,
    StrategySynthesisContent,
)
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_provider import (
    StrategyCostClient,
    StrategyResultInvalid,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    DraftReview,
    DraftSynthesis,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_strategy_core import (
        NOW,
        FakeResponses,
        bundle,
        observation_window_wording,
    )
else:
    from tests.unit.test_strategy_core import (
        NOW,
        FakeResponses,
        bundle,
        observation_window_wording,
    )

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
        self.fault_stage = "extraction"
        self.requests: list[dict[str, Any]] = []
        self.fake = FakeResponses()

    def create(self, **request: Any) -> dict[str, Any]:
        self.requests.append(request)
        name = request["text"]["format"]["name"]
        schema = {
            "StrategySynthesisContent": StrategySynthesisContent,
            "StrategyReviewContent": StrategyReviewContent,
            "DraftSynthesis": DraftSynthesis,
            "DraftReview": DraftReview,
        }[name]
        stage = (
            "extraction"
            if schema in (StrategySynthesisContent, DraftSynthesis)
            else "synthesis"
        )
        assert self.ledger.events[-1] == "dispatch:" + stage
        self.ledger.events.append("create:" + stage)
        fault = self.fault if stage == self.fault_stage else None
        if fault == "transport":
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
        if fault == "usage":
            raw["usage"] = None
        if fault == "schema":
            raw["output"][0]["content"][0]["text"] = "{}"
        if fault in {
            "numeric",
            "numeric_order",
            "numeric_parallel",
            "calendar",
            "calendar_changed",
            "observation_window",
            "observation_window_changed",
        }:
            value = parsed.model_dump(mode="json")
            wording = (
                value["findings"][0]["text"]
                if stage == "extraction"
                else value["decisions"][0]["reason"]
            )
            wording.update(
                en="April 9, 2030: USD 4.99, previously USD 19.99.",
                zh_cn="2030年4月9日：USD 4.99，原价 USD 19.99。",
                zh_tw="2030年4月9日：USD 4.99，原價 USD 19.99。",
            )
            if fault in {"numeric_order", "numeric_parallel"}:
                wording.update(
                    en="2 observations. Window: 2030-01-01 to 2030-02-01.",
                    zh_cn="2 个观测值。范围：2030-01-01 至 2030-02-01。",
                    zh_tw="2 個觀測值。範圍：2030-01-01 至 2030-02-01。",
                )
                if fault == "numeric_order":
                    wording["zh_cn"] = "范围：2030-01-01 至 2030-02-01。2 个观测值。"
            if fault in {"calendar", "calendar_changed"}:
                wording.update(
                    en="The July observation is not a current price.",
                    zh_cn="7 月的观察不能视为现价。",
                    zh_tw="7 月的觀察不能視為現價。",
                )
                if fault == "calendar_changed":
                    wording["zh_cn"] = "8 月的观察不能视为现价。"
            if fault in {"observation_window", "observation_window_changed"}:
                wording.update(observation_window_wording())
                if fault == "observation_window_changed":
                    wording["zh_cn"] = wording["zh_cn"].replace("22 次", "23 次")
            raw["output"][0]["content"][0]["text"] = json.dumps(value)
        if fault in {
            "overlap",
            "duplicate_support",
            "duplicate_counter",
            "duplicate_subject",
        }:
            value = parsed.model_dump(mode="json")
            finding = value["findings"][0]
            if fault == "overlap":
                finding["counterevidence"].append(finding["supports"][0])
            else:
                field = {
                    "duplicate_support": "supports",
                    "duplicate_counter": "counterevidence",
                    "duplicate_subject": "subject_ids",
                }[fault]
                finding[field].append(finding[field][0])
            raw["output"][0]["content"][0]["text"] = json.dumps(value)
        if fault == "refusal":
            raw["output"][0]["content"] = [
                {"type": "refusal", "refusal": "Synthetic refusal."}
            ]
        if fault == "empty":
            raw["output"] = []
        if fault == "incomplete":
            raw["status"] = "incomplete"
            raw["incomplete_details"] = {"reason": "max_output_tokens"}
        return raw


def execute(
    fault: str | None = None,
    *,
    selected_plan: StrategyPlan | None = None,
    execution_deadline: float | None = None,
) -> tuple[StrategyCostClient, Transport, Ledger]:
    policy = selected_plan or plan()
    ledger = Ledger()
    transport = Transport(ledger, fault)
    client = StrategyCostClient(
        cast(OpenAIClient, transport),
        ledger,
        ResearchCostOperation(UUID(int=152), OWNER, policy.cost),
        policy,
        check=lambda: policy.require_current(OWNER, NOW),
        execution_deadline=execution_deadline,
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
    assert isinstance(
        client.failure,
        StrategyResultInvalid if fault == "schema" else ResearchCostUncertain,
    )


@pytest.mark.parametrize("stage", ["extraction", "synthesis"])
@pytest.mark.parametrize(
    "fault",
    [
        "schema",
        "numeric",
        "numeric_order",
        "calendar_changed",
        "observation_window_changed",
        "refusal",
        "empty",
    ],
)
def test_settled_invalid_result_is_not_unknown_cost(stage: str, fault: str) -> None:
    client, transport, ledger = execute(fault)
    transport.fault_stage = stage
    with pytest.raises(ProviderExecutionError):
        generate_strategy(
            bundle(),
            client=client,
            model="synthetic-model",
            run_id=UUID(int=152),
            clock=lambda: NOW,
            check=lambda: None,
        )
    calls = 1 if stage == "extraction" else 2
    assert len(transport.requests) == calls
    assert ledger.spent == 440 * calls
    assert ledger.states[stage] == "settled"
    assert isinstance(client.failure, StrategyResultInvalid)
    assert not isinstance(client.failure, ResearchCostUncertain)


@pytest.mark.parametrize(
    "fault", ["overlap", "duplicate_support", "duplicate_counter", "duplicate_subject"]
)
def test_ambiguous_citations_settle_once_without_review_or_repair(fault: str) -> None:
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
    assert ledger.spent == 440
    assert ledger.states == {"extraction": "settled", "synthesis": "reserved"}
    assert isinstance(client.failure, StrategyResultInvalid)


def test_provider_receives_citation_roles_without_losing_contrary_evidence() -> None:
    client, transport, ledger = execute()
    result = generate_strategy(
        bundle(),
        client=client,
        model="synthetic-model",
        run_id=UUID(int=152),
        clock=lambda: NOW,
        check=lambda: None,
    )
    request = transport.requests[0]
    properties = request["text"]["format"]["schema"]["$defs"]["StrategyFinding"][
        "properties"
    ]
    assert "counterevidence" in properties["supports"]["description"]
    assert "disjoint" in properties["counterevidence"]["description"]
    assert (
        "do not duplicate its citation or hide contrary evidence"
        in request["instructions"]
    )
    review_input = json.loads(transport.requests[1]["input"])
    for finding in review_input["draft"]["findings"]:
        assert finding["supports"] == ["e-0-positioning", "e-1-positioning"]
        assert finding["counterevidence"] == ["e-2-positioning"]
    assert len(result.artifact.accepted) == 1
    assert ledger.spent == 880


@pytest.mark.parametrize("stage", ["extraction", "synthesis"])
def test_numeric_guidance_reaches_both_roles_and_valid_wording_survives(
    stage: str,
) -> None:
    client, transport, ledger = execute("numeric_parallel")
    transport.fault_stage = stage
    result = generate_strategy(
        bundle(),
        client=client,
        model="synthetic-model",
        run_id=UUID(int=152),
        clock=lambda: NOW,
        check=lambda: None,
    )
    assert len(transport.requests) == 2
    assert ledger.spent == 880
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    for request in transport.requests:
        wording = request["text"]["format"]["schema"]["$defs"]["Wording"]
        for language in ("zh_cn", "zh_tw"):
            description = wording["properties"][language]["description"]
            assert "left-to-right numeric order" in description
            assert "counts before date ranges" in description
        assert "compare every digit token left" in request["instructions"]
    presentation = (
        result.artifact.synthesis.findings[0].text
        if stage == "extraction"
        else result.artifact.review.decisions[0].reason
    )
    assert presentation.en == "2 observations. Window: 2030-01-01 to 2030-02-01."
    assert presentation.zh_cn == "2 个观测值。范围：2030-01-01 至 2030-02-01。"
    assert presentation.zh_tw == "2 個觀測值。範圍：2030-01-01 至 2030-02-01。"


@pytest.mark.parametrize("stage", ["extraction", "synthesis"])
def test_calendar_month_equivalence_survives_settlement_and_saved_strategy(
    stage: str,
) -> None:
    client, transport, ledger = execute("calendar")
    transport.fault_stage = stage
    result = generate_strategy(
        bundle(),
        client=client,
        model="synthetic-model",
        run_id=UUID(int=152),
        clock=lambda: NOW,
        check=lambda: None,
    )
    presentation = (
        result.artifact.synthesis.findings[0].text
        if stage == "extraction"
        else result.artifact.review.decisions[0].reason
    )
    assert presentation.en == "The July observation is not a current price."
    assert presentation.zh_cn == "7 月的观察不能视为现价。"
    assert presentation.zh_tw == "7 月的觀察不能視為現價。"
    assert len(transport.requests) == 2
    assert ledger.spent == 880
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert client.failure is None


@pytest.mark.parametrize("stage", ["extraction", "synthesis"])
def test_bound_window_word_order_reaches_review_and_saved_strategy(stage: str) -> None:
    from game_market_intel.research_reports.strategy_figures import SavedStrategy

    client, transport, ledger = execute("observation_window")
    transport.fault_stage = stage
    result = generate_strategy(
        bundle(),
        client=client,
        model="synthetic-model",
        run_id=UUID(int=152),
        clock=lambda: NOW,
        check=lambda: None,
    )
    presentation = (
        result.artifact.synthesis.findings[0].text
        if stage == "extraction"
        else result.artifact.review.decisions[0].reason
    )
    assert presentation.model_dump() == observation_window_wording()
    assert SavedStrategy.model_validate_json(result.model_dump_json()) == result
    assert len(transport.requests) == 2
    assert ledger.spent == 880
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert client.failure is None


@pytest.mark.parametrize("remaining", [None, 90.0, 300.0])
def test_provider_wait_respects_strategy_deadline_without_replay(
    monkeypatch: pytest.MonkeyPatch, remaining: float | None
) -> None:
    from game_market_intel.research_reports.cost_provider import (
        ModelResponseWaitExpired,
    )

    clock = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(
        time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds)
    )
    ledger, policy = Ledger(), plan()
    transport = Transport(ledger)
    creates: list[dict[str, Any]] = []
    reads: list[str] = []
    pending = {"id": "resp_strategy_wait", "status": "in_progress", "store": True}

    def create(**request: Any) -> dict[str, Any]:
        creates.append(request)
        return pending

    def retrieve(identifier: str) -> dict[str, Any]:
        reads.append(identifier)
        return pending

    monkeypatch.setattr(transport, "create", create)
    monkeypatch.setattr(transport, "retrieve", retrieve, raising=False)
    client = StrategyCostClient(
        cast(OpenAIClient, transport),
        ledger,
        ResearchCostOperation(UUID(int=152), OWNER, policy.cost),
        policy,
        check=lambda: None,
        execution_deadline=1000.0 + remaining if remaining is not None else None,
    )
    with pytest.raises(ProviderExecutionError):
        generate_strategy(
            bundle(),
            client=client,
            model="synthetic-model",
            run_id=UUID(int=152),
            clock=lambda: NOW,
            check=lambda: None,
        )
    bound = min(120.0, remaining if remaining is not None else 120.0)
    assert 1000.0 + bound - 2 <= clock[0] <= 1000.0 + bound
    assert len(creates) == 1 and reads and set(reads) == {"resp_strategy_wait"}
    assert isinstance(client.failure, ModelResponseWaitExpired)
    assert ledger.spent == 0
    assert ledger.states == {"extraction": "dispatched", "synthesis": "reserved"}


@pytest.mark.parametrize(
    ("synthesis_seconds", "review_expected"),
    [(89.999, True), (90.0, True), (90.001, False), (104.358, False)],
)
def test_settled_synthesis_preserves_review_dispatch_floor(
    monkeypatch: pytest.MonkeyPatch,
    synthesis_seconds: float,
    review_expected: bool,
) -> None:
    """Reproduce the live timing boundary without waiting or calling a provider."""
    clock = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    client, transport, ledger = execute()
    create = transport.create

    def delayed_create(**request: Any) -> dict[str, Any]:
        raw = create(**request)
        if request["text"]["format"]["name"] == "StrategySynthesisContent":
            clock[0] += synthesis_seconds
        return raw

    monkeypatch.setattr(transport, "create", delayed_create)

    def run() -> None:
        generate_strategy(
            bundle(),
            client=client,
            model="synthetic-model",
            run_id=UUID(int=152),
            clock=lambda: NOW,
            check=lambda: None,
        )

    if review_expected:
        run()
        assert client.failure is None
    else:
        with pytest.raises(ProviderExecutionError):
            run()
        assert isinstance(client.failure, ResearchCostUnavailable)
        assert not isinstance(client.failure, ResearchCostUncertain)
    assert len(transport.requests) == (2 if review_expected else 1)
    assert ledger.spent == (880 if review_expected else 440)
    assert ledger.states == {
        "extraction": "settled",
        "synthesis": "settled" if review_expected else "reserved",
    }
