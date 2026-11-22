"""Concise export keeps local evidence and protected, read-only navigation."""

from __future__ import annotations

import io
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pypdf import PageObject, PdfReader
from pypdf.generic import DictionaryObject

from game_market_intel.publication.appendix import retained_excerpt, saved_evidence_url
from game_market_intel.publication.model import Publication, from_joint
from game_market_intel.publication.renderer import BOTTOM, TOP, render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage
from tools.verification.publication_fixtures import NOW, canonical, prepared

if TYPE_CHECKING:
    from test_audience_pdf import audience_publication
else:
    from tests.unit.test_audience_pdf import audience_publication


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


def test_saved_link_uses_configured_origin_and_exact_translation_revision() -> None:
    url = saved_evidence_url(
        "https://reports.example.test", "report-123", "zh-CN", UUID(int=1)
    )
    assert url == (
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
def test_publication_rejects_wrong_owner_path_or_private_link_parameters(
    monkeypatch: pytest.MonkeyPatch,
    suffix: str,
) -> None:
    value = audience_publication(monkeypatch)
    data = value.model_dump()
    data["saved_evidence_url"] = "https://reports.example.test" + suffix.replace(
        "{id}", value.report_id
    )
    with pytest.raises(ValueError):
        Publication.model_validate(data)


def test_saved_appendix_groups_unused_records_and_keeps_the_image_licence() -> None:
    raw = canonical("rich-artwork")
    standalone, assets = prepared("rich-artwork", original=raw)
    url = saved_evidence_url("https://reports.example.test", standalone.report_id, "en")
    hosted = from_joint(raw, exported_at=NOW, saved_evidence_url=url)
    assert standalone.canonical_sha256 == hosted.canonical_sha256
    changed = [
        (original.text, brief.text)
        for original, brief in zip(standalone.facts, hosted.facts, strict=True)
        if original.text != brief.text
    ]
    assert changed and all(
        original.startswith(brief + "\nExact stored") for original, brief in changed
    )
    standalone_facts = (
        ("uncited-record", "Unselected supporting record."),
        ("direct-citation", "Directly linked retained observation."),
    )
    template = hosted.facts[0]
    extra = tuple(
        template.model_copy(
            update={
                "key": key,
                "text": text,
                "claims": (),
                "translation_claims": (),
                "translation_reading": False,
            }
        )
        for key, text in standalone_facts
    )
    direct = hosted.outcomes[0].model_copy(update={"references": ("direct-citation",)})
    view = Publication.model_validate(
        {
            **hosted.model_dump(),
            "facts": (*hosted.facts, *extra),
            "outcomes": (*hosted.outcomes, direct),
        }
    )
    pdf = PdfReader(io.BytesIO(render_pdf(view, assets)))
    pages = [" ".join(body_text(page).split()) for page in pdf.pages]
    contents = " ".join(pages)
    assert "Additional retained records" in contents
    assert "Unselected supporting record." not in contents
    assert "Directly linked retained observation." in contents
    assert (
        "Exact stored critic data:" not in contents and "Owned chapter:" not in contents
    )
    assert any(
        "IGDB is the retrieval service" in page and "copyrights" in page
        for page in pages
    )
    assert (
        "Use basis:" in pages[-1]
        and assets.images[-1].provenance.source_url in pages[-1]
    )


def test_excerpt_retains_whole_sentences_decimals_and_protected_originals() -> None:
    opening = "The original value is 19.99 and remains an estimate. " * 6
    text = opening + "The rest of the original is retained. " * 30
    shown = retained_excerpt(text)
    assert len(shown) <= 650 and text.startswith(shown) and shown.endswith(".")
    assert "19.99" in shown
    assert retained_excerpt(text, preserve=True) == text
    assert retained_excerpt("单一很长句子" * 150) == "单一很长句子" * 150
    assert retained_excerpt("not " + "qualified " * 100) == "not " + "qualified " * 100


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_compact_pdf_reduces_dense_appendix_without_mutating_evidence(
    monkeypatch: pytest.MonkeyPatch,
    language: ReportLanguage,
    tmp_path: Path,
) -> None:
    full = audience_publication(monkeypatch, language, dense=True)
    before = full.model_dump_json()
    url = saved_evidence_url("https://reports.example.test", full.report_id, language)
    data = full.model_dump()
    data["saved_evidence_url"] = url
    value = Publication.model_validate(data)
    complete = render_pdf(full)
    concise = render_pdf(value)
    (tmp_path / f"complete-{language}.pdf").write_bytes(complete)
    (tmp_path / f"concise-{language}.pdf").write_bytes(concise)
    reader = PdfReader(io.BytesIO(concise))
    assert len(reader.pages) < len(PdfReader(io.BytesIO(complete)).pages) * 0.7
    text = "".join("".join(page.extract_text().split()) for page in reader.pages)
    assert "192" in text and "64" in text
    assert "/language_supports/191" not in text
    assert "Language63longname" not in text  # The exact list is in saved Evidence.
    assert value.commercial == full.commercial and full.model_dump_json() == before
    assert value.commercial is not None
    audience = value.commercial.presentation.audience
    assert audience is not None and audience.material is not None
    coverage = audience.material.subjects[0].coverage
    assert coverage is not None and len(coverage.rows) == 192
    assert coverage.rows[-1].locator == "/language_supports/191"
    for claim in full.claims:
        if claim.original_text:
            assert "".join(claim.original_text.split()) in text
    for fact in full.facts:
        if fact.translation_claims or fact.translation_reading:
            assert "".join(fact.text.split()) in text
    page_ids = {
        page.indirect_reference.idnum
        for page in reader.pages
        if page.indirect_reference
    }
    external = []
    for page in reader.pages:
        for reference in page.get("/Annots", []):
            annotation = reference.get_object()
            if "/Dest" in annotation:
                assert annotation["/Dest"][0].idnum in page_ids
            if "/A" in annotation and "/URI" in annotation["/A"]:
                external.append(annotation["/A"]["/URI"])
    assert url in external
    assert all("token=" not in item and "api_key=" not in item for item in external)
    assert any(item == source.url for item in external for source in full.sources)
    # Regression: the final offer's citation row must not occupy a separate page.
    last = full.facts[-1]
    tail = "".join(last.text[-100:].split())
    page_texts = ["".join(page.extract_text().split()) for page in reader.pages]
    owner_page = next(text for text in reversed(page_texts) if tail in text)
    source_index = next(
        index
        for index, source in enumerate(full.sources, 1)
        if source.key == last.source
    )
    assert f"[S{source_index:02}]" in owner_page
    index_title = {
        "en": "Claim index / original ownership",
        "zh-CN": "结论索引与原始归属",
        "zh-TW": "結論索引與原始歸屬",
    }[language]
    index_page = next(
        text for text in page_texts if "".join(index_title.split()) in text
    )
    chapter_order = {s.key: i for i, s in enumerate(full.sections)}
    first_claim = min(full.claims, key=lambda c: chapter_order[c.section])
    assert f"[C{full.claims.index(first_claim) + 1:02}]" in index_page
    for claim_id in last.claims:
        claim_index = next(
            index for index, claim in enumerate(full.claims, 1) if claim.key == claim_id
        )
        assert f"[C{claim_index:02}]" in owner_page
