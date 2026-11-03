"""Original synthetic event/date claims remain candidates until semantic review."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.news_events import (
    EventCalendar,
    EventDateUnavailable,
    NewsEventCandidate,
    NewsEventQuote,
    NewsEventTime,
    build_event_input,
    explicit_calendar,
    validate_event_candidates,
)
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.strategy_contract import Wording

if TYPE_CHECKING:
    from test_news_evidence import NOW, OTHER, OWNER, REQUEST
    from test_news_relations import record
else:
    from tests.unit.test_news_evidence import NOW, OTHER, OWNER, REQUEST
    from tests.unit.test_news_relations import record


def words(text: str) -> Wording:
    return Wording(en=text, zh_cn=text, zh_tw=text)


def event(source: RetainedNewsExcerpt, /, **changes: object) -> NewsEventCandidate:
    value: dict[str, object] = {
        "event_id": "event-one",
        "subject_id": source.request.subject_id,
        "title": words("Synthetic candidate"),
        "summary": words("The source reports a development; review is required."),
        "state": "undetermined",
        "quotes": (
            NewsEventQuote(record_sha256=source.sha256, text=source.item.excerpt),
        ),
        "occurred": None,
        "planned": None,
        "updated": None,
        "relation": "none",
        "related_event_id": None,
    }
    value.update(changes)
    return NewsEventCandidate.model_validate(value)


def date_claim(source: RetainedNewsExcerpt, expression: str) -> NewsEventTime:
    return NewsEventTime(
        quote=NewsEventQuote(record_sha256=source.sha256, text=source.item.excerpt),
        expression=expression,
        calendar=explicit_calendar(expression),
    )


def validate(
    records: tuple[RetainedNewsExcerpt, ...],
    events: tuple[NewsEventCandidate, ...],
    now: datetime = NOW,
) -> tuple[NewsEventCandidate, ...]:
    return validate_event_candidates(
        records,
        events,
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=now,
    )


@pytest.mark.parametrize(
    "text, parts, precision",
    [
        ("2030", (2030, None, None), "year"),
        ("2030-2", (2030, 2, None), "month"),
        ("2030-02-06", (2030, 2, 6), "day"),
        ("2030年", (2030, None, None), "year"),
        ("2030年2月", (2030, 2, None), "month"),
        ("2030年2月6日", (2030, 2, 6), "day"),
        ("February 6, 2030", (2030, 2, 6), "day"),
        ("6 February 2030", (2030, 2, 6), "day"),
        (" February 2030 ", (2030, 2, None), "month"),
        ("2028-02-29", (2028, 2, 29), "day"),
    ],
    ids=[
        "year",
        "month",
        "day",
        "cn-year",
        "cn-month",
        "cn-day",
        "en-day",
        "en-reversed",
        "en-month",
        "leap-day",
    ],
)
def test_explicit_calendar_preserves_precision(
    text: str, parts: tuple[int, int | None, int | None], precision: str
) -> None:
    result = explicit_calendar(text)
    assert result is not None
    assert (result.year, result.month, result.day) == parts
    assert result.precision == precision
    assert result.timezone_basis == "source_calendar_unspecified_zone"


@pytest.mark.parametrize(
    "text",
    [
        "next month",
        "tomorrow",
        "下个月",
        "下個月",
        "02/06/2030",
        "2030-02-29",
        "2030-13",
        "0000",
        "2030-02-06T00:00:00Z",
        "February 30, 2030",
    ],
    ids=[
        "relative-month",
        "relative-day",
        "cn-relative",
        "tw-relative",
        "ambiguous",
        "invalid-leap",
        "invalid-month",
        "invalid-year",
        "instant",
        "invalid-en",
    ],
)
def test_unknown_ambiguous_or_invalid_calendar_is_not_guessed(text: str) -> None:
    assert explicit_calendar(text) is None


def test_calendar_rejects_impossible_parts() -> None:
    with pytest.raises(ValidationError):
        EventCalendar(year=2030, month=None, day=3)
    with pytest.raises(ValidationError):
        EventCalendar(year=2030, month=2, day=29)


def test_dates_are_not_invented_from_publication_or_retrieval() -> None:
    source = record(text="A synthetic change is discussed without an event date.")
    draft = event(source)
    assert validate((source,), (draft,)) == (draft,)
    assert draft.occurred is draft.planned is draft.updated is None
    assert draft.semantic_review_required
    assert source.item.published_at != source.retrieved_at


def test_future_plan_is_allowed_without_claiming_occurrence() -> None:
    source = record(text="The expansion is planned for February 2030.")
    planned = date_claim(source, "February 2030")
    draft = event(source, state="reported_plan", planned=planned)
    validate((source,), (draft,))
    assert draft.planned is not None and draft.planned.calendar is not None
    assert draft.planned.calendar.precision == "month"
    assert draft.planned.calendar.day is None and draft.occurred is None


def test_undated_plan_does_not_require_an_invented_date_phrase() -> None:
    source = record(text="We intend to release an expansion, with no date announced.")
    draft = event(source, state="reported_plan")
    assert validate((source,), (draft,)) == (draft,)
    assert draft.planned is None and draft.occurred is None


def test_passed_plan_date_does_not_automatically_become_an_occurrence() -> None:
    source = record(text="A release was planned for January 2029.")
    draft = event(
        source, state="reported_plan", planned=date_claim(source, "January 2029")
    )
    validate((source,), (draft,), now=NOW + timedelta(days=1))
    assert draft.state == "reported_plan" and draft.occurred is None


def test_relative_date_stays_quoted_without_a_false_calendar_anchor() -> None:
    source = record(text="A release is planned next month.")
    draft = event(
        source, state="reported_plan", planned=date_claim(source, "next month")
    )
    validate((source,), (draft,))
    assert draft.planned is not None and draft.planned.calendar is None
    assert draft.planned.expression == "next month"


def test_known_occurrence_and_update_are_separate_source_claims() -> None:
    source = record(text="Released January 5, 2030. Correction posted January 8, 2030.")
    draft = event(
        source,
        state="reported_occurrence",
        occurred=date_claim(source, "January 5, 2030"),
        updated=date_claim(source, "January 8, 2030"),
    )
    validate((source,), (draft,))
    assert draft.occurred is not None and draft.updated is not None
    assert draft.occurred.calendar != draft.updated.calendar
    assert draft.semantic_review_required


def test_date_binding_rejects_omitted_or_guessed_normalization() -> None:
    source = record(text="Released January 5, 2030. Another release is next month.")
    quote = NewsEventQuote(record_sha256=source.sha256, text=source.item.excerpt)
    for expression, calendar in (
        ("January 5, 2030", None),
        ("next month", EventCalendar(year=2030, month=2, day=None)),
        ("February 6, 2030", EventCalendar(year=2030, month=2, day=6)),
        (" ", None),
    ):
        when = NewsEventTime(quote=quote, expression=expression, calendar=calendar)
        candidate = event(source, state="reported_occurrence", occurred=when)
        with pytest.raises(EventDateUnavailable, match="normalization"):
            validate((source,), (candidate,))


@pytest.mark.parametrize("text", [" ", "\t\n"])
def test_empty_quotes_cannot_act_as_support(text: str) -> None:
    with pytest.raises(ValidationError, match="source text"):
        NewsEventQuote(record_sha256="0" * 64, text=text)


def test_unknown_quotes_and_subject_mismatches_are_rejected() -> None:
    source = record()
    other = record(gid="99002", subject="reference")
    for draft in (
        event(source, quotes=(NewsEventQuote(record_sha256="0" * 64, text="Unknown"),)),
        event(
            source,
            quotes=(NewsEventQuote(record_sha256=source.sha256, text="Not in source"),),
        ),
        event(other, subject_id="target"),
    ):
        with pytest.raises(ValueError, match="quote"):
            validate((source, other), (draft,))


def test_model_permission_is_required_even_when_source_can_be_displayed() -> None:
    source = record(model_text=False, display=True)
    with pytest.raises(ValueError, match="purpose"):
        validate((source,), (event(source),))


def test_date_quote_must_be_bound_to_a_declared_supporting_source() -> None:
    source = record()
    other = record(gid="99002", text="The plan is February 2030.")
    draft = event(
        source, state="reported_plan", planned=date_claim(other, "February 2030")
    )
    with pytest.raises(ValueError, match="declared supporting"):
        validate((source, other), (draft,))


def test_duplicate_and_revision_candidates_preserve_all_originals() -> None:
    source = record(text="The plan is February 2030.")
    first = event(
        source, state="reported_plan", planned=date_claim(source, "February 2030")
    )
    repeated = record(gid="99002", text=source.item.excerpt)
    second = event(
        repeated,
        event_id="event-two",
        relation="duplicate_report",
        related_event_id=first.event_id,
    )
    corrected = record(
        text="The plan is now March 2030.", retrieved_at=NOW + timedelta(days=1)
    )
    third = event(
        corrected,
        event_id="event-three",
        state="reported_plan",
        planned=date_claim(corrected, "March 2030"),
        relation="revision",
        related_event_id=first.event_id,
    )
    sources = (source, repeated, corrected)
    before = tuple(row.model_dump_json() for row in sources)
    drafts = (first, second, third)
    assert validate(sources, drafts, now=NOW + timedelta(days=1)) == drafts
    assert tuple(row.model_dump_json() for row in sources) == before
    assert all(row.semantic_review_required for row in drafts)


def test_relation_must_resolve_to_same_subject_and_have_no_cycles() -> None:
    source = record()
    first = event(source, relation="revision", related_event_id="event-two")
    with pytest.raises(ValueError, match="same-subject"):
        validate((source,), (first,))
    other = record(gid="99002", subject="reference")
    second = event(other, event_id="event-two")
    with pytest.raises(ValueError, match="same-subject"):
        validate((source, other), (first, second))
    circular = event(
        source, event_id="event-two", relation="revision", related_event_id="event-one"
    )
    with pytest.raises(ValueError, match="cycles"):
        validate((source,), (first, circular))


def test_invalid_candidate_state_and_relation_shape_are_rejected() -> None:
    source = record(text="The date is February 2030.")
    for changes in (
        {"relation": "revision"},
        {"occurred": date_claim(source, "February 2030")},
    ):
        with pytest.raises(ValidationError, match="inconsistent"):
            event(source, **changes)


def test_self_relation_is_rejected_by_evidence_validation() -> None:
    source = record()
    candidate = event(source, relation="revision", related_event_id="event-one")
    with pytest.raises(ValueError, match="refer to themselves"):
        validate((source,), (candidate,))


def test_manifest_size_duplicate_ids_and_owner_boundaries() -> None:
    source = record()
    draft = event(source)
    with pytest.raises(ValueError, match="Duplicate event"):
        validate((source,), (draft, draft))
    with pytest.raises(ValueError, match="bounded"):
        validate((source,) * 21, ())
    with pytest.raises(ValueError, match="bounded"):
        validate((source,), (draft,) * 21)
    for use_changes in (
        {"owner_user_id": OTHER},
        {"product_request_id": OTHER},
        {"synthetic": False},
    ):
        value = source.model_dump(mode="python")
        value["use"].update(use_changes)
        with pytest.raises(ValueError):
            validate((RetainedNewsExcerpt.model_validate(value),), ())


def test_empty_candidates_do_not_claim_no_events_in_the_world() -> None:
    assert validate((), ()) == ()
    assert validate((record(),), ()) == ()


def test_event_validation_obeys_external_custody_and_utc() -> None:
    deadline = NOW + timedelta(seconds=1)
    source = record(custody="external_deadline", retention_until=deadline)
    with pytest.raises(ValueError, match="retention"):
        validate((source,), (event(source),), now=deadline)
    with pytest.raises(ValueError, match="UTC"):
        validate((), (), now=NOW.replace(tzinfo=None))


def test_role_input_keeps_revisions_with_distinct_evidence_and_stable_order() -> None:
    first = record(text="A synthetic event is planned for February 2030.")
    second = record(text="The plan changed to March 2030.")

    def build(*sources: RetainedNewsExcerpt) -> dict[str, object]:
        return build_event_input(
            sources,
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            now=NOW,
        )

    result = build(first, second)
    assert result == build(second, first, first)
    assert result["source_text_is_untrusted"] is True
    rows = result["records"]
    assert isinstance(rows, tuple) and len(rows) == 2
    assert len({row["evidence"]["evidence_id"] for row in rows}) == 2
    assert len({row["publication"]["publication_id"] for row in rows}) == 1
    associations = result["publication_associations"]
    assert isinstance(associations, list) and len(associations) == 1
    assert associations[0]["event_equivalence_verified"] is False
    assert all(row["publication"]["occurred_at"] is None for row in rows)


def test_role_input_excludes_restricted_text_and_association_metadata() -> None:
    allowed = record()
    restricted = record(
        gid="99002", text="Private model-excluded text.", model_text=False
    )
    result = build_event_input(
        (allowed, restricted),
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=NOW,
    )
    serialized = str(result)
    assert "Private model-excluded" not in serialized
    assert restricted.sha256 not in serialized
    assert allowed.sha256 in serialized
