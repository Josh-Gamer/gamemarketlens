"""Mixed C transport through the metered owner; all sources/models are simulated."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, cast
from uuid import UUID

import pytest

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.cost_policy import (
    WEBSITE_RESPONSE_STORAGE,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.event_evidence import RetainedEventExcerpt
from game_market_intel.research_reports.event_model_scope import EventModelScope
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_provider import (
    NewsCostClient,
    NewsModelBinding,
    bind_event_models,
)
from game_market_intel.research_reports.news_review import NewsEventArtifact
from game_market_intel.research_reports.official_web_evidence import (
    RetainedOfficialWebExcerpt,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    _load_prompt,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_news_evidence import NOW
    from test_news_provider import Ledger, Recorder, Transport, binding
    from test_news_relations import record
    from test_official_web_evidence import candidate, compose, web_records
    from test_strategy_provider import plan
else:
    from tests.unit.test_news_evidence import NOW
    from tests.unit.test_news_provider import Ledger, Recorder, Transport, binding
    from tests.unit.test_news_relations import record
    from tests.unit.test_official_web_evidence import candidate, compose, web_records
    from tests.unit.test_strategy_provider import plan


class MixedCase:
    """Synthetic fixed checkpoint and exact ledger, not native SQL admission."""

    def __init__(self, source: str = "mixed") -> None:
        web = web_records()[0]
        steam = record(
            subject=web.request.search.scope.subject_id,
            owner_user_id=web.use.owner_user_id,
            product_request_id=web.use.product_request_id,
        )
        self.records: tuple[RetainedEventExcerpt, ...] = (
            (steam, web)
            if source == "mixed"
            else (web,)
            if source == "web"
            else (steam,)
        )
        self.now = max(NOW, web.retrieved_at)
        self.scope = EventModelScope(
            owner_user_id=UUID(web.use.owner_user_id),
            attempt_id=UUID(web.use.product_request_id),
            request_sha256="a" * 64,
            parent_execution_sha256="b" * 64,
            checkpoint_sha256="c" * 64,
            news_binding_sha256="d" * 64,
            news_collection_sha256="e" * 64,
            web_collection_sha256=(web.use.collection_sha256,)
            if source != "steam"
            else (),
            phase_started_at=self.now - timedelta(seconds=240),
            phase_deadline_at=self.now + timedelta(seconds=630),
        )
        self.frozen = self.bind()
        self.recorder = Recorder()
        self.ledger = Ledger(self.frozen, self.recorder)
        self.transport = Transport(self.ledger, (record(),))
        artifact, _ = compose(
            self.records,
            tuple(
                candidate(row, f"event-{i}")
                for i, row in enumerate(
                    cast(tuple[RetainedEventExcerpt, ...], self.records)
                )
            ),
        )
        self.transport.outputs = (artifact.draft, artifact.review)
        self.client = self.client_for(self.frozen)

    def bind(
        self,
        *,
        records: tuple[RetainedEventExcerpt, ...] | None = None,
        scope: EventModelScope | None = None,
        now: datetime | None = None,
    ) -> NewsModelBinding:
        return bind_event_models(
            scope or self.scope,
            self.records if records is None else records,
            operation_id=UUID(int=701),
            authorization_reference="synthetic-mixed-c-purpose",
            cost=plan().cost,
            now=now or self.now,
        )

    def client_for(self, frozen: NewsModelBinding) -> NewsCostClient:
        operation = ResearchCostOperation(
            self.frozen.operation_id,
            self.frozen.owner_user_id,
            self.frozen.cost,
            execution=self.recorder,
            product=self.frozen.context,
        )
        return NewsCostClient(
            cast(OpenAIClient, self.transport),
            self.ledger,
            operation,
            frozen,
            self.records,
            clock=lambda: self.now,
            check=lambda: None,
        )

    def run(self) -> NewsEventArtifact:
        return generate_news_events(
            self.records,
            owner_user_id=str(self.scope.owner_user_id),
            product_request_id=str(self.scope.attempt_id),
            synthetic=True,
            analysis_id=self.frozen.operation_id,
            client=self.client,
            model="synthetic-model",
            clock=lambda: self.now,
            check=lambda: None,
        )


@pytest.mark.parametrize("source", ["mixed", "web", "steam"])
def test_two_metered_roles_keep_surviving_source_and_exact_request(source: str) -> None:
    case = MixedCase(source)
    result = case.run()
    assert len(result.draft.events) == len(case.records)
    assert set(result.records) == set(case.records)
    assert result.schema_version == (
        "news-event-artifact-v1" if source == "steam" else "news-event-artifact-v2"
    )
    assert case.ledger.spent == 880
    assert case.ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert case.recorder.events.count("invoked:extraction") == 1
    assert case.recorder.events.count("invoked:synthesis") == 1
    assert len(case.transport.requests) == 2
    assert case.frozen.reservation_usd_nano == plan().cost.reserve("extraction") + (
        plan().cost.reserve("synthesis")
    )
    assert all(
        row["store"] is WEBSITE_RESPONSE_STORAGE and row["tools"] == []
        for row in case.transport.requests
    )
    with pytest.raises(ProviderExecutionError):
        case.run()
    assert len(case.transport.requests) == 2


@pytest.mark.parametrize("stage", [0, 1])
@pytest.mark.parametrize(
    "fault", ["transport", "usage", "schema", "refusal", "incomplete"]
)
def test_mixed_failure_preserves_dispatch_and_known_usage(
    stage: int, fault: str
) -> None:
    case = MixedCase()
    case.transport.fault, case.transport.fault_stage = fault, stage
    with pytest.raises(ProviderExecutionError):
        case.run()
    settled = fault in {"schema", "refusal", "incomplete"}
    assert case.ledger.spent == 440 * (stage + int(settled))
    assert len(case.transport.requests) == stage + 1
    current = "extraction" if stage == 0 else "synthesis"
    assert case.ledger.states[current] == ("settled" if settled else "dispatched")
    if not settled:
        assert isinstance(case.client.failure, ResearchCostUncertain)
    with pytest.raises(ProviderExecutionError):
        case.run()
    assert len(case.transport.requests) == stage + 1


def test_mixed_settlement_failure_keeps_unknown_cost_and_never_calls_reviewer() -> None:
    case = MixedCase()
    case.ledger.fail_settlement = True
    with pytest.raises(ProviderExecutionError):
        case.run()
    assert case.ledger.spent == 0  # No confirmed posting; not a zero-cost settlement.
    assert case.ledger.states == {"extraction": "dispatched", "synthesis": "reserved"}
    assert isinstance(case.client.failure, ResearchCostUncertain)
    assert len(case.transport.requests) == 1


@pytest.mark.parametrize("field", ["research_prompt_sha256", "review_prompt_sha256"])
def test_old_prompt_cannot_be_used_with_mixed_binding(field: str) -> None:
    case = MixedCase()
    old = "news_events_v1.txt" if field.startswith("research") else "news_review_v1.txt"
    changed = NewsModelBinding.model_validate(
        {
            **case.frozen.model_dump(),
            field: hashlib.sha256(_load_prompt(old).encode()).hexdigest(),
        }
    )
    with pytest.raises(ResearchCostUnavailable):
        case.client_for(changed)
    assert case.transport.requests == []


@pytest.mark.parametrize("source", ["web", "mixed"])
def test_legacy_binding_cannot_admit_new_pages(source: str) -> None:
    case = MixedCase(source)
    value = case.frozen.model_dump(exclude={"scope"})
    value["version"] = "news-model-binding-v1"
    legacy = NewsModelBinding.model_validate(value)
    with pytest.raises(ResearchCostUnavailable):
        case.client_for(legacy)
    assert case.transport.requests == []


@pytest.mark.parametrize("field", ["owner_user_id", "attempt_id", "request_sha256"])
def test_scope_cannot_be_rebound_to_another_product(field: str) -> None:
    case = MixedCase()
    change = UUID(int=999) if field.endswith("_id") else "f" * 64
    with pytest.raises(ValueError, match="fixed scope"):
        NewsModelBinding.model_validate({**case.frozen.model_dump(), field: change})


def test_changed_page_collection_seal_is_refused_before_dispatch() -> None:
    case = MixedCase()
    scope = EventModelScope.model_validate(
        {**case.scope.model_dump(), "web_collection_sha256": ("f" * 64,)}
    )
    with pytest.raises(ValueError, match="source custody"):
        case.bind(scope=scope)
    altered = NewsModelBinding.model_validate(
        {**case.frozen.model_dump(), "scope": scope, "execution_sha256": scope.sha256}
    )
    with pytest.raises(ResearchCostUnavailable):
        case.client_for(altered)
    assert case.transport.requests == []


def test_empty_or_model_denied_pages_do_not_reserve_a_model() -> None:
    case = MixedCase("web")
    with pytest.raises(ValueError, match="source custody"):
        case.bind(records=())
    denied = web_records(model_text=False)
    with pytest.raises(ValueError, match="source custody"):
        case.bind(records=denied)
    assert case.transport.requests == [] and case.ledger.spent == 0


def test_queue_and_completion_headroom_are_separate_and_never_renewed() -> None:
    case = MixedCase("web")
    scope = case.scope
    scope.require_model_wait(case.now)
    with pytest.raises(ValueError, match="queue"):
        scope.require_model_wait(case.now + timedelta(microseconds=1))
    latest = scope.phase_deadline_at - timedelta(seconds=300)
    value = case.bind(now=latest)
    assert value.scope == scope
    assert value.deadline_at + timedelta(seconds=30) == scope.phase_deadline_at
    with pytest.raises(ValueError, match="original C phase"):
        case.bind(now=latest + timedelta(microseconds=1))
    with pytest.raises(ValueError, match="original C phase"):
        case.bind(now=scope.phase_started_at - timedelta(microseconds=1))
    assert case.transport.requests == []


@pytest.mark.parametrize("fault", ["revoked", "expired"])
def test_current_authority_or_clock_stops_new_mixed_dispatch(fault: str) -> None:
    case = MixedCase()
    if fault == "revoked":
        case.ledger.revoked = True
    else:
        case.now = case.frozen.deadline_at
    with pytest.raises(ProviderExecutionError):
        case.run()
    assert case.transport.requests == [] and case.ledger.spent == 0


def test_legacy_binding_bytes_do_not_gain_optional_scope() -> None:
    value = binding((record(),))
    serialized = value.model_dump_json()
    assert '"scope"' not in serialized
    assert (
        NewsModelBinding.model_validate_json(serialized).model_dump_json() == serialized
    )
    assert value.version == "news-model-binding-v1"


def test_page_content_and_provenance_survive_metered_transport() -> None:
    case = MixedCase("web")
    result = case.run()
    page = result.records[0]
    assert isinstance(page, RetainedOfficialWebExcerpt)
    assert page == case.records[0]
    first = case.transport.requests[0]
    assert page.page.excerpt is not None
    assert page.page.excerpt in str(first["input"])
    assert page.page.candidate.url in str(first["input"])
    assert result.roles[0].version == result.roles[1].version == "news-agents-v2"
