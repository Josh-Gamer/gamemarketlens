"""Automatic-report provider interfaces and implementations."""

from game_market_intel.research_reports.providers.base import (
    ResearchReportSynthesizer,
    StructuredFactExtractor,
)
from game_market_intel.research_reports.providers.factory import (
    create_research_report_providers,
)
from game_market_intel.research_reports.providers.fixture import (
    FixtureResearchReportSynthesizer,
    FixtureStructuredFactExtractor,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIResearchReportSynthesizer,
    OpenAIStructuredFactExtractor,
)

__all__ = [
    "FixtureResearchReportSynthesizer",
    "FixtureStructuredFactExtractor",
    "OpenAIResearchReportSynthesizer",
    "OpenAIStructuredFactExtractor",
    "ResearchReportSynthesizer",
    "StructuredFactExtractor",
    "create_research_report_providers",
]
