"""Checked-in fixture providers for deterministic offline contract proof."""

from pathlib import Path

from pydantic import ValidationError

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.models import (
    FactExtractionContent,
    ProviderStageMetadata,
    ReportSectionDefinition,
    ResearchObject,
    SourceRecord,
    StructuredFact,
    ValidatedSourceMaterial,
)
from game_market_intel.research_reports.synthesis import (
    ReportCoveragePlan,
    ReportSynthesisPlan,
)


def _read_fixture(
    path: Path, model: type[FactExtractionContent] | type[ReportSynthesisPlan]
) -> FactExtractionContent | ReportSynthesisPlan:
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
        sources: tuple[ValidatedSourceMaterial, ...],
    ) -> FactExtractionContent:
        del research_object, sources
        content = _read_fixture(self._fixture_path, FactExtractionContent)
        if not isinstance(content, FactExtractionContent):
            raise ProviderExecutionError(
                "The checked-in fact-extraction fixture is invalid."
            )
        return content


class FixtureResearchReportSynthesizer:
    def __init__(self, fixture_path: Path) -> None:
        self._fixture_path = fixture_path
        self._metadata = ProviderStageMetadata(
            provider="mock",
            model="checked-in-report-plan-fixture-v2",
            prompt_version="fixture-report-planner-v2",
            mode="offline",
        )

    @property
    def metadata(self) -> ProviderStageMetadata:
        return self._metadata

    def synthesize(
        self,
        research_object: ResearchObject,
        source_records: tuple[SourceRecord, ...],
        facts: tuple[StructuredFact, ...],
        section_contract: tuple[ReportSectionDefinition, ...],
        coverage: ReportCoveragePlan,
    ) -> ReportSynthesisPlan:
        del research_object, source_records, facts, section_contract, coverage
        content = _read_fixture(self._fixture_path, ReportSynthesisPlan)
        if not isinstance(content, ReportSynthesisPlan):
            raise ProviderExecutionError(
                "The checked-in report-synthesis fixture is invalid."
            )
        return content
