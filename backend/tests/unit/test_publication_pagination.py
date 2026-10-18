"""Chapter titles must stay with substantive content at a page boundary."""

from __future__ import annotations

import io

import pytest
from pypdf import PdfReader
from pypdf.generic import Destination
from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped]

from game_market_intel.publication import renderer
from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import TextBlock, from_joint
from game_market_intel.publication.renderer import (
    BOTTOM,
    _fonts,
    _Layout,
    _lines,
    render_pdf,
)
from game_market_intel.publication.strategy import evidence as render_strategy_evidence
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_presentation import present_strategy
from tools.verification.competition_reader_fixture import reader_fixture
from tools.verification.publication_fixtures import prepared
from tools.verification.strategy_language_fixture import presentation


@pytest.mark.parametrize(
    "text",
    (
        "译文由 AI 生成，仅供阅读，不增加证据。原文与来源署名保留在证据附录中。" * 3,
        "原始 JSON 和 Markdown 保持不變。匯出不會更新研究、報價或來源許可。" * 3,
    ),
)
def test_mixed_chinese_text_uses_full_line_without_dropping_characters(
    text: str,
) -> None:
    _fonts()
    rows = _lines(text, 380, 11)
    assert len(rows) > 1
    assert "".join("".join(rows).split()) == "".join(text.split())
    assert pdfmetrics.stringWidth(rows[0], "GMLText", 11) > 350
    assert all(pdfmetrics.stringWidth(row, "GMLText", 11) <= 380 for row in rows)


def test_title_and_first_long_block_share_a_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    publication, assets = prepared("bilingual-no-image")
    first_words = "Invented boundary evidence stays with its chapter heading."
    sections = tuple(
        section.model_copy(
            update={"blocks": (TextBlock(text=(first_words + " ") * 30),)}
        )
        if section.key == "product_positioning"
        else section
        for section in publication.sections
    )
    publication = publication.model_copy(update={"sections": sections})
    original_heading = _Layout.heading

    def at_page_boundary(
        self: _Layout,
        title: str,
        *,
        key: str,
        number: str = "",
        level: int = 0,
        keep_after: float = 213,
    ) -> None:
        if key == "product_positioning":
            self.y = BOTTOM + 220
        original_heading(
            self, title, key=key, number=number, level=level, keep_after=keep_after
        )

    monkeypatch.setattr(_Layout, "heading", at_page_boundary)
    reader = PdfReader(io.BytesIO(render_pdf(publication, assets)))
    destination = next(
        item
        for item in reader.outline
        if isinstance(item, Destination) and item.title == "Product positioning"
    )
    page_number = reader.get_destination_page_number(destination)
    assert page_number is not None
    page_text = " ".join(reader.pages[page_number].extract_text().split())
    assert first_words in page_text


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("remaining", [330, 500])
def test_strategic_appendix_heading_stays_with_first_matrix(
    language: ReportLanguage, remaining: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, saved = reader_fixture()
    strategy = present_strategy(saved, now=saved.artifact.generated_at)
    publication = from_joint(
        raw,
        exported_at=saved.artifact.generated_at,
        presentation=presentation(raw, language),
        strategy=strategy,
    )
    original = render_strategy_evidence

    def at_appendix_boundary(layout: _Layout) -> None:
        layout.y = BOTTOM + remaining
        original(layout)

    monkeypatch.setattr(renderer, "strategy_evidence", at_appendix_boundary)
    pdf = PdfReader(io.BytesIO(render_pdf(publication, AssetBundle())))
    title = {
        "en": "Strategic evidence",
        "zh-CN": "战略分析证据",
        "zh-TW": "策略分析證據",
    }[language]
    destination = next(
        row
        for row in pdf.outline
        if isinstance(row, Destination) and row.title == title
    )
    page = pdf.get_destination_page_number(destination)
    assert page is not None
    text = "".join(pdf.pages[page].extract_text().split())
    matrix = next(f for f in strategy.figures if f.kind == "positioning_matrix")
    assert "".join(matrix.title.read(language).split()) in text
    assert "".join(matrix.rows[0].label.split()) in text
