"""Checked-in fixture providers for deterministic offline contract proof."""

from pathlib import Path

from pydantic import ValidationError

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.fact_budgets import FactExtractionResult
from game_market_intel.research_reports.models import (
    FactExtractionContent,
    ProviderStageMetadata,
    ResearchObject,
)
from game_market_intel.research_reports.source_projection import (
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.research_reports.synthesis import (
    ReportFactSelectionPlan,
    ReportPrimaryFactCandidate,
)


def _read_fixture(
    path: Path, model: type[FactExtractionContent] | type[ReportFactSelectionPlan]
) -> FactExtractionContent | ReportFactSelectionPlan:
    try:
        return model.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValidationError, ValueError):
        raise ProviderExecutionError(
            "The checked-in research-report provider fixture is invalid."
        ) from None


class FixtureStructuredFactExtractor:
    def __init__(self, fixture_path: Path) -> None:
        self._fixture_path = fixture_path
        self._metadata = ProviderStageMetadata(
            provider="mock",
            model="checked-in-fact-fixture-v1",
            prompt_version="fixture-fact-extractor-v1",
            mode="offline",
        )

    @property
    def metadata(self) -> ProviderStageMetadata:
        return self._metadata

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> FactExtractionResult:
        del research_object, sources
        content = _read_fixture(self._fixture_path, FactExtractionContent)
        if not isinstance(content, FactExtractionContent):
            raise ProviderExecutionError(
                "The checked-in fact-extraction fixture is invalid."
            )
        return FactExtractionResult(facts=content.facts)


class FixtureResearchReportSynthesizer:
    def __init__(self, fixture_path: Path) -> None:
        self._fixture_path = fixture_path
        self._metadata = ProviderStageMetadata(
            provider="mock",
            model="checked-in-primary-fact-selection-fixture-v3",
            prompt_version="fixture-primary-fact-selector-v3",
            mode="offline",
        )

    @property
    def metadata(self) -> ProviderStageMetadata:
        return self._metadata

    def synthesize(
        self,
        research_object: ResearchObject,
        primary_candidates: tuple[ReportPrimaryFactCandidate, ...],
    ) -> ReportFactSelectionPlan:
        del research_object, primary_candidates
        content = _read_fixture(self._fixture_path, ReportFactSelectionPlan)
        if not isinstance(content, ReportFactSelectionPlan):
            raise ProviderExecutionError(
                "The checked-in report-synthesis fixture is invalid."
            )
        return content
