"""Chinese PDF projections preserve numeric terms, source metadata and scope."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from string import Formatter
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest
from pydantic import BaseModel
from pypdf import PdfReader

from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.evidence_copy import COPY, evidence_text
from game_market_intel.publication.model import Metric, from_joint
from game_market_intel.publication.reader import critic_exact, rounded
from game_market_intel.publication.renderer import _Layout, render_pdf
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_synthesis import JointExtractionContent
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    ReportTranslation,
    TranslationVersion,
    translation_sources,
)
from tools.verification.publication_fixtures import NOW, canonical

if TYPE_CHECKING:
    from test_joint_game_evidence import Model
else:
    from tests.unit.test_joint_game_evidence import Model


def localized(
    raw: bytes,
    language: ReportLanguage,
    version: TranslationVersion = "joint-report-translation-v2",
) -> tuple[bytes, JointReportPresentation]:
    data = json.loads(raw)
    data["descriptor"]["report_language"] = language
    original = JointReportExport.model_validate_json(json.dumps(data))
    units = translation_sources(
        original.report.structured_facts,
        original.report.report_claims,
        original.critic_evidence,
        version=version,
    )
    presentation = JointReportPresentation(
        version=version,
        language=language,
        translations=tuple(
            ReportTranslation(
                unit_id=u.unit_id,
                original_sha256=u.sha256,
                text="合成译文：" + u.original,
            )
            for u in units
            if u.model_eligible
        ),
        untranslated_unit_ids=tuple(u.unit_id for u in units if not u.model_eligible),
        coverage="partial" if any(not u.model_eligible for u in units) else "complete",
    )
    return original.model_dump_json().encode(), presentation


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_quality_readings_keep_each_critic_metric_bound_to_its_own_fact(
    language: ReportLanguage,
) -> None:
    from game_market_intel.research_reports.quality_pair.editions import (
        base_readings,
        make_reading,
    )

    fixture = Path(__file__).parents[3] / "frontend/src/test/joint-root.json"
    raw, presentation = localized(fixture.read_bytes(), language)
    saved = JointReportExport.model_validate_json(raw)
    fields = {fact.fact_id: fact for fact in saved.report.structured_facts}
    scores = {
        "/top_critic_average": "84.25 / 100",
        "/all_numeric_review_average": "80.00 / 100",
        "/critics_recommend_percent": "77.75%",
    }
    previous = base_readings(saved, presentation, language, legacy_metric_blocks=True)
    current = base_readings(saved, presentation, None)
    selected = {
        c.claim_id: {"draft": c.statement, "support": list(c.fact_ids), "contrary": []}
        for c in saved.report.report_claims
        if c.classification == "observation" and fields[c.fact_ids[0]].locator in scores
    }
    assert len(selected) == 6
    assert set(current) == set(previous)
    assert {k for k in current if current[k] != previous[k]} == set(selected)
    edition = make_reading(saved, selected, {}, language, current, {}, None)
    for row in edition["units"]:
        key = row["unit_id"]
        assert row["fact_ids"] == selected[key]["support"]
        (ref,) = row["fact_ids"]
        metric = fields[ref].locator
        assert all(value in previous[key] for value in scores.values())
        assert evidence_text(language, metric[1:]) in row["reading"]
        for text in (row["original"], row["reading"]):
            assert {value for value in scores.values() if value in text} == {
                scores[metric]
            }


@pytest.mark.parametrize("language", ["zh-CN", "zh-TW"])
@pytest.mark.parametrize(
    "case", ["reader-boundaries", "reader-percent", "critic-without-excerpt"]
)
def test_localized_numeric_chapters_preserve_values_and_complete_originals(
    language: ReportLanguage,
    case: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, presentation = localized(canonical(case), language)
    saved = JointReportExport.model_validate_json(raw)
    baseline = from_joint(raw, exported_at=NOW)
    result = from_joint(raw, exported_at=NOW, presentation=presentation)
    assert result.canonical_sha256 == hashlib.sha256(raw).hexdigest()
    assert result.facts == baseline.facts or (
        [(f.key, f.text, f.qualifications, f.claims) for f in result.facts]
        == [(f.key, f.text, f.qualifications, f.claims) for f in baseline.facts]
    )
    critics = next(
        s for s in result.sections if s.key == "professional_critic_evaluation"
    )
    prices = next(s for s in result.sections if s.key == "pricing_and_promotions")
    body = "\n".join(b.text for b in critics.blocks)
    assert "分母未知" in body
    assert ("未阅读全文" if language == "zh-CN" else "未閱讀全文") in body
    assert "Original numeric verdict" not in body and "Top Critic Average" not in body
    assert saved.critic_evidence is not None and saved.pricing is not None
    for row in saved.critic_evidence.projection.reviews:
        block = next(b for b in critics.blocks if b.url == row.external_url)
        assert ("观察" if language == "zh-CN" else "觀察") in block.label
        assert block.references
        assert str(row.original_numeric_score) in block.text
        assert rounded(row.normalized_score) + " / 100" in block.text
        if row.snippet is None:
            assert "Exact retained source metadata" not in block.text
            assert any(b.text == critic_exact(row) for b in result.outcomes)
    if saved.critic_evidence.projection.limitation:
        assert any(
            b.text == saved.critic_evidence.projection.limitation
            for b in result.outcomes
        )
    if case == "reader-boundaries":
        assert "92.86 / 100" in body and "90.88 / 100" in body and "96.67%" in body
        assert "4 / 5" in body and "4 / 20" not in body
    if case == "reader-percent":
        assert "87%" in body and "87 x%" not in body and "87 / 1;" not in body
        assert any("short format: x%." in fact.text for fact in result.facts)
    for offer in saved.pricing.offers:
        block = next(b for b in prices.blocks if b.url == offer.url)
        assert "USD 89.12" in block.text and "USD 100.00" in block.text
        assert "13%" in block.text and "Windows" in block.text
        assert reader_timestamp(offer.timestamp) in block.text and "未知" in block.text
        assert "voucher:" not in block.text and "Expiry:" not in block.text
    assert "Requested streams" not in result.scope
    assert "六" in result.scope and saved.descriptor.scope.locale in result.scope
    player = next(s for s in result.sections if s.key == "player_feedback_themes")
    assert any("英文" in b.label for b in player.blocks)
    assert any(
        ("简体中文" if language == "zh-CN" else "簡體中文") in b.label
        for b in player.blocks
    )
    assert all("unknown" not in b.label.casefold() for b in player.blocks)
    assert result.metrics[0].value == baseline.metrics[0].value
    assert "分母未知" in result.metrics[0].qualification
    strips: list[tuple[str, ...]] = []
    draw_strip = _Layout.metric_strip

    def record_strip(
        self: _Layout,
        metrics: tuple[Metric, ...],
        *,
        dark: bool = False,
        compact: bool = False,
    ) -> None:
        if not dark:
            strips.append(tuple(metric.kind for metric in metrics))
        draw_strip(self, metrics, dark=dark, compact=compact)

    monkeypatch.setattr(_Layout, "metric_strip", record_strip)
    data = render_pdf(result)
    assert strips == [("critic",), ("price",)]
    (tmp_path / f"{case}-{language}.pdf").write_bytes(data)
    text = "".join(
        "".join(p.extract_text().split()) for p in PdfReader(io.BytesIO(data)).pages
    )
    for fact in baseline.facts:
        assert "".join(fact.text.split()) in text
    for block in result.outcomes:
        assert "".join(block.text.split()) in text
    assert saved.model_dump_json().encode() == raw


@pytest.mark.parametrize("language", ["zh-CN", "zh-TW"])
@pytest.mark.parametrize(
    "version", ["joint-report-translation-v1", "joint-report-translation-v2"]
)
def test_unselected_critic_excerpt_has_versioned_coverage_and_exact_pdf_links(
    language: ReportLanguage,
    version: TranslationVersion,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parse_all = Model.parse

    def select_subset(
        self: Model,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> SimpleNamespace:
        result = parse_all(
            self,
            model=model,
            instructions=instructions,
            input=input,
            text_format=text_format,
            store=store,
        )
        if isinstance(result.output_parsed, JointExtractionContent):
            selected = tuple(
                f["fact_id"]
                for f in json.loads(input)["facts"]
                if "An untranslated retained excerpt." not in f["statement"]
            )
            result.output_parsed = result.output_parsed.model_copy(
                update={"selected_fact_ids": selected}
            )
        return result

    monkeypatch.setattr(Model, "parse", select_subset)
    raw, presentation = localized(canonical("critic-unselected"), language, version)
    saved = JointReportExport.model_validate_json(raw)
    result = from_joint(raw, exported_at=NOW, presentation=presentation)
    baseline = from_joint(raw, exported_at=NOW)
    translated_ids = {t.unit_id for t in presentation.translations}
    cited_ids = {key for c in saved.report.report_claims for key in c.fact_ids}
    unselected = [
        fact
        for fact in saved.report.structured_facts
        if fact.kind == "critic_entry" and fact.fact_id not in cited_ids
    ]
    assert len(unselected) == 1
    fact = unselected[0]
    current = version == "joint-report-translation-v2"
    assert (fact.fact_id in translated_ids) is current
    assert saved.critic_evidence is not None
    row = saved.critic_evidence.projection.reviews[int(fact.locator.rsplit("/", 1)[1])]
    assert row.snippet == "An untranslated retained excerpt."
    body = [b for section in result.sections for b in section.blocks]
    block = next(b for b in body if b.url == row.external_url)
    if current:
        assert block.original_reference == fact.fact_id
        assert "合成译文：" + row.snippet in block.text
        assert not result.translation_limitations
    else:
        assert evidence_text(language, "original_excerpt_in_appendix") in block.text
        assert block.original_reference is None
        assert result.translation_limitations == (
            evidence_text(language, "translation_legacy_gap"),
        )
        assert all(row.snippet not in b.text for b in body)
    assert fact.fact_id in block.references
    assert str(row.original_numeric_score) in block.text
    assert rounded(row.normalized_score) + " / 100" in block.text
    assert any(row.snippet in b.text for s in baseline.sections for b in s.blocks)
    appendix = next(f for f in result.facts if f.key == fact.fact_id)
    assert (
        appendix.text == next(f for f in baseline.facts if f.key == fact.fact_id).text
    )
    assert row.snippet in appendix.text and not appendix.translation_claims
    assert appendix.translation_reading is current
    anchors: dict[str, tuple[int, float]] = {}
    draw_anchor = _Layout.anchor

    def record(
        self: _Layout, key: str, title: str | None = None, level: int = 0
    ) -> None:
        if key not in self.anchors:
            anchors[key] = (self.page - 1, self.y + 15)
        draw_anchor(self, key, title, level)

    monkeypatch.setattr(_Layout, "anchor", record)
    data = render_pdf(result)
    (tmp_path / f"unselected-critic-{language}.pdf").write_bytes(data)
    reader = PdfReader(io.BytesIO(data))
    pages = {
        p.indirect_reference.idnum: index
        for index, p in enumerate(reader.pages)
        if p.indirect_reference is not None
    }
    compact = "".join("".join(p.extract_text().split()) for p in reader.pages)
    assert compact.count("".join(row.snippet.split())) == (2 if current else 1)
    target_page, target_y = anchors[fact.fact_id]
    source_page = anchors["sources"][0]
    assert target_page >= source_page
    assert any(
        index < source_page
        and pages[destination[0].idnum] == target_page
        and abs(float(destination[3]) - target_y) < 0.01
        for index, page in enumerate(reader.pages)
        for ref in page.get("/Annots", [])
        if (destination := ref.get_object().get("/Dest")) is not None
    )
    if current:
        reading_page, reading_y = anchors["reading-" + fact.fact_id]
        assert any(
            index == target_page
            and pages[destination[0].idnum] == reading_page
            and abs(float(destination[3]) - reading_y) < 0.01
            for index, page in enumerate(reader.pages)
            for ref in page.get("/Annots", [])
            if (destination := ref.get_object().get("/Dest")) is not None
        )
    assert raw == saved.model_dump_json().encode()


@pytest.mark.parametrize("language", ["zh-CN", "zh-TW"])
def test_selected_edition_prices_remain_attributed_to_base_game(
    language: ReportLanguage,
) -> None:
    path = Path(__file__).parents[3] / "frontend/src/test/edition-base-root.json"
    raw, presentation = localized(path.read_bytes(), language)
    saved = JointReportExport.model_validate_json(raw)
    result = from_joint(raw, exported_at=NOW, presentation=presentation)
    base = saved.descriptor.scope.edition_base
    assert base is not None
    assert (
        saved.report.research_object.title in result.scope
        and base.title in result.scope
    )
    price = next(s for s in result.sections if s.key == "pricing_and_promotions")
    note = price.blocks[0].text
    assert saved.report.research_object.title in note and base.title in note
    assert ("未取得所选版本" if language == "zh-CN" else "未取得所選版本") in note
    price_label = result.metrics[-1].label
    assert ("游戏本体" if language == "zh-CN" else "遊戲本體") in price_label
    assert all(
        "edition-exclusive" not in b.text for s in result.sections for b in s.blocks
    )


def test_every_fixed_copy_variant_retains_its_interpolation_fields() -> None:
    formatter = Formatter()
    for key, variants in COPY.items():
        fields = [
            {name for _, name, _, _ in formatter.parse(v) if name} for v in variants
        ]
        assert fields[0] == fields[1] == fields[2], key
        for language in (None, "en", "zh-CN", "zh-TW"):
            rendered = evidence_text(language, key, **{f: f"[{f}]" for f in fields[0]})
            assert all(f"[{f}]" in rendered for f in fields[0])
