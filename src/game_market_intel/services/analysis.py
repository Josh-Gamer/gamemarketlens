"""Orchestrate the approved first vertical slice."""

from datetime import UTC, datetime
from pathlib import Path

from game_market_intel.analysis import render_markdown_report
from game_market_intel.ingestion import load_sample_inputs, normalize_inputs
from game_market_intel.llm import (
    CompetitorSummaryProvider,
    MockCompetitorSummaryProvider,
)
from game_market_intel.models import (
    AnalysisResult,
    CompetitorSummary,
    NormalizedProject,
)

DEFAULT_SAMPLE_DIR = Path(__file__).resolve().parents[3] / "data" / "sample"


class AnalysisPipelineError(RuntimeError):
    """A safe, actionable failure at the application-service boundary."""


def _validate_citations(project: NormalizedProject, summary: CompetitorSummary) -> None:
    available = {item.evidence_id for item in project.competitors}
    unknown = {
        evidence_id
        for claim in summary.claims
        for evidence_id in claim.evidence_ids
        if evidence_id not in available
    }
    if unknown:
        raise AnalysisPipelineError(
            "Provider returned unknown competitor evidence IDs: "
            + ", ".join(sorted(unknown))
        )


def run_sample_analysis(
    sample_dir: Path = DEFAULT_SAMPLE_DIR,
    provider: CompetitorSummaryProvider | None = None,
) -> AnalysisResult:
    """Load, normalize, summarize, validate, and render the bundled sample."""

    game, competitors, feedback = load_sample_inputs(sample_dir)
    project = normalize_inputs(game, competitors, feedback)
    summary = (provider or MockCompetitorSummaryProvider()).summarize(project)
    _validate_citations(project, summary)
    generated_at = datetime.now(UTC)
    markdown = render_markdown_report(project, summary, generated_at)
    return AnalysisResult(
        project=project,
        summary=summary,
        generated_at=generated_at,
        markdown=markdown,
    )
