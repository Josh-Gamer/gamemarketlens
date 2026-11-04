"""Native language spellings render intact without weakening missing-glyph guards."""

from __future__ import annotations

import io
from typing import TYPE_CHECKING

import pytest
from pypdf import PdfReader
from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped]

from game_market_intel.publication.model import Publication
from game_market_intel.publication.renderer import _font, _fonts, render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    from test_audience_pdf import audience_publication
else:
    from tests.unit.test_audience_pdf import audience_publication


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_korean_native_names_survive_body_appendix_and_extraction(
    monkeypatch: pytest.MonkeyPatch, language: ReportLanguage
) -> None:
    value = audience_publication(monkeypatch, language)
    data = value.model_dump()
    rows = data["commercial"]["presentation"]["audience"]["material"]["subjects"][0][
        "coverage"
    ]["rows"]
    for row in rows:
        if row["language"]["id"] == 10:
            row["language"].update(name="Korean", native_name="한국어", locale="ko-KR")
    value = Publication.model_validate(data)
    before = value.model_dump_json()
    result = PdfReader(io.BytesIO(render_pdf(value)))
    text = "".join(page.extract_text() for page in result.pages)
    assert text.count("한국어") >= 3  # Body and both exact source relations.
    assert "Korean" in text and "ko-KR" in text
    assert "/language_supports/0" in text and "/language_supports/1" in text
    assert value.model_dump_json() == before


def test_font_covers_all_modern_hangul_and_keeps_missing_glyph_rejection() -> None:
    _fonts()
    glyphs = pdfmetrics.getFont("GMLText").face.charToGlyph
    assert all(code in glyphs for code in range(0xAC00, 0xD7A4))
    assert _font("한국어 / 简体中文 / 繁體中文 / English / 日本語") == "GMLText"
    with pytest.raises(ValueError, match="outside the embedded font repertoire"):
        _font("\U0010ffff")
