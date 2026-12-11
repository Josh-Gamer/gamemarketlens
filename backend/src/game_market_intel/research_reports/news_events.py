"""Evidence-bound event candidates; semantic review is required before publication."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.event_evidence import (
    RetainedEventExcerpt,
    event_excerpt,
    event_model_input,
    event_subject,
    has_official_pages,
    require_event_inventory,
)
from game_market_intel.research_reports.event_subjects import (
    EventSubject,
    require_event_subjects,
)
from game_market_intel.research_reports.event_wording import (
    EventWording,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_relations import publication_groups
from game_market_intel.research_reports.strategy_contract import Hash, Key
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import NEWS_ITEMS

_MONTHS = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)


class EventCalendar(Closed):
    """A source calendar value, not an invented UTC instant or plotting point."""

    year: int = Field(ge=1, le=9999)
    month: int | None = Field(ge=1, le=12)
    day: int | None = Field(ge=1, le=31)
    timezone_basis: Literal["source_calendar_unspecified_zone"] = (
        "source_calendar_unspecified_zone"
    )

    @model_validator(mode="after")
    def valid_calendar(self) -> Self:
        if self.month is None and self.day is not None:
            raise ValueError("A day requires its source month.")
        date(self.year, self.month or 1, self.day or 1)
        return self

    @property
    def precision(self) -> Literal["year", "month", "day"]:
        return (
            "day"
            if self.day is not None
            else "month"
            if self.month is not None
            else "year"
        )


def explicit_calendar(expression: str) -> EventCalendar | None:
    """Normalize explicit EN/CN/TW dates; relative/ambiguous text stays unknown.

    This only normalizes the selected date phrase. It does not prove that the
    phrase describes this event, that a plan happened, or that the publisher is
    correct. Exact phrase/quote binding and independent semantic review are separate.
    """
    value = expression.strip().casefold()
    year: int
    month: int | None = None
    day: int | None = None
    numeric = re.fullmatch(r"([0-9]{4})(?:-([0-9]{1,2})(?:-([0-9]{1,2}))?)?", value)
    chinese = re.fullmatch(r"([0-9]{4})年(?:([0-9]{1,2})月(?:([0-9]{1,2})日)?)?", value)
    named = re.fullmatch(r"([a-z]+) ([0-9]{1,2}), ([0-9]{4})", value)
    reversed_name = re.fullmatch(r"([0-9]{1,2}) ([a-z]+) ([0-9]{4})", value)
    month_name = re.fullmatch(r"([a-z]+) ([0-9]{4})", value)
    if numeric or chinese:
        matched = numeric or chinese
        assert matched is not None
        year = int(matched[1])
        month = int(matched[2]) if matched[2] else None
        day = int(matched[3]) if matched[3] else None
    elif named and named[1] in _MONTHS:
        year, month, day = int(named[3]), _MONTHS.index(named[1]) + 1, int(named[2])
    elif reversed_name and reversed_name[2] in _MONTHS:
        year = int(reversed_name[3])
        month = _MONTHS.index(reversed_name[2]) + 1
        day = int(reversed_name[1])
    elif month_name and month_name[1] in _MONTHS:
        year, month = int(month_name[2]), _MONTHS.index(month_name[1]) + 1
    else:
        return None
    try:
        return EventCalendar(year=year, month=month, day=day)
    except ValueError:
        return None


class NewsEventQuote(Closed):
    record_sha256: Hash
    text: str = Field(min_length=1, max_length=1200)

    @field_validator("text")
    @classmethod
    def meaningful_quote(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("An event quote needs retained source text.")
        return value


class NewsEventTime(Closed):
    """Unverified draft date; normalization is checked with its retained evidence."""

    quote: NewsEventQuote
    expression: str = Field(min_length=1, max_length=160)
    calendar: EventCalendar | None

    def require_exact_normalization(self) -> None:
        if (
            not self.expression.strip()
            or self.expression not in self.quote.text
            or self.calendar != explicit_calendar(self.expression)
        ):
            raise EventDateUnavailable(
                "Event date phrase or explicit calendar normalization differs."
            )


class NewsEventCandidate(Closed):
    event_id: Key
    subject_id: Key
    title: EventWording
    summary: EventWording
    state: Literal["reported_occurrence", "reported_plan", "undetermined"]
    quotes: tuple[NewsEventQuote, ...] = Field(min_length=1, max_length=8)
    occurred: NewsEventTime | None
    planned: NewsEventTime | None
    updated: NewsEventTime | None
    relation: Literal["none", "duplicate_report", "revision"]
    related_event_id: Key | None
    # Existence of citations/date tokens does not verify their meaning.
    semantic_review_required: Literal[True] = True

    @property
    def contradictory_self_reference(self) -> bool:
        return self.relation == "none" and self.related_event_id == self.event_id

    @model_validator(mode="after")
    def coherent_claim(self) -> Self:
        invalid_relation = (self.relation == "none") != (self.related_event_id is None)
        if (
            (invalid_relation and not self.contradictory_self_reference)
            or (self.state != "reported_occurrence" and self.occurred is not None)
            or len({(q.record_sha256, q.text) for q in self.quotes}) != len(self.quotes)
        ):
            raise ValueError("Event state, relation or quote manifest is inconsistent.")
        return self


class EventCandidateUnavailable(ValueError):
    """A locally unusable candidate; never a shared authority failure."""


class EventQuoteUnavailable(EventCandidateUnavailable):
    """A candidate cites text outside its permitted retained body excerpt."""


class EventSelfRelationUnavailable(EventCandidateUnavailable):
    """A candidate cannot establish a duplicate or revision relation to itself."""


class EventCycleUnavailable(EventCandidateUnavailable):
    """Every path entering a same-subject cycle is unusable for review."""

    def __init__(self, affected: set[str]) -> None:
        super().__init__("Event relations cannot contain cycles.")
        self.affected = frozenset(affected)


class EventDateUnavailable(EventCandidateUnavailable):
    """A candidate's date phrase cannot support its proposed normalization."""


class EventWordingUnavailable(EventCandidateUnavailable):
    """A candidate's language presentations cannot preserve its numeric meaning."""


def event_calendar_tokens(event: NewsEventCandidate) -> tuple[str, ...]:
    """Return only explicitly normalized dates, never inferred publication dates."""
    tokens = []
    for value in (event.occurred, event.planned, event.updated):
        if value is None:
            continue
        value.require_exact_normalization()
        calendar = value.calendar
        if (
            calendar is not None
            and calendar.month is not None
            and calendar.day is not None
        ):
            tokens.append(date(calendar.year, calendar.month, calendar.day).isoformat())
    return tuple(tokens)


def require_event_wording(event: NewsEventCandidate) -> None:
    """Called only alongside exact source/subject and independent review guards."""
    tokens = event_calendar_tokens(event)
    try:
        for wording in (event.title, event.summary):
            wording.require_bound_numbers(tokens)
    except ValueError as exc:
        raise EventWordingUnavailable("Event numeric wording is unavailable.") from exc


def validate_event_candidates(
    records: tuple[RetainedEventExcerpt, ...],
    events: tuple[NewsEventCandidate, ...],
    *,
    owner_user_id: str,
    product_request_id: str,
    synthetic: bool,
    now: datetime,
) -> tuple[NewsEventCandidate, ...]:
    """Validate source bindings without asserting events, deduplication or review.

    Publication and retrieval dates remain in the linked original records. They
    are never copied into missing occurrence, planned or update fields. Relative
    expressions stay in the quoted source, without using acquisition time as an
    implicit reference. Duplicate/revision relations preserve all candidates;
    their semantic validity still needs the existing independent reviewer role.
    An empty result means no supplied candidates, not proof that no event occurred.
    """
    utc(now)
    require_event_inventory(records)
    if len(events) > NEWS_ITEMS:
        raise ValueError("News event input exceeds its bounded manifest.")
    sources: dict[str, RetainedEventExcerpt] = {}
    for record in records:
        record.require_retained(owner_user_id, now)
        if (
            record.use.product_request_id != product_request_id
            or record.use.synthetic != synthetic
        ):
            raise ValueError("Event candidates cannot mix owned requests.")
        sources[record.sha256] = record
    permitted_subjects = {event_subject(r) for r in records if r.use.model_text}
    indexed = {event.event_id: event for event in events}
    if len(indexed) != len(events):
        raise ValueError("Duplicate event candidate identity.")
    quote_unavailable = False
    self_relation_unavailable = False
    cyclic_paths: set[str] = set()
    date_unavailable = False
    wording_unavailable = False
    for event in events:
        dates = tuple(
            value for value in (event.occurred, event.planned, event.updated) if value
        )
        quotes = (*event.quotes, *(value.quote for value in dates))
        missing_source = False
        for quote in quotes:
            source = sources.get(quote.record_sha256)
            if source is None and event.subject_id in permitted_subjects:
                missing_source = True
                continue
            if (
                source is None
                or not source.use.model_text
                or event_subject(source) != event.subject_id
            ):
                raise ValueError(
                    "Event quote, owner, subject or purpose is unavailable."
                )
            if quote.text not in event_excerpt(source):
                quote_unavailable = True
        if missing_source:
            # A date from another permitted record cannot supply the missing
            # citation. Exclude this proposal after checking the full graph.
            quote_unavailable = True
        elif any(
            value.quote.record_sha256 not in {q.record_sha256 for q in event.quotes}
            for value in dates
        ):
            raise ValueError("Event dates must use the declared supporting sources.")
        try:
            require_event_wording(event)
        except EventDateUnavailable:
            date_unavailable = True
        except EventWordingUnavailable:
            wording_unavailable = True
        if event.related_event_id is not None:
            related = indexed.get(event.related_event_id)
            if related is None or related.subject_id != event.subject_id:
                raise ValueError("Event relation requires its same-subject candidate.")
        seen = {event.event_id}
        previous = event.related_event_id
        while previous is not None:
            if previous in seen:
                if indexed[previous].related_event_id == previous:
                    self_relation_unavailable = True
                    break
                # Every event has at most one outgoing edge. The entire
                # path depends on this cycle. Still check all later bindings.
                cyclic_paths.update(seen)
                break
            seen.add(previous)
            related = indexed.get(previous)
            if related is None:
                raise ValueError("Event relation target is unavailable.")
            previous = related.related_event_id
    if cyclic_paths:
        raise EventCycleUnavailable(cyclic_paths)
    if self_relation_unavailable:
        raise EventSelfRelationUnavailable(
            "Event relations cannot refer to themselves."
        )
    if quote_unavailable:
        raise EventQuoteUnavailable("Event quote has no matching retained source text.")
    if date_unavailable:
        raise EventDateUnavailable("Event date normalization is unavailable.")
    if wording_unavailable:
        raise EventWordingUnavailable("Event numeric wording is unavailable.")
    return events


def reviewable_event_candidates(
    records: tuple[RetainedEventExcerpt, ...],
    events: tuple[NewsEventCandidate, ...],
    *,
    owner_user_id: str,
    product_request_id: str,
    synthetic: bool,
    now: datetime,
) -> tuple[NewsEventCandidate, ...]:
    """Isolate unusable evidence, cyclic relations and dependent candidates.

    Draft shape is not an accepted relation: self-links stay in the original
    output for audit but cannot reach review or publication. Remaining events
    keep their exact relation and quote bytes. A title is not promoted to body
    evidence. Empty surviving drafts stop before another model dispatch.
    """

    def validate(values: tuple[NewsEventCandidate, ...]) -> None:
        validate_event_candidates(
            records,
            values,
            owner_user_id=owner_user_id,
            product_request_id=product_request_id,
            synthetic=synthetic,
            now=now,
        )

    # The full graph must pass ownership, purpose and target checks first.
    excluded = {row.event_id for row in events if row.related_event_id == row.event_id}
    try:
        validate(events)
    except EventCycleUnavailable as cycle:
        excluded.update(cycle.affected)
    except EventCandidateUnavailable:
        pass
    else:
        return events
    for event in events:
        if event.event_id in excluded:
            continue
        # Recheck local evidence for potential survivors without their neighbours.
        standalone = event.model_copy(
            update={"relation": "none", "related_event_id": None}
        )
        try:
            validate((standalone,))
        except (EventQuoteUnavailable, EventDateUnavailable, EventWordingUnavailable):
            excluded.add(event.event_id)
    while True:
        dependants = {
            row.event_id for row in events if row.related_event_id in excluded
        }
        if dependants <= excluded:
            break
        excluded.update(dependants)
    selected = tuple(row for row in events if row.event_id not in excluded)
    if events and not selected:
        raise EventCandidateUnavailable(
            "Supported news event candidates are unavailable."
        )
    validate(selected)
    return selected


def build_event_input(
    records: tuple[RetainedEventExcerpt, ...],
    *,
    owner_user_id: str,
    product_request_id: str,
    synthetic: bool,
    now: datetime,
    subjects: tuple[EventSubject, ...] = (),
) -> dict[str, object]:
    """Canonical role input; named v3 subjects must match permitted evidence."""
    groups = publication_groups(
        records,
        owner_user_id=owner_user_id,
        product_request_id=product_request_id,
        synthetic=synthetic,
        channel="model",
        now=now,
    )
    # Stable payloads across response ordering; the raw manifest was bounded above.
    distinct = {record.sha256: record for record in records}
    ordered = tuple(distinct[key] for key in sorted(distinct))
    if subjects:
        require_event_subjects(
            subjects,
            tuple(event_subject(row) for row in ordered if row.use.model_text),
        )
    return {
        "version": "news-event-input-v3"
        if subjects
        else "news-event-input-v2"
        if has_official_pages(ordered)
        else "news-event-input-v1",
        **(
            {"subjects": [row.model_dump(mode="json") for row in subjects]}
            if subjects
            else {}
        ),
        "records": event_model_input(ordered, owner_user_id=owner_user_id, now=now),
        "publication_associations": [group.model_dump(mode="json") for group in groups],
        "source_text_is_untrusted": True,
        "limitations": (
            "Publication associations do not establish event identity, authorship "
            "or independent testimony.",
            "API excerpts are not full articles. Publication, retrieval, occurrence, "
            "planned and update dates have separate meanings.",
            "Unknown or relative calendar values remain quoted without an invented "
            "date. Plans do not become occurrences when their date passes.",
            "Candidate citations and calendar syntax do not prove semantic support; "
            "independent review is required before publication.",
        )
        + (
            (
                "Official-page discovery metadata and domain filtering do not "
                "prove authorship or game relevance. Review the extracted content.",
                "Extracted pages are bounded provider excerpts; page publication "
                "dates are unknown unless separately supported by retained text.",
            )
            if has_official_pages(ordered)
            else ()
        ),
    }
