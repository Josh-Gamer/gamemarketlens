"""Owned saved C results for readers, independent of later strategy success.

The owning read service must validate the durable snapshot and current access.
This pure projection never collects, regenerates, renews custody or settles fees.
Web and PDF use the same structure with their own exact-item use permissions.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.research_reports.event_wording import EventWording
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_collection_completion import (
    NewsFailureOutcome,
    NewsProjectionOutcome,
    NewsQueueOmission,
    NewsQueueOutcome,
    NewsTransportOutcome,
    OrdinaryNewsFailure,
)
from game_market_intel.research_reports.news_events import (
    NewsEventCandidate,
    event_calendar_tokens,
    require_event_wording,
)
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_review import (
    ReviewCoverage,
    event_support,
    publishable_events,
)
from game_market_intel.research_reports.saved_event_view import SavedEventView
from game_market_intel.research_reports.saved_news import (
    ReviewedSavedNews,
    SavedNewsOutcome,
)
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    Key,
    StrategyEvidence,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import NEWS_ITEMS


class NewsSourceCoverage(Closed):
    subject_id: Key
    steam_app_id: int
    publication_window_start: datetime
    publication_window_end: datetime
    requested_items: int
    state: Literal["received", "failed", "not_started"]
    reason: OrdinaryNewsFailure | NewsQueueOmission | None
    # Count means eligible retained excerpts, never all news or real-world events.
    permitted_excerpt_count: int | None
    visible_excerpt_count: int


class NewsIdentityGap(Closed):
    subject_id: Key
    reason: str = Field(min_length=1, max_length=80)


class NewsEvidencePresentation(Closed):
    evidence: StrategyEvidence
    publication_id: Key
    source_title: str
    source_author: str
    feed_name: str
    reported_url_kind: Literal["internal", "external"]
    publisher_verified: Literal[False] = False
    published_at: datetime
    locally_truncated: bool
    capture_extent: Literal["bounded_projection_only"] = "bounded_projection_only"


class NewsEventPresentation(Closed):
    event: NewsEventCandidate
    evidence_ids: tuple[Key, ...] = Field(min_length=1, max_length=NEWS_ITEMS)
    review_status: Literal["supported", "limited"]
    review_reason: EventWording
    interpretation: Literal["source_reported_event"] = "source_reported_event"
    independent_fact_confirmation: Literal[False] = False
    subject_review: Literal["named_subject_and_relation"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    relation_omitted: bool = Field(default=False, exclude_if=lambda value: not value)

    @model_validator(mode="after")
    def verified_event_wording(self) -> Self:
        require_event_wording(self.event)
        self.review_reason.require_review_numbers(
            event_calendar_tokens(self.event), tuple(q.text for q in self.event.quotes)
        )
        if self.relation_omitted and (
            self.subject_review is None or self.event.relation != "none"
        ):
            raise ValueError("An omitted relation requires explicit semantic review.")
        return self


class NewsPresentation(Closed):
    version: Literal["news-reader-v1"] = "news-reader-v1"
    saved_sha256: Hash
    completed_at: datetime
    state: Literal["reviewed", "no_usable_news_evidence", "no_verified_news_identity"]
    collection: tuple[NewsSourceCoverage, ...] = Field(max_length=6)
    identity_gaps: tuple[NewsIdentityGap, ...] = Field(max_length=6)
    events: tuple[NewsEventPresentation, ...] = Field(max_length=NEWS_ITEMS)
    evidence: tuple[NewsEvidencePresentation, ...] = Field(max_length=NEWS_ITEMS)
    review_coverage: ReviewCoverage | None
    excluded_events: int = Field(ge=0, le=NEWS_ITEMS)
    withheld_events: int = Field(ge=0, le=NEWS_ITEMS)


def _evidence(
    record: RetainedNewsExcerpt, owner: str, now: datetime
) -> NewsEvidencePresentation:
    return NewsEvidencePresentation(
        evidence=record.evidence(owner, now),
        publication_id=record.publication_id,
        source_title=record.item.title,
        source_author=record.item.author,
        feed_name=record.item.feed_name,
        reported_url_kind=record.item.reported_url_kind,
        published_at=record.item.published_at,
        locally_truncated=record.item.locally_truncated,
    )


def _coverage(
    saved: SavedNewsOutcome | SavedEventView, records: tuple[RetainedNewsExcerpt, ...]
) -> tuple[NewsSourceCoverage, ...]:
    sources = saved.binding.plan.sources if saved.binding.plan else ()
    result = []
    for source, receipt in zip(sources, saved.collection, strict=True):
        outcome = receipt.outcome
        if isinstance(outcome, NewsProjectionOutcome):
            state: Literal["received", "failed", "not_started"] = "received"
            reason: OrdinaryNewsFailure | NewsQueueOmission | None = None
            count: int | None = outcome.permitted_items
        elif isinstance(outcome, (NewsFailureOutcome, NewsTransportOutcome)):
            state, reason, count = "failed", outcome.reason, None
        elif isinstance(outcome, NewsQueueOutcome):
            state, reason, count = "not_started", outcome.reason, None
        else:
            raise ValueError("Saved source completion is unavailable.")
        result.append(
            NewsSourceCoverage(
                subject_id=source.request.subject_id,
                steam_app_id=source.request.steam_app_id,
                publication_window_start=source.request.window_start,
                publication_window_end=source.request.window_end,
                requested_items=source.request.count,
                state=state,
                reason=reason,
                permitted_excerpt_count=count,
                visible_excerpt_count=sum(
                    record.request == source.request for record in records
                ),
            )
        )
    return tuple(result)


def present_news(
    value: SavedNewsOutcome,
    *,
    owner_user_id: UUID,
    channel: Literal["web", "pdf"],
    now: datetime,
    check: Callable[[], None],
) -> NewsPresentation:
    """Project a validated owned snapshot, then recheck access before release.

    Execution deadlines are historical: they do not expire a saved report.
    External custody, exact-item display/export permission and current access
    remain independent guards. Publication and retrieval dates never fill an
    absent event occurrence/plan/update date. Global model-authored limitations
    are excluded because they may discuss material withheld from this channel.
    """
    utc(now)
    saved = SavedNewsOutcome.model_validate_json(value.to_bytes())
    if (
        saved.owner_user_id != owner_user_id
        or now < saved.completed_at
        or channel not in ("web", "pdf")
    ):
        raise ValueError("Owned saved news is unavailable.")
    outcome = saved.outcome
    owner = str(owner_user_id)
    records: tuple[RetainedNewsExcerpt, ...] = ()
    events: tuple[NewsEventPresentation, ...] = ()
    coverage: ReviewCoverage | None = None
    excluded = withheld = 0
    if isinstance(outcome, ReviewedSavedNews):
        artifact = outcome.artifact
        published = publishable_events(
            artifact, owner_user_id=owner, channel=channel, now=now, check=check
        )
        records = tuple(
            record
            for record in outcome.records
            if (record.use.display if channel == "web" else record.use.export)
        )
        indexed = {event.event_id: event for event in artifact.draft.events}
        ids = {record.sha256: record.evidence_id for record in records}
        events = tuple(
            NewsEventPresentation(
                event=row.event,
                evidence_ids=tuple(
                    ids[key] for key in sorted(event_support(row.event, indexed))
                ),
                review_status=row.review.status,
                review_reason=row.review.reason,
            )
            for row in published
            if row.review.status != "reject"
        )
        coverage = artifact.review.coverage
        excluded = artifact.excluded_event_count
        withheld = len(artifact.draft.events) - excluded - len(events)
        state: Literal[
            "reviewed", "no_usable_news_evidence", "no_verified_news_identity"
        ] = "reviewed"
    else:
        state = outcome.proof.reason
    projection = NewsPresentation(
        saved_sha256=saved.sha256,
        completed_at=saved.completed_at,
        state=state,
        collection=_coverage(saved, records),
        identity_gaps=tuple(
            NewsIdentityGap(subject_id=row.subject_id, reason=row.reason)
            for row in saved.binding.omissions
        ),
        events=events,
        evidence=tuple(_evidence(record, owner, now) for record in records),
        review_coverage=coverage,
        excluded_events=excluded,
        withheld_events=withheld,
    )
    check()
    return projection
