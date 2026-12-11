"""Bounded event review and publication closure; runtime dispatch stays separate."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.event_evidence import (
    MAX_EVENT_RECORDS,
    RetainedEventExcerpt,
    has_official_pages,
)
from game_market_intel.research_reports.event_subjects import EventSubject
from game_market_intel.research_reports.event_wording import (
    EventWording,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_events import (
    NewsEventCandidate,
    build_event_input,
    event_calendar_tokens,
    reviewable_event_candidates,
)
from game_market_intel.research_reports.news_evidence import Identity
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    Key,
    Wording,
    fingerprint,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import NEWS_ITEMS

ReviewCoverage = Literal["complete_for_retained_input", "incomplete"]


class NewsEventDraft(Closed):
    events: tuple[NewsEventCandidate, ...] = Field(max_length=NEWS_ITEMS)
    limitations: Wording


class NewsEventDecision(Closed):
    event_id: Key
    status: Literal["supported", "limited", "reject"]
    reason: EventWording
    checked_record_sha256: tuple[Hash, ...] = Field(
        min_length=1, max_length=MAX_EVENT_RECORDS
    )


class NewsEventReview(Closed):
    decisions: tuple[NewsEventDecision, ...] = Field(max_length=NEWS_ITEMS)
    checked_record_sha256: tuple[Hash, ...] = Field(
        min_length=1, max_length=MAX_EVENT_RECORDS
    )
    coverage: ReviewCoverage
    omitted_record_sha256: tuple[Hash, ...] = Field(max_length=MAX_EVENT_RECORDS)
    limitations: Wording


class NewsSemanticDecision(NewsEventDecision):
    """Separate semantic findings; a limited status never substitutes for these."""

    subject_relevance: Literal["supported", "unsupported", "uncertain"]
    relation_support: Literal["supported", "unsupported", "not_applicable"]
    standalone_supported: bool


class NewsSemanticReview(NewsEventReview):
    version: Literal["news-semantic-review-v1"]
    decisions: tuple[NewsSemanticDecision, ...] = Field(max_length=NEWS_ITEMS)


class NewsRoleReceipt(Closed):
    """Composition receipts; durable dispatched/settled ledger proof is separate."""

    version: Literal["news-agents-v1", "news-agents-v2", "news-agents-v3"] = (
        "news-agents-v1"
    )
    role: Literal["events_researcher", "evidence_reviewer"]
    input_sha256: Hash
    output_sha256: Hash
    evidence_ids: tuple[Key, ...] = Field(min_length=1, max_length=MAX_EVENT_RECORDS)
    status: Literal["completed"] = "completed"


def event_support(
    event: NewsEventCandidate, indexed: dict[str, NewsEventCandidate]
) -> frozenset[str]:
    """Relations depend on both sides, including earlier revision/duplicate links."""
    result: set[str] = set()
    visited: set[str] = set()
    current: NewsEventCandidate | None = event
    while current is not None:
        if current.event_id in visited:
            raise ValueError("Event support contains a relation cycle.")
        visited.add(current.event_id)
        result.update(quote.record_sha256 for quote in current.quotes)
        if current.related_event_id is None:
            current = None
        else:
            current = indexed.get(current.related_event_id)
            if current is None:
                raise ValueError("Event support target is unavailable.")
    return frozenset(result)


def event_review_input(
    records: tuple[RetainedEventExcerpt, ...],
    draft: NewsEventDraft,
    *,
    owner_user_id: str,
    product_request_id: str,
    synthetic: bool,
    now: datetime,
    subjects: tuple[EventSubject, ...] = (),
) -> dict[str, object]:
    selected = reviewable_event_candidates(
        records,
        draft.events,
        owner_user_id=owner_user_id,
        product_request_id=product_request_id,
        synthetic=synthetic,
        now=now,
    )
    visible = build_event_input(
        records,
        owner_user_id=owner_user_id,
        product_request_id=product_request_id,
        synthetic=synthetic,
        now=now,
        subjects=subjects,
    )
    if not visible["records"]:
        raise ValueError("No model-permitted news evidence is available for review.")
    indexed = {event.event_id: event for event in selected}
    return {
        **visible,
        "draft": draft.model_copy(update={"events": selected}).model_dump(mode="json"),
        "required_event_records": {
            event.event_id: sorted(event_support(event, indexed)) for event in selected
        },
    }


class NewsEventArtifact(Closed):
    schema_version: Literal[
        "news-event-artifact-v1", "news-event-artifact-v2", "news-event-artifact-v3"
    ] = "news-event-artifact-v1"
    subjects: tuple[EventSubject, ...] = Field(
        default=(), max_length=6, exclude_if=lambda value: not value
    )
    analysis_id: Key
    owner_user_id: Identity
    product_request_id: Identity
    synthetic: bool
    generated_at: datetime
    records: tuple[RetainedEventExcerpt, ...] = Field(
        min_length=1, max_length=MAX_EVENT_RECORDS
    )
    draft: NewsEventDraft
    review: NewsSemanticReview | NewsEventReview
    # Older strategy receipts fingerprint the original event projection.
    # Omitting this rule on read preserves those inputs and their exact bytes.
    review_number_rule: Literal["quoted-half-price-v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    roles: tuple[NewsRoleReceipt, NewsRoleReceipt]
    _utc = field_validator("generated_at")(utc)

    @property
    def reviewable_events(self) -> tuple[NewsEventCandidate, ...]:
        return reviewable_event_candidates(
            self.records,
            self.draft.events,
            owner_user_id=self.owner_user_id,
            product_request_id=self.product_request_id,
            synthetic=self.synthetic,
            now=self.generated_at,
        )

    @property
    def excluded_candidate_count(self) -> int:
        return len(self.draft.events) - len(self.reviewable_events)

    @property
    def excluded_review_ids(self) -> frozenset[str]:
        """Keep unusable review wording and its dependants out of publication."""
        events = self.reviewable_events
        decisions = {row.event_id: row for row in self.review.decisions}
        excluded: set[str] = set()
        for event in events:
            try:
                reason = decisions[event.event_id].reason
                dates = event_calendar_tokens(event)
                if self.review_number_rule is None:
                    reason.require_bound_numbers(dates)
                else:
                    reason.require_review_numbers(
                        dates, tuple(q.text for q in event.quotes)
                    )
            except ValueError:
                excluded.add(event.event_id)
        while True:
            propagated = excluded | {
                event.event_id for event in events if event.related_event_id in excluded
            }
            if propagated == excluded:
                return frozenset(excluded)
            excluded = propagated

    @property
    def publication_candidates(self) -> tuple[NewsEventCandidate, ...]:
        if not isinstance(self.review, NewsSemanticReview):
            return self.reviewable_events
        from game_market_intel.research_reports.event_semantic_selection import (
            semantic_events,
        )

        return semantic_events(
            self.reviewable_events, self.review.decisions, self.excluded_review_ids
        )

    @property
    def excluded_event_count(self) -> int:
        if isinstance(self.review, NewsSemanticReview):
            return len(self.draft.events) - len(self.publication_candidates)
        excluded = self.excluded_review_ids
        return (
            self.excluded_candidate_count
            + len(excluded)
            + sum(
                row.status == "reject" and row.event_id not in excluded
                for row in self.review.decisions
            )
        )

    @model_validator(mode="after")
    def complete_review(self) -> Self:
        web = has_official_pages(self.records)
        semantic = self.schema_version == "news-event-artifact-v3"
        expected_role = (
            "news-agents-v3"
            if semantic
            else "news-agents-v2"
            if web
            else "news-agents-v1"
        )
        if (
            semantic != bool(self.subjects)
            or (not semantic and self.review_number_rule is not None)
            or semantic != isinstance(self.review, NewsSemanticReview)
            or (
                not semantic
                and self.schema_version
                != ("news-event-artifact-v2" if web else "news-event-artifact-v1")
            )
            or any(role.version != expected_role for role in self.roles)
        ):
            raise ValueError("Event artifact and role versions differ from sources.")
        if len(self.records) != len({record.sha256 for record in self.records}):
            raise ValueError("Duplicate retained news records in the artifact.")
        reviewed = event_review_input(
            self.records,
            self.draft,
            owner_user_id=self.owner_user_id,
            product_request_id=self.product_request_id,
            synthetic=self.synthetic,
            now=self.generated_at,
            subjects=self.subjects,
        )
        indexed = {event.event_id: event for event in self.reviewable_events}
        decisions = {decision.event_id: decision for decision in self.review.decisions}
        eligible = sorted(
            (record for record in self.records if record.use.model_text),
            key=lambda record: record.sha256,
        )
        checked = self.review.checked_record_sha256
        if (
            len(decisions) != len(self.review.decisions)
            or decisions.keys() != indexed.keys()
            or len(set(checked)) != len(checked)
            or set(checked) != {record.sha256 for record in eligible}
        ):
            raise ValueError("Event review does not cover the exact supplied manifest.")
        omissions = self.review.omitted_record_sha256
        if (
            len(set(omissions)) != len(omissions)
            or not set(omissions) <= set(checked)
            or bool(omissions) != (self.review.coverage == "incomplete")
        ):
            raise ValueError("Event review coverage or omission manifest differs.")
        for event in indexed.values():
            checked = decisions[event.event_id].checked_record_sha256
            if len(set(checked)) != len(checked) or set(checked) != event_support(
                event, indexed
            ):
                raise ValueError("Event review omits its event or relation support.")
        visible = build_event_input(
            self.records,
            owner_user_id=self.owner_user_id,
            product_request_id=self.product_request_id,
            synthetic=self.synthetic,
            now=self.generated_at,
            subjects=self.subjects,
        )
        if (
            tuple(role.role for role in self.roles)
            != ("events_researcher", "evidence_reviewer")
            or tuple(role.input_sha256 for role in self.roles)
            != (fingerprint(visible), fingerprint(reviewed))
            or tuple(role.output_sha256 for role in self.roles)
            != (
                fingerprint(self.draft.model_dump(mode="json")),
                fingerprint(self.review.model_dump(mode="json")),
            )
            or any(
                role.evidence_ids != tuple(record.evidence_id for record in eligible)
                for role in self.roles
            )
        ):
            raise ValueError(
                "Event role order, evidence or content fingerprints differ."
            )
        return self


class ReviewedNewsEvent(Closed):
    event: NewsEventCandidate
    review: NewsEventDecision
    review_coverage: ReviewCoverage
    # The draft's permanent review-required flag is not rewritten after review.
    interpretation: Literal["source_reported_event"] = "source_reported_event"
    independent_fact_confirmation: Literal[False] = False


def publishable_events(
    artifact: NewsEventArtifact,
    *,
    owner_user_id: str,
    channel: Literal["web", "pdf", "model"],
    now: datetime,
    check: Callable[[], None],
) -> tuple[ReviewedNewsEvent, ...]:
    """Rejects and permission-incomplete chains cannot reach readers or models.

    This does not save, collect, renew permission, or prove that model dispatch
    actually occurred. The owning product must verify current access/revocation
    and durable role settlement through check before releasing this projection.
    Global model-authored limitations are not emitted: they may discuss records
    excluded from this channel. All original drafts and decisions remain stored.
    """
    utc(now)
    if (
        artifact.owner_user_id != owner_user_id
        or now < artifact.generated_at
        or channel not in ("web", "pdf", "model")
    ):
        raise ValueError("Owned event presentation is unavailable.")
    records = {record.sha256: record for record in artifact.records}
    for record in artifact.records:
        record.require_retained(owner_user_id, now)
    selected = artifact.publication_candidates
    indexed = {event.event_id: event for event in selected}
    original = {event.event_id: event for event in artifact.reviewable_events}
    decisions = {decision.event_id: decision for decision in artifact.review.decisions}
    visible: set[str] = set()
    excluded = artifact.excluded_review_ids
    for event in selected:
        if event.event_id in excluded:
            continue
        # Review reasons may discuss the original relationship. Its original
        # source permissions remain required even if the visible link is removed.
        support = event_support(original[event.event_id], original)
        if decisions[event.event_id].status != "reject" and all(
            (
                records[key].use.model_text
                if channel == "model"
                else records[key].use.display
                if channel == "web"
                else records[key].use.export
            )
            for key in support
        ):
            visible.add(event.event_id)
    # A visible correction must not reveal a rejected or hidden predecessor.
    while True:
        closed = {
            key
            for key in visible
            if indexed[key].related_event_id is None
            or indexed[key].related_event_id in visible
        }
        if closed == visible:
            break
        visible = closed
    check()
    return tuple(
        ReviewedNewsEvent(
            event=event,
            review=decisions[event.event_id],
            review_coverage=artifact.review.coverage,
        )
        for event in selected
        if event.event_id in visible
    )
