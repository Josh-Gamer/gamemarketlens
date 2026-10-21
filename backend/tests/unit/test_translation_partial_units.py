"""Local presentation failures preserve independent units and exact saved evidence."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from game_market_intel.research_reports import joint_translation
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_translation import (
    JointTranslationContent,
    translate_joint_report,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportTranslation,
    TranslationSource,
    translation_sources,
)
from game_market_intel.research_reports.report_translation_record import (
    SavedReportTranslation,
    TranslationBinding,
)
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.report_extension_snapshot import (
    StoredTranslationSnapshot,
)
from tools.verification.publication_fixtures import NOW, canonical

OWNER, ATTEMPT = UUID(int=101), UUID(int=102)


@dataclass
class Reply:
    output_parsed: JointTranslationContent


class MixedModel:
    def __init__(self, invalid: set[str]) -> None:
        self.invalid = invalid
        self.calls = 0

    @property
    def responses(self) -> MixedModel:
        return self

    def parse(self, **request: Any) -> Reply:
        self.calls += 1
        units = json.loads(request["input"])["translation_units"]
        return Reply(
            JointTranslationContent.model_validate_json(
                json.dumps(
                    {
                        "translations": [
                            {
                                "unit_id": unit["unit_id"],
                                "text": unit["original"]
                                + (" 99999" if unit["unit_id"] in self.invalid else ""),
                            }
                            for unit in units
                        ]
                    }
                )
            )
        )


def original() -> JointReportExport:
    raw = json.loads(canonical("reader-boundaries"))
    raw["descriptor"]["report_language"] = "zh-TW"
    return JointReportExport.model_validate_json(json.dumps(raw))


def test_failed_fact_excludes_dependent_inference_but_not_independent_units(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    units = (
        TranslationSource("fact-111111111111", "22 observations.", (), True),
        TranslationSource("fact-222222222222", "Independent evidence.", (), True),
        TranslationSource(
            "claim-333333333333", "Dependent conclusion.", ("fact-111111111111",), True
        ),
        TranslationSource(
            "claim-444444444444",
            "Independent conclusion.",
            ("fact-222222222222",),
            True,
        ),
        TranslationSource(
            "fact-555555555555", "Excluded by source permission.", (), False
        ),
    )
    monkeypatch.setattr(joint_translation, "translation_sources", lambda *_: units)
    model = MixedModel({units[0].unit_id})
    report = original()
    before = report.model_dump_json()
    result = translate_joint_report(
        report, "zh-TW", client=model, model="synthetic", before_stage=lambda: None
    )
    assert model.calls == 1
    assert result.coverage == "partial"
    assert tuple(row.unit_id for row in result.translations) == (
        units[1].unit_id,
        units[3].unit_id,
    )
    assert result.untranslated_unit_ids == (
        units[0].unit_id,
        units[2].unit_id,
        units[4].unit_id,
    )
    result.validate_sources(units)
    assert report.model_dump_json() == before
    forged = result.model_copy(
        update={
            "translations": (
                *result.translations,
                ReportTranslation(
                    unit_id=units[2].unit_id,
                    original_sha256=units[2].sha256,
                    text=units[2].original,
                ),
            ),
            "untranslated_unit_ids": (units[0].unit_id, units[4].unit_id),
        }
    )
    with pytest.raises(ValueError, match="dependencies"):
        forged.validate_sources(units)


@pytest.mark.parametrize(
    "version", ["joint-report-translation-v1", "joint-report-translation-v2"]
)
def test_old_saved_contract_does_not_gain_partial_eligible_unit_semantics(
    version: str,
) -> None:
    unit = TranslationSource("fact-111111111111", "22 observations.", (), True)
    value = JointReportPresentation.model_validate_json(
        json.dumps(
            {
                "version": version,
                "language": "zh-TW",
                "translations": [],
                "untranslated_unit_ids": [unit.unit_id],
                "coverage": "partial",
            }
        )
    )
    before = value.model_dump_json()
    with pytest.raises(ValueError, match="exactly the permitted"):
        value.validate_sources((unit,))
    assert value.model_dump_json() == before


def partial_saved() -> tuple[bytes, SavedReportTranslation]:
    report = original()
    units = translation_sources(
        report.report.structured_facts,
        report.report.report_claims,
        report.critic_evidence,
    )
    first = next(unit for unit in units if unit.model_eligible)
    model = MixedModel({first.unit_id})
    presentation = translate_joint_report(
        report, "zh-TW", client=model, model="synthetic", before_stage=lambda: None
    )
    assert presentation.coverage == "partial" and presentation.translations
    canonical_bytes = report.model_dump_json().encode()
    saved = SavedReportTranslation(
        binding=TranslationBinding.for_original(OWNER, canonical_bytes),
        attempt_id=ATTEMPT,
        completed_at=NOW,
        model="synthetic",
        policy_version="synthetic",
        presentation=presentation,
    )
    return canonical_bytes, saved


def test_partial_roundtrip_keeps_original_bytes_and_valid_translations() -> None:
    canonical_bytes, saved = partial_saved()
    raw = saved.artifact_bytes(owner=OWNER, canonical=canonical_bytes)
    reopened = SavedReportTranslation.read_artifact(
        raw, owner=OWNER, canonical=canonical_bytes
    )
    assert reopened.artifact_bytes(owner=OWNER, canonical=canonical_bytes) == raw
    reader = reopened.reader_view(OWNER, canonical_bytes)
    source = JointReportExport.model_validate_json(canonical_bytes)
    assert reader.report == source.report and reader.markdown == source.markdown
    assert reader.presentation is not None
    assert reader.presentation == saved.presentation
    assert reader.presentation.coverage == "partial"
    with pytest.raises(ValueError):
        SavedReportTranslation.read_artifact(
            raw, owner=UUID(int=999), canonical=canonical_bytes
        )


def test_partial_saved_translation_cannot_reach_complete_product_write(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    canonical_bytes, saved = partial_saved()
    report_id = saved.binding.report_id
    captured = MagicMock()
    captured.attempt.original.report_id = report_id
    captured.attempt.original.content_sha256 = "a" * 64
    captured.attempt.kind = "report"
    details = MagicMock()
    details.report.owner_user_id = OWNER
    details.report.report_family = "joint_game_evidence"
    details.json_sha256 = "a" * 64
    details.report_json_bytes = canonical_bytes
    snapshot = MagicMock()
    snapshot.validate.return_value = details
    captured.originals = {report_id: snapshot}
    captured.translation = StoredTranslationSnapshot.capture(
        saved.artifact_bytes(owner=OWNER, canonical=canonical_bytes),
        OWNER,
        report_id,
        "zh-TW",
        ATTEMPT,
    )
    captured.strategy = None
    monkeypatch.setattr(OwnedProductCompletionService, "_capture", lambda *_: captured)
    factory = MagicMock()
    service = OwnedProductCompletionService(factory)
    with pytest.raises(PersistenceConflictError):
        service.finish(ProductExecutionContext(OWNER, UUID(int=103), "b" * 64), "zh-TW")
    factory.assert_called_once_with(OWNER)
    factory.return_value.__enter__.return_value.daily_products.complete.assert_not_called()
    factory.return_value.__enter__.return_value.commit.assert_not_called()


def test_partial_publication_keeps_validation_gap_and_originals() -> None:
    from game_market_intel.publication.evidence_copy import evidence_text
    from game_market_intel.publication.model import from_joint

    canonical_bytes, saved = partial_saved()
    publication = from_joint(
        canonical_bytes, exported_at=NOW, presentation=saved.presentation
    )
    assert evidence_text("zh-TW", "translation_validation_gap") in (
        publication.translation_limitations
    )
    assert evidence_text("zh-TW", "translation_legacy_gap") not in (
        publication.translation_limitations
    )
    assert publication.facts
    assert publication.reading_notes
    summaries = " ".join(note[0] for note in publication.reading_notes)
    reasons = " ".join(note[1] for note in publication.reading_notes)
    assert "保留原文" in summaries and "沒有可用的已核對譯文" in reasons
    assert "未區分譯文缺失與譯文被拒絕" in reasons
    assert "未通過" not in reasons
    assert publication.canonical_sha256 == saved.binding.canonical_sha256
