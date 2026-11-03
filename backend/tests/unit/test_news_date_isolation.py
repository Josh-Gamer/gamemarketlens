"""A malformed date claim cannot discard independently supported event candidates."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from game_market_intel.publication.news import date_label
from game_market_intel.research_reports.event_wording import EventWording
from game_market_intel.research_reports.news_events import (
    EventCalendar,
    EventDateUnavailable,
    NewsEventCandidate,
    NewsEventQuote,
    NewsEventTime,
)
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_presentation import NewsEventPresentation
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
    from test_news_evidence import NOW, OWNER, REQUEST
    from test_news_presentation import read
    from test_news_provider import prepare
    from test_news_provider import run as metered_run
    from test_news_relations import record
    from test_news_review import artifact, review_for
    from test_saved_news import fixture
else:
    from tests.unit.test_news_agents import Client, run
    from tests.unit.test_news_events import date_claim, event, words
    from tests.unit.test_news_evidence import NOW, OWNER, REQUEST
    from tests.unit.test_news_presentation import read
    from tests.unit.test_news_provider import prepare
    from tests.unit.test_news_provider import run as metered_run
    from tests.unit.test_news_relations import record
    from tests.unit.test_news_review import artifact, review_for
    from tests.unit.test_saved_news import fixture


def incorrectly_dated(
    records: tuple[RetainedNewsExcerpt, ...], *, dependent: bool = False
) -> tuple[NewsEventDraft, NewsEventReview]:
    source = records[0]
    valid = event(source)
    invalid = event(
        source,
        event_id="invalid-date",
        state="reported_occurrence",
        occurred=NewsEventTime(
            quote=NewsEventQuote(record_sha256=source.sha256, text=source.item.excerpt),
            expression=source.item.excerpt[:160],
            calendar=EventCalendar(year=2026, month=3, day=4),
        ),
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
    # Match provider parsing; do not bypass validation with model_construct/copy.
    draft = NewsEventDraft.model_validate_json(original.model_dump_json())
    selected = NewsEventDraft(events=(valid,), limitations=draft.limitations)
    return draft, review_for(records, selected)


@pytest.mark.parametrize("dependent", [False, True])
def test_date_normalization_failure_is_local_and_auditable(dependent: bool) -> None:
    records = (record(text="As of March 4, 2026", export=True),)
    draft, review = incorrectly_dated(records, dependent=dependent)
    before = draft.model_dump_json()
    client = Client((draft, review))
    result = run(records, client)
    assert len(client.calls) == 2
    assert result.draft.model_dump_json() == before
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
    with pytest.raises(ValidationError, match="exact supplied manifest"):
        artifact(records, draft, review_for(records, draft))


def test_exact_phrase_still_passes_without_changing_dates_or_receipts() -> None:
    source = record(text="As of March 4, 2026", export=True)
    candidate = event(
        source,
        state="reported_occurrence",
        occurred=date_claim(source, "March 4, 2026"),
    )
    draft = NewsEventDraft(events=(candidate,), limitations=words("Synthetic scope."))
    result = artifact((source,), draft)
    assert result.excluded_candidate_count == 0
    assert result.draft == draft
    assert result.roles[0].output_sha256 == fingerprint(draft.model_dump(mode="json"))
    assert candidate.occurred is not None
    assert date_label(candidate.occurred) == "2026-03-04 (March 4, 2026)"


def test_metered_dates_keep_exact_binding_settlement_and_dispatch_count() -> None:
    client, transport, ledger, recorder, records = prepare()
    transport.outputs = incorrectly_dated(records)
    result = metered_run(client, records)
    assert result.excluded_candidate_count == 1
    assert len(transport.requests) == 2
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880
    assert recorder.events.count("invoked:extraction") == 1
    assert recorder.events.count("invoked:synthesis") == 1


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_saved_dates_keep_usable_results_exact_exclusions_and_fees(
    channel: Literal["web", "pdf"],
) -> None:
    with patch("tests.unit.test_saved_news.outputs", side_effect=incorrectly_dated):
        case = fixture()
    before = case.value.to_bytes(), case.evidence.after.model_dump_json()
    view = read(case, channel)
    assert len(view.events) == 1
    assert view.excluded_events == 1
    assert view.withheld_events == 0
    assert (case.value.to_bytes(), case.evidence.after.model_dump_json()) == before


@pytest.mark.parametrize("field", ["occurred", "planned", "updated"])
def test_reader_dto_and_pdf_label_cannot_publish_invalid_dates(field: str) -> None:
    source = record(text="As of March 4, 2026")
    draft, _ = incorrectly_dated((source,))
    invalid = draft.events[1].occurred
    candidate = event(source, state="reported_occurrence", **{field: invalid})
    with pytest.raises(ValidationError, match="normalization"):
        NewsEventPresentation(
            event=candidate,
            evidence_ids=("e-source",),
            review_status="supported",
            review_reason=EventWording.model_validate(
                words("A review cannot replace the date evidence guard.")
            ),
        )
    assert invalid is not None
    with pytest.raises(EventDateUnavailable, match="normalization"):
        date_label(invalid)


@pytest.mark.parametrize("kind", ["source", "subject", "target", "date_source"])
def test_bad_date_does_not_mask_independent_hard_boundaries(kind: str) -> None:
    source = record()
    other = record(gid="99002", text="Another independently retained record.")
    draft, _ = incorrectly_dated((source,))
    invalid = draft.events[1]
    if kind in ("source", "date_source"):
        assert invalid.occurred is not None
        invalid = invalid.model_copy(
            update={
                "occurred": invalid.occurred.model_copy(
                    update={
                        "quote": NewsEventQuote(
                            record_sha256="f" * 64
                            if kind == "source"
                            else other.sha256,
                            text=other.item.excerpt,
                        )
                    }
                )
            }
        )
    else:
        invalid = invalid.model_copy(
            update={"subject_id": "foreign-subject"}
            if kind == "subject"
            else {"relation": "revision", "related_event_id": "missing-target"}
        )
    with pytest.raises(
        ValueError, match="owner, subject or purpose|same-subject|declared supporting"
    ):
        event_review_input(
            (source, other),
            draft.model_copy(update={"events": (draft.events[0], invalid)}),
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            now=NOW,
        )


def test_all_invalid_dates_stop_before_review_dispatch() -> None:
    records = (record(text="As of March 4, 2026"),)
    draft, _ = incorrectly_dated(records)
    only_invalid = NewsEventDraft(
        events=(draft.events[1],), limitations=draft.limitations
    )
    client = Client((only_invalid,))
    with pytest.raises(ValueError, match="unavailable"):
        run(records, client)
    assert len(client.calls) == 1
