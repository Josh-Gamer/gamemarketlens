"""Simulated role dispatch proves sequencing, fences and input/output closure."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pydantic import BaseModel, ValidationError

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports import news_agents
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDraft,
    NewsEventReview,
)

if TYPE_CHECKING:
    from test_news_events import event, words
    from test_news_evidence import NOW, OTHER, OWNER, REQUEST
    from test_news_relations import record
    from test_news_review import review_for
else:
    from tests.unit.test_news_events import event, words
    from tests.unit.test_news_evidence import NOW, OTHER, OWNER, REQUEST
    from tests.unit.test_news_relations import record
    from tests.unit.test_news_review import review_for


@dataclass
class Response:
    output_parsed: object


class Client:
    def __init__(
        self,
        outputs: tuple[object, ...],
        after_call: Callable[[int], None] = lambda _: None,
    ) -> None:
        self.outputs = outputs
        self.after_call = after_call
        self.calls: list[dict[str, object]] = []

    @property
    def responses(self) -> Client:
        return self

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> Response:
        self.calls.append(
            {
                "model": model,
                "instructions": instructions,
                "input": json.loads(input),
                "text_format": text_format,
                "store": store,
            }
        )
        index = len(self.calls) - 1
        self.after_call(index)
        output = self.outputs[index]
        if isinstance(output, Exception):
            raise output
        return Response(output)


def run(
    source: tuple[RetainedNewsExcerpt, ...],
    client: Client,
    *,
    clock: Callable[[], datetime] = lambda: NOW,
    check: Callable[[], None] = lambda: None,
) -> NewsEventArtifact:
    return generate_news_events(
        source,
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        analysis_id=UUID("00000000-0000-0000-0000-000000000003"),
        client=client,
        model="synthetic-model",
        clock=clock,
        check=check,
    )


def outputs(source: tuple[RetainedNewsExcerpt, ...]) -> tuple[object, ...]:
    draft = NewsEventDraft(
        events=(event(source[0]),), limitations=words("Bounded synthetic excerpt.")
    )
    return draft, review_for(source, draft)


def test_two_roles_are_separate_and_review_receives_exact_draft_and_originals() -> None:
    source = (record(),)
    client = Client(outputs(source))
    result = run(source, client)
    assert len(client.calls) == 2
    assert [call["text_format"] for call in client.calls] == [
        NewsEventDraft,
        NewsEventReview,
    ]
    assert all(call["store"] is False for call in client.calls)
    research = client.calls[0]["input"]
    review = client.calls[1]["input"]
    assert isinstance(research, dict) and isinstance(review, dict)
    assert "draft" not in research
    assert review["draft"] == result.draft.model_dump(mode="json")
    assert review["records"] == research["records"]
    assert result.records == source
    assert "untrusted" in str(client.calls[0]["instructions"])
    assert "independent" in str(client.calls[1]["instructions"]).lower()


def test_forbidden_material_is_not_transmitted_to_either_role() -> None:
    permitted = record()
    forbidden = record(
        gid="99002", text="Model-restricted synthetic material.", model_text=False
    )
    source = (permitted, forbidden)
    client = Client(outputs(source))
    result = run(source, client)
    assert len(result.records) == 2
    for call in client.calls:
        assert forbidden.item.excerpt not in str(call["input"])
        assert forbidden.sha256 not in str(call["input"])


@pytest.mark.parametrize("source", [(), (record(model_text=False),)])
def test_no_eligible_material_dispatches_nothing(
    source: tuple[RetainedNewsExcerpt, ...],
) -> None:
    client = Client(())
    with pytest.raises(ValueError, match="No model-permitted"):
        run(source, client)
    assert client.calls == []


def test_raw_manifest_limit_applies_before_replay_deduplication() -> None:
    client = Client(())
    with pytest.raises(ValueError, match="bounded manifest"):
        run((record(),) * 21, client)
    assert client.calls == []


def test_exact_record_replay_is_canonical_without_an_extra_dispatch() -> None:
    source = record()
    client = Client(outputs((source,)))
    result = run((source, source), client)
    assert result.records == (source,)
    assert len(client.calls) == 2


@pytest.mark.parametrize("stage", [0, 1])
def test_transport_failure_never_retries_or_advances(stage: int) -> None:
    source = (record(),)
    replies = list(outputs(source))
    replies[stage] = TimeoutError("Synthetic response loss.")
    client = Client(tuple(replies))
    with pytest.raises(ProviderExecutionError):
        run(source, client)
    assert len(client.calls) == stage + 1


@pytest.mark.parametrize("stage", [0, 1])
def test_invalid_structured_response_is_not_published_or_retried(stage: int) -> None:
    source = (record(),)
    replies = list(outputs(source))
    replies[stage] = None
    client = Client(tuple(replies))
    with pytest.raises(ProviderExecutionError, match="structured"):
        run(source, client)
    assert len(client.calls) == stage + 1


def test_unsupported_quote_stops_before_independent_review() -> None:
    source = record()
    other = record(gid="99002", text="Not supplied to this request.")
    draft = NewsEventDraft(
        events=(event(other),), limitations=words("Invalid synthetic support.")
    )
    client = Client((draft,))
    with pytest.raises(ValueError, match="unavailable"):
        run((source,), client)
    assert len(client.calls) == 1


def test_missing_review_decision_fails_after_two_calls_without_repair() -> None:
    source = (record(),)
    draft, review = outputs(source)
    assert isinstance(review, NewsEventReview)
    value = review.model_dump(mode="python")
    value["decisions"] = ()
    client = Client((draft, NewsEventReview.model_validate(value)))
    with pytest.raises(ValidationError, match="manifest"):
        run(source, client)
    assert len(client.calls) == 2


@pytest.mark.parametrize("stage", [0, 1])
def test_current_authority_is_rechecked_after_each_response(stage: int) -> None:
    source = (record(),)
    revoked = False

    def after_call(index: int) -> None:
        nonlocal revoked
        revoked = index == stage

    def check() -> None:
        if revoked:
            raise PermissionError("Current authority revoked.")

    client = Client(outputs(source), after_call)
    with pytest.raises(PermissionError, match="revoked"):
        run(source, client, check=check)
    assert len(client.calls) == stage + 1


def test_external_custody_expiring_during_research_stops_review() -> None:
    source = record(
        custody="external_deadline", retention_until=NOW + timedelta(seconds=1)
    )
    now = NOW

    def after_call(_: int) -> None:
        nonlocal now
        now += timedelta(seconds=1)

    client = Client(outputs((source,)), after_call)
    with pytest.raises(ValueError, match="retention"):
        run((source,), client, clock=lambda: now)
    assert len(client.calls) == 1


@pytest.mark.parametrize("calls", [0, 1])
def test_byte_bounds_stop_before_the_affected_dispatch(
    monkeypatch: pytest.MonkeyPatch, calls: int
) -> None:
    source = (record(),)
    client = Client(outputs(source))
    limits = (1, 524288) if calls == 0 else (262144, 1)
    monkeypatch.setattr(news_agents, "news_input_limits", lambda _cost: limits)
    with pytest.raises(ValueError, match="byte limit"):
        run(source, client)
    assert len(client.calls) == calls


def test_other_account_context_cannot_dispatch() -> None:
    value = record().model_dump(mode="python")
    value["use"]["owner_user_id"] = OTHER
    client = Client(())
    with pytest.raises(ValueError, match="retention"):
        run((RetainedNewsExcerpt.model_validate(value),), client)
    assert client.calls == []


def test_empty_draft_has_review_without_asserting_global_absence() -> None:
    source = (record(),)
    draft = NewsEventDraft(events=(), limitations=words("No qualified candidate."))
    review = review_for(source, draft)
    client = Client((draft, review))
    result = run(source, client)
    assert len(client.calls) == 2
    assert result.draft.events == ()
    assert result.review.coverage == "complete_for_retained_input"
