"""The saved reader and PDF share exact wording and original evidence roles."""

from hashlib import sha256
from io import BytesIO

import pytest
from pydantic import ValidationError
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.reviewed_reading import (
    ReviewedParagraph,
    ReviewedReading,
)
from tools.verification.publication_fixtures import NOW, canonical


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_pdf_uses_the_saved_wording_and_links_to_original_facts(
    language: ReportLanguage,
) -> None:
    raw = canonical("reader-boundaries")
    source = JointReportExport.model_validate_json(raw)
    claim = source.report.report_claims[0]
    section = source.report.sections[1].section_id
    row = ReviewedParagraph(
        unit_id=claim.claim_id,
        section=section,
        text="Verified reading",
        credit="Source attribution",
        supporting=claim.fact_ids,
        opposing=(),
    )
    remaining = next(
        f.fact_id
        for f in source.report.structured_facts
        if f.fact_id not in claim.fact_ids
    )
    strategy = ReviewedParagraph(
        unit_id="f-example",
        section=section,
        text="Scoped finding",
        rationale="Saved rationale",
        limitations="Saved limits",
        condition="Saved condition",
        validation_metric="Saved measure",
        stop_condition="Saved stop condition",
        priority="Saved priority",
        credit="",
        supporting=claim.fact_ids,
        opposing=(remaining,),
    )
    reading = ReviewedReading(
        version="reviewed-reading-v1",
        language=language,
        original_sha256=sha256(raw).hexdigest(),
        edition_sha256="1" * 64,
        review_sha256="2" * 64,
        paragraphs=(row, strategy),
    )
    reading.check_original(raw, language, now=NOW)
    pdf = from_joint(raw, exported_at=NOW, reviewed=reading)
    assert pdf.report_language == language
    # A saved profile field may already be a cited reviewed paragraph.
    assert pdf.metadata == (("Reviewed edition", pdf.title),)
    rendered = PdfReader(BytesIO(render_pdf(pdf, AssetBundle())))
    visible = "".join("".join(page.extract_text().split()) for page in rendered.pages)
    label = {"en": "Reviewededition", "zh-CN": "审查阅读版", "zh-TW": "審查閱讀版"}
    assert label[language] in visible
    assert "Verifiedreading" in visible
    blocks = pdf.sections[1].blocks
    assert (blocks[0].text, blocks[0].label, blocks[0].references) == (
        row.text,
        row.credit,
        row.supporting,
    )
    assert [b.text for b in blocks[1:-1]] == [
        strategy.text,
        strategy.rationale,
        strategy.limitations,
        strategy.condition,
        strategy.validation_metric,
        strategy.stop_condition,
        strategy.priority,
    ]
    for detail in (
        "Savedcondition",
        "Savedmeasure",
        "Savedstopcondition",
        "Savedpriority",
    ):
        assert detail in visible
    assert blocks[1].references == strategy.supporting
    assert blocks[-1].references == strategy.opposing
    assert {f.key for f in pdf.facts} == set((*row.supporting, remaining))
    assert all(not s.blocks for s in (*pdf.sections[:1], *pdf.sections[2:]))
    with pytest.raises(ValueError, match="different original claim"):
        wrong = row.model_copy(update={"supporting": (remaining,)})
        reading.model_copy(update={"paragraphs": (wrong,)}).check_original(
            raw, language, now=NOW
        )
    with pytest.raises(ValueError, match="requested original"):
        reading.check_original(raw + b" ", language, now=NOW)
    with pytest.raises(ValidationError, match="Repeated reviewed paragraph"):
        ReviewedReading.model_validate(
            {**reading.model_dump(), "paragraphs": (row, row)}
        )
