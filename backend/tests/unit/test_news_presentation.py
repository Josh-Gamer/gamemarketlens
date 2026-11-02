"""Saved C reader checks use sealed synthetic records and no provider calls."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from uuid import UUID

import pytest

from game_market_intel.research_reports.news_evidence import (
    NewsExcerptUse,
    RetainedNewsExcerpt,
)
from game_market_intel.research_reports.news_plan import PlannedNewsSource
from game_market_intel.research_reports.news_presentation import (
    NewsPresentation,
    present_news,
)
from game_market_intel.research_reports.news_review import (
    NewsEventDraft,
    NewsEventReview,
)
from game_market_intel.research_reports.saved_news import ReviewedSavedNews
from game_market_intel.sources.steam_news import SteamNewsSnapshot

if TYPE_CHECKING:
    import test_saved_news as saved_fixture
    from test_news_collection_completion import snapshot
    from test_news_events import date_claim, event, words
    from test_news_review import review_for
    from test_saved_news import Fixture
else:
    from tests.unit import test_saved_news as saved_fixture
    from tests.unit.test_news_collection_completion import snapshot
    from tests.unit.test_news_events import date_claim, event, words
    from tests.unit.test_news_review import review_for
    from tests.unit.test_saved_news import Fixture


def read(case: Fixture, channel: Literal["web", "pdf"] = "web") -> NewsPresentation:
    now = case.value.completed_at + timedelta(days=1)
    saved = case.value.validate_read(
        case.canonical,
        context=case.evidence.context,
        seal=case.seal(),
        attempt=case.evidence.after,
        model_completion=case.evidence.model_completion,
        now=now,
    )
    return present_news(
        saved,
        owner_user_id=saved.owner_user_id,
        channel=channel,
        now=now,
        check=lambda: None,
    )


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_one_source_failure_keeps_other_events_after_execution_expiry(
    channel: Literal["web", "pdf"],
) -> None:
    case = saved_fixture.fixture(source_failure=True)
    before = case.value.to_bytes(), case.evidence.after.model_dump_json()
    reader = read(case, channel)
    assert reader.state == "reviewed"
    assert len(reader.events) == len(reader.evidence) == 1
    failed, received = reader.collection
    assert (failed.state, failed.reason, failed.permitted_excerpt_count) == (
        "failed",
        "news_upstream",
        None,
    )
    assert failed.visible_excerpt_count == 0
    assert received.state == "received" and received.permitted_excerpt_count == 1
    assert received.visible_excerpt_count == 1
    assert reader.events[0].event.subject_id == received.subject_id
    assert reader.events[0].evidence_ids == (reader.evidence[0].evidence.evidence_id,)
    assert reader.events[0].event.occurred is None
    assert reader.events[0].event.planned is None
    source = reader.evidence[0]
    assert source.published_at < source.evidence.retrieved_at
    assert source.reported_url_kind == "external" and not source.publisher_verified
    assert source.capture_extent == "bounded_projection_only"
    assert source.evidence.reading_extent == "bounded_excerpt"
    assert reader.excluded_events == reader.withheld_events == 0
    assert before == (case.value.to_bytes(), case.evidence.after.model_dump_json())
    assert NewsPresentation.model_validate_json(reader.model_dump_json()) == reader


@pytest.mark.parametrize("kind", ["empty", "identity"])
def test_absence_explains_scope_without_claiming_no_event_happened(
    kind: Literal["empty", "identity"],
) -> None:
    case = saved_fixture.fixture(kind, source_failure=kind == "empty")
    reader = read(case)
    assert not reader.events and not reader.evidence
    assert reader.review_coverage is None
    if kind == "empty":
        assert reader.state == "no_usable_news_evidence"
        assert [row.state for row in reader.collection] == ["failed", "received"]
        assert reader.collection[1].permitted_excerpt_count == 0
    else:
        assert reader.state == "no_verified_news_identity"
        assert not reader.collection and reader.identity_gaps
        assert reader.identity_gaps[0].reason == "missing_steam_identity"
    assert case.evidence.model_completion is None
    assert all(row.state == "no_evidence" for row in case.evidence.after.stages[2:4])


@pytest.mark.parametrize("field,denied", [("display", "web"), ("export", "pdf")])
def test_channel_permission_hides_content_without_rewriting_source_outcome(
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    denied: Literal["web", "pdf"],
) -> None:
    def use(**values: object) -> NewsExcerptUse:
        values[field] = False
        return NewsExcerptUse.model_validate(values)

    monkeypatch.setattr(saved_fixture, "NewsExcerptUse", use)
    case = saved_fixture.fixture()
    hidden = read(case, denied)
    visible = read(case, "pdf" if denied == "web" else "web")
    assert hidden.events == ()
    assert hidden.evidence == ()
    assert hidden.state == "reviewed" and hidden.withheld_events == 1
    assert hidden.collection[0].permitted_excerpt_count == 1
    assert hidden.collection[0].visible_excerpt_count == 0
    assert len(visible.events) == len(visible.evidence) == 1
    assert isinstance(case.value.outcome, ReviewedSavedNews)
    raw = hidden.model_dump_json()
    retained = case.value.outcome.artifact.records[0]
    assert isinstance(retained, RetainedNewsExcerpt)
    assert retained.item.excerpt not in raw
    assert case.value.outcome.artifact.draft.events[0].title.en not in raw


def dated_fixture(monkeypatch: pytest.MonkeyPatch, *, reject: bool) -> Fixture:
    def with_dates(
        source: PlannedNewsSource, *, feed: str | None = None
    ) -> SteamNewsSnapshot:
        captured = snapshot(source, feed=feed)
        data = captured.model_dump()
        for row in data["items"]:
            text = "Planned for 2030-02. Revised next month."
            row.update(
                excerpt=text,
                excerpt_sha256=hashlib.sha256(text.encode()).hexdigest(),
                received_content_sha256=hashlib.sha256(text.encode()).hexdigest(),
                received_characters=len(text),
            )
        return SteamNewsSnapshot.model_validate(data)

    def outputs(records: tuple[RetainedNewsExcerpt, ...]) -> tuple[object, ...]:
        source = records[0]
        first = event(
            source,
            state="reported_plan",
            planned=date_claim(source, "2030-02"),
        )
        second = event(
            source,
            event_id="event-two",
            state="reported_plan",
            planned=date_claim(source, "next month"),
            relation="revision",
            related_event_id=first.event_id,
        )
        third = event(
            source,
            event_id="event-three",
            relation="duplicate_report",
            related_event_id=first.event_id,
        )
        draft = NewsEventDraft(
            events=(first, second, third),
            limitations=words("GLOBAL-DRAFT-NOT-FOR-READERS"),
        )
        review = review_for(records, draft).model_dump()
        review["limitations"] = words("GLOBAL-REVIEW-NOT-FOR-READERS")
        if reject:
            review["decisions"][0]["status"] = "reject"
        return draft, NewsEventReview.model_validate(review)

    monkeypatch.setattr(saved_fixture, "snapshot", with_dates)
    monkeypatch.setattr(saved_fixture, "outputs", outputs)
    return saved_fixture.fixture()


def test_dates_and_relations_keep_precision_and_do_not_invent_occurrence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = dated_fixture(monkeypatch, reject=False)
    result = read(case)
    first, revision, duplicate = result.events
    assert first.event.planned and first.event.planned.calendar
    assert first.event.planned.calendar.precision == "month"
    assert first.event.planned.calendar.day is None
    assert revision.event.planned and revision.event.planned.calendar is None
    assert revision.event.planned.expression == "next month"
    assert revision.event.relation == "revision"
    assert duplicate.event.relation == "duplicate_report"
    assert all(row.event.occurred is None for row in result.events)
    assert all(not row.independent_fact_confirmation for row in result.events)
    assert len(result.evidence) == 1  # Shared publication is not independent support.
    assert "GLOBAL-" not in result.model_dump_json()
    assert result.saved_sha256 == hashlib.sha256(case.value.to_bytes()).hexdigest()


def test_rejected_predecessor_keeps_valid_sources_but_not_its_dependent_claims(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = dated_fixture(monkeypatch, reject=True)
    result = read(case)
    assert result.state == "reviewed" and result.events == ()
    assert len(result.evidence) == 1
    assert result.excluded_events == 1 and result.withheld_events == 2
    assert isinstance(case.value.outcome, ReviewedSavedNews)
    assert len(case.value.outcome.artifact.draft.events) == 3


@pytest.mark.parametrize("kind", ["reviewed", "empty", "identity"])
def test_access_revocation_blocks_release_even_for_absence(
    kind: Literal["reviewed", "empty", "identity"],
) -> None:
    case = saved_fixture.fixture(kind)

    def denied() -> None:
        raise PermissionError("Synthetic account revocation.")

    with pytest.raises(PermissionError, match="revocation"):
        present_news(
            case.value,
            owner_user_id=case.value.owner_user_id,
            channel="web",
            now=case.value.completed_at,
            check=denied,
        )


@pytest.mark.parametrize("kind", ["transport_failure", "queue_omission"])
def test_source_wait_expiry_keeps_valid_event_and_distinguishes_nondispatch(
    kind: Literal["transport_failure", "queue_omission"],
) -> None:
    case = saved_fixture.fixture(source_failure=True)
    data = case.value.model_dump()
    first = data["collection"][0]
    first["observation"] = None
    first["state"] = "settled" if kind == "transport_failure" else "released"
    first["spent_usd_nano"] = 0 if kind == "transport_failure" else None
    first["outcome"] = {
        "kind": kind,
        "reason": "news_timeout"
        if kind == "transport_failure"
        else "source_wait_expired",
    }
    saved = type(case.value).model_validate(data)
    case = replace(
        case,
        value=saved,
        evidence=replace(case.evidence, collection=saved.collection),
    )
    reader = read(case)
    assert len(reader.events) == 1
    assert reader.collection[0].state == (
        "failed" if kind == "transport_failure" else "not_started"
    )
    assert reader.collection[0].reason == first["outcome"]["reason"]
    assert reader.collection[0].permitted_excerpt_count is None
    assert reader.collection[1].visible_excerpt_count == 1


def test_revocation_after_event_selection_still_prevents_output() -> None:
    case = saved_fixture.fixture()
    checks = []

    def guard() -> None:
        checks.append(True)
        if len(checks) == 2:
            raise PermissionError("Synthetic late revocation.")

    with pytest.raises(PermissionError, match="late revocation"):
        present_news(
            case.value,
            owner_user_id=case.value.owner_user_id,
            channel="web",
            now=case.value.completed_at,
            check=guard,
        )
    assert len(checks) == 2


def test_wrong_owner_and_external_custody_expiry_remain_refusals() -> None:
    case = saved_fixture.fixture(ongoing=False)
    with pytest.raises(ValueError, match="Owned saved news"):
        present_news(
            case.value,
            owner_user_id=UUID(int=999),
            channel="web",
            now=case.value.completed_at,
            check=lambda: None,
        )
    assert isinstance(case.value.outcome, ReviewedSavedNews)
    end = case.value.outcome.artifact.records[0].use.retention_until
    assert end is not None
    with pytest.raises(ValueError, match="retention"):
        present_news(
            case.value,
            owner_user_id=case.value.owner_user_id,
            channel="pdf",
            now=end,
            check=lambda: None,
        )
