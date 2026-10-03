"""Chinese PDF projections preserve numeric terms, source metadata and scope."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from string import Formatter

import pytest
from pypdf import PdfReader

from game_market_intel.publication.evidence_copy import COPY, evidence_text
from game_market_intel.publication.model import Metric, from_joint
from game_market_intel.publication.reader import critic_exact, rounded
from game_market_intel.publication.renderer import _Layout, render_pdf
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    ReportTranslation,
    translation_sources,
)
from tools.verification.publication_fixtures import NOW, canonical


def localized(
    raw: bytes, language: ReportLanguage
) -> tuple[bytes, JointReportPresentation]:
    data = json.loads(raw)
    data["descriptor"]["report_language"] = language
    original = JointReportExport.model_validate_json(json.dumps(data))
    units = translation_sources(
        original.report.structured_facts,
        original.report.report_claims,
        original.critic_evidence,
    )
    presentation = JointReportPresentation(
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


@pytest.mark.parametrize("language", ["zh-CN", "zh-TW"])
@pytest.mark.parametrize("case", ["reader-boundaries", "critic-without-excerpt"])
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
        assert "92.9 / 100" in body and "90.9 / 100" in body and "96.7%" in body
        assert "4 x / 5" in body and "4 / 20" not in body
    for offer in saved.pricing.offers:
        block = next(b for b in prices.blocks if b.url == offer.url)
        assert "USD 89.12" in block.text and "USD 100.00" in block.text
        assert "13%" in block.text and "Windows" in block.text
        assert offer.timestamp.isoformat() in block.text and "未知" in block.text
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
