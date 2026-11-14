"""Shared originals remain complete, distinct and navigable in concise PDFs."""

from __future__ import annotations

import hashlib
import io
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pypdf import PdfReader

from game_market_intel.publication.appendix import saved_evidence_url
from game_market_intel.publication.appendix_reuse import existing_evidence, return_links
from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import Publication
from game_market_intel.publication.renderer import _Layout, render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_contract import StrategyEvidence
from game_market_intel.research_reports.strategy_presentation import present_strategy

if TYPE_CHECKING:
    from test_news_pdf import publication
    from test_publication_brief_appendix import body_text
    from test_saved_news import fixture
    from test_strategy_news_generation import generate
else:
    from tests.unit.test_news_pdf import publication
    from tests.unit.test_publication_brief_appendix import body_text
    from tests.unit.test_saved_news import fixture
    from tests.unit.test_strategy_news_generation import generate


def combined(language: ReportLanguage = "en") -> Publication:
    case = fixture(source_failure=True)
    value = publication(case, language)
    saved, _ = generate(case)
    data = value.model_dump()
    data["strategy"] = present_strategy(saved, now=case.value.completed_at).model_dump()
    data["saved_evidence_url"] = saved_evidence_url(
        "https://reports.example.test", value.report_id, language
    )
    return Publication.model_validate(data)


def root_evidence(value: Publication) -> StrategyEvidence:
    assert value.strategy is not None
    return next(
        row
        for row in value.strategy.evidence
        if any(fact.key == row.original_fact_id for fact in value.facts)
    )


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_shared_passages_keep_qualifications_and_bidirectional_links(
    language: ReportLanguage, tmp_path: Path
) -> None:
    initial = combined(language)
    assert initial.news is not None and initial.strategy is not None
    data = initial.model_dump()
    news_row = data["news"]["presentation"]["evidence"][0]["evidence"]
    root_row = root_evidence(initial)
    markers = ("Retained news qualification.", "Retained translated qualification.")
    for key, original, marker in (
        (news_row["evidence_id"], news_row["statement"], markers[0]),
        (root_row.evidence_id, root_row.statement, markers[1]),
    ):
        statement = original + " Limited source context." * 40 + " " + marker
        target = next(
            row for row in data["strategy"]["evidence"] if row["evidence_id"] == key
        )
        target["statement"] = statement
        target["content_sha256"] = hashlib.sha256(statement.encode()).hexdigest()
        if key == news_row["evidence_id"]:
            news_row.update(target)
        else:
            fact = next(
                row for row in data["facts"] if row["key"] == root_row.original_fact_id
            )
            fact["text"] = statement
            # Existing translation ownership stays unchanged; the counter-role
            # below requires this complete original even without translation.
    # A distinct finding contrasts the root record; roles never overlap.
    other = next(
        row
        for row in data["strategy"]["findings"]
        if root_row.evidence_id not in row["finding"]["supports"]
    )
    other["finding"]["counterevidence"] = (root_row.evidence_id,)
    other["review"]["checked_evidence_ids"] += (root_row.evidence_id,)
    value = Publication.model_validate(data)
    before = initial.model_dump_json(), value.model_dump_json()
    pdf_bytes = render_pdf(value, AssetBundle())
    (tmp_path / (language + "-shared.pdf")).write_bytes(pdf_bytes)
    pdf = PdfReader(io.BytesIO(pdf_bytes))
    compact = "".join("".join(body_text(page) for page in pdf.pages).split())
    for marker in markers:
        assert compact.count("".join(marker.split())) == 1
    for fact in value.facts:
        if fact.translation_claims or fact.translation_reading:
            assert "".join(fact.text.split()) in compact
    assert "AnalysisSHA-256:" not in compact
    assert "DatasetSHA-256:" not in compact
    assert "SpecificationSHA-256:" not in compact
    assert "DiscoverySHA-256:" not in compact
    assert "ProfileSHA-256:" not in compact
    assert value.strategy is not None
    layout = _Layout(value, AssetBundle(), "ocean")
    for row in value.strategy.evidence:
        shared = existing_evidence(layout, row)
        if shared is None:
            continue
        target, label = shared
        assert "".join(label.split()) in compact
        backlinks = return_links(layout, target)
        assert any(
            destination == "strategy-" + row.evidence_id for _, destination in backlinks
        )
        assert all("".join(text.split()) in compact for text, _ in backlinks)
    pages = {page.indirect_reference for page in pdf.pages}
    external: list[str] = []
    for page in pdf.pages:
        for reference in page.get("/Annots", []):
            link = reference.get_object()
            if "/Dest" in link:
                assert link["/Dest"][0] in pages
            if "/A" in link and "/URI" in link["/A"]:
                external.append(str(link["/A"]["/URI"]))
    assert value.saved_evidence_url in external
    assert news_row["source_url"] in external and root_row.source_url in external
    standalone = Publication.model_validate(
        {**value.model_dump(), "saved_evidence_url": None}
    )
    full_pdf = PdfReader(io.BytesIO(render_pdf(standalone, AssetBundle())))
    full = "".join("".join(body_text(page) for page in full_pdf.pages).split())
    for marker in markers:
        assert full.count("".join(marker.split())) == 2
    assert "AnalysisSHA-256:" in full
    assert "DatasetSHA-256:" in full
    assert "SpecificationSHA-256:" in full
    assert "DiscoverySHA-256:" in full
    assert "ProfileSHA-256:" in full
    assert before == (initial.model_dump_json(), value.model_dump_json())


@pytest.mark.parametrize(
    "field", ["subject", "original", "locator", "source", "statement"]
)
def test_similar_root_evidence_is_not_merged(field: str) -> None:
    value = combined()
    row = root_evidence(value)
    layout = _Layout(value, AssetBundle(), "ocean")
    assert existing_evidence(layout, row) is not None
    changes: dict[str, dict[str, str]] = {
        "subject": {"subject_id": "other-subject"},
        "original": {"original_sha256": "0" * 64},
        "locator": {"locator": row.locator + "/other"},
        "source": {"source_url": row.source_url + "?different=1"},
        "statement": {"statement": row.statement + " Different qualification."},
    }
    assert isinstance(changes[field], dict)
    assert existing_evidence(layout, row.model_copy(update=changes[field])) is None


@pytest.mark.parametrize("field", ["observed_at", "reading_extent", "statement"])
def test_news_with_different_scope_or_time_keeps_its_own_record(field: str) -> None:
    value = combined()
    assert value.news is not None
    row = value.news.presentation.evidence[0].evidence
    layout = _Layout(value, AssetBundle(), "ocean")
    assert existing_evidence(layout, row) is not None
    changes = {
        "observed_at": row.observed_at + timedelta(seconds=1),
        "reading_extent": "other retained scope",
        "statement": row.statement + " Different qualification.",
    }
    assert (
        existing_evidence(layout, row.model_copy(update={field: changes[field]}))
        is None
    )


def test_standalone_and_missing_strategy_never_create_dangling_reuse_links() -> None:
    value = combined()
    row = root_evidence(value)
    for changes in ({"saved_evidence_url": None}, {"strategy": None}):
        altered = Publication.model_validate({**value.model_dump(), **changes})
        layout = _Layout(altered, AssetBundle(), "ocean")
        assert existing_evidence(layout, row) is None
        assert return_links(layout, row.original_fact_id) == ()
