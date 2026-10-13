"""Bounded extension bytes captured under authorization, validated after close."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, overload
from uuid import UUID

from game_market_intel.research_reports.competition_artifact import SavedCompetition
from game_market_intel.research_reports.competition_receipt import CompetitionReceipt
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
from game_market_intel.research_reports.strategy_versions import (
    ResearchReceipt,
    SavedResearch,
    original_bundle,
    parse_saved,
)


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
    competition: bool = False

    @classmethod
    def capture(cls, payload: bytes) -> StoredStrategyPayload:
        value = _document(payload, 1_048_576)
        try:
            artifact = value["artifact"]
            analysis = artifact["analysis_id"]
            bundle = artifact["bundle"]
            if value.get("schema_version") == "saved_strategic_research_v2":
                bundle = bundle["base"]
            elif value.get("schema_version") != "saved_strategic_research_v1":
                raise ResearchCostUnavailable()
            subjects = bundle["scope"]["subjects"]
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
        return cls(
            payload,
            selected,
            reports,
            competition=value["schema_version"] == "saved_strategic_research_v2",
        )

    @overload
    def validate(self, report_id: str, receipt: StrategyReceipt) -> SavedStrategy: ...

    @overload
    def validate(
        self, report_id: str, receipt: CompetitionReceipt
    ) -> SavedCompetition: ...

    def validate(self, report_id: str, receipt: ResearchReceipt) -> SavedResearch:
        saved = parse_saved(self.payload)
        if isinstance(saved, SavedCompetition) != isinstance(
            receipt, CompetitionReceipt
        ):
            raise ResearchCostUnavailable()
        if (
            receipt.state != "completed"
            or receipt.run_id != self.selected
            or receipt.report_id != report_id
            or receipt.artifact_sha256 != hashlib.sha256(self.payload).hexdigest()
            or UUID(hex=saved.artifact.analysis_id.removeprefix("strategy-"))
            != self.selected
            or tuple(
                s.original_report_id for s in original_bundle(saved).scope.subjects
            )
            != self.reports
            or self.reports[0] != report_id
        ):
            raise ResearchCostUnavailable()
        return saved
