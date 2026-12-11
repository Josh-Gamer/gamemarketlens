"""Isolate same-subject cycles only after authenticating every original edge."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.news_events import NewsEventCandidate
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_review import (
    NewsEventDraft,
    NewsEventReview,
    event_review_input,
)
from game_market_intel.research_reports.strategy_contract import fingerprint

if TYPE_CHECKING:
    from test_news_agents import Client, run
    from test_news_date_isolation import incorrectly_dated
    from test_news_events import event, words
    from test_news_evidence import NOW, OWNER, REQUEST
    from test_news_presentation import read
    from test_news_provider import prepare
    from test_news_provider import run as metered_run
    from test_news_relations import record
    from test_news_review import artifact, review_for
    from test_news_wording_isolation import isolated
    from test_saved_news import fixture
else:
    from tests.unit.test_news_agents import Client, run
    from tests.unit.test_news_date_isolation import incorrectly_dated
    from tests.unit.test_news_events import event, words
    from tests.unit.test_news_evidence import NOW, OWNER, REQUEST
    from tests.unit.test_news_presentation import read
    from tests.unit.test_news_provider import prepare
    from tests.unit.test_news_provider import run as metered_run
    from tests.unit.test_news_relations import record
    from tests.unit.test_news_review import artifact, review_for
    from tests.unit.test_news_wording_isolation import isolated
    from tests.unit.test_saved_news import fixture


def link(source: RetainedNewsExcerpt, key: str, target: str) -> NewsEventCandidate:
    return event(source, event_id=key, relation="revision", related_event_id=target)


def cyclic(
    records: tuple[RetainedNewsExcerpt, ...],
) -> tuple[NewsEventDraft, NewsEventReview]:
    source = records[0]
    valid = event(source)
    rows = (
        link(source, "outside", "dependent"),
        link(source, "a", "b"),
        valid,
        link(source, "b", "c"),
        link(source, "c", "a"),
        link(source, "dependent", "b"),
        link(source, "self", "self"),
    )
    draft = NewsEventDraft(events=rows, limitations=words("Synthetic events."))
    return draft, review_for(records, draft.model_copy(update={"events": (valid,)}))


def test_mixed_draft_keeps_nine_independent_candidates_in_order() -> None:
    records = (record(),)
    source = records[0]
    wording, _ = isolated(records)
    dated, _ = incorrectly_dated(records)
    kept = tuple(event(source, event_id=f"item-{i}") for i in range(9))
    events = (
        link(source, "a", "b"),
        link(source, "b", "a"),
        *kept[:6],
        wording.events[1],
        *kept[6:],
        dated.events[1],
    )
    draft = NewsEventDraft(events=events, limitations=wording.limitations)
    checked = NewsEventDraft.model_validate_json(draft.model_dump_json())
    review = review_for(records, checked.model_copy(update={"events": kept}))
    client = Client((checked, review))
    result = run(records, client)
    assert result.reviewable_events == kept
    assert result.excluded_candidate_count == 4
    assert result.roles[0].output_sha256 == fingerprint(draft.model_dump(mode="json"))
    sent = client.calls[1]["input"]
    assert isinstance(sent, dict)
    assert sent["required_event_records"] == {
        row.event_id: [source.sha256] for row in kept
    }
    forged = review.decisions[0].model_copy(update={"event_id": "a"})
    with pytest.raises(ValidationError, match="exact supplied manifest"):
        artifact(
            records,
            checked,
            review.model_copy(update={"decisions": (*review.decisions, forged)}),
        )


@pytest.mark.parametrize("kind", ["unpermitted", "missing", "foreign", "duplicate"])
def test_early_cycle_cannot_hide_a_later_binding_failure(kind: str) -> None:
    source = record()
    other = record(gid="99002", subject="reference")
    forbidden = record(gid="99003", model_text=False)
    draft, _ = cyclic((source,))
    bad = {
        "unpermitted": event(forbidden, event_id="blocked"),
        "missing": link(source, "dangling", "absent"),
        "foreign": link(other, "foreign", "a"),
        "duplicate": event(source, event_id="b"),
    }[kind]
    with pytest.raises(ValueError, match="purpose|same-subject|Duplicate event"):
        event_review_input(
            (source, other, forbidden),
            draft.model_copy(update={"events": (*draft.events, bad)}),
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            now=NOW,
        )


def test_no_survivors_means_no_review_dispatch() -> None:
    source = record()
    draft = NewsEventDraft(
        events=(link(source, "a", "b"), link(source, "b", "a")),
        limitations=words("Synthetic cycle."),
    )
    client = Client((draft,))
    with pytest.raises(ValueError, match="candidates are unavailable"):
        run((source,), client)
    assert len(client.calls) == 1


def test_metered_review_keeps_only_independent_event_and_charges_once() -> None:
    client, transport, ledger, recorder, records = prepare()
    transport.outputs = cyclic(records)
    result = metered_run(client, records)
    assert result.excluded_candidate_count == 6
    assert result.reviewable_events == (result.draft.events[2],)
    assert len(transport.requests) == 2
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880
    assert recorder.events.count("invoked:extraction") == 1
    assert recorder.events.count("invoked:synthesis") == 1


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_saved_cycle_keeps_original_and_accounting(
    channel: Literal["web", "pdf"],
) -> None:
    with patch("tests.unit.test_saved_news.outputs", side_effect=cyclic):
        case = fixture()
    before = case.value.to_bytes(), case.evidence.after.model_dump_json()
    view = read(case, channel)
    assert len(view.events) == 1
    assert view.excluded_events == 6
    assert view.withheld_events == 0
    assert (case.value.to_bytes(), case.evidence.after.model_dump_json()) == before
