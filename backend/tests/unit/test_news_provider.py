"""Offline C fee transport through the existing production request constructor."""

from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from pydantic import BaseModel, ValidationError

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostPolicy,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import NewsReviewOutputLimit
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
)
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_events import build_event_input
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_provider import (
    NewsCostClient,
    NewsModelBinding,
    NewsResultInvalid,
)
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDraft,
    NewsEventReview,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    _load_prompt,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_news_agents import outputs
    from test_news_evidence import NOW, OTHER, OWNER, REQUEST
    from test_news_relations import record
    from test_strategy_provider import plan
else:
    from tests.unit.test_news_agents import outputs
    from tests.unit.test_news_evidence import NOW, OTHER, OWNER, REQUEST
    from tests.unit.test_news_relations import record
    from tests.unit.test_strategy_provider import plan


def binding(records: tuple[RetainedNewsExcerpt, ...]) -> NewsModelBinding:
    return NewsModelBinding(
        owner_user_id=UUID(OWNER),
        attempt_id=UUID(REQUEST),
        request_sha256="a" * 64,
        operation_id=UUID(int=701),
        execution_sha256="b" * 64,
        authorization_reference="synthetic-c-news-purpose",
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=270),
        records_sha256=fingerprint(
            [
                row.model_dump(mode="json")
                for row in sorted(records, key=lambda r: r.sha256)
            ]
        ),
        research_prompt_sha256=hashlib.sha256(
            _load_prompt("news_events_v1.txt").encode()
        ).hexdigest(),
        review_prompt_sha256=hashlib.sha256(
            _load_prompt("news_review_v1.txt").encode()
        ).hexdigest(),
        cost=plan().cost,
    )


class Recorder:
    def __init__(self) -> None:
        self.events: list[str] = []

    def register(
        self, value: ModelRequestBinding, policy: ResearchCostPolicy | None = None
    ) -> None:
        raise AssertionError("C requires product-bound dispatch.")

    def registration_committed(self, value: ModelRequestBinding) -> None:
        self.events.append("registered:" + value.stage)

    def invoked(self, value: ModelRequestBinding) -> None:
        self.events.append("invoked:" + value.stage)

    def abandon_before_invocation(self, value: ModelRequestBinding) -> None:
        self.events.append("abandoned:" + value.stage)

    def observe(self, value: ModelExecutionObservation) -> None:
        self.events.append("observed:" + value.binding.stage)

    def finish(self) -> None:
        self.events.append("finished")


class Ledger:
    """An exact-binding test double, not a durable or account acceptance proof."""

    def __init__(self, expected: NewsModelBinding, recorder: Recorder) -> None:
        self.expected, self.recorder = expected, recorder
        self.revoked = False
        self.fail_settlement = False
        self.states = {"extraction": "reserved", "synthesis": "reserved"}
        self.events: list[str] = []
        self.spent = 0

    def require_news(self, value: NewsModelBinding) -> None:
        if self.revoked or value != self.expected:
            raise ResearchCostUnavailable()

    def dispatch(self, operation: ResearchCostOperation, stage: CostStage) -> None:
        raise AssertionError("C cannot use legacy admission.")

    def dispatch_product(
        self, operation: ResearchCostOperation, value: ModelRequestBinding
    ) -> None:
        self.require_news(self.expected)
        assert operation.product == self.expected.context
        assert (
            operation.operation_id == value.operation_id == self.expected.operation_id
        )
        assert operation.policy == self.expected.cost
        assert self.states[value.stage] == "reserved"
        if value.stage == "synthesis":
            assert self.states["extraction"] == "settled"
        self.states[value.stage] = "dispatched"
        self.events.append("dispatch:" + value.stage)
        self.recorder.registration_committed(value)

    def settle(
        self, operation: ResearchCostOperation, stage: CostStage, amount: int
    ) -> None:
        assert self.states[stage] == "dispatched"
        assert 0 <= amount <= operation.policy.reserve(stage)
        if self.fail_settlement:
            raise ResearchCostUncertain()
        self.states[stage] = "settled"
        self.spent += amount
        self.events.append("settle:" + stage)


class Transport:
    def __init__(
        self, ledger: Ledger, records: tuple[RetainedNewsExcerpt, ...]
    ) -> None:
        self.responses = self
        self.ledger = ledger
        self.outputs = outputs(records)
        self.requests: list[dict[str, Any]] = []
        self.fault: str | None = None
        self.fault_stage = 0

    def create(self, **request: Any) -> dict[str, Any]:
        index = len(self.requests)
        self.requests.append(request)
        stage = "extraction" if index == 0 else "synthesis"
        assert self.ledger.events[-1] == "dispatch:" + stage
        self.ledger.events.append("create:" + stage)
        fault = self.fault if index == self.fault_stage else None
        if fault == "transport":
            raise TimeoutError("Synthetic response loss.")
        parsed = self.outputs[index]
        assert isinstance(parsed, BaseModel)
        raw: dict[str, Any] = {
            "id": "resp_synthetic_news_" + str(index),
            "created_at": 0,
            "object": "response",
            "model": request["model"],
            "metadata": request["metadata"],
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
        if fault == "refusal":
            raw["output"][0]["content"] = [
                {"type": "refusal", "refusal": "Synthetic refusal."}
            ]
        if fault == "incomplete":
            raw["status"] = "incomplete"
            raw["incomplete_details"] = {"reason": "max_output_tokens"}
        return raw


def prepare() -> tuple[
    NewsCostClient, Transport, Ledger, Recorder, tuple[RetainedNewsExcerpt, ...]
]:
    records = (record(),)
    frozen = binding(records)
    recorder = Recorder()
    ledger = Ledger(frozen, recorder)
    transport = Transport(ledger, records)
    operation = ResearchCostOperation(
        frozen.operation_id,
        frozen.owner_user_id,
        frozen.cost,
        execution=recorder,
        product=frozen.context,
    )
    client = NewsCostClient(
        cast(OpenAIClient, transport),
        ledger,
        operation,
        frozen,
        records,
        clock=lambda: NOW,
        check=lambda: None,
    )
    return client, transport, ledger, recorder, records


def run(
    client: NewsCostClient, records: tuple[RetainedNewsExcerpt, ...]
) -> NewsEventArtifact:
    return generate_news_events(
        records,
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        analysis_id=UUID(int=702),
        client=client,
        model="synthetic-model",
        clock=lambda: NOW,
        check=lambda: None,
    )


def test_bound_transport_records_and_settles_two_roles_once() -> None:
    client, transport, ledger, recorder, records = prepare()
    result = run(client, records)
    assert result.records == records
    assert ledger.events == [
        "dispatch:extraction",
        "create:extraction",
        "settle:extraction",
        "dispatch:synthesis",
        "create:synthesis",
        "settle:synthesis",
    ]
    assert recorder.events == [
        "registered:extraction",
        "invoked:extraction",
        "observed:extraction",
        "registered:synthesis",
        "invoked:synthesis",
        "observed:synthesis",
    ]
    assert ledger.spent == 880
    assert client.binding.reservation_usd_nano == 34816
    assert all(
        request["tools"] == []
        and request["tool_choice"] == "none"
        and request["max_output_tokens"] == 512
        and request["truncation"] == "disabled"
        for request in transport.requests
    )
    with pytest.raises(ResearchCostUnavailable):
        client.parse(
            model="synthetic-model",
            instructions="again",
            input="again",
            text_format=NewsEventDraft,
            store=False,
        )
    assert len(transport.requests) == 2


@pytest.mark.parametrize("stage", [0, 1])
@pytest.mark.parametrize(
    "fault", ["transport", "usage", "schema", "refusal", "incomplete"]
)
def test_failure_does_not_replay_or_erase_settled_usage(stage: int, fault: str) -> None:
    client, transport, ledger, _, records = prepare()
    transport.fault, transport.fault_stage = fault, stage
    with pytest.raises(ProviderExecutionError):
        run(client, records)
    settled = fault in {"schema", "refusal", "incomplete"}
    assert ledger.spent == 440 * (stage + int(settled))
    assert len(transport.requests) == stage + 1
    current = "extraction" if stage == 0 else "synthesis"
    assert ledger.states[current] == ("settled" if settled else "dispatched")
    expected: type[Exception] = (
        NewsResultInvalid if fault in {"schema", "refusal"} else ResearchCostUncertain
    )
    if stage == 1 and fault == "incomplete":
        assert isinstance(client.failure, NewsReviewOutputLimit)
        assert client.failure.receipt.review_interruption == "max_output_tokens"
        assert (
            client.failure.receipt.binding.operation_id == client.binding.operation_id
        )
        assert client.failure.receipt.response_id == "resp_synthetic_news_1"
        assert client.failure.charged_units == 440
        expected = NewsReviewOutputLimit
    assert isinstance(client.failure, expected)
    with pytest.raises(ResearchCostUnavailable):
        client.parse(
            model="synthetic-model",
            instructions="next",
            input="next",
            text_format=NewsEventReview,
            store=False,
        )
    assert len(transport.requests) == stage + 1
    assert isinstance(client.failure, expected)


@pytest.mark.parametrize(
    "fault",
    ["reason_missing", "content_filter", "binding", "observer", "usage", "settle"],
)
def test_unverified_review_limit_does_not_enable_continuation(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    client, transport, ledger, recorder, records = prepare()
    transport.fault, transport.fault_stage = "incomplete", 1
    create, observe = transport.create, recorder.observe

    def reply(**request: Any) -> dict[str, Any]:
        raw = create(**request)
        if raw["status"] == "incomplete":
            if fault == "reason_missing":
                del raw["incomplete_details"]
            elif fault == "content_filter":
                raw["incomplete_details"] = {"reason": "content_filter"}
            elif fault == "binding":
                raw["metadata"] = {}
            elif fault == "usage":
                raw["usage"] = None
            elif fault == "settle":
                ledger.fail_settlement = True
        return raw

    def record(observation: ModelExecutionObservation) -> None:
        if fault == "observer" and observation.status == "incomplete":
            raise TimeoutError("Synthetic acknowledgement loss.")
        observe(observation)

    monkeypatch.setattr(transport, "create", reply)
    monkeypatch.setattr(recorder, "observe", record)
    with pytest.raises(ProviderExecutionError):
        run(client, records)
    assert type(client.failure) is ResearchCostUncertain
    assert len(transport.requests) == 2
    assert ledger.states["synthesis"] == (
        "dispatched" if fault in {"usage", "settle"} else "settled"
    )


def test_settlement_failure_keeps_claim_without_publishing_or_retry() -> None:
    client, transport, ledger, _, records = prepare()
    ledger.fail_settlement = True
    with pytest.raises(ProviderExecutionError):
        run(client, records)
    assert len(transport.requests) == 1
    assert ledger.spent == 0
    assert ledger.states == {"extraction": "dispatched", "synthesis": "reserved"}
    assert isinstance(client.failure, ResearchCostUncertain)


@pytest.mark.parametrize(
    "field",
    [
        "owner_user_id",
        "attempt_id",
        "operation_id",
        "request_sha256",
        "execution_sha256",
        "records_sha256",
        "research_prompt_sha256",
        "review_prompt_sha256",
    ],
)
def test_changed_binding_cannot_reuse_original_operation(field: str) -> None:
    client, transport, ledger, recorder, records = prepare()
    frozen = client.binding
    value = frozen.model_dump(mode="python")
    value[field] = UUID(OTHER) if field.endswith("_id") else "f" * 64
    changed = NewsModelBinding.model_validate(value)
    operation = ResearchCostOperation(
        frozen.operation_id,
        frozen.owner_user_id,
        frozen.cost,
        execution=recorder,
        product=frozen.context,
    )
    with pytest.raises(ResearchCostUnavailable):
        NewsCostClient(
            cast(OpenAIClient, transport),
            ledger,
            operation,
            changed,
            records,
            clock=lambda: NOW,
            check=lambda: None,
        )
    assert transport.requests == []


@pytest.mark.parametrize("field", ["input", "instructions", "role"])
def test_changed_first_input_prompt_or_role_cannot_dispatch(field: str) -> None:
    client, transport, _, _, records = prepare()
    payload = build_event_input(
        records,
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=NOW,
    )
    with pytest.raises(ResearchCostUnavailable):
        client.parse(
            model="synthetic-model",
            instructions="changed"
            if field == "instructions"
            else _load_prompt("news_events_v1.txt"),
            input="{}"
            if field == "input"
            else json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            text_format=NewsEventReview if field == "role" else NewsEventDraft,
            store=False,
        )
    assert transport.requests == []


def test_current_durable_admission_is_required_again_before_dispatch() -> None:
    client, transport, ledger, _, records = prepare()
    ledger.revoked = True
    with pytest.raises(ProviderExecutionError):
        run(client, records)
    assert transport.requests == []


@pytest.mark.parametrize("change", ["revoked", "expired"])
def test_authority_change_during_response_keeps_fees_and_stops_review(
    change: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, transport, ledger, _, records = prepare()
    original = transport.create

    def changing_response(**request: Any) -> dict[str, Any]:
        result = original(**request)
        if change == "revoked":
            ledger.revoked = True
        else:
            monkeypatch.setattr(client, "_clock", lambda: NOW + timedelta(seconds=270))
        return result

    monkeypatch.setattr(transport, "create", changing_response)
    with pytest.raises(ProviderExecutionError):
        run(client, records)
    assert len(transport.requests) == 1
    assert ledger.spent == 440
    assert ledger.states == {"extraction": "settled", "synthesis": "reserved"}
    with pytest.raises(ProviderExecutionError):
        run(client, records)
    assert len(transport.requests) == 1


def test_review_input_is_bound_to_the_exact_settled_first_result() -> None:
    client, transport, ledger, _, records = prepare()
    payload = build_event_input(
        records,
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=NOW,
    )
    client.parse(
        model="synthetic-model",
        instructions=_load_prompt("news_events_v1.txt"),
        input=json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        text_format=NewsEventDraft,
        store=False,
    )
    with pytest.raises(ResearchCostUnavailable):
        client.parse(
            model="synthetic-model",
            instructions=_load_prompt("news_review_v1.txt"),
            input="{}",
            text_format=NewsEventReview,
            store=False,
        )
    assert len(transport.requests) == 1
    assert ledger.spent == 440
    assert ledger.states == {"extraction": "settled", "synthesis": "reserved"}


@pytest.mark.parametrize("case", ["legacy_admission", "unbound_product", "cost"])
def test_existing_research_permission_is_not_news_admission(case: str) -> None:
    client, transport, ledger, recorder, records = prepare()
    frozen = client.binding
    cost = frozen.cost
    if case == "cost":
        value = cost.model_dump(mode="python")
        value["synthesis_output"] = 256
        cost = ResearchCostPolicy.model_validate(value)
    operation = ResearchCostOperation(
        frozen.operation_id,
        frozen.owner_user_id,
        cost,
        execution=recorder,
        product=None if case == "unbound_product" else frozen.context,
    )
    admission = object() if case == "legacy_admission" else ledger
    with pytest.raises(ResearchCostUnavailable):
        NewsCostClient(
            cast(OpenAIClient, transport),
            cast(Any, admission),
            operation,
            frozen,
            records,
            clock=lambda: NOW,
            check=lambda: None,
        )
    assert transport.requests == []


@pytest.mark.parametrize("case", ["duplicate", "changed"])
def test_replaced_or_duplicate_evidence_cannot_reuse_the_binding(case: str) -> None:
    client, transport, ledger, recorder, records = prepare()
    frozen = client.binding
    supplied = records * 2 if case == "duplicate" else (record(text="Changed."),)
    operation = ResearchCostOperation(
        frozen.operation_id,
        frozen.owner_user_id,
        frozen.cost,
        execution=recorder,
        product=frozen.context,
    )
    with pytest.raises(ResearchCostUnavailable):
        NewsCostClient(
            cast(OpenAIClient, transport),
            ledger,
            operation,
            frozen,
            supplied,
            clock=lambda: NOW,
            check=lambda: None,
        )
    assert transport.requests == []


@pytest.mark.parametrize("seconds", [-1, 270])
def test_not_current_binding_cannot_create_a_client(seconds: int) -> None:
    client, transport, ledger, recorder, records = prepare()
    frozen = client.binding
    operation = ResearchCostOperation(
        frozen.operation_id,
        frozen.owner_user_id,
        frozen.cost,
        execution=recorder,
        product=frozen.context,
    )
    with pytest.raises(ResearchCostUnavailable):
        NewsCostClient(
            cast(OpenAIClient, transport),
            ledger,
            operation,
            frozen,
            records,
            clock=lambda: NOW + timedelta(seconds=seconds),
            check=lambda: None,
        )
    assert transport.requests == []


@pytest.mark.parametrize("seconds", [0, -1, 271])
def test_invalid_execution_window_is_refused(seconds: int) -> None:
    value = binding((record(),)).model_dump(mode="python")
    value["deadline_at"] = NOW + timedelta(seconds=seconds)
    with pytest.raises(ValidationError, match="finite scope"):
        NewsModelBinding.model_validate(value)
