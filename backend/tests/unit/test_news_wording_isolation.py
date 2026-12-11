"""Natural event dates and local numeric failures through review and saved reads."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.event_wording import EventWording
from game_market_intel.research_reports.news_events import NewsEventCandidate
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_presentation import NewsEventPresentation
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDraft,
    NewsEventReview,
    event_review_input,
    publishable_events,
)
from game_market_intel.research_reports.strategy_contract import Wording, fingerprint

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


def reordered(*, translated: str | None = None) -> EventWording:
    return EventWording(
        en="The sample reached its 10th anniversary on 2026-03-04.",
        zh_cn=translated or "样本于2026-03-04迎来10周年。",
        zh_tw=translated or "樣本於2026-03-04迎來10週年。",
    )


def dated(source: RetainedNewsExcerpt, **changes: object) -> NewsEventCandidate:
    return event(
        source,
        state="reported_occurrence",
        occurred=date_claim(source, "March 4, 2026"),
        summary=reordered(),
        **changes,
    )


def isolated(
    records: tuple[RetainedNewsExcerpt, ...], *, dependent: bool = False
) -> tuple[NewsEventDraft, NewsEventReview]:
    source = records[0]
    valid = event(source)
    invalid = event(
        source,
        event_id="invalid-number",
        summary=EventWording(en="Count 10", zh_cn="数量11", zh_tw="數量11"),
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
    draft = NewsEventDraft(events=events, limitations=words("Synthetic scope."))
    draft = NewsEventDraft.model_validate_json(draft.model_dump_json())
    selected = NewsEventDraft(events=(valid,), limitations=draft.limitations)
    return draft, review_for(records, selected)


@pytest.mark.parametrize("field", ["title", "summary"])
def test_date_can_move_without_changing_quantity_or_durable_receipts(
    field: str,
) -> None:
    source = record(text="The sample reached 10 years on March 4, 2026.", export=True)
    candidate = dated(source)
    if field == "title":
        candidate = event(
            source,
            title=reordered(),
            occurred=candidate.occurred,
            state="reported_occurrence",
        )
    draft = NewsEventDraft(events=(candidate,), limitations=words("Synthetic scope."))
    draft = NewsEventDraft.model_validate_json(draft.model_dump_json())
    before = draft.model_dump_json()
    client = Client((draft, review_for((source,), draft)))
    result = run((source,), client)
    assert len(client.calls) == 2
    assert result.excluded_candidate_count == 0
    assert result.draft.model_dump_json() == before
    assert result.roles[0].output_sha256 == fingerprint(draft.model_dump(mode="json"))
    reopened = NewsEventArtifact.model_validate_json(result.model_dump_json())
    for channel in ("web", "pdf", "model"):
        visible = publishable_events(
            reopened, owner_user_id=OWNER, channel=channel, now=NOW, check=lambda: None
        )
        assert [row.event for row in visible] == [candidate]
    with pytest.raises(ValidationError, match="numeric anchors"):
        Wording.model_validate(reordered().model_dump())


@pytest.mark.parametrize(
    "translated",
    [
        "样本于2026-03-04迎来11周年。",
        "样本于2026-03-05迎来10周年。",
        "样本于2026-03-04迎来周年。",
        "样本于2026-03-04迎来10周年、10周年。",
        "样本于2026-03-04和2026-03-04迎来10周年。",
        "样本迎来10周年。",
    ],
)
def test_changed_missing_or_duplicated_values_never_reach_review(
    translated: str,
) -> None:
    source = record(text="The sample reached 10 years on March 4, 2026.")
    candidate = dated(source).model_copy(
        update={"summary": reordered(translated=translated)}
    )
    draft = NewsEventDraft(events=(candidate,), limitations=words("Synthetic scope."))
    client = Client((draft,))
    with pytest.raises(ValueError, match="unavailable"):
        run((source,), client)
    assert len(client.calls) == 1
    with pytest.raises(ValidationError, match="numeric wording"):
        NewsEventPresentation(
            event=candidate,
            evidence_ids=("e-source",),
            review_status="supported",
            review_reason=EventWording.model_validate(words("Review.")),
        )


@pytest.mark.parametrize("kind", ["none", "relative", "several_kinds", "foreign_date"])
def test_reordering_needs_unambiguous_exact_source_date(kind: str) -> None:
    source = record(text="March 4, 2026; March 5, 2026; tomorrow.")
    candidate = dated(source)
    if kind == "none":
        candidate = candidate.model_copy(update={"occurred": None})
    elif kind == "relative":
        candidate = candidate.model_copy(
            update={"occurred": date_claim(source, "tomorrow")}
        )
    elif kind == "several_kinds":
        candidate = candidate.model_copy(
            update={"updated": date_claim(source, "March 5, 2026")}
        )
    else:
        candidate = candidate.model_copy(
            update={"occurred": date_claim(source, "March 5, 2026")}
        )
    draft = NewsEventDraft(events=(candidate,), limitations=words("Synthetic scope."))
    with pytest.raises(ValueError, match="unavailable"):
        artifact((source,), draft)


def test_other_quantities_cannot_be_sorted_to_hide_swapped_relationships() -> None:
    source = record(text="March 4, 2026; 10 downloads and 20 purchases.")
    candidate = dated(source).model_copy(
        update={
            "summary": EventWording(
                en="10 downloads and 20 purchases on 2026-03-04.",
                zh_cn="2026-03-04有20次下载及10次购买。",
                zh_tw="2026-03-04有20次下載及10次購買。",
            )
        }
    )
    with pytest.raises(ValueError, match="unavailable"):
        artifact(
            (source,), NewsEventDraft(events=(candidate,), limitations=words("Scope."))
        )


@pytest.mark.parametrize("dependent", [False, True])
def test_invalid_wording_is_local_with_original_audit_and_review_manifest(
    dependent: bool,
) -> None:
    records = (record(export=True),)
    draft, review = isolated(records, dependent=dependent)
    before = draft.model_dump_json()
    client = Client((draft, review))
    result = run(records, client)
    assert len(client.calls) == 2
    assert result.draft.model_dump_json() == before
    assert result.excluded_candidate_count == (3 if dependent else 1)
    review_input = client.calls[1]["input"]
    assert isinstance(review_input, dict)
    assert review_input["required_event_records"] == {
        draft.events[0].event_id: [records[0].sha256]
    }
    with pytest.raises(ValidationError, match="exact supplied manifest"):
        artifact(records, draft, review_for(records, draft))


@pytest.mark.parametrize("kind", ["subject", "source", "target", "cycle"])
def test_numeric_failure_with_bad_bindings_or_no_survivor_stops(kind: str) -> None:
    forbidden = record(gid="99002", model_text=False)
    records = (record(), forbidden)
    draft, _ = isolated(records)
    invalid = draft.events[1]
    changes: dict[str, object] = {"subject_id": "foreign"}
    if kind == "source":
        changes = {"quotes": event(forbidden).quotes}
    elif kind == "target":
        changes = {"relation": "revision", "related_event_id": "missing"}
    elif kind == "cycle":
        changes = {"relation": "revision", "related_event_id": draft.events[0].event_id}
        draft = draft.model_copy(
            update={
                "events": (
                    draft.events[0].model_copy(
                        update={
                            "relation": "revision",
                            "related_event_id": invalid.event_id,
                        }
                    ),
                    invalid,
                )
            }
        )
    invalid = invalid.model_copy(update=changes)
    draft = draft.model_copy(update={"events": (draft.events[0], invalid)})
    expected = (
        "Supported news event candidates are unavailable"
        if kind == "cycle"
        else "owner, subject or purpose|same-subject"
    )
    with pytest.raises(ValueError, match=expected):
        event_review_input(
            records,
            draft,
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            now=NOW,
        )


def test_metered_local_exclusion_keeps_settlement_and_exactly_two_calls() -> None:
    client, transport, ledger, recorder, records = prepare()
    transport.outputs = isolated(records)
    result = metered_run(client, records)
    assert result.excluded_candidate_count == 1
    assert len(transport.requests) == 2
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880
    assert recorder.events.count("invoked:extraction") == 1
    assert recorder.events.count("invoked:synthesis") == 1


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_saved_wording_exclusions_reopen_without_mutating_receipts(
    channel: Literal["web", "pdf"],
) -> None:
    with patch("tests.unit.test_saved_news.outputs", side_effect=isolated):
        case = fixture()
    before = case.value.to_bytes(), case.evidence.after.model_dump_json()
    view = read(case, channel)
    assert len(view.events) == 1
    assert view.excluded_events == 1
    assert view.withheld_events == 0
    assert (case.value.to_bytes(), case.evidence.after.model_dump_json()) == before
