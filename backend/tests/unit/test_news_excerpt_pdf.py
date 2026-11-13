"""PDF markup cleanup does not alter stored evidence or standalone exports."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import Publication
from game_market_intel.publication.news_excerpt import readable_excerpt
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_presentation import present_strategy

if TYPE_CHECKING:
    from test_news_pdf import publication
    from test_saved_news import fixture
    from test_strategy_news_generation import generate
else:
    from tests.unit.test_news_pdf import publication
    from tests.unit.test_saved_news import fixture
    from tests.unit.test_strategy_news_generation import generate


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (
            'A <a href="https://example.test/path">70% sale</a> ends.',
            "A 70% sale ends.",
        ),
        (
            "<p>10.94 &lt; 12 &amp; 16</p><p>Not verified.</p>",
            "10.94 < 12 & 16\n\nNot verified.",
        ),
        ("<no output> is a literal label.", "<no output> is a literal label."),
        ('<a href="https://example.test">unfinished label', "unfinished label"),
        ("A <b>bold</b><br/>B", "A bold\nB"),
        ('Start <a href="unterminated', 'Start <a href="unterminated'),
        ("Text <!-- truncated", "Text <!-- truncated"),
        ("Use <CODE>x</CODE>.", "Use <CODE>x</CODE>."),
        ("Rate 1 < 2 and 3 > 1.", "Rate 1 < 2 and 3 > 1."),
        ("<!DOCTYPE html>Full declaration", "<!DOCTYPE html>Full declaration"),
        ("<![unknown]>Keep", "<![unknown]>Keep"),
        ("<?instruction?>Keep", "<?instruction?>Keep"),
    ],
)
def test_markup_reader_keeps_words_numbers_and_unknown_literals(
    source: str, expected: str
) -> None:
    assert readable_excerpt(source) == expected


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("protected", [False, True])
@pytest.mark.parametrize("with_strategy", [False, True])
def test_saved_pdf_simplifies_links_without_changing_evidence(
    language: ReportLanguage, protected: bool, with_strategy: bool, tmp_path: Path
) -> None:
    case = fixture(source_failure=True)
    value = publication(case, language)
    data = value.model_dump()
    if with_strategy:
        saved, _ = generate(case)
        data["strategy"] = present_strategy(
            saved, now=case.value.completed_at
        ).model_dump()
    original = data["news"]["presentation"]["evidence"][0]["evidence"]["statement"]
    markup = (
        ' <a href="https://example.test/long-link">Sale remains unverified: 70%.</a>'
    )
    data["news"]["presentation"]["evidence"][0]["evidence"]["statement"] = (
        original + markup
    )
    data["news"]["presentation"]["evidence"][0]["evidence"]["content_sha256"] = (
        hashlib.sha256((original + markup).encode()).hexdigest()
    )
    if with_strategy:
        news_row = data["news"]["presentation"]["evidence"][0]["evidence"]
        rows = [
            row
            for row in data["strategy"]["evidence"]
            if row["evidence_id"] == news_row["evidence_id"]
        ]
        assert len(rows) == 1
        rows[0]["statement"] = news_row["statement"]
        rows[0]["content_sha256"] = news_row["content_sha256"]
    if protected:
        data["saved_evidence_url"] = (
            f"https://reports.example.test/reports/{value.report_id}?language={language}#evidence"
        )
    value = Publication.model_validate(data)
    before = value.model_dump_json(), case.canonical, case.value.to_bytes()
    output = render_pdf(value, AssetBundle())
    (tmp_path / f"{language}-{protected}.pdf").write_bytes(output)
    pdf = PdfReader(io.BytesIO(output))
    text = " ".join(" ".join(page.extract_text() for page in pdf.pages).split())
    assert "Sale remains unverified: 70%." in text
    assert ('href="https://example.test/long-link"' in text) is not protected
    assert "[N1]" in text
    links = [
        str(link.get_object()["/A"]["/URI"])
        for page in pdf.pages
        for link in page.get("/Annots", [])
        if "/A" in link.get_object() and "/URI" in link.get_object()["/A"]
    ]
    if protected:
        assert value.saved_evidence_url in links
        assert "https://example.test/long-link" not in links
    assert before == (value.model_dump_json(), case.canonical, case.value.to_bytes())
