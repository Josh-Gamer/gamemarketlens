"""Saved translations cannot be substituted across owners, reports or languages."""

from __future__ import annotations

import hashlib
import json
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportTranslation,
    translation_sources,
)
from game_market_intel.research_reports.report_translation_record import (
    MAX_TRANSLATION_ARTIFACT_BYTES,
    SavedReportTranslation,
    TranslationBinding,
)
from tools.verification.publication_fixtures import NOW, canonical

OWNER = UUID("11111111-1111-4111-8111-111111111111")
OTHER = UUID("22222222-2222-4222-8222-222222222222")


@pytest.fixture
def saved_original() -> bytes:
    raw = json.loads(canonical("bilingual-no-image"))
    raw["descriptor"]["report_language"] = "zh-CN"
    return (
        JointReportExport.model_validate_json(json.dumps(raw))
        .model_dump_json()
        .encode()
    )


@pytest.fixture
def saved_translation(saved_original: bytes) -> SavedReportTranslation:
    original = JointReportExport.model_validate_json(saved_original)
    units = translation_sources(
        original.report.structured_facts,
        original.report.report_claims,
        original.critic_evidence,
    )
    missing = tuple(row.unit_id for row in units if not row.model_eligible)
    return SavedReportTranslation(
        binding=TranslationBinding.for_original(OWNER, saved_original),
        attempt_id=OTHER,
        completed_at=NOW,
        model="synthetic-model",
        policy_version="synthetic-translation-v1",
        presentation=JointReportPresentation(
            language="zh-CN",
            translations=tuple(
                ReportTranslation(
                    unit_id=row.unit_id,
                    original_sha256=row.sha256,
                    text="合成译文：" + row.original,
                )
                for row in units
                if row.model_eligible
            ),
            untranslated_unit_ids=missing,
            coverage="partial" if missing else "complete",
        ),
    )


def test_sidecar_roundtrip_preserves_exact_original(
    saved_original: bytes, saved_translation: SavedReportTranslation
) -> None:
    original_hash = hashlib.sha256(saved_original).hexdigest()
    data = saved_translation.artifact_bytes(owner=OWNER, canonical=saved_original)
    reopened = SavedReportTranslation.read_artifact(
        data, owner=OWNER, canonical=saved_original
    )
    assert reopened == saved_translation
    assert reopened.artifact_bytes(owner=OWNER, canonical=saved_original) == data
    reader = reopened.reader_view(OWNER, saved_original)
    original = JointReportExport.model_validate_json(saved_original)
    assert reader.presentation == reopened.presentation
    assert reader.report == original.report
    assert reader.markdown == original.markdown
    assert reader.descriptor == original.descriptor
    assert original.presentation is None
    assert hashlib.sha256(saved_original).hexdigest() == original_hash
    assert original_hash == reopened.binding.canonical_sha256
    assert str(OWNER) not in repr(reopened)
    assert "合成译文" not in repr(reopened)


@pytest.mark.parametrize("fault", ["owner", "bytes", "report", "language", "sources"])
def test_rejects_substituted_saved_context(
    saved_original: bytes, saved_translation: SavedReportTranslation, fault: str
) -> None:
    raw = json.loads(saved_original)
    owner = OWNER
    candidate = saved_translation
    if fault == "owner":
        owner = OTHER
    elif fault == "bytes":
        saved_original += b" "
    elif fault == "report":
        raw["report"]["report_id"] = "report-ffffffffffff"
        saved_original = json.dumps(raw).encode()
    elif fault == "language":
        raw["descriptor"]["report_language"] = "zh-TW"
        saved_original = json.dumps(raw).encode()
    else:
        binding = candidate.binding.model_copy(update={"sources_sha256": "f" * 64})
        candidate = candidate.model_copy(update={"binding": binding})
    with pytest.raises(ValueError, match="binding"):
        candidate.reader_view(owner, saved_original)
    with pytest.raises(ValueError, match="binding"):
        candidate.artifact_bytes(owner=owner, canonical=saved_original)


def test_rejects_translation_text_drift_before_write_and_after_read(
    saved_original: bytes, saved_translation: SavedReportTranslation
) -> None:
    raw = saved_translation.model_dump(mode="json")
    raw["presentation"]["translations"][0]["text"] += " 99999"
    corrupt = SavedReportTranslation.model_validate_json(json.dumps(raw))
    with pytest.raises(ValueError, match="numeric"):
        corrupt.artifact_bytes(owner=OWNER, canonical=saved_original)
    with pytest.raises(ValueError, match="numeric"):
        SavedReportTranslation.read_artifact(
            json.dumps(raw).encode(), owner=OWNER, canonical=saved_original
        )


def test_no_implicit_language_adoption_or_translation_on_translation(
    saved_original: bytes, saved_translation: SavedReportTranslation
) -> None:
    with pytest.raises(ValueError, match="declared original"):
        TranslationBinding.for_original(OWNER, canonical("bilingual-no-image"))
    derived = saved_translation.reader_view(OWNER, saved_original)
    with pytest.raises(ValueError, match="declared original"):
        TranslationBinding.for_original(OWNER, derived.model_dump_json().encode())


@pytest.mark.parametrize("field", ["canonical_sha256", "sources_sha256"])
def test_binding_requires_full_digests(
    saved_translation: SavedReportTranslation, field: str
) -> None:
    raw = saved_translation.binding.model_dump(mode="json")
    raw[field] = "short"
    with pytest.raises(ValidationError):
        TranslationBinding.model_validate_json(json.dumps(raw))


def test_sidecar_bounds_unknown_fields_and_language(
    saved_original: bytes, saved_translation: SavedReportTranslation
) -> None:
    with pytest.raises(ValueError, match="byte bound"):
        SavedReportTranslation.read_artifact(
            b"x" * (MAX_TRANSLATION_ARTIFACT_BYTES + 1),
            owner=OWNER,
            canonical=saved_original,
        )
    raw = saved_translation.model_dump(mode="json")
    raw["presentation"]["language"] = "zh-TW"
    with pytest.raises(ValidationError, match="language"):
        SavedReportTranslation.model_validate_json(json.dumps(raw))
    raw = saved_translation.model_dump(mode="json")
    raw["unexpected"] = "discarding fields would hide corruption"
    with pytest.raises(ValidationError):
        SavedReportTranslation.model_validate_json(json.dumps(raw))
