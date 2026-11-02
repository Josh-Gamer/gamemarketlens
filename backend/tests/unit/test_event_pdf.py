"""Mixed C PDF preserves event quotes, unknown provenance and source gaps."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.news import PublicationNews
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.event_presentation import present_events
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    translation_sources,
)

if TYPE_CHECKING:
    from test_event_snapshot import capture
else:
    from tests.unit.test_event_snapshot import capture


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("mode", ["mixed", "gap", "absence"])
def test_mixed_pdf_preserves_unknown_dates_and_surviving_content(
    language: ReportLanguage, mode: str, tmp_path: Path
) -> None:
    canonical, saved, snapshot = capture(mode)
    reader = present_events(
        saved,
        owner_user_id=snapshot.owner,
        channel="pdf",
        now=saved.completed_at,
        check=Mock(),
    )
    original = JointReportExport.model_validate_json(canonical)
    units = translation_sources(
        original.report.structured_facts,
        original.report.report_claims,
        original.critic_evidence,
    )
    # C labels and event wording use the requested language. The synthetic base
    # retains its original text explicitly; this is not paid translation proof.
    translated = JointReportPresentation(
        language=language,
        translations=(),
        untranslated_unit_ids=tuple(unit.unit_id for unit in units),
        coverage="partial" if units else "complete",
    )
    value = from_joint(
        canonical,
        exported_at=saved.completed_at,
        presentation=translated,
        news=PublicationNews(
            report_id=snapshot.report_id,
            original_sha256=hashlib.sha256(canonical).hexdigest(),
            presentation=reader,
        ),
    )
    before = saved.to_bytes()
    data = render_pdf(value, AssetBundle())
    (tmp_path / f"{mode}-{language}.pdf").write_bytes(data)
    pdf = PdfReader(io.BytesIO(data))
    text = "".join("".join(page.extract_text().split()) for page in pdf.pages)
    for event in reader.events:
        assert "".join(event.event.title.read(language).split()) in text
    for record in reader.evidence:
        assert "".join(record.evidence.statement.split()) in text
    urls = [
        str(link.get_object()["/A"].get("/URI", ""))
        for page in pdf.pages
        for link in page.get("/Annots", [])
        if "/A" in link.get_object()
    ]
    assert all(record.evidence.source_url in urls for record in reader.evidence)
    for index, record in enumerate(reader.evidence, 1):
        # These short excerpts must retain their heading and source on one page.
        heading = "".join(f"[N{index}] {record.source_title}".split())
        pages = [
            page
            for page in pdf.pages
            if heading in "".join(page.extract_text().split())
        ]
        assert len(pages) == 1
        text_on_page = "".join(pages[0].extract_text().split())
        assert "".join(record.evidence.statement.split()) in text_on_page
        assert "".join(record.evidence.source_url.split()) in text_on_page
    expected = {
        "mixed": {
            "en": "publication time have not been verified",
            "zh-CN": "作者与发布时间未经核实",
            "zh-TW": "作者與發布時間未經核實",
        },
        "gap": {
            "en": "other usable sources remain",
            "zh-CN": "其他可用来源仍予以保留",
            "zh-TW": "其他可用來源仍予以保留",
        },
        "absence": {
            "en": "does not establish that no event occurred",
            "zh-CN": "不代表没有事件发生",
            "zh-TW": "不代表沒有事件發生",
        },
    }[mode][language]
    assert "".join(expected.split()) in text
    assert saved.to_bytes() == before and len(value.sections) == 14
