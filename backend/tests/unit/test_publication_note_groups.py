"""Identical appendix notes stay readable without losing chapter ownership."""

from __future__ import annotations

import io
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pypdf import PdfReader

from game_market_intel.publication import appendix_facts
from game_market_intel.publication.model import Publication
from game_market_intel.publication.renderer import BOTTOM, _Layout, render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    from test_play_pdf import play_publication
else:
    from tests.unit.test_play_pdf import play_publication

KEYS = ("executive_summary", "game_profile", "product_positioning")
NOTE = "Retained sample limitation: this does not establish demand."
DIFFERENT = "Distinct sample limitation: this may indicate demand."


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("compact", [True, False])
def test_exact_notes_share_only_in_concise_pdf_and_keep_all_links(
    monkeypatch: pytest.MonkeyPatch,
    language: ReportLanguage,
    compact: bool,
    tmp_path: Path,
) -> None:
    value = play_publication(monkeypatch, language, compact=compact)
    sections = tuple(
        section.model_copy(
            update={
                "limitation": DIFFERENT if section.key == KEYS[2] else NOTE,
                "reader_notes": ("Reader-facing overview; exact note follows.",),
            }
        )
        if section.key in KEYS
        else section
        for section in value.sections
    )
    value = Publication.model_validate(value.model_copy(update={"sections": sections}))
    before = value.model_dump_json()
    anchors: dict[str, tuple[int, float]] = {}
    original_anchor = _Layout.anchor
    original_notes = appendix_facts.original_notes

    def record_anchor(
        self: _Layout, key: str, title: str | None = None, level: int = 0
    ) -> None:
        original_anchor(self, key, title, level)
        anchors.setdefault(key, (self.page - 1, self.y + 15))

    def at_boundary(layout: _Layout) -> None:
        layout.y = BOTTOM + 125
        original_notes(layout)

    monkeypatch.setattr(_Layout, "anchor", record_anchor)
    monkeypatch.setattr(appendix_facts, "original_notes", at_boundary)
    raw = render_pdf(value)
    (tmp_path / f"notes-{language}-{compact}.pdf").write_bytes(raw)
    reader = PdfReader(io.BytesIO(raw))
    texts = [" ".join(page.extract_text().split()) for page in reader.pages]
    joined = " ".join(texts)
    assert joined.count(NOTE) == (1 if compact else 2)
    assert joined.count(DIFFERENT) == 1
    targets = [anchors["note-original-" + key] for key in KEYS]
    assert (targets[0] == targets[1]) is compact
    assert targets[2] != targets[0]
    shared = {
        "en": "Shared original note",
        "zh-CN": "共用的原始说明",
        "zh-TW": "共用的原始說明",
    }[language]
    if compact:
        page = texts[targets[0][0]]
        assert shared in page and NOTE in page
        for key in KEYS[:2]:
            title = next(s.title for s in value.sections if s.key == key)
            assert title in page
    # Inspect actual serialized annotations, not just renderer bookkeeping.
    destinations = {
        (annotation["/Dest"][0].idnum, float(annotation["/Dest"][3]))
        for page in reader.pages
        for reference in page.get("/Annots", [])
        if "/Dest" in (annotation := reference.get_object())
    }
    for key in KEYS:
        for prefix in ("note-original-", "note-reading-"):
            page_index, y = anchors[prefix + key]
            reference = reader.pages[page_index].indirect_reference
            assert reference is not None
            assert any(
                page_id == reference.idnum and abs(top - y) < 0.001
                for page_id, top in destinations
            )
    assert value.model_dump_json() == before


def test_long_original_note_keeps_final_lines_and_return_link_together(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    value = play_publication(monkeypatch, "en", compact=True)
    end = "The final qualification must remain with its chapter return."
    long_note = "The retained observations have a limited scope. " * 90 + end
    sections = tuple(
        s.model_copy(
            update={"limitation": long_note, "reader_notes": ("Bounded overview.",)}
        )
        if s.key == KEYS[0]
        else s
        for s in value.sections
    )
    value = value.model_copy(update={"sections": sections})
    raw = render_pdf(value)
    (tmp_path / "long-note.pdf").write_bytes(raw)
    texts = [
        " ".join(page.extract_text().split())
        for page in PdfReader(io.BytesIO(raw)).pages
    ]
    final_page = next(text for text in texts if end in text)
    assert "Return to chapter note" in final_page
    # Page headers/footers interrupt whole-document extraction at page breaks.
    # Read the actual content frame to prove the original survives intact.
    from pypdf.generic import DictionaryObject

    from game_market_intel.publication.renderer import TOP

    body: list[str] = []

    def retain_body(
        text: str,
        _matrix: list[float],
        position: list[float],
        _font: DictionaryObject | None,
        _size: float,
    ) -> None:
        if BOTTOM <= position[5] <= TOP:
            body.append(text)

    for page in PdfReader(io.BytesIO(raw)).pages:
        page.extract_text(visitor_text=retain_body)
    assert "".join(long_note.split()) in "".join("".join(body).split())
