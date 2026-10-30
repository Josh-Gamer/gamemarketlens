"""Localized limits retain saved counts, temporal scope, originals and PDF links."""

from __future__ import annotations

import io
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from string import Formatter

import pytest
from pypdf import PdfReader
from test_publication_brief_appendix import body_text
from test_publication_evidence_translation import localized

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.guidance import localized_guidance
from game_market_intel.publication.guidance_copy import COPY, guidance_text
from game_market_intel.publication.guidance_english import COPY as ENGLISH_COPY
from game_market_intel.publication.image_copy import COPY as IMAGE_COPY
from game_market_intel.publication.image_copy import image_status
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.notes import reader_notes
from game_market_intel.publication.renderer import _Layout
from game_market_intel.publication.source_copy import reason_label, stream_label
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import ReportLanguage
from tools.verification.publication_fixtures import NOW, canonical


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_guidance_preserves_scope_counts_time_and_exact_appendix(
    language: ReportLanguage, tmp_path: Path
) -> None:
    raw, presentation = localized(canonical("reader-boundaries"), language)
    saved = JointReportExport.model_validate_json(raw)
    value = saved.model_copy(update={"presentation": presentation})
    result = from_joint(raw, exported_at=NOW, presentation=presentation)
    lookup = {s.section_id: s for s in value.report.sections}
    notes = {
        s.section_id: reader_notes(value, s)
        for s in value.report.sections
        if s.limitation
    }
    for key in (
        "game_profile",
        "product_positioning",
        "pricing_and_promotions",
        "agent_summary_and_next_checks",
        "evidence_and_limitations",
    ):
        assert notes[key]
    assert any("4000" in n for n in notes["product_positioning"])
    assert any("61 / 35" in n for n in notes["pricing_and_promotions"])
    assert value.pricing is not None
    for offer in value.pricing.offers:
        assert any(
            reader_timestamp(offer.timestamp) in n and str(offer.shop.id) in n
            for n in notes["pricing_and_promotions"]
        )
    assert any("amountInt" in n for n in notes["pricing_and_promotions"])
    assert value.critic_evidence is not None
    updated_at = value.critic_evidence.projection.provider_updated_at
    assert updated_at is not None
    critic_notes = notes["professional_critic_evaluation"]
    assert any(reader_timestamp(updated_at) in note for note in critic_notes)
    # This fixture supplies a date only; formatting must not invent a clock.
    stop = "." if language == "en" else "。"
    separator = ": " if language == "en" else "："
    assert any(note.endswith(f"{updated_at}{stop}") for note in critic_notes)
    for outcome in value.outcomes:
        row = next(
            n
            for n in notes["evidence_and_limitations"]
            if n.startswith(stream_label(language, outcome.stream) + separator)
        )
        assert reason_label(language, outcome.reason) in row
        assert outcome.reason not in row
        for count in (
            outcome.received_count,
            outcome.excluded_count,
            outcome.retained_count,
        ):
            unknown = "Unknown" if language == "en" else "未知"
            assert (unknown if count is None else str(count)) in row
    custom = lookup["competitor_comparison"].model_copy(
        update={"limitation": "An unknown retained limitation.", "claim_ids": ()}
    )
    assert reader_notes(value, custom) == (
        () if language == "en" else (guidance_text(language, "untranslated"),)
    )
    unsupported = custom.model_copy(
        update={
            "limitation": "No qualifying evidence supports this section. "
            "No outside facts or cross-source substitution were used."
        }
    )
    assert reader_notes(value, unsupported) == (
        () if language == "en" else (guidance_text(language, "unsupported"),)
    )
    assets = AssetBundle()
    layout = _Layout(result, assets, "ocean")
    data = layout.finish()
    (tmp_path / f"guidance-{language}.pdf").write_bytes(data)
    assert assets.status == AssetBundle().status
    assert layout.image_status == image_status(language, assets.status)
    for section in result.sections:
        if section.reader_notes and section.limitation:
            assert "note-reading-" + section.key in layout.anchors
            assert "note-original-" + section.key in layout.anchors
    pdf = PdfReader(io.BytesIO(data))
    text = "".join("".join(p.extract_text().split()) for p in pdf.pages)
    # Running headers/footers interrupt extraction when an intact note spans pages.
    body = "".join("".join(body_text(page).split()) for page in pdf.pages)
    for original_section in saved.report.sections:
        if original_section.limitation:
            assert "".join(original_section.limitation.split()) in body
    assert ("Returntochapter" if language == "en" else "返回章") in text
    image_label = {"en": "Nogameimages", "zh-CN": "无游戏图片", "zh-TW": "無遊戲圖片"}
    assert image_label[language] in text
    assert "No game images: presentation access" not in text
    assert saved.model_dump_json().encode() == raw


@pytest.mark.parametrize("language", ["zh-CN", "zh-TW"])
def test_guidance_unknown_is_not_zero_and_stale_is_saved_time(
    language: ReportLanguage,
) -> None:
    raw, presentation = localized(canonical("reader-boundaries"), language)
    value = JointReportExport.model_validate_json(raw).model_copy(
        update={"presentation": presentation}
    )
    counts = next(
        s for s in value.report.sections if s.section_id == "evidence_and_limitations"
    )
    outcomes = list(value.outcomes)
    outcomes[0] = outcomes[0].model_copy(
        update={"received_count": None, "excluded_count": 0, "retained_count": 1}
    )
    changed = value.model_copy(update={"outcomes": tuple(outcomes)})
    rows = localized_guidance(changed, counts)
    assert any("收到 未知" in r and "排除 0" in r and "保留 1" in r for r in rows)
    assert changed.pricing
    pricing = changed.pricing.model_copy(
        update={
            "offers": tuple(
                offer.model_copy(
                    update={
                        "timestamp": changed.pricing.retrieved_at - timedelta(days=8)
                    }
                )
                for offer in changed.pricing.offers
            )
        }
    )
    changed = changed.model_copy(update={"pricing": pricing})
    checks = next(
        s
        for s in changed.report.sections
        if s.section_id == "agent_summary_and_next_checks"
    )
    assert guidance_text(language, "stale") in localized_guidance(changed, checks)
    prices = next(
        s for s in changed.report.sections if s.section_id == "pricing_and_promotions"
    )
    assert any("8" in row for row in localized_guidance(changed, prices))
    assert (
        localized_guidance(value.model_copy(update={"presentation": None}), prices)
        == ()
    )


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize(
    ("updated_at", "expected"),
    [
        (datetime(2026, 10, 4, 8, 27, 4, 464000, UTC), "2026-10-04 08:27 UTC"),
        (
            datetime(2026, 10, 4, 4, 27, 4, 464000, timezone(timedelta(hours=-4))),
            "2026-10-04 08:27 UTC",
        ),
        (date(2026, 10, 4), "2026-10-04"),
        (None, None),
    ],
)
def test_critic_note_formats_only_known_timestamp_precision(
    language: ReportLanguage, updated_at: date | None, expected: str | None
) -> None:
    raw, presentation = localized(canonical("reader-boundaries"), language)
    saved = JointReportExport.model_validate_json(raw)
    assert saved.critic_evidence is not None
    evidence = saved.critic_evidence.model_copy(
        update={
            "projection": saved.critic_evidence.projection.model_copy(
                update={"provider_updated_at": updated_at}
            )
        }
    )
    value = saved.model_copy(
        update={"critic_evidence": evidence, "presentation": presentation}
    )
    before = value.model_dump_json()
    section = next(
        s
        for s in value.report.sections
        if s.section_id == "professional_critic_evaluation"
    )
    note = reader_notes(value, section)[-1]
    label = {"en": "Source update", "zh-CN": "来源更新时间", "zh-TW": "來源更新時間"}
    unknown = "Unknown" if language == "en" else "未知"
    separator, stop = (": ", ".") if language == "en" else ("：", "。")
    assert note == f"{label[language]}{separator}{expected or unknown}{stop}"
    assert value.model_dump_json() == before


def test_copy_parameters_and_unknown_image_status_are_preserved() -> None:
    assert COPY.keys() == ENGLISH_COPY.keys()
    for key, variants in COPY.items():
        parameters = {
            field for _, field, _, _ in Formatter().parse(variants[0]) if field
        }
        assert parameters == {
            field for _, field, _, _ in Formatter().parse(variants[1]) if field
        }
        assert parameters == {
            field for _, field, _, _ in Formatter().parse(ENGLISH_COPY[key]) if field
        }
    for original, variants in IMAGE_COPY.items():
        english = (
            "No game images are available for this report. "
            "The complete text report is retained."
            if original == "No game images: presentation access is not active."
            else original
        )
        assert image_status(None, original) == english
        assert image_status("en", original) == english
        assert image_status("zh-CN", original) == variants[0]
        assert image_status("zh-TW", original) == variants[1]
    unknown = "Unrecognized saved image status."
    assert image_status("zh-CN", unknown) == unknown
