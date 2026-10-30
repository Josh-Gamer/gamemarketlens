"""SC45 saved-reader exports retain evidence while reducing repeated appendix text."""

from __future__ import annotations

import io
from pathlib import Path
from uuid import UUID

import pytest
from pypdf import PageObject, PdfReader
from pypdf.generic import DictionaryObject

from game_market_intel.publication.appendix import retained_excerpt, saved_evidence_url
from game_market_intel.publication.model import (
    Publication,
    PublicationFact,
    TextBlock,
    from_joint,
)
from game_market_intel.publication.renderer import BOTTOM, TOP, render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_presentation import present_strategy
from tools.verification.competition_reader_fixture import reader_fixture
from tools.verification.strategy_language_fixture import presentation

KEYS = ("strengths", "weaknesses_and_player_pain_points")


def body_text(page: PageObject) -> str:
    parts: list[str] = []

    def collect(
        text: str,
        _cm: list[float],
        tm: list[float],
        _font: DictionaryObject | None,
        _size: float,
    ) -> None:
        # Exclude only the running frame, so continuous originals can span pages.
        if BOTTOM <= tm[5] <= TOP:
            parts.append(text)

    page.extract_text(visitor_text=collect)
    return "".join(parts)


def reader_publication(
    language: ReportLanguage = "en", *, dense: bool = False, compact: bool = False
) -> Publication:
    raw, saved = reader_fixture()
    value = from_joint(
        raw,
        exported_at=saved.artifact.generated_at,
        presentation=presentation(raw, language),
        strategy=present_strategy(saved, now=saved.artifact.generated_at),
    )
    # Invented missing-coverage and long-evidence cases, never saved production data.
    notes = {
        "en": (
            "No usable review sample was retained; "
            "this does not prove an absence of concerns."
        ),
        "zh-CN": "未保留可用的评论样本；这不能证明玩家没有顾虑。",
        "zh-TW": "未保留可用的評論樣本；這不能證明玩家沒有顧慮。",
    }
    original = (
        "No usable review sample was retained. Retrieved 2026-10-01T00:00:00+00:00."
    )
    sections = tuple(
        section.model_copy(
            update={
                "status": "not_collected",
                "blocks": (),
                "limitation": original,
                "reader_notes": (notes[language],),
            }
        )
        if section.key in KEYS
        else section.model_copy(
            update={"blocks": (TextBlock(text="Retained feedback finding."),)}
        )
        if section.key == "player_feedback_themes"
        else section
        for section in value.sections
    )
    facts = value.facts
    if dense:
        text = (
            "This synthetic opening describes a bounded observation at 19.99 USD. " * 7
            + "The retained remainder describes separate context and is not a summary. "
            * 15
        )
        facts = tuple(
            fact.model_copy(update={"text": fact.text + " " + text})
            if fact.translation_claims or fact.translation_reading
            else fact
            for fact in facts
        ) + tuple(
            PublicationFact(
                key=f"fact-reader-extra-{index}",
                source=value.sources[0].key,
                locator=f"/synthetic/{index}",
                text=f"Sample {index}. " + text,
                qualifications="Synthetic fixture; not representative.",
                claims=(),
            )
            for index in range(18)
        )
    data = value.model_dump()
    data.update(sections=sections, facts=facts)
    if compact:
        data["saved_evidence_url"] = saved_evidence_url(
            "https://reports.example.test", value.report_id, language, UUID(int=1)
        )
    return Publication.model_validate(data)


def test_saved_link_uses_configured_origin_and_exact_translation_revision() -> None:
    assert saved_evidence_url(
        "https://reports.example.test", "report-123", "zh-CN", UUID(int=1)
    ) == (
        "https://reports.example.test/reports/report-123?language=zh-CN"
        "&revision=00000000-0000-0000-0000-000000000001#evidence"
    )


@pytest.mark.parametrize(
    "origin",
    [
        None,
        "http://127.0.0.1:20821",
        "https://localhost",
        "https://example.test/other",
        "https://example.test?token=secret",
        "https://user:password@example.test",
    ],
)
def test_unusable_link_keeps_complete_standalone_appendix(origin: str | None) -> None:
    assert saved_evidence_url(origin, "report-123", "en") is None


@pytest.mark.parametrize(
    "suffix",
    [
        "/reports/another#evidence",
        "/reports/{id}#unknown",
        "/reports/{id}?language=unknown#evidence",
        "/reports/{id}?token=value#evidence",
        "/reports/{id}?revision=wrong#evidence",
        "/reports/{id}?language=en&language=zh-CN#evidence",
    ],
)
def test_publication_rejects_wrong_report_or_private_link_parameters(
    suffix: str,
) -> None:
    value = reader_publication()
    data = value.model_dump()
    data["saved_evidence_url"] = "https://reports.example.test" + suffix.replace(
        "{id}", value.report_id
    )
    with pytest.raises(ValueError):
        Publication.model_validate(data)


def test_excerpt_retains_whole_sentences_decimals_and_protected_originals() -> None:
    text = "The original value is 19.99 and remains an estimate. " * 40
    shown = retained_excerpt(text)
    assert len(shown) <= 650 and text.startswith(shown) and shown.endswith(".")
    assert "19.99" in shown
    assert retained_excerpt(text, preserve=True) == text
    assert retained_excerpt("单一很长句子" * 150) == "单一很长句子" * 150
    assert retained_excerpt("not " + "qualified " * 100) == "not " + "qualified " * 100


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_compact_pdf_preserves_originals_and_real_links(
    language: ReportLanguage, tmp_path: Path
) -> None:
    full = reader_publication(language, dense=True)
    before = full.model_dump_json()
    value = reader_publication(language, dense=True, compact=True)
    complete = render_pdf(full)
    concise = render_pdf(value)
    (tmp_path / f"complete-{language}.pdf").write_bytes(complete)
    (tmp_path / f"concise-{language}.pdf").write_bytes(concise)
    pdf = PdfReader(io.BytesIO(concise))
    assert len(pdf.pages) < len(PdfReader(io.BytesIO(complete)).pages)
    compact = "".join("".join(body_text(page).split()) for page in pdf.pages)
    assert value.facts == full.facts and value.claims == full.claims
    assert value.strategy == full.strategy and full.model_dump_json() == before
    for claim in full.claims:
        if claim.original_text:
            assert "".join(claim.original_text.split()) in compact
    for fact in full.facts:
        if fact.translation_claims or fact.translation_reading:
            assert "".join(fact.text.split()) in compact
        else:
            assert "".join(retained_excerpt(fact.text).split()) in compact
    assert full.strategy is not None
    counter_ids = {
        key for item in full.strategy.findings for key in item.finding.counterevidence
    }
    for evidence in full.strategy.evidence:
        if evidence.evidence_id in counter_ids:
            assert "".join(evidence.statement.split()) in compact
    assert "Syntheticfixture;notrepresentative." in compact
    assert full.canonical_sha256 in compact
    page_ids = {p.indirect_reference.idnum for p in pdf.pages if p.indirect_reference}
    external = []
    for page in pdf.pages:
        for reference in page.get("/Annots", []):
            annotation = reference.get_object()
            if "/Dest" in annotation:
                assert annotation["/Dest"][0].idnum in page_ids
            if "/A" in annotation and "/URI" in annotation["/A"]:
                external.append(annotation["/A"]["/URI"])
    assert value.saved_evidence_url in external
    assert all("token=" not in link and "api_key=" not in link for link in external)
    assert all(source.url in external for source in full.sources)
    last = full.facts[-1]
    tail = "".join(retained_excerpt(last.text)[-100:].split())
    pages = ["".join(page.extract_text().split()) for page in pdf.pages]
    last_page = next(text for text in reversed(pages) if tail in text)
    index_title = {
        "en": "Claim index / original ownership",
        "zh-CN": "结论索引与原始归属",
        "zh-TW": "結論索引與原始歸屬",
    }[language]
    index_page = next(text for text in pages if "".join(index_title.split()) in text)
    assert "[C01]" in index_page
    assert "[S01]" in last_page
