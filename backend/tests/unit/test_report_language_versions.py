"""A selected reader language must never rewrite the original research."""

from __future__ import annotations

import hashlib
import json
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    ReportTranslation,
    translation_sources,
)
from game_market_intel.research_reports.report_translation_record import (
    SavedReportTranslation,
    TranslationBinding,
)
from tools.verification.publication_fixtures import NOW, canonical

OWNER = UUID("11111111-1111-4111-8111-111111111111")
ATTEMPT = UUID("22222222-2222-4222-8222-222222222222")


def artifact(data: bytes, language: ReportLanguage) -> SavedReportTranslation:
    original = JointReportExport.model_validate_json(data)
    units = translation_sources(
        original.report.structured_facts,
        original.report.report_claims,
        original.critic_evidence,
    )
    missing = tuple(row.unit_id for row in units if not row.model_eligible)
    return SavedReportTranslation(
        binding=TranslationBinding.for_original(OWNER, data, language=language),
        attempt_id=ATTEMPT,
        completed_at=NOW,
        model="synthetic-model",
        policy_version="synthetic-translation-v1",
        presentation=JointReportPresentation(
            language=language,
            translations=tuple(
                ReportTranslation(
                    unit_id=row.unit_id,
                    original_sha256=row.sha256,
                    text=row.original,
                )
                for row in units
                if row.model_eligible
            ),
            untranslated_unit_ids=missing,
            coverage="partial" if missing else "complete",
        ),
    )


@pytest.mark.parametrize("initial", [None, "en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("selected", ["en", "zh-CN", "zh-TW"])
def test_all_reader_languages_preserve_initial_research(
    initial: ReportLanguage | None, selected: ReportLanguage
) -> None:
    raw = json.loads(canonical("bilingual-no-image"))
    if initial is not None:
        raw["descriptor"]["report_language"] = initial
    original = JointReportExport.model_validate_json(json.dumps(raw))
    data = original.model_dump_json().encode()
    before = hashlib.sha256(data).hexdigest()
    saved = artifact(data, selected)
    persisted = saved.artifact_bytes(owner=OWNER, canonical=data)
    reopened = SavedReportTranslation.read_artifact(
        persisted, owner=OWNER, canonical=data
    )
    reader = reopened.reader_view(OWNER, data)
    assert reader.descriptor == original.descriptor
    assert reader.report == original.report
    assert reader.markdown == original.markdown
    assert reader.presentation is not None
    assert reader.presentation.language == selected
    assert reader.reader_language == (selected if selected != initial else None)
    assert reopened.binding.canonical_sha256 == before
    assert hashlib.sha256(data).hexdigest() == before
    assert "reader_language" not in json.loads(data)
    with pytest.raises(ValueError, match="declared original"):
        TranslationBinding.for_original(
            OWNER, reader.model_dump_json().encode(), language=selected
        )


def test_reader_language_does_not_relabel_missing_or_other_translation() -> None:
    data = canonical("bilingual-no-image")
    raw = json.loads(data)
    raw["reader_language"] = "zh-TW"
    with pytest.raises(ValidationError, match="not a complete reader language"):
        JointReportExport.model_validate_json(json.dumps(raw))
    raw = artifact(data, "zh-CN").reader_view(OWNER, data).model_dump(mode="json")
    raw["reader_language"] = "zh-TW"
    with pytest.raises(ValidationError, match="language differs"):
        JointReportExport.model_validate_json(json.dumps(raw))


def test_changing_initial_language_still_invalidates_the_canonical_binding() -> None:
    data = canonical("bilingual-no-image")
    saved = artifact(data, "zh-TW")
    raw = json.loads(data)
    raw["descriptor"]["report_language"] = "en"
    altered = JointReportExport.model_validate_json(json.dumps(raw)).model_dump_json()
    with pytest.raises(ValueError, match="binding differs"):
        saved.reader_view(OWNER, altered.encode())
