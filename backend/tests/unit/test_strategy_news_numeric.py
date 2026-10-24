"""C dates retain calendar meaning; exact saved sources remain the authority."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING, Literal

import pytest

from game_market_intel.research_reports.news_events import EventCalendar
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_plan import PlannedNewsSource
from game_market_intel.research_reports.news_review import NewsEventDraft
from game_market_intel.research_reports.strategy_numeric_facts import (
    LANGUAGES,
    NumericCatalog,
    NumericFact,
)
from game_market_intel.research_reports.strategy_numeric_sources import (
    build_numeric_catalog,
    validate_numeric_catalog,
)
from game_market_intel.research_reports.strategy_semantic_units import bind_wording
from game_market_intel.sources.steam_news import SteamNewsSnapshot, project_steam_news

if TYPE_CHECKING:
    from test_news_collection_completion import FINISHED
    from test_news_events import date_claim, event, words
    from test_news_review import review_for
    from test_saved_news import Fixture, fixture
    from test_strategy_core import NOW
    from test_strategy_news_bundle import compose
    from test_strategy_numeric_facts import template
else:
    from tests.unit.test_news_collection_completion import FINISHED
    from tests.unit.test_news_events import date_claim, event, words
    from tests.unit.test_news_review import review_for
    from tests.unit.test_saved_news import Fixture, fixture
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_news_bundle import compose
    from tests.unit.test_strategy_numeric_facts import template


def dated_case(
    monkeypatch: pytest.MonkeyPatch,
    expression: str = "2030-02",
    field: Literal["occurred", "planned", "updated"] = "planned",
    *,
    rejected: bool = False,
) -> Fixture:
    def snapshot(
        source: PlannedNewsSource, *, feed: str | None = None
    ) -> SteamNewsSnapshot:
        body = json.dumps(
            {
                "appnews": {
                    "appid": source.request.steam_app_id,
                    "newsitems": [
                        {
                            "appid": source.request.steam_app_id,
                            "gid": "123",
                            "title": "Synthetic update",
                            "url": "https://example.test/news",
                            "author": "Synthetic author",
                            "feedname": feed,
                            "feedlabel": "Synthetic feed",
                            "is_external_url": True,
                            "date": int(NOW.timestamp()),
                            "contents": f"Source reports its schedule: {expression}.",
                        }
                    ],
                }
            }
        ).encode()
        return project_steam_news(body, source.request, FINISHED)

    def outputs(records: tuple[RetainedNewsExcerpt, ...]) -> tuple[object, ...]:
        row = event(
            records[0],
            state="reported_occurrence" if field == "occurred" else "reported_plan",
            **{field: date_claim(records[0], expression)},
        )
        draft = NewsEventDraft(events=(row,), limitations=words("Source report only."))
        review = review_for(records, draft)
        if rejected:
            review = review.model_copy(
                update={
                    "decisions": tuple(
                        decision.model_copy(update={"status": "reject"})
                        for decision in review.decisions
                    )
                }
            )
        return draft, review

    monkeypatch.setattr("tests.unit.test_saved_news.snapshot", snapshot)
    monkeypatch.setattr("tests.unit.test_saved_news.outputs", outputs)
    return fixture()


@pytest.mark.parametrize("field", ["occurred", "planned", "updated"])
@pytest.mark.parametrize(
    "expression, expected",
    [
        ("2030", EventCalendar(year=2030, month=None, day=None)),
        ("2030-02", EventCalendar(year=2030, month=2, day=None)),
        ("2030-02-06", EventCalendar(year=2030, month=2, day=6)),
        ("next month", None),
    ],
)
def test_reviewed_calendar_preserves_precision_and_never_uses_publication(
    monkeypatch: pytest.MonkeyPatch,
    field: Literal["occurred", "planned", "updated"],
    expression: str,
    expected: EventCalendar | None,
) -> None:
    case = dated_case(monkeypatch, expression, field)
    bundle = compose(case)
    catalog = build_numeric_catalog(bundle, now=case.value.completed_at)
    assert catalog.version == "semantic-numeric-catalog-v2"
    base = build_numeric_catalog(bundle.base, now=case.value.completed_at)
    assert catalog.facts[: len(base.facts)] == base.facts
    news = catalog.facts[len(base.facts) :]
    assert len(news) == (1 if expected is None else 2)
    publication = news[0]
    assert publication.meaning == "news_publication_time"
    assert publication.value == NOW
    assert publication.qualification == "publication_not_occurrence"
    if expected is not None:
        observed = news[1]
        assert observed.value == expected
        assert observed.unit == "calendar_period"
        assert (
            observed.meaning
            == {
                "occurred": "news_occurrence_date",
                "planned": "news_planned_date",
                "updated": "news_updated_date",
            }[field]
        )
        wording = bind_wording(template(observed.marker), catalog)
        assert wording.numeric_facts.version == catalog.version
        wording.require_catalog(catalog)
        for language in LANGUAGES:
            assert observed.read(language) == wording.read(language)
        assert expected.precision == (
            "year"
            if "-" not in expression
            else ("month" if expression.count("-") == 1 else "day")
        )
    assert NumericCatalog.model_validate_json(catalog.model_dump_json()) == catalog
    validate_numeric_catalog(catalog, bundle, now=case.value.completed_at)


def test_rejected_event_exposes_only_publisher_timestamp(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = dated_case(monkeypatch, rejected=True)
    bundle = compose(case)
    catalog = build_numeric_catalog(bundle, now=case.value.completed_at)
    assert [
        fact.meaning for fact in catalog.facts if fact.meaning.startswith("news_")
    ] == ["news_publication_time"]


@pytest.mark.parametrize("change", ["value", "meaning", "qualification", "unit"])
def test_matching_source_hash_does_not_authorize_changed_date(
    monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    case = dated_case(monkeypatch)
    bundle = compose(case)
    catalog = build_numeric_catalog(bundle, now=case.value.completed_at)
    fact = catalog.facts[-1]
    replacements: dict[str, object] = {
        "value": EventCalendar(year=2030, month=2, day=1),
        "meaning": "news_occurrence_date",
        "qualification": "reported_event_date",
        "unit": "calendar_date",
    }
    forged = fact.model_copy(update={change: replacements[change]})
    changed = catalog.model_copy(update={"facts": (*catalog.facts[:-1], forged)})
    with pytest.raises(ValueError, match="exact retained source"):
        validate_numeric_catalog(changed, bundle, now=case.value.completed_at)


def test_new_dates_cannot_masquerade_as_old_catalog(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = dated_case(monkeypatch)
    catalog = build_numeric_catalog(compose(case), now=case.value.completed_at)
    with pytest.raises(ValueError, match="versioned C catalog"):
        NumericCatalog(facts=catalog.facts)
    with pytest.raises(ValueError, match="News publication cannot follow retrieval"):
        NumericFact.model_validate(
            {
                **catalog.facts[-2].model_dump(),
                "value": case.value.completed_at + timedelta(days=1),
            }
        )


@pytest.mark.parametrize("hour", [0, 18])
def test_publication_timestamp_roundtrip_never_turns_midnight_into_a_date(
    monkeypatch: pytest.MonkeyPatch, hour: int
) -> None:
    case = dated_case(monkeypatch)
    catalog = build_numeric_catalog(compose(case), now=case.value.completed_at)
    fact = NumericFact.model_validate(
        {**catalog.facts[-2].model_dump(), "value": NOW.replace(hour=hour)}
    )
    assert NumericFact.model_validate_json(fact.model_dump_json()) == fact
