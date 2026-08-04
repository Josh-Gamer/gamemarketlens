"""Provider-neutral protocols for fact extraction and report synthesis."""

from typing import Protocol

from game_market_intel.research_reports.models import (
    FactExtractionContent,
    ProviderStageMetadata,
    ResearchObject,
    ValidatedSourceMaterial,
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
        sources: tuple[ValidatedSourceMaterial, ...],
    ) -> FactExtractionContent: ...


class ResearchReportSynthesizer(Protocol):
    @property
    def metadata(self) -> ProviderStageMetadata: ...

    def synthesize(
        self,
        research_object: ResearchObject,
        primary_candidates: tuple[ReportPrimaryFactCandidate, ...],
    ) -> ReportFactSelectionPlan: ...
