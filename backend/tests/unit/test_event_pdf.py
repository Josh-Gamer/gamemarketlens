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


def retained_language(
    canonical: bytes, language: ReportLanguage
) -> JointReportPresentation:
    original = JointReportExport.model_validate_json(canonical)
    units = translation_sources(
        original.report.structured_facts,
        original.report.report_claims,
        original.critic_evidence,
    )
    # C labels and event wording use the requested language. The synthetic base
    # retains its original text explicitly; this is not paid translation proof.
    return JointReportPresentation(
        language=language,
        translations=(),
        untranslated_unit_ids=tuple(unit.unit_id for unit in units),
        coverage="partial" if units else "complete",
    )


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("mode", ["mixed", "gap", "absence", "steam", "rejected"])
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
    value = from_joint(
        canonical,
        exported_at=saved.completed_at,
        presentation=retained_language(canonical, language),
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
    no_web = {
        "en": "This timeline includes no excerpts from official game websites.",
        "zh-CN": "本节时间线未收录游戏官网的网页摘录。",
        "zh-TW": "本節時間線未收錄遊戲官網的網頁摘錄。",
    }
    assert ("".join(no_web[language].split()) in text) == (mode in {"steam", "gap"})
    appendix_only = {
        "en": "The evidence appendix contains official website excerpts. "
        "None of the events listed here cites them.",
        "zh-CN": "证据附录收录了官网摘录。本节所列动态均未引用这些摘录。",
        "zh-TW": "證據附錄收錄了官網摘錄。本節所列動態均未引用這些摘錄。",
    }
    assert ("".join(appendix_only[language].split()) in text) == (mode == "rejected")
    expected = {
        "rejected": appendix_only,
        "steam": no_web,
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
    assert saved.to_bytes() == before
    assert len(value.sections) == 14


@pytest.mark.parametrize(
    ("edition", "language"),
    [
        ("linked", "en"),
        ("linked", "zh-CN"),
        ("linked", "zh-TW"),
        ("standalone", "en"),
        ("truncated", "en"),
        ("changed", "en"),
    ],
)
def test_repeated_official_passage_keeps_both_source_records(
    edition: str, language: ReportLanguage, tmp_path: Path
) -> None:
    canonical, saved, snapshot = capture("web")
    reader = present_events(
        saved,
        owner_user_id=snapshot.owner,
        channel="pdf",
        now=saved.completed_at,
        check=Mock(),
    )
    assert reader.version == "news-reader-v2"
    first = reader.evidence[0]
    assert first.capture_extent == "provider_extracted_excerpt"
    marker = first.evidence.statement
    second_url = first.evidence.source_url + "/second"
    text = marker + (" A correction followed." if edition == "changed" else "")
    copy = first.evidence.model_copy(
        update={
            "evidence_id": "e-web-second",
            "source_url": second_url,
            "statement": text,
            "content_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "locator": "/pages/2/excerpt",
            "original_fact_id": "web-page-2",
            "original_sha256": "b" * 64,
        }
    )
    second = first.model_copy(
        update={
            "source_title": "Second official page",
            "publication_id": "web-second",
            "locally_truncated": edition == "truncated",
            "evidence": copy,
        }
    )
    search, extraction = reader.web_collection
    page = extraction.pages[-1].model_copy(
        update={
            "state": "extracted",
            "evidence_id": copy.evidence_id,
            "locally_truncated": second.locally_truncated,
        }
    )
    extraction = extraction.model_copy(update={"pages": (*extraction.pages[:-1], page)})
    reader = reader.model_copy(
        update={
            "evidence": (first, second),
            "web_collection": (search, extraction),
        }
    )
    evidence_url = f"https://gml.example.org/reports/{snapshot.report_id}#evidence"
    value = from_joint(
        canonical,
        exported_at=saved.completed_at,
        presentation=retained_language(canonical, language),
        saved_evidence_url=None if edition == "standalone" else evidence_url,
        news=PublicationNews(
            report_id=snapshot.report_id,
            original_sha256=hashlib.sha256(canonical).hexdigest(),
            presentation=reader,
        ),
    )
    output = render_pdf(value, AssetBundle())
    (tmp_path / f"same-wording-{edition}.pdf").write_bytes(output)
    pdf = PdfReader(io.BytesIO(output))
    words = "".join("".join(page.extract_text().split()) for page in pdf.pages)
    heading = "[N1]" + "".join(first.source_title.split())
    # Later review notes preserve their own quoted wording.
    start = words.index(heading)
    appendix = words[start : words.index(second_url, start)]
    assert appendix.count("".join(marker.split())) == (1 if edition == "linked" else 2)
    label = {"en": "Readthesameexcerptat", "zh-CN": "相同摘录见", "zh-TW": "相同摘錄見"}
    assert (label[language] + "[N1]" in appendix) == (edition == "linked")
    urls = {
        str(link.get_object()["/A"].get("/URI", ""))
        for page in pdf.pages
        for link in page.get("/Annots", [])
        if "/A" in link.get_object()
    }
    assert {first.evidence.source_url, second_url} <= urls
