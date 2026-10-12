"""Reader translations retain canonical evidence and exact PDF return targets."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from pypdf import PdfReader

from game_market_intel.publication.model import Publication, from_joint
from game_market_intel.publication.notes import reader_notes
from game_market_intel.publication.reader import critic_text
from game_market_intel.publication.renderer import _Layout, render_pdf
from game_market_intel.publication.translation import translation_label
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    ReportTranslation,
    translation_sources,
)
from tools.verification.publication_fixtures import NOW

FIXTURE = Path(__file__).parents[3] / "frontend/src/test/joint-root.json"


@pytest.fixture(scope="module")
def original() -> JointReportExport:
    return JointReportExport.model_validate_json(FIXTURE.read_bytes())


@pytest.fixture(scope="module")
def translated(original: JointReportExport) -> JointReportExport:
    units = translation_sources(
        original.report.structured_facts,
        original.report.report_claims,
        original.critic_evidence,
    )
    presentation = JointReportPresentation(
        language="zh-CN",
        translations=tuple(
            ReportTranslation(
                unit_id=unit.unit_id,
                original_sha256=unit.sha256,
                text="合成译文：" + unit.original,
            )
            for unit in units
            if unit.model_eligible
        ),
        untranslated_unit_ids=tuple(
            unit.unit_id for unit in units if not unit.model_eligible
        ),
        coverage="partial"
        if any(not unit.model_eligible for unit in units)
        else "complete",
    )
    raw = original.model_dump(mode="json")
    raw["descriptor"]["report_language"] = "zh-CN"
    raw["presentation"] = presentation.model_dump(mode="json")
    return JointReportExport.model_validate_json(json.dumps(raw))


def test_separate_presentation_preserves_original_hash_and_pending_language(
    translated: JointReportExport,
) -> None:
    raw = translated.model_dump(mode="json")
    del raw["presentation"]
    canonical = (
        JointReportExport.model_validate_json(json.dumps(raw))
        .model_dump_json()
        .encode()
    )
    pending = from_joint(canonical, exported_at=NOW)
    assert pending.report_language is None
    assert all(
        block.original_reference is None
        for section in pending.sections
        for block in section.blocks
    )
    completed = from_joint(
        canonical, exported_at=NOW, presentation=translated.presentation
    )
    assert completed.report_language == "zh-CN"
    assert completed.canonical_sha256 == hashlib.sha256(canonical).hexdigest()
    assert completed.canonical_sha256 == pending.canonical_sha256
    with pytest.raises(ValueError, match="already has a presentation"):
        from_joint(
            translated.model_dump_json().encode(),
            exported_at=NOW,
            presentation=translated.presentation,
        )


def test_body_uses_saved_translation_while_appendix_keeps_exact_original(
    original: JointReportExport, translated: JointReportExport
) -> None:
    before = original.model_dump_json()
    publication = from_joint(translated.model_dump_json().encode(), exported_at=NOW)
    baseline = from_joint(original.model_dump_json().encode(), exported_at=NOW)
    assert publication.report_language == "zh-CN"
    assert {fact.key: fact.text for fact in publication.facts} == {
        fact.key: fact.text for fact in baseline.facts
    }
    translated_blocks = [
        block
        for section in publication.sections
        for block in section.blocks
        if block.original_reference is not None
    ]
    assert translated_blocks
    for block in translated_blocks:
        assert "合成译文：" in block.text
        assert block.original_reference in block.references
    opinion = next(
        claim
        for claim in original.report.report_claims
        if claim.classification == "analysis_inference"
    )
    retained = next(c for c in publication.claims if c.key == opinion.claim_id)
    assert retained.original_text == opinion.statement
    original_facts = {f.fact_id: f for f in original.report.structured_facts}
    for fact in publication.facts:
        if fact.translation_claims:
            expected = tuple(
                claim.claim_id
                for claim in original.report.report_claims
                if claim.classification != "analysis_inference"
                and claim.fact_ids == (fact.key,)
            )
            assert fact.translation_claims == expected
            assert original_facts[fact.key].fact_id == fact.key
    assert any(len(f.translation_claims) > 1 for f in publication.facts)
    assert original.model_dump_json() == before


@pytest.mark.parametrize("language", ("en", "zh-CN", "zh-TW"))
def test_same_language_comments_read_exactly_from_immutable_old_revisions(
    translated: JointReportExport, language: str
) -> None:
    raw = translated.model_dump(mode="json")
    raw["descriptor"]["report_language"] = language
    raw["presentation"]["language"] = language
    saved = JointReportExport.model_validate_json(json.dumps(raw))
    before = saved.model_dump_json()
    publication = from_joint(before.encode(), exported_at=NOW)
    blocks = [block for section in publication.sections for block in section.blocks]
    comments = [
        fact
        for fact in saved.report.structured_facts
        if fact.kind == "player_text"
        and fact.language == ("english" if language == "en" else "schinese")
        and saved.presentation is not None
        and any(row.unit_id == fact.fact_id for row in saved.presentation.translations)
    ]
    assert comments
    for fact in comments:
        reading = [block for block in blocks if fact.fact_id in block.references]
        assert reading
        if language == "zh-TW":
            assert any(block.original_reference == fact.fact_id for block in reading)
        else:
            assert all(block.original_reference is None for block in reading)
            assert any(block.text == fact.statement for block in reading)
            retained = next(row for row in publication.facts if row.key == fact.fact_id)
            assert not retained.translation_claims and not retained.translation_reading
    assert any(block.original_reference for block in blocks)
    assert saved.model_dump_json() == before


@pytest.mark.parametrize(
    ("language", "source_language", "matches"),
    (
        ("en", "en-US", True),
        ("zh-CN", "zh-Hans", True),
        ("zh-TW", "zh-Hant", True),
        ("zh-CN", "zh", False),
        ("zh-TW", "zh-Hans", False),
        ("zh-CN", None, False),
    ),
)
def test_critic_reading_respects_verified_language_without_losing_excerpt(
    original: JointReportExport,
    language: ReportLanguage,
    source_language: str | None,
    matches: bool,
) -> None:
    assert original.critic_evidence is not None
    row = next(
        r for r in original.critic_evidence.projection.reviews if r.snippet is not None
    ).model_copy(update={"language": source_language})
    before = row.model_dump_json()
    result = critic_text(
        row,
        eligible=True,
        language=language,
        translated_excerpt="Synthetic translation",
    )
    assert row.snippet is not None
    assert result.startswith(row.snippet if matches else "Synthetic translation")
    if matches:
        assert critic_text(row, eligible=True, language=language).startswith(
            row.snippet
        )
    assert row.model_dump_json() == before


@pytest.mark.parametrize("fault", ["return", "original", "language", "target"])
def test_incomplete_navigation_is_rejected(
    translated: JointReportExport, fault: str
) -> None:
    publication = from_joint(translated.model_dump_json().encode(), exported_at=NOW)
    raw = publication.model_dump(mode="json")
    if fault == "return":
        fact = next(f for f in raw["facts"] if f["translation_claims"])
        fact["translation_claims"] = []
    elif fault == "original":
        claim = next(c for c in raw["claims"] if c["original_text"])
        claim["original_text"] = None
    elif fault == "language":
        raw["report_language"] = None
    else:
        block = next(
            b
            for section in raw["sections"]
            for b in section["blocks"]
            if b["original_reference"]
        )
        block["original_reference"] = "fact-ffffffffffff"
    with pytest.raises(ValidationError):
        Publication.model_validate_json(json.dumps(raw))


def test_pdf_has_real_bidirectional_destinations_and_full_originals(
    translated: JointReportExport,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    publication = from_joint(translated.model_dump_json().encode(), exported_at=NOW)
    anchors: dict[str, tuple[int, float]] = {}
    original_anchor = _Layout.anchor

    def record(
        self: _Layout, key: str, title: str | None = None, level: int = 0
    ) -> None:
        if key not in self.anchors:
            anchors[key] = (self.page - 1, self.y + 15)
        original_anchor(self, key, title, level)

    monkeypatch.setattr(_Layout, "anchor", record)
    data = render_pdf(publication)
    path = tmp_path / "translated-report.pdf"
    path.write_bytes(data)
    assert path.read_bytes() == data
    reader = PdfReader(io.BytesIO(data))
    page_numbers = {
        page.indirect_reference.idnum: index
        for index, page in enumerate(reader.pages)
        if page.indirect_reference is not None
    }
    links: list[tuple[int, int, float]] = []
    for index, page in enumerate(reader.pages):
        for reference in page.get("/Annots", []):
            link = reference.get_object()
            destination = link.get("/Dest")
            if destination is not None:
                links.append(
                    (
                        index,
                        page_numbers[destination[0].idnum],
                        float(destination[3]),
                    )
                )
    text = "".join(page.extract_text() for page in reader.pages)
    compact = "".join(text.split())
    assert "合成译文：" in text
    for key in ("original", "return", "notice"):
        assert "".join(translation_label("zh-CN", key).split()) in compact
    source_page = anchors["sources"][0]
    for fact in publication.facts:
        if not fact.translation_claims:
            continue
        target_page, target_y = anchors[fact.key]
        assert target_page >= source_page
        assert any(
            source <= source_page and page == target_page and abs(y - target_y) < 0.01
            for source, page, y in links
        )
        for claim_key in fact.translation_claims:
            return_page, return_y = anchors["reading-" + claim_key]
            assert return_page <= source_page
            assert any(
                source >= source_page
                and page == return_page
                and abs(y - return_y) < 0.01
                for source, page, y in links
            )
        assert "".join(fact.text.split()) in compact
    for claim in publication.claims:
        if claim.original_text is not None:
            assert "".join(claim.original_text.split()) in compact
            assert claim.key in anchors
            assert "reading-" + claim.key in anchors


@pytest.mark.parametrize("language", ("en", "zh-TW"))
def test_saved_language_controls_pdf_navigation_and_keeps_source_text(
    translated: JointReportExport, language: str
) -> None:
    raw = translated.model_dump(mode="json")
    raw["descriptor"]["report_language"] = language
    raw["presentation"]["language"] = language
    saved = JointReportExport.model_validate_json(json.dumps(raw))
    canonical = saved.model_dump_json().encode()
    publication = from_joint(canonical, exported_at=NOW)
    data = render_pdf(publication)
    reader = PdfReader(io.BytesIO(data))
    text = "".join("".join(page.extract_text().split()) for page in reader.pages)
    if language == "zh-TW":
        assert "報告目錄" in text and "專業媒體評價" in text
        assert "來源與證據附錄" in text and "證據不足" in text
        assert "返回正文譯文" in text
        assert "Inside the report" not in text
    else:
        assert "Insidethereport" in text
        assert "Professionalcriticevaluation" in text
    assert publication.canonical_sha256 == hashlib.sha256(canonical).hexdigest()
    for section in publication.sections:
        assert "".join(section.title.split()) in text
    for fact in publication.facts:
        assert "".join(fact.text.split()) in text
    assert any(
        str(entry.get("/Title", "")) == publication.sections[0].title
        for entry in reader.outline
        if isinstance(entry, dict) and "/Title" in entry
    )


@pytest.mark.parametrize("language", ("zh-CN", "zh-TW"))
def test_translated_sample_notes_keep_counts_limits_and_originals(
    translated: JointReportExport, language: str
) -> None:
    raw = translated.model_dump(mode="json")
    raw["descriptor"]["report_language"] = language
    raw["presentation"]["language"] = language
    saved = JointReportExport.model_validate_json(json.dumps(raw))
    original = saved.model_dump_json()
    player = next(
        row
        for row in saved.report.sections
        if row.section_id == "player_feedback_themes"
    ).model_copy(update={"limitation": "Exact original player note."})
    notes = reader_notes(saved, player)
    facts = saved.report.structured_facts
    cited = {key for claim in saved.report.report_claims for key in claim.fact_ids}
    counter = "条" if language == "zh-CN" else "則"
    for source_language, label in (
        ("english", "英文"),
        ("schinese", "简体中文" if language == "zh-CN" else "簡體中文"),
    ):
        for polarity, display in (
            ("positive", "好评" if language == "zh-CN" else "好評"),
            ("negative", "差评" if language == "zh-CN" else "負評"),
        ):
            group = [
                f
                for f in facts
                if f.kind == "player_text"
                and f.language == source_language
                and f.polarity == polarity
            ]
            assert (
                f"{label} / {display}：保留 {len(group)} {counter}，"
                f"引用 {sum(f.fact_id in cited for f in group)} {counter}。"
            ) in notes
    critic = next(
        row
        for row in saved.report.sections
        if row.section_id == "professional_critic_evaluation"
    ).model_copy(update={"limitation": "Exact original critic note."})
    critic_notes = reader_notes(saved, critic)
    assert any("分母未知" in row for row in critic_notes)
    assert any("100" in row for row in critic_notes) is False
    assert any("百分制" in row for row in critic_notes)
    assert saved.model_dump_json() == original
    assert player.limitation == "Exact original player note."
    assert critic.limitation == "Exact original critic note."
