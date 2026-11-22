"""A self-referencing event is excluded, never repaired into accepted evidence."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.news_events import (
    NewsEventCandidate,
    NewsEventQuote,
)
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDraft,
    NewsEventReview,
    event_review_input,
    publishable_events,
)
from game_market_intel.research_reports.strategy_contract import fingerprint

if TYPE_CHECKING:
    from test_news_agents import Client, run
    from test_news_events import event, words
    from test_news_evidence import NOW, OWNER, REQUEST
    from test_news_presentation import read
    from test_news_provider import prepare
    from test_news_provider import run as metered_run
    from test_news_relations import record
    from test_news_review import artifact, review_for
    from test_saved_news import fixture
else:
    from tests.unit.test_news_agents import Client, run
    from tests.unit.test_news_events import event, words
    from tests.unit.test_news_evidence import NOW, OWNER, REQUEST
    from tests.unit.test_news_presentation import read
    from tests.unit.test_news_provider import prepare
    from tests.unit.test_news_provider import run as metered_run
    from tests.unit.test_news_relations import record
    from tests.unit.test_news_review import artifact, review_for
    from tests.unit.test_saved_news import fixture


def self_linked(
    records: tuple[RetainedNewsExcerpt, ...], *, dependent: bool = False
) -> tuple[NewsEventDraft, NewsEventReview]:
    source = records[0]
    valid = event(source)
    invalid = event(
        source,
        event_id="self-reference",
        relation="duplicate_report",
        related_event_id="self-reference",
    )
    events: tuple[NewsEventCandidate, ...] = (valid, invalid)
    if dependent:
        events += (
            event(
                source,
                event_id="dependent",
                relation="revision",
                related_event_id=invalid.event_id,
            ),
            event(
                source,
                event_id="transitive",
                relation="duplicate_report",
                related_event_id="dependent",
            ),
        )
    original = NewsEventDraft(events=events, limitations=words("Synthetic coverage."))
    # Exercise the actual typed JSON boundary, not an unchecked model_copy input.
    draft = NewsEventDraft.model_validate_json(original.model_dump_json())
    selected = NewsEventDraft(events=(valid,), limitations=draft.limitations)
    return draft, review_for(records, selected)


@pytest.mark.parametrize("dependent", [False, True])
def test_only_self_link_and_dependants_are_excluded(dependent: bool) -> None:
    records = (record(export=True),)
    draft, review = self_linked(records, dependent=dependent)
    original = draft.model_dump_json()
    client = Client((draft, review))
    result = run(records, client)
    assert len(client.calls) == 2
    assert result.draft.model_dump_json() == original
    assert result.roles[0].output_sha256 == fingerprint(draft.model_dump(mode="json"))
    assert result.excluded_candidate_count == (3 if dependent else 1)
    reviewed = client.calls[1]["input"]
    assert isinstance(reviewed, dict)
    assert reviewed["required_event_records"] == {
        draft.events[0].event_id: [records[0].sha256]
    }
    reopened = NewsEventArtifact.model_validate_json(result.model_dump_json())
    for channel in ("web", "pdf", "model"):
        visible = publishable_events(
            reopened, owner_user_id=OWNER, channel=channel, now=NOW, check=lambda: None
        )
        assert [row.event for row in visible] == [draft.events[0]]
    forged = review.model_copy(
        update={
            "decisions": tuple(
                review.decisions[0].model_copy(update={"event_id": row.event_id})
                for row in draft.events
            )
        }
    )
    with pytest.raises(ValidationError, match="exact supplied manifest"):
        artifact(records, draft, forged)


def test_contradictory_self_reference_preserves_the_independent_review() -> None:
    client, transport, ledger, recorder, records = prepare()
    source = records[0]
    independent = tuple(event(source, event_id=f"item-{i}") for i in range(15))
    invalid = event(
        source,
        event_id="unbound",
        related_event_id="unbound",
        quotes=(NewsEventQuote(record_sha256="f" * 64, text="Unbound proposal"),),
    )
    dependent = event(
        source,
        event_id="dependent",
        relation="duplicate_report",
        related_event_id=invalid.event_id,
    )
    draft = NewsEventDraft(
        events=(*independent[:14], invalid, dependent, independent[-1]),
        limitations=words("Synthetic coverage."),
    )
    selected = draft.model_copy(update={"events": independent})
    transport.outputs = draft, review_for(records, selected)
    result = metered_run(client, records)
    reopened = NewsEventArtifact.model_validate_json(result.model_dump_json())
    assert reopened.draft.model_dump_json() == draft.model_dump_json()
    assert reopened.roles[0].output_sha256 == fingerprint(draft.model_dump(mode="json"))
    assert reopened.reviewable_events == independent
    assert reopened.excluded_candidate_count == 2
    assert [row.event_id for row in reopened.review.decisions] == [
        row.event_id for row in independent
    ]
    for channel in ("web", "pdf"):
        visible = publishable_events(
            reopened, owner_user_id=OWNER, channel=channel, now=NOW, check=lambda: None
        )
        assert tuple(row.event for row in visible) == independent
    assert len(transport.requests) == 2
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880
    assert recorder.events.count("invoked:synthesis") == 1


@pytest.mark.parametrize(
    ("subject", "permitted", "unbound"),
    [("other", False, False), ("target", True, False), ("absent", True, True)],
    ids=["unpermitted-record", "wrong-record-subject", "unknown-draft-subject"],
)
def test_contradictory_self_reference_preserves_source_boundaries(
    subject: str, permitted: bool, unbound: bool
) -> None:
    source = record()
    other = record(gid="99002", subject="other", model_text=permitted)
    quote = NewsEventQuote(
        record_sha256="f" * 64 if unbound else other.sha256, text="Unbound proposal"
    )
    invalid = event(
        source,
        event_id="unbound",
        related_event_id="unbound",
        subject_id=subject,
        quotes=(quote,),
    )
    draft = NewsEventDraft(events=(event(source), invalid), limitations=words("Scope."))
    with pytest.raises(ValueError, match="owner, subject or purpose"):
        event_review_input(
            (source, other),
            draft,
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            now=NOW,
        )


def test_self_link_keeps_two_metered_roles_and_exact_fees() -> None:
    client, transport, ledger, recorder, records = prepare()
    transport.outputs = self_linked(records)
    result = metered_run(client, records)
    assert result.excluded_candidate_count == 1
    assert len(transport.requests) == 2
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880
    assert recorder.events.count("invoked:extraction") == 1
    assert recorder.events.count("invoked:synthesis") == 1


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_saved_self_link_exclusion_keeps_original_and_accounting(
    channel: Literal["web", "pdf"],
) -> None:
    with patch("tests.unit.test_saved_news.outputs", side_effect=self_linked):
        case = fixture()
    before = case.value.to_bytes(), case.evidence.after.model_dump_json()
    view = read(case, channel)
    assert len(view.events) == 1
    assert view.excluded_events == 1
    assert view.withheld_events == 0
    assert (case.value.to_bytes(), case.evidence.after.model_dump_json()) == before


@pytest.mark.parametrize("kind", ["source", "subject", "target", "cycle"])
def test_self_link_cannot_mask_other_hard_failures(kind: str) -> None:
    source = record()
    draft, _ = self_linked((source,))
    invalid = draft.events[1]
    events = draft.events
    if kind == "source":
        invalid = invalid.model_copy(
            update={
                "quotes": (
                    NewsEventQuote(record_sha256="f" * 64, text="Unavailable source"),
                )
            }
        )
        events = (draft.events[0], invalid)
    elif kind == "subject":
        invalid = invalid.model_copy(update={"subject_id": "foreign-subject"})
        events = (draft.events[0], invalid)
    elif kind == "target":
        events += (
            event(
                source,
                event_id="missing",
                relation="revision",
                related_event_id="absent",
            ),
        )
    else:
        events += (
            event(
                source,
                event_id="cycle-a",
                relation="revision",
                related_event_id="cycle-b",
            ),
            event(
                source,
                event_id="cycle-b",
                relation="revision",
                related_event_id="cycle-a",
            ),
        )
    with pytest.raises(
        ValueError, match="owner, subject or purpose|same-subject|cycles"
    ):
        event_review_input(
            (source,),
            draft.model_copy(update={"events": events}),
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            now=NOW,
        )


def test_all_self_linked_candidates_do_not_dispatch_review() -> None:
    records = (record(),)
    draft, _ = self_linked(records)
    only_invalid = NewsEventDraft(
        events=(draft.events[1],), limitations=draft.limitations
    )
    client = Client((only_invalid,))
    with pytest.raises(ValueError, match="unavailable"):
        run(records, client)
    assert len(client.calls) == 1
