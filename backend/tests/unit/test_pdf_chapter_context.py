"""Long chapter notes must not strand screenshots on a page without evidence."""

from __future__ import annotations

import io
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import Publication, from_joint
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_presentation import present_strategy
from tools.verification.competition_reader_fixture import reader_fixture
from tools.verification.strategy_language_fixture import presentation

if TYPE_CHECKING:
    from test_image_layout import picture
    from test_news_pdf import publication
    from test_saved_news import fixture
    from test_strategy_core import NOW
else:
    from tests.unit.test_image_layout import picture
    from tests.unit.test_news_pdf import publication
    from tests.unit.test_saved_news import fixture
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("with_strategy", [False, True])
def test_long_chapter_ends_keep_screenshots_with_context(
    language: ReportLanguage, with_strategy: bool, tmp_path: Path
) -> None:
    if with_strategy:
        raw, saved = reader_fixture()
        value = from_joint(
            raw,
            exported_at=NOW,
            presentation=presentation(raw, language),
            strategy=present_strategy(saved, now=NOW),
        )
    else:
        value = publication(fixture(source_failure=True), language)
    data = value.model_dump()
    keys = {"product_positioning", "core_experience_and_differentiation"}
    for section in data["sections"]:
        if section["key"] in keys:
            section["reader_notes"] = ()
            section["limitation"] = (
                "Retained limitation; no independent validation. " * 90
            )
    value = Publication.model_validate(data)
    assets = AssetBundle((picture("screenshot", 2), picture("screenshot", 3)))
    before = value.model_dump_json()
    output = render_pdf(value, assets)
    (tmp_path / (language + "-long-chapters.pdf")).write_bytes(output)
    pdf = PdfReader(io.BytesIO(output))
    images = [page for page in pdf.pages if page.images]
    assert len(images) == 2
    for page, key in zip(
        images,
        ("product_positioning", "core_experience_and_differentiation"),
        strict=True,
    ):
        section = next(row for row in value.sections if row.key == key)
        assert section.title in page.extract_text()
    assert value.model_dump_json() == before
