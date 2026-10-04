"""Date readability preserves date-local qualifiers and canonical evidence."""

from __future__ import annotations

import io
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.reader import reader_text
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.publication.wikidata import (
    date_text,
    publication_dates,
    qualifier_text,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.sources.wikidata_game_profile import (
    WikidataContextSnak,
    WikidataItemValue,
    WikidataMonolingualTextValue,
)
from tools.verification.publication_fixtures import NOW

if TYPE_CHECKING:
    import test_private_source_failures as service
    import test_wikidata_statement_context as fixture
else:
    from tests.unit import test_private_source_failures as service
    from tests.unit import test_wikidata_statement_context as fixture


@pytest.fixture(scope="module", params=[False, True])
def saved(request: pytest.FixtureRequest) -> JointReportExport:
    result, _, _ = service.run(fixture.ContextFixtures(large_context=request.param))
    assert isinstance(result, JointReportExport)
    return result


def test_dates_preserve_local_conditions_precision_and_original(
    saved: JointReportExport,
) -> None:
    original = saved.model_dump_json()
    matched = [(f, publication_dates(saved, f)) for f in saved.report.structured_facts]
    dates = [(f, text) for f, text in matched if text is not None]
    assert len(dates) == 1
    fact, text = dates[0]
    assert text is not None
    lines = text.splitlines()
    assert "2024-03 (month precision)" in lines[0]
    assert "Unresolved item Q900" in lines[0] and "Q901" not in lines[0]
    assert "2025-04 (month precision)" in lines[1]
    assert "Unresolved item Q901" in lines[1] and "Q900" not in lines[1]
    assert "P577" not in text and "precision 10" not in text
    assert "not independently opened" in text
    assert reader_text(saved, fact, exact=True) == fact.statement
    assert (
        publication_dates(
            saved, fact.model_copy(update={"statement": fact.statement + " "})
        )
        is None
    )
    assert (
        publication_dates(saved, fact.model_copy(update={"locator": "/other"})) is None
    )
    assert saved.model_dump_json() == original


def test_missing_context_and_unusual_calendar_are_explicit(
    saved: JointReportExport,
) -> None:
    p = saved.wikidata_projection
    assert p is not None
    date = p.publication_dates[0]
    unusual = replace(
        date, calendarmodel="https://example.test/calendar", before=2, after=1
    )
    assert "source calendar: https://example.test/calendar" in date_text(unusual)
    assert "before/after: 2/1" in date_text(unusual)
    fact = next(f for f in saved.report.structured_facts if publication_dates(saved, f))
    legacy = saved.model_copy(
        update={"wikidata_projection": replace(p, statement_contexts=None)}
    )
    legacy_fact = fact.model_copy(
        update={
            "locator": "json:wikidata_game_profile_source_v1#/publication_dates",
            "statement": "Wikidata publication date values are "
            + ", ".join(d.display for d in p.publication_dates)
            + ".",
        }
    )
    result = publication_dates(legacy, legacy_fact)
    assert (
        result is not None
        and "date-specific platforms, places and references not retained" in result
    )
    assert "Synthetic linked Q900" not in result


def test_qualifier_unknowns_and_original_language_remain_distinct() -> None:
    unknown = WikidataContextSnak("P400", "somevalue", "wikibase-item", None)
    absent = WikidataContextSnak("P400", "novalue", "wikibase-item", None)
    labelled = WikidataContextSnak(
        "P400",
        "value",
        "wikibase-item",
        WikidataItemValue(
            "Q123", "https://www.wikidata.org/wiki/Q123", "Synthetic platform", "en"
        ),
    )
    original = WikidataContextSnak(
        "P518",
        "value",
        "monolingualtext",
        WikidataMonolingualTextValue("zh", "合成版本"),
    )
    assert qualifier_text(unknown) == "platform: Unknown value"
    assert qualifier_text(absent) == "platform: Explicitly no value"
    assert qualifier_text(labelled) == "platform: Synthetic platform"
    assert qualifier_text(original) == "applies to: 合成版本 (zh)"


def test_pdf_keeps_exact_statement_in_appendix_and_readable_dates_in_body(
    saved: JointReportExport,
) -> None:
    original = saved.model_dump_json().encode()
    publication = from_joint(original, exported_at=NOW)
    date_fact = next(
        f for f in saved.report.structured_facts if publication_dates(saved, f)
    )
    assert (
        next(f.text for f in publication.facts if f.key == date_fact.fact_id)
        == date_fact.statement
    )
    assert any(
        "Publication date:" in b.text for s in publication.sections for b in s.blocks
    )
    data = render_pdf(publication, AssetBundle(status="Synthetic no-image test."))
    fragments: list[str] = []

    def body_text(
        text: str,
        cm: list[float],
        tm: list[float],
        font: Any,
        size: float,
    ) -> None:
        # Match the existing PDF content gate: repeated page furniture must not
        # interrupt an exact saved statement that spans consecutive pages.
        if 45 < tm[5] < 798:
            fragments.append(text)

    for page in PdfReader(io.BytesIO(data)).pages:
        page.extract_text(visitor_text=body_text)
    text = "".join("".join(fragments).split())
    expected = "".join(date_fact.statement.split())
    assert expected in text
    assert text.count(expected) == 1
    assert "2024-03(monthprecision)" in text and "2025-04(monthprecision)" in text
    assert saved.model_dump_json().encode() == original
