"""Page-edge note navigation stays with readable qualifications."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import PublicationSection
from game_market_intel.publication.renderer import BOTTOM, _Layout
from game_market_intel.research_reports.report_language import ReportLanguage
from tools.verification.publication_fixtures import prepared


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("remaining", [45, 85])
@pytest.mark.parametrize("reader_notes", [True, False])
def test_original_note_navigation_never_creates_a_link_only_page(
    language: ReportLanguage, remaining: int, reader_notes: bool, tmp_path: Path
) -> None:
    value, _ = prepared("bilingual-no-image")
    value = value.model_copy(update={"report_language": language})
    first, last = {
        "en": (
            "Only the retained source was checked.",
            "This is not whole-site coverage.",
        ),
        "zh-CN": ("仅核对保留的来源资料。", "这不代表整个网站的覆盖情况。"),
        "zh-TW": ("僅核對保留的來源資料。", "這不代表整個網站的覆蓋情況。"),
    }[language]
    section = PublicationSection(
        key="product_positioning",
        title="Product positioning",
        status="available",
        blocks=(),
        limitation=first + " " + last,
        reader_notes=(first, last) if reader_notes else (),
    )
    before = section.model_dump_json()
    layout = _Layout(value, AssetBundle(), "ocean")
    layout.new_page()
    layout.y = BOTTOM + remaining
    layout.section_notes(section)
    note_page = layout.page - 1
    # 85pt is enough for both short qualifications. The former trailing link
    # consumed an extra29pt and created an otherwise empty continuation page.
    assert layout.page == (1 if remaining == 85 else 2)
    layout.new_page()
    layout.anchor("note-original-" + section.key)
    assert section.limitation is not None
    layout.paragraph(section.limitation)
    layout.canvas.save()
    raw = layout.out.getvalue()
    (tmp_path / f"notes-{language}-{remaining}-{reader_notes}.pdf").write_bytes(raw)
    pdf = PdfReader(io.BytesIO(raw))
    text = " ".join(pdf.pages[note_page].extract_text().split())
    assert first in text and last in text
    destinations = [
        reference.get_object()["/Dest"]
        for reference in pdf.pages[note_page].get("/Annots", [])
        if "/Dest" in reference.get_object()
    ]
    if reader_notes:
        title = {
            "en": "Original note (appendix)",
            "zh-CN": "原始说明（附录）",
            "zh-TW": "原始說明（附錄）",
        }[language]
        assert title in text
        assert len(destinations) == 1
        target = pdf.pages[note_page + 1].indirect_reference
        assert target is not None and destinations[0][0].idnum == target.idnum
    else:
        assert not destinations
    assert section.model_dump_json() == before
