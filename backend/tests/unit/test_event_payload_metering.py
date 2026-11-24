"""Large retained inputs through metered roles, using fictional Responses usage.

This proves exact input/receipt controls, not tokenization, model quality,
native publication or the sufficiency of a production output allowance.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

import pytest

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.cost_policy import (
    LUNA_INPUT_POLICY_VERSION,
    LUNA_MAX_INPUT,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import NewsReviewOutputLimit
from game_market_intel.research_reports.event_evidence import event_subject
from game_market_intel.research_reports.event_subjects import EventSubject
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_provider import (
    NewsCostClient,
    NewsModelBinding,
    bind_event_models,
)
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDraft,
    NewsEventReview,
    NewsSemanticReview,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_capacity import (
    C_COST_VERSION,
    C_WIRE_BYTES,
)
from game_market_intel.research_reports.strategy_contract import Wording, fingerprint
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_event_payload_capacity import large_input, wording
    from test_news_provider import Ledger, Recorder, Transport
    from test_research_cost_luna import luna_policy
    from test_saved_events import Fixture, fixture
else:
    from tests.unit.test_event_payload_capacity import large_input, wording
    from tests.unit.test_news_provider import Ledger, Recorder, Transport
    from tests.unit.test_research_cost_luna import luna_policy
    from tests.unit.test_saved_events import Fixture, fixture


class MeteredTransport(Transport):
    """Only transport and usage are simulated; all request controls remain real."""

    def __init__(
        self,
        ledger: Ledger,
        outputs: tuple[NewsEventDraft, NewsEventReview],
        fault: str,
        stage: int,
    ) -> None:
        self.responses = self
        self.ledger = ledger
        self.outputs = outputs
        self.requests: list[dict[str, Any]] = []
        self.fault = None
        self.fault_stage = stage
        self.scenario = fault
        self.raw: list[dict[str, Any]] = []

    def create(self, **request: Any) -> dict[str, Any]:
        raw = super().create(**request)
        index = len(self.requests) - 1
        incoming, outgoing = 300_000, 2000
        fault = self.scenario if index == self.fault_stage else "none"
        if fault == "expanded_usage":
            outgoing = 10_000
        elif fault == "input_usage":
            incoming = LUNA_MAX_INPUT + 1
        if fault == "output_usage":
            outgoing = request["max_output_tokens"] + 1
        raw["usage"] = {
            "input_tokens": incoming,
            "output_tokens": outgoing,
            "total_tokens": incoming + outgoing,
            "input_tokens_details": {"cached_tokens": 1000, "cache_write_tokens": 2000},
            "output_tokens_details": {"reasoning_tokens": 500},
        }
        if fault == "incomplete":
            raw["status"] = "incomplete"
            raw["incomplete_details"] = {"reason": "max_output_tokens"}
            raw["output"][0]["status"] = "incomplete"
            raw["output"][0]["content"][0]["text"] = '{"events":['
        if fault == "missing_usage":
            raw["usage"] = None
        self.raw.append(raw)
        return raw


@dataclass
class Case:
    sample: Fixture
    client: NewsCostClient
    ledger: Ledger
    recorder: Recorder
    transport: MeteredTransport

    def run(self) -> NewsEventArtifact:
        binding = self.client.binding
        return generate_news_events(
            self.sample.value.artifact.records,
            owner_user_id=str(binding.owner_user_id),
            product_request_id=str(binding.attempt_id),
            synthetic=True,
            analysis_id=binding.operation_id,
            client=self.client,
            subjects=binding.subjects,
            cost=binding.cost,
            model=binding.cost.model,
            clock=lambda: self.sample.value.completed_at,
            check=lambda: None,
        )


def setup(
    monkeypatch: pytest.MonkeyPatch,
    *,
    fault: str = "none",
    expanded: bool = False,
    stage: int = 0,
    semantic_output: int | None = None,
) -> Case:
    large_input(monkeypatch, {}, summary=800)
    sample = fixture()
    original = sample.value.artifact
    draft = NewsEventDraft(
        events=tuple(
            event.model_copy(
                update={
                    "title": Wording(
                        en="Training area", zh_cn="练习区域", zh_tw="練習區域"
                    ),
                    "summary": Wording(
                        en="The retained fictional update describes a training area.",
                        zh_cn="所留虚构更新介绍了练习区域。",
                        zh_tw="所留虛構更新介紹了練習區域。",
                    ),
                    "quotes": (
                        event.quotes[0].model_copy(
                            update={"text": event.quotes[0].text[:40]}
                        ),
                    ),
                }
            )
            for event in original.draft.events
        ),
        limitations=Wording(
            en="Fictional retained input.",
            zh_cn="虚构留存输入。",
            zh_tw="虛構留存輸入。",
        ),
    )
    review = NewsEventReview(
        **{
            **original.review.model_dump(),
            "decisions": tuple(
                decision.model_copy(update={"reason": draft.limitations})
                for decision in original.review.decisions
            ),
            "limitations": draft.limitations,
        }
    )
    if fault == "review_bytes":
        draft = original.draft.model_copy(
            update={
                "events": tuple(
                    event.model_copy(update={"summary": wording(1600)})
                    for event in original.draft.events
                )
            }
        )
    policy = luna_policy(
        version=C_COST_VERSION if expanded else LUNA_INPUT_POLICY_VERSION,
        request_bytes=C_WIRE_BYTES if expanded else 1048576,
        bound_method="responses-max-input-v1",
        input_ceiling=LUNA_MAX_INPUT,
        synthetic=True,
        synthesis_output=6144 if semantic_output is None else semantic_output,
    )
    source = sample.value.model
    if semantic_output is None:
        binding = NewsModelBinding.model_validate_json(
            source.model_copy(update={"cost": policy}).model_dump_json()
        )
    else:
        assert source.scope is not None
        subjects = tuple(
            EventSubject(subject_id=key, name=f"Test {key}", identity_sha256="a" * 64)
            for key in sorted({event_subject(row) for row in original.records})
        )
        binding = bind_event_models(
            source.scope,
            original.records,
            subjects=subjects,
            operation_id=source.operation_id,
            authorization_reference=source.authorization_reference,
            now=source.created_at,
            cost=policy,
        )
        review = NewsSemanticReview.model_validate(
            {
                **review.model_dump(),
                "version": "news-semantic-review-v1",
                "decisions": tuple(
                    {
                        **row.model_dump(),
                        "subject_relevance": "supported",
                        "relation_support": "not_applicable",
                        "standalone_supported": True,
                    }
                    for row in review.decisions
                ),
            }
        )
    recorder = Recorder()
    ledger = Ledger(binding, recorder)
    transport = MeteredTransport(ledger, (draft, review), fault, stage)
    operation = ResearchCostOperation(
        binding.operation_id,
        binding.owner_user_id,
        policy,
        execution=recorder,
        product=binding.context,
    )
    client = NewsCostClient(
        cast(OpenAIClient, transport),
        ledger,
        operation,
        binding,
        original.records,
        clock=lambda: sample.value.completed_at,
        check=lambda: None,
    )
    return Case(sample, client, ledger, recorder, transport)


def test_full_retained_inventory_crosses_both_metered_roles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = setup(monkeypatch)
    original = case.sample.value.to_bytes()
    artifact = case.run()
    assert len(artifact.records) == 23
    assert artifact.records == case.sample.value.artifact.records
    assert len(artifact.draft.events) == len(artifact.review.decisions) == 20
    assert case.ledger.states == {"extraction": "settled", "synthesis": "settled"}
    # Fictional long-context usage: ordinary/cache-read/cache-write/output once.
    assert case.ledger.spent == 2 * (297000 * 200 + 1000 * 20 + 2000 * 250 + 2000 * 750)
    for index, request in enumerate(case.transport.requests):
        visible = json.loads(request["input"])
        assert len(visible["records"]) == 23
        assert len(request["input"].encode()) > 230_000
        assert fingerprint(visible) == artifact.roles[index].input_sha256
        assert request["truncation"] == "disabled"
        assert request["max_output_tokens"] == (4096, 6144)[index]
        assert request["text"]["format"]["schema"]
        assert request["metadata"]["gml_operation_id"] == str(
            case.client.binding.operation_id
        )
    assert case.sample.value.to_bytes() == original


@pytest.mark.parametrize("stage", [0, 1])
@pytest.mark.parametrize(
    "fault", ["incomplete", "input_usage", "output_usage", "missing_usage"]
)
def test_large_response_failure_keeps_usage_and_never_replays(
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
    stage: int,
) -> None:
    case = setup(monkeypatch, fault=fault, stage=stage)
    original = case.sample.value.to_bytes()
    with pytest.raises(ProviderExecutionError):
        case.run()
    assert len(case.transport.requests) == stage + 1
    failure = case.client.failure
    if stage == 1 and fault == "incomplete":
        assert isinstance(failure, NewsReviewOutputLimit)
        assert failure.receipt.review_interruption == "max_output_tokens"
        assert failure.receipt.binding.operation_id == case.client.binding.operation_id
        assert failure.receipt.response_id == case.transport.raw[stage]["id"]
        assert failure.charged_units == 61_420_000
    else:
        assert isinstance(failure, ResearchCostUncertain)
    known = stage + int(fault == "incomplete")
    assert case.ledger.spent == known * 61_420_000
    current = ("extraction", "synthesis")[stage]
    assert case.ledger.states[current] == (
        "settled" if fault == "incomplete" else "dispatched"
    )
    assert case.ledger.states["synthesis"] == (
        "reserved" if stage == 0 else case.ledger.states[current]
    )
    assert "observed:" + current in case.recorder.events
    with pytest.raises(ProviderExecutionError):
        case.run()
    assert len(case.transport.requests) == stage + 1
    assert case.sample.value.to_bytes() == original


def test_review_byte_rejection_preserves_first_role_charge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = setup(monkeypatch, fault="review_bytes")
    original = case.sample.value.to_bytes()
    with pytest.raises(ValueError, match="News review input exceeds"):
        case.run()
    assert len(case.transport.requests) == 1
    assert case.ledger.states == {"extraction": "settled", "synthesis": "reserved"}
    assert case.ledger.spent == 61_420_000
    assert case.sample.value.to_bytes() == original
