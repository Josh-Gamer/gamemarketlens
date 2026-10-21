"""Retained unselected critic excerpts participate in translation and PDF reading."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.evidence_copy import evidence_text
from game_market_intel.publication.model import Publication, from_joint
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_translation import translate_joint_report
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportTranslation,
    TranslationVersion,
    missing_reader_translations,
    translation_sources,
)
from game_market_intel.research_reports.report_translation_record import (
    SavedReportTranslation,
    TranslationBinding,
)
from tools.verification.publication_fixtures import NOW

if TYPE_CHECKING:
    from test_joint_translation import TranslationModel
else:
    from tests.unit.test_joint_translation import TranslationModel

OWNER = UUID("11111111-1111-4111-8111-111111111111")
ATTEMPT = UUID("22222222-2222-4222-8222-222222222222")


@pytest.fixture(scope="module")
def original() -> bytes:
    path = Path(__file__).parents[3] / "frontend/src/test/reader-unselected.json"
    return (
        JointReportExport.model_validate_json(path.read_bytes())
        .model_dump_json()
        .encode()
    )


def saved(original: bytes, version: TranslationVersion) -> SavedReportTranslation:
    value = JointReportExport.model_validate_json(original)
    units = translation_sources(
        value.report.structured_facts,
        value.report.report_claims,
        value.critic_evidence,
        version=version,
    )
    return SavedReportTranslation(
        binding=TranslationBinding.for_original(OWNER, original, version=version),
        attempt_id=ATTEMPT,
        completed_at=NOW,
        model="synthetic-model",
        policy_version="synthetic-translation-v1",
        presentation=JointReportPresentation(
            version=version,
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
        ),
    )


def test_new_coverage_includes_every_retained_reader_excerpt(original: bytes) -> None:
    value = JointReportExport.model_validate_json(original)
    current = saved(original, "joint-report-translation-v2")
    legacy = saved(original, "joint-report-translation-v1")
    old_ids = {row.unit_id for row in legacy.presentation.translations}
    new_ids = {row.unit_id for row in current.presentation.translations}
    cited = {key for claim in value.report.report_claims for key in claim.fact_ids}
    retained = {
        fact.fact_id
        for fact in value.report.structured_facts
        if fact.kind == "critic_entry"
    }
    assert retained - cited
    assert new_ids - old_ids == retained - cited
    current.reader_view(OWNER, original)
    assert not missing_reader_translations(
        current.presentation,
        value.report.structured_facts,
        value.report.report_claims,
        value.critic_evidence,
    )
    assert current.binding.sources_sha256 != legacy.binding.sources_sha256
    raw = current.presentation.model_dump(mode="json")
    raw["translations"] = [
        row for row in raw["translations"] if row["unit_id"] not in retained - cited
    ]
    incomplete = JointReportPresentation.model_validate_json(json.dumps(raw))
    with pytest.raises(ValueError, match="exactly the permitted"):
        incomplete.validate_sources(
            translation_sources(
                value.report.structured_facts,
                value.report.report_claims,
                value.critic_evidence,
            )
        )


def test_legacy_bytes_stay_valid_but_missing_reader_coverage_is_disclosed(
    original: bytes,
) -> None:
    legacy = saved(original, "joint-report-translation-v1")
    data = legacy.artifact_bytes(owner=OWNER, canonical=original)
    reopened = SavedReportTranslation.read_artifact(
        data, owner=OWNER, canonical=original
    )
    assert reopened.artifact_bytes(owner=OWNER, canonical=original) == data
    assert reopened.presentation.coverage == "complete"
    publication = from_joint(
        original, exported_at=NOW, presentation=reopened.presentation
    )
    assert publication.translation_limitations == (
        evidence_text("zh-CN", "translation_legacy_gap"),
    )
    assert len(publication.reading_notes) == 1
    summary, explanation = publication.reading_notes[0]
    assert summary == "1 段评论保留原文。"
    assert "专业媒体评价" in explanation
    assert "旧版语言记录" in explanation
    assert "未通过" not in explanation
    assert publication.canonical_sha256 == hashlib.sha256(original).hexdigest()
    raw = json.loads(data)
    raw["presentation"]["version"] = "joint-report-translation-v2"
    with pytest.raises(ValueError, match="binding differs"):
        SavedReportTranslation.read_artifact(
            json.dumps(raw).encode(), owner=OWNER, canonical=original
        )


def test_unclaimed_reader_occurrences_have_exact_returns_and_one_byline_note(
    original: bytes,
) -> None:
    current = saved(original, "joint-report-translation-v2")
    publication = from_joint(
        original, exported_at=NOW, presentation=current.presentation
    )
    section = next(
        row
        for row in publication.sections
        if row.key == "professional_critic_evaluation"
    )
    value = JointReportExport.model_validate_json(original)
    retained = {
        fact.fact_id
        for fact in value.report.structured_facts
        if fact.kind == "critic_entry"
    }
    assert {
        block.original_reference for block in section.blocks if block.original_reference
    } == retained
    assert any(fact.translation_reading for fact in publication.facts)
    assert not publication.translation_limitations
    note = evidence_text("zh-CN", "critic_attribution")
    assert (
        sum(
            block.text.count(note)
            for chapter in publication.sections
            for block in chapter.blocks
        )
        == 1
    )
    assert all("本条摘录未翻译" not in block.text for block in section.blocks)
    raw = publication.model_dump(mode="json")
    next(fact for fact in raw["facts"] if fact["translation_reading"])[
        "translation_reading"
    ] = False
    with pytest.raises(ValueError, match="reading occurrence"):
        Publication.model_validate_json(json.dumps(raw))


@pytest.mark.parametrize("fault", ["", "missing"])
def test_one_call_preserves_verified_excerpts_and_discloses_an_omitted_reply(
    original: bytes,
    fault: str,
) -> None:
    value = JointReportExport.model_validate_json(original)
    events: list[str] = []
    model = TranslationModel(events, fault)

    def translate() -> JointReportPresentation:
        return translate_joint_report(
            value,
            "zh-CN",
            client=model,
            model="synthetic-model",
            before_stage=lambda: events.append("authorized"),
        )

    presentation = translate()
    assert presentation.version == "joint-report-translation-v3"
    assert presentation.coverage == ("partial" if fault else "complete")
    gaps = missing_reader_translations(
        presentation,
        value.report.structured_facts,
        value.report.report_claims,
        value.critic_evidence,
    )
    assert bool(gaps) == bool(fault)
    if fault:
        omitted = json.loads(model.requests[0]["input"])["translation_units"][-1]
        assert omitted["unit_id"] in presentation.untranslated_unit_ids
        assert presentation.translations
    assert events == ["authorized", "request"]
    sent = json.loads(model.requests[0]["input"])["translation_units"]
    assert {
        fact.fact_id
        for fact in value.report.structured_facts
        if fact.kind == "critic_entry"
    } <= {row["unit_id"] for row in sent}
    assert value.model_dump_json().encode() == original


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2026-10-03T11:18:56.334521+00:00", "2026-10-03 11:18 UTC"),
        ("2026-10-03T23:58:22-04:00", "2026-10-04 03:58 UTC"),
    ],
)
def test_reader_time_uses_one_explicit_zone_without_changing_original(
    raw: str, expected: str
) -> None:
    assert reader_timestamp(raw) == expected
    assert reader_timestamp(datetime.fromisoformat(raw)) == expected


def test_reader_time_does_not_guess_missing_zone() -> None:
    assert reader_timestamp(date(2026, 9, 22)) == "2026-09-22"
    with pytest.raises(ValueError, match="explicit time zone"):
        reader_timestamp("2026-10-03T11:18:56")
