"""Orchestrate the approved offline Phase 2A vertical slice."""

from datetime import UTC, datetime
from pathlib import Path

from game_market_intel.analysis import (
    analyze_player_feedback,
    render_json_export,
    render_markdown_report,
)
from game_market_intel.config import AppSettings, load_settings
from game_market_intel.ingestion import load_sample_inputs, normalize_inputs
from game_market_intel.llm import (
    CompetitorSummaryProvider,
    ProviderError,
    create_competitor_summary_provider,
)
from game_market_intel.models import (
    AnalysisResult,
    CompetitorSummary,
    NormalizedProject,
    PlayerFeedbackTheme,
)

DEFAULT_SAMPLE_DIR = Path(__file__).resolve().parents[3] / "data" / "sample"


class AnalysisPipelineError(RuntimeError):
    """A safe, actionable failure at the application-service boundary."""


def _validate_competitor_citations(
    project: NormalizedProject, summary: CompetitorSummary
) -> None:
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


def _validate_feedback_citations(
    project: NormalizedProject, themes: tuple[PlayerFeedbackTheme, ...]
) -> None:
    available = {item.evidence_id for item in project.player_feedback}
    unknown = {
        evidence_id
        for theme in themes
        for evidence_id in theme.evidence_ids
        if evidence_id not in available
    }
    if unknown:
        raise AnalysisPipelineError(
            "Theme analysis returned unknown player-feedback evidence IDs: "
            + ", ".join(sorted(unknown))
        )


def run_sample_analysis(
    sample_dir: Path = DEFAULT_SAMPLE_DIR,
    provider: CompetitorSummaryProvider | None = None,
    settings: AppSettings | None = None,
) -> AnalysisResult:
    """Load, normalize, analyze, validate, and export the bundled sample."""

    game, competitors, feedback = load_sample_inputs(sample_dir)
    project = normalize_inputs(game, competitors, feedback)
    try:
        selected_provider = provider
        if selected_provider is None:
            selected_provider = create_competitor_summary_provider(
                settings or load_settings()
            )
        summary = selected_provider.summarize(project)
    except ProviderError as exc:
        raise AnalysisPipelineError(str(exc)) from None

    themes = analyze_player_feedback(project.player_feedback)
    _validate_competitor_citations(project, summary)
    _validate_feedback_citations(project, themes)
    generated_at = datetime.now(UTC)
    markdown = render_markdown_report(project, summary, themes, generated_at)
    json_export = render_json_export(project, summary, themes, generated_at, markdown)
    return AnalysisResult(
        project=project,
        summary=summary,
        player_feedback_themes=themes,
        generated_at=generated_at,
        markdown=markdown,
        json_export=json_export,
    )
