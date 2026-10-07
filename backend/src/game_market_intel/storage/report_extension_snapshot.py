"""Bounded extension bytes captured under authorization, validated after close."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.report_history_validation import (
    require_report_id,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.report_translation_record import (
    MAX_TRANSLATION_ARTIFACT_BYTES,
    SavedReportTranslation,
)
from game_market_intel.research_reports.strategy_figures import SavedStrategy
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt


def _document(payload: bytes, maximum: int) -> dict[str, Any]:
    if type(payload) is not bytes or not 0 < len(payload) <= maximum:
        raise ResearchCostUnavailable()
    value = json.loads(payload)
    if type(value) is not dict:
        raise ResearchCostUnavailable()
    return value


@dataclass(frozen=True, slots=True, repr=False)
class StoredTranslationSnapshot:
    """No Session or release authority; only its finite lookup key is decoded."""

    payload: bytes
    owner: UUID
    report_id: str
    language: ReportLanguage | None
    revision: UUID | None
    attempt_id: UUID

    @classmethod
    def capture(
        cls,
        payload: bytes,
        owner: UUID,
        report_id: str,
        language: ReportLanguage | None,
        revision: UUID | None,
    ) -> StoredTranslationSnapshot:
        value = _document(payload, MAX_TRANSLATION_ARTIFACT_BYTES)
        selected = value.get("attempt_id")
        if type(selected) is not str:
            raise ResearchCostUnavailable()
        attempt = UUID(selected)
        if revision is not None and attempt != revision:
            raise ResearchCostUnavailable()
        return cls(payload, owner, report_id, language, revision, attempt)

    def validate(self, canonical: bytes) -> SavedReportTranslation:
        saved = SavedReportTranslation.read_artifact(
            self.payload, owner=self.owner, canonical=canonical
        )
        if (
            saved.binding.report_id != self.report_id
            or saved.attempt_id != self.attempt_id
            or (self.language is not None and saved.binding.language != self.language)
            or (self.revision is not None and saved.attempt_id != self.revision)
        ):
            raise ResearchCostUnavailable()
        return saved


@dataclass(frozen=True, slots=True, repr=False)
class StoredStrategyPayload:
    """Untrusted routing hints are bounded; full graph/figure validation follows."""

    payload: bytes
    selected: UUID
    reports: tuple[str, ...]

    @classmethod
    def capture(cls, payload: bytes) -> StoredStrategyPayload:
        value = _document(payload, 1_048_576)
        try:
            artifact = value["artifact"]
            analysis = artifact["analysis_id"]
            subjects = artifact["bundle"]["scope"]["subjects"]
            if (
                type(analysis) is not str
                or not analysis.startswith("strategy-")
                or type(subjects) is not list
                or not 1 <= len(subjects) <= 6
            ):
                raise ResearchCostUnavailable()
            selected = UUID(hex=analysis.removeprefix("strategy-"))
            reports = tuple(subject["original_report_id"] for subject in subjects)
            for report in reports:
                require_report_id(report)
            if len(set(reports)) != len(reports):
                raise ResearchCostUnavailable()
        except (KeyError, TypeError, ValueError):
            raise ResearchCostUnavailable() from None
        return cls(payload, selected, reports)

    def validate(self, report_id: str, receipt: StrategyReceipt) -> SavedStrategy:
        saved = SavedStrategy.model_validate_json(self.payload)
        if (
            receipt.state != "completed"
            or receipt.run_id != self.selected
            or receipt.report_id != report_id
            or receipt.artifact_sha256 != hashlib.sha256(self.payload).hexdigest()
            or UUID(hex=saved.artifact.analysis_id.removeprefix("strategy-"))
            != self.selected
            or tuple(s.original_report_id for s in saved.artifact.bundle.scope.subjects)
            != self.reports
            or self.reports[0] != report_id
        ):
            raise ResearchCostUnavailable()
        return saved
