"""Saved omission notes reach publication without changing success or artifacts."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from game_market_intel.publication.reading_notes import analysis_notes
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_semantic_presentation import (
    present_semantic,
)

if TYPE_CHECKING:
    from test_strategy_core import NOW
    from test_strategy_semantic_artifact import saved
else:
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_semantic_artifact import saved


@pytest.mark.parametrize(
    ("language", "chapter", "reason"),
    [
        ("en", "Pricing and promotions", "specific explanation was not retained"),
        ("zh-CN", "定价与促销", "未保留具体审查解释"),
        ("zh-TW", "定價與促銷", "未保留具體審查解釋"),
    ],
)
def test_publication_uses_saved_chapter_and_admits_missing_reviewer_explanation(
    language: ReportLanguage, chapter: str, reason: str
) -> None:
    original = saved(bad_review=True)
    before = original.model_dump_json()
    reader = present_semantic(original, now=NOW)
    notes = analysis_notes(reader, language)
    assert len(notes) == 1
    assert notes[0][0].startswith("1 ")
    assert chapter in notes[0][1] and reason in notes[0][1]
    assert "GOG" not in notes[0][1]  # No sample-specific invented rejection reason.
    assert reader.partial and reader.excluded_findings == 1
    assert original.model_dump_json() == before


def test_summary_omission_keeps_accepted_findings_and_separate_count() -> None:
    original = saved(bad_summary=True)
    reader = present_semantic(original, now=NOW)
    notes = analysis_notes(reader, "en")
    assert len(reader.findings) == 2 and reader.excluded_findings == 0
    assert reader.partial
    assert notes == (
        (
            "1 summary item was not included.",
            "Executive summary — The proposed summary referred to an analysis "
            "finding that was not retained, so that summary item was not included.",
        ),
    )


def test_invalid_unit_has_no_invented_chapter_and_complete_has_no_notice() -> None:
    notes = analysis_notes(present_semantic(saved(bad_synthesis=True), now=NOW), "en")
    assert len(notes) == 1
    assert "Chapter not retained in the saved record" in notes[0][1]
    assert "numeric wording" in notes[0][1]
    assert analysis_notes(present_semantic(saved(), now=NOW), "en") == ()
