"""Provider-neutral protocols for fact extraction and report synthesis."""

from typing import Protocol

from game_market_intel.research_reports.fact_budgets import FactExtractionResult
from game_market_intel.research_reports.models import (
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


class StructuredFactExtractor(Protocol):
    @property
    def metadata(self) -> ProviderStageMetadata: ...

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> FactExtractionResult: ...


class ResearchReportSynthesizer(Protocol):
    @property
    def metadata(self) -> ProviderStageMetadata: ...

    def synthesize(
        self,
        research_object: ResearchObject,
        primary_candidates: tuple[ReportPrimaryFactCandidate, ...],
    ) -> ReportFactSelectionPlan: ...
