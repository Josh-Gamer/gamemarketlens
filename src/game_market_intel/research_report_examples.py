"""Registry for bounded checked-in automatic-report source packets."""

from dataclasses import dataclass
from pathlib import Path

from game_market_intel.research_reports.synthesis import (
    ReportCoveragePlan,
    collected_report_coverage,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC_FOUNDATION_ROOT = (
    REPOSITORY_ROOT / "data" / "research_reports" / "examples" / "synthetic_foundation"
)


@dataclass(frozen=True)
class ResearchReportExamplePack:
    example_id: str
    label: str
    description: str
    disclosure: str
    source_packet_path: Path
    fact_extraction_fixture_path: Path
    primary_fact_selection_fixture_path: Path
    report_coverage: ReportCoveragePlan


RESEARCH_REPORT_EXAMPLES: tuple[ResearchReportExamplePack, ...] = (
    ResearchReportExamplePack(
        example_id="synthetic-foundation",
        label="Synthetic automatic-report foundation",
        description=(
            "Fictional checked-in source packet proving the offline generalized "
            "source/fact/claim and fixed-report contracts."
        ),
        disclosure=(
            "Synthetic checked-in fixture; not live research or representative "
            "market evidence."
        ),
        source_packet_path=SYNTHETIC_FOUNDATION_ROOT / "source_packet.json",
        fact_extraction_fixture_path=(
            SYNTHETIC_FOUNDATION_ROOT / "fixture_fact_extraction.json"
        ),
        primary_fact_selection_fixture_path=(
            SYNTHETIC_FOUNDATION_ROOT / "fixture_primary_fact_selection.json"
        ),
        report_coverage=collected_report_coverage(),
    ),
)


def get_research_report_example(example_id: str) -> ResearchReportExamplePack:
    for example in RESEARCH_REPORT_EXAMPLES:
        if example.example_id == example_id:
            return example
    available = ", ".join(example.example_id for example in RESEARCH_REPORT_EXAMPLES)
    raise ValueError(
        f"Unknown research-report example ID: {example_id}. Available IDs: {available}"
    )
