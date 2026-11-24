"""Saved event comparisons use each report's own authorized evidence and links."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.event_presentation import (
    EventPresentation,
    MixedEventPresentation,
    present_events,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.market_event_changes import (
    EventSnapshot,
    EventVersionRef,
    compare_event_snapshots,
)
from game_market_intel.research_reports.news_events import EventCalendar, NewsEventTime
from game_market_intel.services.owned_news import NewsView, OwnedNewsService

if TYPE_CHECKING:
    from test_event_semantic_saved import semantic_saved
    from test_saved_events import Fixture
else:
    from tests.unit.test_event_semantic_saved import semantic_saved
    from tests.unit.test_saved_events import Fixture


@pytest.fixture(scope="module")
def saved() -> Fixture:
    return semantic_saved(fault="relation_chain")


@pytest.fixture(scope="module")
def reader(saved: Fixture) -> EventPresentation:
    outcome = saved.read()
    view = present_events(
        outcome,
        owner_user_id=outcome.context.owner_user_id,
        channel="web",
        now=outcome.completed_at,
        check=lambda: None,
    )
    assert isinstance(view, EventPresentation)
    return view


def snapshot(reader: EventPresentation, *, later: bool = False) -> EventSnapshot:
    ref = EventVersionRef(
        report_id="report-000000000002" if later else "report-000000000001",
        original_sha256=("b" if later else "a") * 64,
        events_sha256=reader.saved_sha256,
    )
    return EventSnapshot(
        ref,
        "scope",
        reader.completed_at + timedelta(days=int(later)),
        channel="web",
        synthetic=True,
        reader=reader,
    )


def test_local_ids_do_not_pair_unrelated_statements(reader: EventPresentation) -> None:
    first, second, _ = reader.events
    # Same exact statement and source in another report, but new local identifiers.
    quote = first.event.quotes[0]
    new_quote = quote.model_copy(update={"record_sha256": "7" * 64})
    replacement = first.model_copy(
        update={
            "event": first.event.model_copy(
                update={"event_id": second.event.event_id, "quotes": (new_quote,)}
            ),
            "evidence_ids": ("second-report-evidence",),
        }
    )
    evidence = next(
        r for r in reader.evidence if r.evidence.original_sha256 == quote.record_sha256
    )
    new_evidence = evidence.model_copy(
        update={
            "evidence": evidence.evidence.model_copy(
                update={
                    "original_sha256": "7" * 64,
                    "evidence_id": "second-report-evidence",
                }
            )
        }
    )
    left = reader.model_copy(update={"events": (first, second)})
    right = reader.model_copy(
        update={"events": (replacement,), "evidence": (new_evidence,)}
    )
    result = compare_event_snapshots(
        snapshot(left), snapshot(right, later=True), channel="web"
    )
    same, missing = result.statements
    assert same.status == "same_statement" and same.before and same.after
    assert same.before.event_id == first.event.event_id
    assert same.before.evidence_ids == first.evidence_ids
    assert same.after.evidence_ids == ("second-report-evidence",)
    assert missing.status == "not_reobserved" and missing.after is None
    assert not result.revisions


def test_one_publication_and_duplicate_statements_cannot_choose_a_match(
    reader: EventPresentation,
) -> None:
    first, second, _ = reader.events
    ambiguous = first.model_copy(
        update={"event": first.event.model_copy(update={"event_id": "other-statement"})}
    )
    other_subject = second.model_copy(
        update={"event": second.event.model_copy(update={"subject_id": "subject-1"})}
    )
    left = reader.model_copy(update={"events": (first, ambiguous)})
    right = reader.model_copy(update={"events": (first, second, other_subject)})
    result = compare_event_snapshots(
        snapshot(left), snapshot(right, later=True), channel="web"
    )
    assert [row.status for row in result.statements] == [
        "unresolved_match",
        "newly_included",
        "unresolved_match",
        "unresolved_match",
    ]
    assert not result.revisions


def plan(
    row: MixedEventPresentation, event_id: str, day: int
) -> MixedEventPresentation:
    expression = f"2026-11-{day:02d}"
    quote = row.event.quotes[0].model_copy(update={"text": f"Launch on {expression}."})
    when = NewsEventTime(
        quote=quote,
        expression=expression,
        calendar=EventCalendar(year=2026, month=11, day=day),
    )
    event = row.event.model_copy(
        update={
            "event_id": event_id,
            "state": "reported_plan",
            "quotes": (quote,),
            "planned": when,
        }
    )
    return row.model_copy(update={"event": event, "review_status": "supported"})


@pytest.mark.parametrize(
    ("relation", "review", "precise", "expected"),
    [
        ("revision", "supported", True, "reported_plan_date_change"),
        ("revision", "supported", False, "reported_revision"),
        ("revision", "limited", True, None),
        ("duplicate_report", "supported", True, None),
        ("none", "supported", True, None),
    ],
)
def test_only_reviewed_links_to_a_uniquely_matched_prior_plan_are_used(
    reader: EventPresentation,
    relation: str,
    review: str,
    precise: bool,
    expected: str | None,
) -> None:
    old = plan(reader.events[0], "old-plan", 17)
    previous = plan(reader.events[0], "same-plan-new-id", 17)
    revised = plan(reader.events[1], "updated-plan", 23)
    event = revised.event.model_copy(
        update={
            "relation": relation,
            "related_event_id": previous.event.event_id if relation != "none" else None,
            "planned": revised.event.planned if precise else None,
        }
    )
    revised = revised.model_copy(update={"event": event, "review_status": review})
    before = snapshot(reader.model_copy(update={"events": (old,)}))
    after = snapshot(
        reader.model_copy(update={"events": (revised, previous)}), later=True
    )
    result = compare_event_snapshots(before, after, channel="web")
    assert [link.kind for link in result.revisions] == ([expected] if expected else [])
    if result.revisions:
        link = result.revisions[0]
        assert (
            link.baseline_statement,
            link.update_prior_statement,
            link.update_revising_statement,
        ) == ("old-plan", "same-plan-new-id", "updated-plan")


def test_repeated_revision_is_not_a_new_plan_change(reader: EventPresentation) -> None:
    previous = plan(reader.events[0], "prior", 17)
    updated = plan(reader.events[1], "revised", 23)
    event = updated.event.model_copy(
        update={"relation": "revision", "related_event_id": previous.event.event_id}
    )
    revision = updated.model_copy(update={"event": event})
    old = reader.model_copy(update={"events": (previous, revision)})
    new_prior = previous.model_copy(
        update={"event": previous.event.model_copy(update={"event_id": "new-prior"})}
    )
    new_revision = revision.model_copy(
        update={
            "event": event.model_copy(
                update={"event_id": "new-revision", "related_event_id": "new-prior"}
            )
        }
    )
    new = reader.model_copy(update={"events": (new_revision, new_prior)})
    diff = compare_event_snapshots(
        snapshot(old), snapshot(new, later=True), channel="web"
    )
    assert [row.status for row in diff.statements] == ["same_statement"] * 2
    assert diff.revisions == ()
    duplicate = new_revision.model_copy(
        update={
            "event": new_revision.event.model_copy(update={"event_id": "another-id"})
        }
    )
    baseline = snapshot(reader.model_copy(update={"events": (previous,)}))
    update = snapshot(
        reader.model_copy(update={"events": (new_prior, duplicate, new_revision)}),
        later=True,
    )
    assert not compare_event_snapshots(baseline, update, channel="web").revisions


def test_absence_scope_time_and_seals(reader: EventPresentation) -> None:
    before = snapshot(reader)
    empty = reader.model_copy(update={"events": ()})
    after = snapshot(empty, later=True)
    result = compare_event_snapshots(before, after, channel="web")
    assert result.status == "compared" and result.update.state == "reviewed"
    assert all(row.status == "not_reobserved" for row in result.statements)
    absent = replace(
        after,
        reader=None,
        version=after.version.model_copy(update={"events_sha256": None}),
    )
    result = compare_event_snapshots(before, absent, channel="web")
    assert result.status == "review_unavailable" and not result.statements
    assert result.update.state == "no_saved_review"
    for changes in ({"target_sha256": "other-game"}, {"synthetic": False}):
        result = compare_event_snapshots(
            before, replace(after, **changes), channel="web"
        )
        assert result.status == "incomparable_scope" and not result.statements
    with pytest.raises(ValueError, match="later original"):
        compare_event_snapshots(after, before, channel="web")
    with pytest.raises(ValueError, match="Publication channel"):
        compare_event_snapshots(before, after, channel="pdf")
    with pytest.raises(ValueError, match="selected version"):
        compare_event_snapshots(replace(before, reader=None), after, channel="web")


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_owned_results_recheck_both_reports_and_reject_changed_pins(
    saved: Fixture, monkeypatch: pytest.MonkeyPatch, channel: Literal["web", "pdf"]
) -> None:
    outcome = saved.read()
    account = outcome.context.owner_user_id
    raw = saved.evidence.before.original_bytes
    first = EventVersionRef(
        report_id=outcome.original.report_id,
        original_sha256=hashlib.sha256(raw).hexdigest(),
        events_sha256=outcome.sha256,
    )
    now = outcome.completed_at + timedelta(minutes=5)
    original = JointReportExport.model_validate_json(raw)
    # A later saved original for the same game, with no separate C outcome.
    report = original.report.model_copy(
        update={"report_id": "report-000000009999", "generated_at": now}
    )
    later = original.model_copy(update={"report": report})
    raw_update = later.model_dump_json().encode()
    second = EventVersionRef(
        report_id=report.report_id,
        original_sha256=hashlib.sha256(raw_update).hexdigest(),
        events_sha256=None,
    )
    reads: list[str] = []
    views = {
        first.report_id: NewsView(raw, outcome),
        second.report_id: NewsView(raw_update, None),
    }

    historic_run = UUID(int=8181)

    def read(owner: UUID, report_id: str, *, run_id: UUID | None = None) -> NewsView:
        assert owner == account
        reads.append(report_id)
        if run_id is not None:
            assert run_id == historic_run and report_id == first.report_id
            return NewsView(raw, outcome)
        return views[report_id]

    service = OwnedNewsService(Mock(), clock=lambda: now)
    monkeypatch.setattr(service, "read", read)
    checked = Mock()
    result = service.compare_saved_events(
        account, first, second, channel=channel, check=checked
    )
    assert (result.channel, result.status) == (channel, "review_unavailable")
    assert (
        result.baseline.state == "reviewed" and result.update.state == "no_saved_review"
    )
    expected_reads = [first.report_id, second.report_id] * 2
    assert reads == expected_reads
    reads.clear()
    assert (
        service.compare_saved_events(
            account, first.report_id, second.report_id, channel=channel, check=checked
        )
        == result
    )
    assert reads == expected_reads
    assert [call.args[0] for call in checked.call_args_list[-2:]] == [first, second]

    views[first.report_id] = NewsView(raw, None)
    assert (
        service.compare_saved_events(
            account,
            first,
            second,
            channel=channel,
            check=checked,
            archived_runs={first.report_id: historic_run, second.report_id: None},
        )
        == result
    )
    views[first.report_id] = NewsView(raw, outcome)

    # A pinned result still requires current retention rights.
    now = min(
        r.use.retention_until
        for r in outcome.artifact.records
        if r.use.retention_until is not None
    )
    with pytest.raises(ValueError, match="retention"):
        service.compare_saved_events(
            account, first, second, channel=channel, check=checked
        )
    expires_at = now
    now = outcome.completed_at + timedelta(minutes=5)
    reads.clear()

    def expire_before_release(ref: EventVersionRef) -> None:
        nonlocal now
        if len(reads) == 4 and ref == second:
            now = expires_at

    with pytest.raises(ValueError, match="retention"):
        service.compare_saved_events(
            account, first, second, channel=channel, check=expire_before_release
        )
    now = outcome.completed_at + timedelta(minutes=6)

    def revoke(ref: EventVersionRef) -> None:
        if ref.report_id == second.report_id:
            views[first.report_id] = NewsView(raw, None)

    with pytest.raises(ResearchCostUnavailable):
        service.compare_saved_events(
            account, first, second, channel=channel, check=revoke
        )
