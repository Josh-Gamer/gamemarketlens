"""Actual semantic PDF output keeps readable partial state and evidence links."""

from __future__ import annotations

import io
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError
from pypdf import PdfReader

from game_market_intel.publication.model import from_joint
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_presentation import present_strategy
from game_market_intel.research_reports.strategy_semantic_units import DraftSynthesis
from tools.verification.competition_reader_fixture import reader_fixture
from tools.verification.strategy_language_fixture import presentation

if TYPE_CHECKING:
    from test_strategy_core import NOW
    from test_strategy_semantic_generation import SemanticResponses, execute
    from test_strategy_semantic_units import word
else:
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_semantic_generation import SemanticResponses, execute
    from tests.unit.test_strategy_semantic_units import word


class MixedOmissions(SemanticResponses):
    """One retained finding plus distinct, legitimate disclosure groups."""

    def parse(self, **kwargs: Any) -> SimpleNamespace:
        schema = kwargs["text_format"]
        data = super().parse(**kwargs).output_parsed.model_dump()
        if schema is DraftSynthesis:
            template = data["findings"][0]
            rows = [{**template, "finding_id": f"finding-{i}"} for i in range(7)]
            rows[0]["text"] = word("Unbound 999")
            rows[1]["kind"] = "recommendation"
            data["findings"] = tuple(rows)
            data["executive_finding_ids"] = ("finding-6", "missing-feedback")
        else:
            rows = list(data["decisions"])[1:]
            rows[0]["checked_evidence_ids"] = ()
            rows[1]["status"] = "reject"
            rows[2]["reason"] = word("Unsupported 999")
            data["decisions"] = tuple(rows)
            data["limitations"] = word("Wrong 999")
        return SimpleNamespace(output_parsed=schema.model_validate(data))


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_analysis_and_translation_notes_fit_the_same_publication(
    language: ReportLanguage,
) -> None:
    raw, prior = reader_fixture()
    client, transport, ledger, policy = execute()
    transport.fake = MixedOmissions()
    saved = generate_strategy(
        prior.artifact.bundle,
        client=client,
        model=policy.cost.model,
        run_id=UUID(int=152),
        clock=lambda: NOW,
        check=lambda: None,
        semantic=True,
    )
    reader = present_strategy(saved, now=NOW)
    assert len(reader.findings) == 1
    full = presentation(raw, language)
    baseline = from_joint(raw, exported_at=NOW, presentation=full, strategy=reader)
    assert len(baseline.reading_notes) == 8
    partial = full.model_copy(
        update={
            "translations": full.translations[:-1],
            "untranslated_unit_ids": (full.translations[-1].unit_id,),
            "coverage": "partial",
        }
    )
    publication = from_joint(
        raw, exported_at=NOW, presentation=partial, strategy=reader
    )
    assert publication.reading_notes[:-1] == baseline.reading_notes
    assert len(publication.reading_notes) == 9
    # Test the representation bound separately from the real nine-group case.
    fields = publication.model_dump()
    for size in (12, 13, 14):
        notes = tuple((f"Group {i}", f"Reason {i}") for i in range(size))
        fields["reading_notes"] = notes
        if size == 14:
            with pytest.raises(ValidationError) as rejected:
                type(publication).model_validate(fields)
            assert [e["loc"] for e in rejected.value.errors()] == [("reading_notes",)]
        else:
            assert type(publication).model_validate(fields).reading_notes == notes
    pdf = PdfReader(io.BytesIO(render_pdf(publication)))
    compact = "".join("".join(page.extract_text().split()) for page in pdf.pages)
    for summary, explanation in publication.reading_notes:
        assert "".join(summary.split()) in compact
        assert "".join(explanation.split()) in compact
    assert "Unbound999" not in compact and "Unsupported999" not in compact
    assert len(transport.requests) == 2 and ledger.spent == 880


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("fault", [None, "one_invalid", "missing_summary"])
def test_semantic_pdf_retains_valid_findings_and_partial_notice(
    language: ReportLanguage, fault: str | None, tmp_path: Path
) -> None:
    raw, prior = reader_fixture()
    client, transport, ledger, policy = execute(fault)
    saved = generate_strategy(
        prior.artifact.bundle,
        client=client,
        model=policy.cost.model,
        run_id=UUID(int=152),
        clock=lambda: NOW,
        check=lambda: None,
        semantic=True,
    )
    reader = present_strategy(saved, now=NOW)
    publication = from_joint(
        raw,
        exported_at=NOW,
        presentation=presentation(raw, language),
        strategy=reader,
    )
    before = publication.model_dump_json()
    data = render_pdf(publication)
    (tmp_path / ("semantic-" + language + ".pdf")).write_bytes(data)
    pdf = PdfReader(io.BytesIO(data))
    pages = [page.extract_text() for page in pdf.pages]
    compact = "".join("".join(pages).split())
    notice = {
        "en": "Report saved. You can start reading.",
        "zh-CN": "报告已保存，可以开始阅读。",
        "zh-TW": "報告已儲存，可以開始閱讀。",
    }[language]
    assert ("".join(notice.split()) in compact) is (fault is not None)
    assert "[[N:" not in compact and "Invalid999" not in compact
    assert len(reader.findings) == (1 if fault == "one_invalid" else 2)
    appendix_link = {
        "en": "AI review and evidence context (appendix)",
        "zh-CN": "AI 审查与证据说明（附录）",
        "zh-TW": "AI 審查與證據說明（附錄）",
    }[language]
    limit_label = {
        "en": "Reading limit:",
        "zh-CN": "解读边界：",
        "zh-TW": "解讀邊界：",
    }[language]
    for page_text in pages:
        normalized = "".join(page_text.split())
        if "".join(appendix_link.split()) in normalized:
            assert "".join(limit_label.split()) in normalized
    for row in reader.findings:
        assert "".join(row.finding.text.read(language).split()) in compact
        assert "".join(row.review.reason.read(language).split()) in compact
        for context in row.numeric_context:
            assert "".join(context.wording.read(language).split()) in compact
            assert context.evidence_id in row.review.checked_evidence_ids
    for figure in reader.history_figures:
        assert "".join(figure.title.read(language).split()) in compact
    targets = set()
    for page in pdf.pages:
        assert page.indirect_reference is not None
        targets.add(page.indirect_reference.idnum)
    links = [
        annotation.get_object()["/Dest"][0].idnum
        for page in pdf.pages
        for annotation in page.get("/Annots", [])
        if "/Dest" in annotation.get_object()
    ]
    assert links and set(links) <= targets
    assert publication.model_dump_json() == before
    assert len(transport.requests) == 2 and ledger.spent == 880
