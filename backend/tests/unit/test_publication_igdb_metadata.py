"""Exact application metadata labels never rewrite originals or inferred prose."""

from __future__ import annotations

from dataclasses import replace

import pytest
import research_report_g8a_projection_legacy as legacy
from test_publication_evidence_translation import localized

from game_market_intel.publication.evidence_copy import evidence_text
from game_market_intel.publication.igdb_metadata import metadata_items
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.reader import reader_text
from game_market_intel.research_reports.igdb_fact_projector import (
    IgdbStructuredFactProjector,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import ReportLanguage
from tools.verification.publication_fixtures import NOW, canonical


@pytest.fixture(scope="module")
def saved() -> JointReportExport:
    return JointReportExport.model_validate_json(canonical("reader-boundaries"))


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize(
    "field", ["platforms", "genres", "themes", "game_modes", "player_perspectives"]
)
def test_exact_owner_matches_real_bounded_projector(
    saved: JointReportExport, language: ReportLanguage, field: str
) -> None:
    _, _, material = legacy._selected_material()
    assert material.structured_projection is not None
    original_projection = material.structured_projection
    long_values = tuple("🎮" * 81 + str(n) for n in range(10))
    projection = replace(
        original_projection,
        platforms=long_values
        if field == "platforms"
        else original_projection.platforms,
        genres=long_values if field == "genres" else original_projection.genres,
        themes=long_values if field == "themes" else original_projection.themes,
        game_modes=long_values
        if field == "game_modes"
        else original_projection.game_modes,
        player_perspectives=(
            long_values
            if field == "player_perspectives"
            else original_projection.player_perspectives
        ),
    )
    drafted = IgdbStructuredFactProjector().project(
        replace(material, structured_projection=projection)
    )
    locator = f"json:igdb_game_profile_source_v1#/{field}"
    draft = next(
        d.draft for d in drafted if d.draft.source_references[0].locator == locator
    )
    original = next(f for f in saved.report.structured_facts if f.stream == "igdb")
    fact = original.model_copy(
        update={"kind": "metadata", "locator": locator, "statement": draft.statement}
    )
    value = saved.model_copy(update={"igdb_projection": projection})
    before = value.model_dump_json()
    text = metadata_items(value, fact, language=language)
    assert text is not None and evidence_text(language, field) + ": " in text
    assert "🎮" * 79 + "…" in text and "🎮" * 80 not in text
    qualified = metadata_items(
        value, fact, language=language, describe_platform_selection=True
    )
    if field == "platforms":
        # Seven long labels fit the character budget, even though the item cap is eight.
        assert qualified == text + "\n" + evidence_text(
            language, "platform_selection", shown="7", total="10"
        )
    else:
        assert qualified == text
    assert value.model_dump_json() == before
    assert reader_text(value, fact, exact=True) == fact.statement
    for change in (
        {"statement": fact.statement + " unrelated"},
        {"locator": "/unowned"},
        {"stream": "wikidata"},
        {"kind": "metadata_text"},
    ):
        assert metadata_items(value, fact.model_copy(update=change)) is None
    base_fact = fact.model_copy(
        update={
            "locator": "/edition_base/" + fact.locator,
            "statement": f"Base game — {projection.canonical_title}: {fact.statement}",
        }
    )
    base_value = value.model_copy(update={"edition_base_projection": projection})
    base_text = metadata_items(base_value, base_fact, language=language)
    assert (
        base_text
        and evidence_text(language, "base_metadata", title=projection.canonical_title)
        in base_text
    )
    assert metadata_items(value, base_fact, language=language) is None


@pytest.mark.parametrize("language", ["zh-CN", "zh-TW"])
def test_pdf_uses_fixed_labels_without_rewriting_saved_translation(
    language: ReportLanguage, saved: JointReportExport
) -> None:
    raw, presentation = localized(saved.model_dump_json().encode(), language)
    before = presentation.model_dump_json()
    value = JointReportExport.model_validate_json(raw)
    result = from_joint(raw, exported_at=NOW, presentation=presentation)
    matches = [
        f for f in value.report.structured_facts if metadata_items(value, f) is not None
    ]
    assert matches
    for fact in matches:
        body = [
            b
            for section in result.sections
            for b in section.blocks
            if fact.fact_id in b.references
        ]
        assert body
        assert all(b.original_reference is None for b in body)
        assert all("合成译文：" not in b.text for b in body)
        assert all("game_type:" not in b.text for b in body)
        original = next(f for f in result.facts if f.key == fact.fact_id)
        assert original.text == fact.statement
        assert original.translation_claims == ()
        assert original.claims
    assert presentation.model_dump_json() == before
    assert JointReportExport.model_validate_json(raw) == value
