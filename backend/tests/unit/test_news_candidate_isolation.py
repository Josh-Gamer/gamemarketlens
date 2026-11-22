"""Local bad citations cannot discard independently supported news candidates."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.news_events import (
    NewsEventCandidate,
    NewsEventQuote,
    reviewable_event_candidates,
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
    from test_news_events import date_claim, event, words
    from test_news_evidence import NOW, OTHER, OWNER, REQUEST
    from test_news_presentation import read
    from test_news_provider import prepare
    from test_news_provider import run as metered_run
    from test_news_relations import record
    from test_news_review import artifact, review_for
    from test_saved_news import fixture
else:
    from tests.unit.test_news_agents import Client, run
    from tests.unit.test_news_events import date_claim, event, words
    from tests.unit.test_news_evidence import NOW, OTHER, OWNER, REQUEST
    from tests.unit.test_news_presentation import read
    from tests.unit.test_news_provider import prepare
    from tests.unit.test_news_provider import run as metered_run
    from tests.unit.test_news_relations import record
    from tests.unit.test_news_review import artifact, review_for
    from tests.unit.test_saved_news import fixture


def partly_invalid(
    records: tuple[RetainedNewsExcerpt, ...], *, dependent: bool = False
) -> tuple[NewsEventDraft, NewsEventReview]:
    source = records[0]
    valid = event(source)
    bad = event(
        source,
        event_id="title-only",
        quotes=(NewsEventQuote(record_sha256=source.sha256, text=source.item.title),),
    )
    assert source.item.title not in source.item.excerpt
    events: tuple[NewsEventCandidate, ...] = (valid, bad)
    if dependent:
        events += (
            event(
                source,
                event_id="depends-on-title",
                relation="duplicate_report",
                related_event_id=bad.event_id,
            ),
        )
    draft = NewsEventDraft(events=events, limitations=words("Synthetic coverage."))
    selected = draft.model_copy(update={"events": (valid,)})
    return draft, review_for(records, selected)


@pytest.mark.parametrize("dependent", [False, True])
def test_title_quote_and_dependants_are_isolated_without_changing_receipts(
    dependent: bool,
) -> None:
    records = (record(export=True),)
    draft, review = partly_invalid(records, dependent=dependent)
    original = draft.model_dump_json()
    client = Client((draft, review))
    result = run(records, client)
    assert len(client.calls) == 2
    reviewed = client.calls[1]["input"]
    assert isinstance(reviewed, dict)
    assert reviewed["draft"] == draft.model_copy(
        update={"events": (draft.events[0],)}
    ).model_dump(mode="json")
    assert result.draft.model_dump_json() == original
    assert result.roles[0].output_sha256 == fingerprint(draft.model_dump(mode="json"))
    assert result.roles[1].output_sha256 == fingerprint(review.model_dump(mode="json"))
    assert result.excluded_candidate_count == (2 if dependent else 1)
    reopened = NewsEventArtifact.model_validate_json(result.model_dump_json())
    for channel in ("web", "pdf", "model"):
        visible = publishable_events(
            reopened, owner_user_id=OWNER, channel=channel, now=NOW, check=lambda: None
        )
        assert [row.event.event_id for row in visible] == [draft.events[0].event_id]
    assert "excluded_candidate_count" not in result.model_dump()


def test_metered_review_keeps_binding_settlement_and_no_extra_dispatch() -> None:
    client, transport, ledger, recorder, records = prepare()
    transport.outputs = partly_invalid(records)
    result = metered_run(client, records)
    assert result.excluded_candidate_count == 1
    assert len(transport.requests) == 2
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880
    assert recorder.events.count("invoked:extraction") == 1
    assert recorder.events.count("invoked:synthesis") == 1


def test_reviewer_cannot_reintroduce_excluded_candidate() -> None:
    records = (record(),)
    draft, _ = partly_invalid(records)
    with pytest.raises(ValidationError, match="exact supplied manifest"):
        artifact(records, draft, review_for(records, draft))


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_saved_reopening_reports_exact_exclusions_without_changing_fees(
    channel: Literal["web", "pdf"],
) -> None:
    with patch("tests.unit.test_saved_news.outputs", side_effect=partly_invalid):
        case = fixture()
    original = case.value.to_bytes(), case.evidence.after.model_dump_json()
    view = read(case, channel)
    assert len(view.events) == 1
    assert view.excluded_events == 1
    assert view.withheld_events == 0
    assert (case.value.to_bytes(), case.evidence.after.model_dump_json()) == original


@pytest.mark.parametrize("kind", ["owner", "request", "synthetic", "expired"])
def test_local_isolation_does_not_swallow_shared_authority_failure(kind: str) -> None:
    source = record(
        custody="external_deadline", retention_until=NOW + timedelta(seconds=1)
    )
    draft, _ = partly_invalid((source,))
    with pytest.raises(ValueError):
        reviewable_event_candidates(
            (source,),
            draft.events,
            owner_user_id=OTHER if kind == "owner" else OWNER,
            product_request_id=OTHER if kind == "request" else REQUEST,
            synthetic=kind != "synthetic",
            now=NOW + timedelta(seconds=1) if kind == "expired" else NOW,
        )


@pytest.mark.parametrize("missing_date_source", [False, True])
def test_all_candidates_rejected_do_not_dispatch_reviewer(
    missing_date_source: bool,
) -> None:
    source = record()
    draft, _ = partly_invalid((source,))
    invalid = draft.events[1]
    if missing_date_source:
        date = date_claim(source, "next month")
        missing = date.quote.model_copy(update={"record_sha256": "f" * 64})
        invalid = event(source, planned=date.model_copy(update={"quote": missing}))
    draft = draft.model_copy(update={"events": (invalid,)})
    client = Client((draft,))
    with pytest.raises(ValueError, match="unavailable"):
        run((source,), client)
    assert len(client.calls) == 1


@pytest.mark.parametrize("dependants", [False, True])
def test_missing_source_excludes_only_its_proposal_and_dependants(
    dependants: bool,
) -> None:
    client, transport, ledger, recorder, records = prepare()
    source = records[0]
    proposals = [event(source, event_id=f"item-{i}") for i in range(10)]
    # A real date quote must not substitute for the missing declared source.
    proposals[7] = event(
        source,
        event_id="item-7",
        state="reported_plan",
        planned=date_claim(source, "next month"),
        quotes=(NewsEventQuote(record_sha256="f" * 64, text=source.item.excerpt),),
    )
    if dependants:
        for index in (8, 9):
            proposals[index] = event(
                source,
                event_id=f"item-{index}",
                relation="revision",
                related_event_id=proposals[index - 1].event_id,
            )
    expected = tuple(proposals[:7] if dependants else proposals[:7] + proposals[8:])
    draft = NewsEventDraft(events=tuple(proposals), limitations=words("Coverage."))
    selected = draft.model_copy(update={"events": expected})
    transport.outputs = draft, review_for(records, selected)
    reopened = NewsEventArtifact.model_validate_json(
        metered_run(client, records).model_dump_json()
    )
    assert reopened.draft == draft
    assert reopened.roles[0].output_sha256 == fingerprint(draft.model_dump(mode="json"))
    assert reopened.reviewable_events == expected
    assert reopened.excluded_candidate_count == (3 if dependants else 1)
    assert tuple(row.event_id for row in reopened.review.decisions) == tuple(
        row.event_id for row in expected
    )
    for channel in ("web", "pdf"):
        visible = publishable_events(
            reopened, owner_user_id=OWNER, channel=channel, now=NOW, check=lambda: None
        )
        assert tuple(row.event for row in visible) == expected
    research_call, review_call = transport.requests
    assert "draft" not in json.loads(research_call["input"])
    reviewed_input = json.loads(review_call["input"])
    assert reviewed_input["draft"] == selected.model_dump(mode="json")
    assert reviewed_input["required_event_records"] == {
        row.event_id: [source.sha256] for row in expected
    }
    assert recorder.events.count("invoked:synthesis") == 1
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880


@pytest.mark.parametrize("kind", ["subject", "purpose", "unknown_subject", "target"])
@pytest.mark.parametrize("separate", [False, True])
def test_missing_source_cannot_mask_a_hard_failure(kind: str, separate: bool) -> None:
    source = record()
    other = record(
        gid="99002",
        subject="reference" if kind == "subject" else "target",
        model_text=kind != "purpose",
    )
    missing = NewsEventQuote(record_sha256="f" * 64, text=source.item.excerpt)
    invalid = event(source, event_id="missing-source", quotes=(missing,))
    quotes = () if separate else (missing,)
    if kind == "unknown_subject":
        violation = event(
            source, event_id="bad", subject_id="unknown", quotes=(missing,)
        )
    elif kind == "target":
        violation = event(
            source,
            event_id="bad",
            quotes=(*quotes, *event(source).quotes),
            relation="revision",
            related_event_id="absent",
        )
    else:
        violation = event(
            source, event_id="bad", quotes=(*quotes, *event(other).quotes)
        )
    rows = (
        (event(source), invalid, violation) if separate else (event(source), violation)
    )
    draft = NewsEventDraft(events=rows, limitations=words("Coverage."))
    client = Client((draft,))
    with pytest.raises(ValueError, match="owner, subject or purpose|same-subject"):
        run((source, other), client)
    assert len(client.calls) == 1


def test_valid_legacy_review_input_keeps_original_receipts() -> None:
    source = record()
    result = artifact((source,))
    supplied = event_review_input(
        (source,),
        result.draft,
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=NOW,
    )
    assert supplied["draft"] == result.draft.model_dump(mode="json")
    assert result.excluded_candidate_count == 0
    assert fingerprint(supplied) == result.roles[1].input_sha256
