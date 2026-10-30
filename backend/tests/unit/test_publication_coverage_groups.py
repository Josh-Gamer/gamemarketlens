"""Coverage compaction preserves substantive material and exact navigation."""

from __future__ import annotations

import io
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pypdf import PdfReader

from game_market_intel.publication import coverage_groups
from game_market_intel.publication.model import (
    Publication,
    PublicationSection,
    TextBlock,
)
from game_market_intel.publication.renderer import BOTTOM, _Layout, render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    from test_publication_brief_appendix import reader_publication
else:
    from tests.unit.test_publication_brief_appendix import reader_publication

KEYS = ("strengths", "weaknesses_and_player_pain_points")


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_group_pdf_retains_chapters_original_notes_and_actual_links(
    monkeypatch: pytest.MonkeyPatch, language: ReportLanguage, tmp_path: Path
) -> None:
    value = reader_publication(language, compact=True)
    before = value.model_dump_json()
    groups = coverage_groups.groups(value)
    assert tuple(s.key for s in groups[KEYS[0]]) == KEYS
    # The feedback chapter retains a block despite its coverage label.
    assert "player_feedback_themes" not in groups
    anchors: dict[str, tuple[int, float]] = {}
    original = _Layout.anchor
    draw = coverage_groups.draw

    def record(
        self: _Layout, key: str, title: str | None = None, level: int = 0
    ) -> None:
        original(self, key, title, level)
        anchors.setdefault(key, (self.page - 1, self.y + 15))

    def at_boundary(
        layout: _Layout, sections: tuple[PublicationSection, ...], first: int
    ) -> None:
        layout.y = BOTTOM + 70
        draw(layout, sections, first)

    monkeypatch.setattr(_Layout, "anchor", record)
    monkeypatch.setattr(coverage_groups, "draw", at_boundary)
    raw = render_pdf(value)
    (tmp_path / f"coverage-{language}.pdf").write_bytes(raw)
    reader = PdfReader(io.BytesIO(raw))
    texts = [" ".join(page.extract_text().split()) for page in reader.pages]
    group_page = anchors["coverage-" + KEYS[0]][0]
    for key in KEYS:
        section = next(s for s in value.sections if s.key == key)
        assert anchors[key][0] == group_page
        assert section.title in texts[group_page]
        assert anchors["note-reading-" + key][0] == group_page
        assert " ".join((section.limitation or "").split()) in " ".join(texts)
        assert any(
            getattr(item, "title", None) == section.title for item in reader.outline
        )
    first = next(s for s in value.sections if s.key == KEYS[0])
    note = first.reader_notes[0] if first.reader_notes else first.limitation
    feedback = next(s for s in value.sections if s.key == "player_feedback_themes")
    # Later, distinct chapters can share the page and correctly repeat this note.
    group_text = texts[group_page].split(feedback.title, 1)[0]
    assert note and group_text.count(" ".join(note.split())) == 1
    assert anchors[feedback.key][0] >= group_page
    assert feedback.blocks
    destinations = {
        (annotation["/Dest"][0].idnum, float(annotation["/Dest"][3]))
        for page in reader.pages
        for reference in page.get("/Annots", [])
        if "/Dest" in (annotation := reference.get_object())
    }
    for key in KEYS:
        prefixes = (
            ("", "note-reading-", "note-original-") if first.reader_notes else ("",)
        )
        for prefix in prefixes:
            index, top = anchors[prefix + key]
            reference = reader.pages[index].indirect_reference
            assert reference is not None
            assert any(
                pid == reference.idnum and abs(y - top) < 0.001
                for pid, y in destinations
            )
    assert value.model_dump_json() == before


@pytest.mark.parametrize("change", ["status", "reason", "reader_note", "block"])
def test_distinct_coverage_or_retained_content_breaks_group(
    monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    value = reader_publication()
    section = next(s for s in value.sections if s.key == KEYS[1])
    changes: dict[str, object] = {
        "status": "insufficient_evidence",
        "limitation": "Different saved reason.",
        "reader_notes": ("Different reader context.",),
        "blocks": (TextBlock(text="Retained independent finding."),),
    }
    field = {
        "reason": "limitation",
        "reader_note": "reader_notes",
        "block": "blocks",
    }.get(change, change)
    replacement = section.model_copy(update={field: changes[field]})
    value = Publication.model_validate(
        value.model_copy(
            update={
                "sections": tuple(
                    replacement if s.key == section.key else s for s in value.sections
                )
            }
        )
    )
    assert not coverage_groups.groups(value)
