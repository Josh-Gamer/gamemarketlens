"""Compare published target statements in two explicitly selected saved reports."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import Field

from game_market_intel.research_reports.event_evidence import MAX_EVENT_RECORDS
from game_market_intel.research_reports.event_presentation import EventPresentation
from game_market_intel.research_reports.event_wording import EventWording
from game_market_intel.research_reports.joint_contract import digest, utc
from game_market_intel.research_reports.market_selection import MarketObservationOrder
from game_market_intel.research_reports.news_events import NewsEventQuote, NewsEventTime
from game_market_intel.research_reports.news_presentation import (
    NewsEventPresentation,
    NewsPresentation,
)
from game_market_intel.research_reports.strategy_contract import Hash, Key
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import NEWS_ITEMS


class EventVersionRef(Closed):
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    original_sha256: Hash
    events_sha256: Hash | None


class EventCitation(Closed):
    event_id: Key
    title: EventWording
    evidence_ids: tuple[Key, ...] = Field(min_length=1, max_length=MAX_EVENT_RECORDS)
    review_status: Literal["supported", "limited"]


class StatementChange(Closed):
    status: Literal[
        "same_statement", "newly_included", "unresolved_match", "not_reobserved"
    ]
    before: EventCitation | None
    after: EventCitation | None


class ReportedRevision(Closed):
    kind: Literal["reported_revision", "reported_plan_date_change"]
    baseline_statement: Key
    update_prior_statement: Key
    update_revising_statement: Key


class EventReportCoverage(Closed):
    version: EventVersionRef
    generated_at: datetime
    state: Literal[
        "reviewed",
        "no_usable_news_evidence",
        "no_verified_news_identity",
        "no_saved_review",
    ]
    review_coverage: Literal["complete_for_retained_input", "incomplete"] | None


class EventComparison(Closed):
    """Citations resolve only against their own pinned report and channel."""

    method: Literal["reviewed-target-statements-v1"] = "reviewed-target-statements-v1"
    baseline: EventReportCoverage
    update: EventReportCoverage
    channel: Literal["web", "pdf"]
    status: Literal["compared", "incomparable_scope", "review_unavailable"]
    statements: tuple[StatementChange, ...] = Field(max_length=2 * NEWS_ITEMS)
    revisions: tuple[ReportedRevision, ...] = Field(max_length=NEWS_ITEMS)


@dataclass(frozen=True, slots=True)
class EventSnapshot:
    version: EventVersionRef
    target_sha256: str
    generated_at: datetime
    channel: Literal["web", "pdf"]
    synthetic: bool | None
    reader: EventPresentation | NewsPresentation | None

    @property
    def coverage(self) -> EventReportCoverage:
        reader = self.reader
        return EventReportCoverage(
            version=self.version,
            generated_at=self.generated_at,
            state=reader.state if reader is not None else "no_saved_review",
            review_coverage=reader.review_coverage if reader is not None else None,
        )


@dataclass(frozen=True, slots=True)
class _Statement:
    row: NewsEventPresentation
    assertion: str
    publications: frozenset[str]

    @property
    def citation(self) -> EventCitation:
        return EventCitation(
            event_id=self.row.event.event_id,
            title=self.row.event.title,
            evidence_ids=self.row.evidence_ids,
            review_status=self.row.review_status,
        )


def _statements(reader: EventPresentation | NewsPresentation) -> list[_Statement]:
    sources = {
        row.evidence.original_sha256: (row.publication_id, row.evidence.source_url)
        for row in reader.evidence
    }

    def anchor(quote: NewsEventQuote) -> tuple[str, str, str]:
        return (*sources[quote.record_sha256], quote.text)

    def time_anchor(value: NewsEventTime | None) -> object:
        if value is None:
            return None
        calendar = value.calendar.model_dump() if value.calendar is not None else None
        return anchor(value.quote), value.expression, calendar

    statements = []
    for row in reader.events:
        event = row.event
        if event.subject_id != "subject-0":
            continue
        quotes = sorted(anchor(quote) for quote in event.quotes)
        dates = [
            time_anchor(value)
            for value in (event.occurred, event.planned, event.updated)
        ]
        assertion = digest(
            [
                event.title.model_dump(),
                event.summary.model_dump(),
                event.state,
                quotes,
                dates,
            ]
        )
        publications = {q[0] for q in quotes}
        for value in (event.occurred, event.planned, event.updated):
            if value is not None:
                publications.add(sources[value.quote.record_sha256][0])
        statements.append(_Statement(row, assertion, frozenset(publications)))
    return statements


def _revisions(
    updated: list[_Statement], matches: dict[str, _Statement], old_counts: Counter[str]
) -> tuple[ReportedRevision, ...]:
    rows = {item.row.event.event_id: item.row for item in updated}
    changes = []
    for item in updated:
        row = item.row
        event = row.event
        previous_id = event.related_event_id
        if event.relation != "revision" or previous_id is None:
            continue
        previous = matches.get(previous_id)
        if previous is None:
            continue
        matched_revision = matches.get(event.event_id)
        if old_counts[item.assertion] and matched_revision is None:
            continue
        if matched_revision is not None:
            old_link = matched_revision.row.event
            if (
                old_link.relation == "revision"
                and old_link.related_event_id == previous.row.event.event_id
            ):
                continue
        prior = rows[previous_id]
        if any(
            part.subject_review is None or part.review_status != "supported"
            for part in (previous.row, prior, row)
        ):
            continue
        old, new = prior.event.planned, event.planned
        date_changed = (
            prior.event.state == event.state == "reported_plan"
            and old is not None
            and new is not None
            and old.calendar is not None
            and new.calendar is not None
            and old.calendar.day is not None
            and new.calendar.day is not None
            and old.calendar != new.calendar
        )
        changes.append(
            ReportedRevision(
                kind="reported_plan_date_change"
                if date_changed
                else "reported_revision",
                baseline_statement=previous.row.event.event_id,
                update_prior_statement=prior.event.event_id,
                update_revising_statement=event.event_id,
            )
        )
    return tuple(changes)


def compare_event_snapshots(
    before: EventSnapshot, after: EventSnapshot, *, channel: Literal["web", "pdf"]
) -> EventComparison:
    for snapshot in (before, after):
        if snapshot.channel != channel:
            raise ValueError("Publication channel differs from the saved projection.")
        utc(snapshot.generated_at)
        seal = snapshot.reader.saved_sha256 if snapshot.reader is not None else None
        if seal != snapshot.version.events_sha256:
            raise ValueError("Event reader differs from the selected version.")
    if before.version.report_id == after.version.report_id:
        raise ValueError("Select a distinct saved report for the update.")
    rows: list[StatementChange] = []
    revisions: tuple[ReportedRevision, ...] = ()
    status: Literal["compared", "incomparable_scope", "review_unavailable"]
    if before.target_sha256 != after.target_sha256 or (
        before.synthetic is not None
        and after.synthetic is not None
        and before.synthetic != after.synthetic
    ):
        status = "incomparable_scope"
    elif before.generated_at >= after.generated_at:
        raise MarketObservationOrder("Select a later original report as the update.")
    elif (
        before.reader is None
        or after.reader is None
        or before.reader.state != "reviewed"
        or after.reader.state != "reviewed"
    ):
        status = "review_unavailable"
    else:
        status = "compared"
        old, new = _statements(before.reader), _statements(after.reader)
        old_counts = Counter(item.assertion for item in old)
        new_counts = Counter(item.assertion for item in new)
        unique = {
            item.assertion: item
            for item in old
            if old_counts[item.assertion] == new_counts[item.assertion] == 1
        }
        publications = {key for item in old for key in item.publications}
        observed_again = {key for item in new for key in item.publications}
        matches = {}
        for item in new:
            earlier = unique.get(item.assertion)
            change: Literal["same_statement", "unresolved_match", "newly_included"]
            if earlier is not None:
                matches[item.row.event.event_id] = earlier
                change = "same_statement"
            elif publications.intersection(item.publications):
                change = "unresolved_match"
            else:
                change = "newly_included"
            rows.append(
                StatementChange(
                    status=change,
                    before=earlier.citation if earlier else None,
                    after=item.citation,
                )
            )
        rows.extend(
            StatementChange(
                status="unresolved_match"
                if observed_again.intersection(item.publications)
                else "not_reobserved",
                before=item.citation,
                after=None,
            )
            for item in old
            if item.assertion not in unique
        )
        unambiguous = [item for item in new if new_counts[item.assertion] == 1]
        revisions = _revisions(unambiguous, matches, old_counts)
    return EventComparison(
        baseline=before.coverage,
        update=after.coverage,
        channel=channel,
        status=status,
        statements=tuple(rows),
        revisions=revisions,
    )
