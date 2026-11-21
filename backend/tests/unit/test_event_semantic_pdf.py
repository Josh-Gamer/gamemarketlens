"""Reader notes preserve historical uncertainty and explicit semantic selection."""

import hashlib
import io
from pathlib import Path
from typing import TYPE_CHECKING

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
from game_market_intel.research_reports.saved_events import SavedEventOutcome
from game_market_intel.research_reports.saved_news import SavedNewsOutcome

if TYPE_CHECKING:
    from test_event_semantic_saved import semantic_saved
    from test_news_pdf import publication
    from test_news_presentation import dated_fixture
else:
    from tests.unit.test_event_semantic_saved import semantic_saved
    from tests.unit.test_news_pdf import publication
    from tests.unit.test_news_presentation import dated_fixture


def presentation(canonical: bytes, language: ReportLanguage) -> JointReportPresentation:
    original = JointReportExport.model_validate_json(canonical)
    units = translation_sources(
        original.report.structured_facts,
        original.report.report_claims,
        original.critic_evidence,
    )
    # Event wording is trilingual; unrelated synthetic base text stays original.
    return JointReportPresentation(
        language=language,
        translations=(),
        untranslated_unit_ids=tuple(unit.unit_id for unit in units),
        coverage="partial" if units else "complete",
    )


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("legacy", [False, True])
def test_pdf_distinguishes_old_relation_and_new_standalone(
    language: ReportLanguage,
    legacy: bool,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    saved: SavedNewsOutcome | SavedEventOutcome
    if legacy:
        monkeypatch.setattr("tests.unit.test_news_pdf.presentation", presentation)
        case = dated_fixture(monkeypatch, reject=False)
        before = case.value.to_bytes()
        value = publication(case, language)
        saved = case.value
    else:
        current = semantic_saved(fault="relation")
        saved = current.read()
        before = saved.to_bytes()
        canonical = current.evidence.before.original_bytes
        reader = present_events(
            saved,
            owner_user_id=saved.context.owner_user_id,
            channel="pdf",
            now=saved.completed_at,
            check=lambda: None,
        )
        assert sum(row.relation_omitted for row in reader.events) == 1
        value = from_joint(
            canonical,
            exported_at=saved.completed_at,
            presentation=presentation(canonical, language),
            news=PublicationNews(
                report_id=saved.original.report_id,
                original_sha256=hashlib.sha256(canonical).hexdigest(),
                presentation=reader,
            ),
        )
    data = render_pdf(value, AssetBundle())
    (tmp_path / f"{'legacy' if legacy else 'semantic'}-{language}.pdf").write_bytes(
        data
    )
    pdf = PdfReader(io.BytesIO(data))
    text = "".join("".join(page.extract_text().split()) for page in pdf.pages)
    expected = (
        {
            "en": "Earlier suggested link (unverified)",
            "zh-CN": "此前建议的关联（未核实）",
            "zh-TW": "先前建議的關聯（未核實）",
        }
        if legacy
        else {
            "en": "Its link to another entry is unconfirmed",
            "zh-CN": "它与另一条动态的关系尚未证实",
            "zh-TW": "它與另一條動態的關係尚未證實",
        }
    )[language]
    assert "".join(expected.split()) in text
    if not legacy:
        event_pages = [
            page.extract_text()
            for page in pdf.pages
            if "".join(expected.split()) in "".join(page.extract_text().split())
        ]
        assert event_pages and value.title in event_pages[0]
        # Even at a page boundary, the first source link identifies its event.
        first = reader.events[0]
        numbers = {
            row.evidence.evidence_id: i for i, row in enumerate(reader.evidence, 1)
        }
        marker = f"[N{numbers[first.evidence_ids[0]]}]"
        citation_page = next(
            rows
            for page in pdf.pages
            if marker in (rows := page.extract_text().splitlines())
        )
        lead = "".join("".join(citation_page[: citation_page.index(marker)]).split())
        assert "".join(first.event.title.read(language).split()) in lead
    assert value.news is not None
    for row in value.news.presentation.events:
        assert "".join(row.event.title.read(language).split()) in text
    assert saved.to_bytes() == before
    assert any(page.get("/Annots") for page in pdf.pages)
