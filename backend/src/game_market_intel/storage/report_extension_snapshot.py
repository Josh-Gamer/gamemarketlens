"""Bounded extension bytes captured under authorization, validated after close."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, overload
from uuid import UUID, uuid5

from game_market_intel.research_reports.competition_artifact import SavedCompetition
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_receipt import CompetitionReceipt
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.report_history_validation import (
    require_report_id,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.report_translation_record import (
    MAX_TRANSLATION_ARTIFACT_BYTES,
    SavedReportTranslation,
)
from game_market_intel.research_reports.saved_event_view import SavedEventResult
from game_market_intel.research_reports.strategy_capacity import (
    C_SAVED_BYTES,
    saved_byte_limit,
)
from game_market_intel.research_reports.strategy_commercial_sources import (
    CommercialStrategySources,
)
from game_market_intel.research_reports.strategy_figures import (
    SavedStrategy,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.strategy_versions import (
    ResearchReceipt,
    SavedResearch,
    model_plan,
    original_bundle,
    parse_saved,
    validate_saved_protocol,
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
class StoredNewsLookup:
    """Untrusted bounded routing only; owned journal capture must match it."""

    context: ProductExecutionContext
    execution_sha256: str

    @property
    def run_id(self) -> UUID:
        return uuid5(self.context.attempt_id, "news:" + self.execution_sha256)

    @classmethod
    def capture(cls, value: dict[str, Any]) -> StoredNewsLookup:
        news = value["news"]
        if value.get("schema_version") == "strategy_evidence_v8":
            if (
                not isinstance(news, dict)
                or news.get("schema_version") != "saved-news-outcome-v2"
                or news.get("kind") not in {"reviewed", "no_evidence"}
            ):
                raise ResearchCostUnavailable()
            news = news["collection"]
        execution = news["binding"]["execution_sha256"]
        if (
            any(
                type(news[key]) is not str
                for key in ("owner_user_id", "attempt_id", "request_sha256")
            )
            or type(execution) is not str
            or len(execution) != 64
            or any(char not in "0123456789abcdef" for char in execution)
        ):
            raise ResearchCostUnavailable()
        return cls(
            ProductExecutionContext(
                UUID(news["owner_user_id"]),
                UUID(news["attempt_id"]),
                news["request_sha256"],
            ),
            execution,
        )


@dataclass(frozen=True, slots=True, repr=False)
class StoredStrategyPayload:
    """Untrusted routing hints are bounded; full graph/figure validation follows."""

    payload: bytes
    selected: UUID
    reports: tuple[str, ...]
    competition: bool = False
    news: StoredNewsLookup | None = None
    commercial: bool = False

    @classmethod
    def capture(cls, payload: bytes) -> StoredStrategyPayload:
        value = _document(payload, C_SAVED_BYTES)
        if len(payload) > saved_byte_limit(value.get("schema_version")):
            raise ResearchCostUnavailable()
        try:
            artifact = value["artifact"]
            analysis = artifact["analysis_id"]
            bundle = artifact["bundle"]
            version = value.get("schema_version")
            if type(bundle) is not dict:
                raise ResearchCostUnavailable()
            news = None
            commercial = version in {
                "saved_strategic_research_v5",
                "saved_strategic_research_v6",
            }
            if version in {
                "saved_strategic_research_v4",
                "saved_strategic_research_v5",
                "saved_strategic_research_v6",
            }:
                expected = (
                    "strategy_evidence_v8"
                    if version == "saved_strategic_research_v6"
                    else "strategy_evidence_v5"
                    if commercial
                    else "strategy_evidence_v4"
                )
                if bundle.get("schema_version") != expected:
                    raise ResearchCostUnavailable()
                news = StoredNewsLookup.capture(bundle)
                bundle = bundle["base"]
                if type(bundle) is not dict:
                    raise ResearchCostUnavailable()
            competition = version == "saved_strategic_research_v2" or (
                version
                in {
                    "saved_strategic_research_v3",
                    "saved_strategic_research_v4",
                    "saved_strategic_research_v5",
                    "saved_strategic_research_v6",
                }
                and bundle.get("schema_version")
                in {
                    "strategy_evidence_v2",
                    "strategy_evidence_v3",
                    "strategy_evidence_v6",
                    "strategy_evidence_v7",
                }
            )
            if competition:
                bundle = bundle["base"]
            elif version not in {
                "saved_strategic_research_v1",
                "saved_strategic_research_v3",
                "saved_strategic_research_v4",
                "saved_strategic_research_v5",
                "saved_strategic_research_v6",
            }:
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
            competition=competition,
            news=news,
            commercial=commercial,
        )

    def require_sources(
        self,
        bundle: object,
        news: SavedEventResult | None,
        commercial: CommercialStrategySources | None,
    ) -> None:
        """Embedded bytes alone never release C or commercial evidence."""
        if StoredStrategyPayload.capture(self.payload) != self:
            raise ResearchCostUnavailable()
        if isinstance(bundle, NewsStrategyBundle):
            if (
                news is None
                or bundle.news != news
                or self.news is None
                or bundle.commercial != commercial
                or self.commercial != (commercial is not None)
            ):
                raise ResearchCostUnavailable()
        elif (
            any(value is not None for value in (news, self.news, commercial))
            or self.commercial
        ):
            raise ResearchCostUnavailable()

    @overload
    def validate(
        self,
        report_id: str,
        receipt: StrategyReceipt,
        *,
        news: SavedEventResult | None = None,
        commercial: CommercialStrategySources | None = None,
    ) -> SavedStrategy | SavedSemanticResearch: ...

    @overload
    def validate(
        self,
        report_id: str,
        receipt: CompetitionReceipt,
        *,
        news: SavedEventResult | None = None,
        commercial: CommercialStrategySources | None = None,
    ) -> SavedCompetition | SavedSemanticResearch: ...

    def validate(
        self,
        report_id: str,
        receipt: ResearchReceipt,
        *,
        news: SavedEventResult | None = None,
        commercial: CommercialStrategySources | None = None,
    ) -> SavedResearch:
        saved = parse_saved(self.payload)
        bundle = saved.artifact.bundle
        self.require_sources(bundle, news, commercial)
        if isinstance(bundle, NewsStrategyBundle):
            bundle = bundle.base
        competitive = isinstance(bundle, CompetitionBundle)
        if self.competition != competitive or competitive != isinstance(
            receipt, CompetitionReceipt
        ):
            raise ResearchCostUnavailable()
        execution_plan = model_plan(receipt.plan)
        validate_saved_protocol(saved, execution_plan)
        if (
            len(self.payload) > execution_plan.saved_artifact_bytes
            or receipt.state != "completed"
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
