"""Owned mixed-event reading without coercing web pages into Steam news.

Callers validate saved custody and accounting before projection. Search titles
remain discovery metadata; publication dates/authors stay unknown. No collection,
model call, mutation, permission renewal or inferred source fee occurs here.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.research_reports.event_absence import SAVED_EVENT_RESULT
from game_market_intel.research_reports.event_evidence import (
    MAX_EVENT_RECORDS,
    RetainedEventExcerpt,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_presentation import (
    NewsEventPresentation,
    NewsEvidencePresentation,
    NewsIdentityGap,
    NewsPresentation,
    NewsSourceCoverage,
    _coverage,
    _evidence,
    present_news,
)
from game_market_intel.research_reports.news_review import (
    ReviewCoverage,
    event_support,
    publishable_events,
)
from game_market_intel.research_reports.official_web_accounting import WebReleaseReason
from game_market_intel.research_reports.official_web_evidence import (
    RetainedOfficialWebExcerpt,
)
from game_market_intel.research_reports.saved_event_review_version import (
    SavedEventReviewVersion,
)
from game_market_intel.research_reports.saved_event_view import (
    SavedEventResult,
    SavedEventView,
)
from game_market_intel.research_reports.saved_news import SavedNewsOutcome
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    Key,
    StrategyEvidence,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_web_request import (
    WEB_EXTRACT_PAGES,
    WEB_SEARCH_RESULTS,
)
from game_market_intel.sources.official_web_source import WebFailure
from game_market_intel.sources.steam_news import NEWS_ITEMS


class WebEventEvidencePresentation(Closed):
    evidence: StrategyEvidence
    publication_id: Key
    source_title: str
    title_origin: Literal["unverified_discovery_metadata"] = (
        "unverified_discovery_metadata"
    )
    source_author: None = None
    feed_name: None = None
    reported_url_kind: Literal["external"] = "external"
    publisher_verified: Literal[False] = False
    published_at: None = None
    locally_truncated: bool
    capture_extent: Literal["provider_extracted_excerpt"] = "provider_extracted_excerpt"


class MixedEventPresentation(NewsEventPresentation):
    evidence_ids: tuple[Key, ...] = Field(min_length=1, max_length=MAX_EVENT_RECORDS)


class WebPageCoverage(Closed):
    ordinal: int = Field(ge=0, lt=WEB_SEARCH_RESULTS)
    state: Literal[
        "extracted",
        "not_returned",
        "provider_failed",
        "invalid_content",
        "conflicting_response",
    ]
    locally_truncated: bool
    evidence_id: Key | None


class WebCollectionCoverage(Closed):
    kind: Literal["search", "extract"]
    state: Literal["finished", "released"]
    failure: WebFailure | None
    release_reason: WebReleaseReason | None
    candidate_count: int | None = Field(ge=0, le=WEB_SEARCH_RESULTS)
    pages: tuple[WebPageCoverage, ...] = Field(max_length=WEB_EXTRACT_PAGES)


class EventPresentation(Closed):
    version: Literal["news-reader-v2"] = "news-reader-v2"
    saved_sha256: Hash
    completed_at: datetime
    state: Literal["reviewed", "no_usable_news_evidence"]
    collection: tuple[NewsSourceCoverage, ...] = Field(max_length=6)
    web_collection: tuple[WebCollectionCoverage, ...] = Field(max_length=2)
    identity_gaps: tuple[NewsIdentityGap, ...] = Field(max_length=6)
    events: tuple[MixedEventPresentation, ...] = Field(max_length=NEWS_ITEMS)
    evidence: tuple[NewsEvidencePresentation | WebEventEvidencePresentation, ...] = (
        Field(max_length=MAX_EVENT_RECORDS)
    )
    review_coverage: ReviewCoverage | None
    excluded_events: int = Field(ge=0, le=NEWS_ITEMS)
    withheld_events: int = Field(ge=0, le=NEWS_ITEMS)


def _web_evidence(
    record: RetainedOfficialWebExcerpt, owner: str, now: datetime
) -> WebEventEvidencePresentation:
    return WebEventEvidencePresentation(
        evidence=record.evidence(owner, now),
        publication_id=record.publication_id,
        source_title=record.page.candidate.title,
        locally_truncated=record.page.locally_truncated,
    )


def _web_coverage(
    view: SavedEventView, records: tuple[RetainedEventExcerpt, ...]
) -> tuple[WebCollectionCoverage, ...]:
    visible = {
        (record.use.binding_sha256, record.page.candidate.ordinal): record.evidence_id
        for record in records
        if isinstance(record, RetainedOfficialWebExcerpt)
    }
    return tuple(
        WebCollectionCoverage(
            kind=row.kind,
            state=row.state,
            failure=row.failure,
            release_reason=row.release_reason,
            candidate_count=row.candidate_count,
            pages=tuple(
                WebPageCoverage(
                    ordinal=page.candidate.ordinal,
                    state=page.status,
                    locally_truncated=page.locally_truncated,
                    evidence_id=visible.get(
                        (row.binding_sha256, page.candidate.ordinal)
                    ),
                )
                for page in row.pages
            ),
        )
        for row in view.web
    )


def present_events(
    value: SavedEventResult | SavedEventReviewVersion,
    *,
    owner_user_id: UUID,
    channel: Literal["web", "pdf"],
    now: datetime,
    check: Callable[[], None],
) -> NewsPresentation | EventPresentation:
    if isinstance(value, SavedNewsOutcome):
        return present_news(
            value, owner_user_id=owner_user_id, channel=channel, now=now, check=check
        )
    utc(now)
    saved = (
        SavedEventReviewVersion.model_validate_json(value.to_bytes())
        if isinstance(value, SavedEventReviewVersion)
        else SAVED_EVENT_RESULT.validate_json(value.to_bytes())
    )
    if (
        saved.context.owner_user_id != owner_user_id
        or now < saved.completed_at
        or channel not in ("web", "pdf")
    ):
        raise ValueError("Owned saved events are unavailable.")
    view = SavedEventView(saved)
    artifact = view.artifact
    owner = str(owner_user_id)
    records: tuple[RetainedEventExcerpt, ...] = ()
    events: tuple[MixedEventPresentation, ...] = ()
    coverage: ReviewCoverage | None = None
    excluded = withheld = 0
    if artifact is not None:
        published = publishable_events(
            artifact, owner_user_id=owner, channel=channel, now=now, check=check
        )
        records = tuple(
            record
            for record in artifact.records
            if (record.use.display if channel == "web" else record.use.export)
        )
        draft = {event.event_id: event for event in artifact.draft.events}
        visible = {row.event.event_id: row.event for row in published}
        ids = {record.sha256: record.evidence_id for record in records}
        events = tuple(
            MixedEventPresentation(
                event=row.event,
                evidence_ids=tuple(
                    ids[key] for key in sorted(event_support(row.event, visible))
                ),
                review_status=row.review.status,
                review_reason=row.review.reason,
                subject_review="named_subject_and_relation"
                if artifact.schema_version == "news-event-artifact-v3"
                else None,
                relation_omitted=(
                    draft[row.event.event_id].relation != row.event.relation
                ),
            )
            for row in published
            if row.review.status != "reject"
        )
        coverage = artifact.review.coverage
        excluded = artifact.excluded_event_count
        withheld = len(artifact.draft.events) - excluded - len(events)
    steam_records = tuple(
        record for record in records if isinstance(record, RetainedNewsExcerpt)
    )
    result = EventPresentation(
        saved_sha256=saved.sha256,
        completed_at=saved.completed_at,
        state="reviewed" if artifact is not None else "no_usable_news_evidence",
        collection=_coverage(view, steam_records),
        web_collection=_web_coverage(view, records),
        identity_gaps=tuple(
            NewsIdentityGap(subject_id=row.subject_id, reason=row.reason)
            for row in view.binding.omissions
        ),
        events=events,
        evidence=tuple(
            _evidence(record, owner, now)
            if isinstance(record, RetainedNewsExcerpt)
            else _web_evidence(record, owner, now)
            for record in records
        ),
        review_coverage=coverage,
        excluded_events=excluded,
        withheld_events=withheld,
    )
    check()
    return result
