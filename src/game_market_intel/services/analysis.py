"""Orchestrate bundled and custom-input analysis through one validated pipeline."""

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from game_market_intel.analysis import (
    analyze_opportunities_and_risks,
    analyze_player_feedback,
    analyze_recommendation_candidates,
    build_executive_snapshot,
    build_source_register,
    render_json_export,
    render_markdown_report,
)
from game_market_intel.analysis.export import EvidenceAuditValidationError
from game_market_intel.config import AppSettings, load_settings
from game_market_intel.ingestion import (
    load_custom_inputs,
    load_sample_inputs,
    normalize_inputs,
)
from game_market_intel.llm import (
    CompetitorSummaryProvider,
    ProviderConfigurationError,
    ProviderError,
    ProviderExecutionError,
    create_competitor_summary_provider,
)
from game_market_intel.models import (
    AnalysisResult,
    CompetitorInput,
    CompetitorSummary,
    ExecutiveSnapshot,
    GameInput,
    NormalizedProject,
    OpportunityRiskItem,
    PlayerFeedbackInput,
    PlayerFeedbackTheme,
    RecommendationCandidate,
)

CUSTOM_INPUT_LIMITATION = (
    "Custom uploads are bounded, user-supplied inputs and are not statistically "
    "representative."
)
DEFAULT_SAMPLE_DIR = Path(__file__).resolve().parents[3] / "data" / "sample"


type AnalysisPipelineErrorKind = Literal[
    "input_validation",
    "provider_configuration",
    "provider_execution",
    "citation_validation",
    "invalid_export",
    "unknown_internal",
]


class AnalysisPipelineError(RuntimeError):
    """Structured failure at the shared analysis-service boundary."""

    def __init__(
        self,
        message: str,
        *,
        kind: AnalysisPipelineErrorKind = "unknown_internal",
        api_message: str | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.api_message = api_message


def _citation_validation_error(message: str) -> AnalysisPipelineError:
    return AnalysisPipelineError(message, kind="citation_validation")


def _validated_evidence_ids(project: NormalizedProject) -> set[str]:
    return {item.evidence_id for item in project.competitors} | {
        item.evidence_id for item in project.player_feedback
    }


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
        raise _citation_validation_error(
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
        raise _citation_validation_error(
            "Theme analysis returned unknown player-feedback evidence IDs: "
            + ", ".join(sorted(unknown))
        )


def _validate_opportunity_risk_citations(
    project: NormalizedProject,
    opportunities_and_risks: tuple[OpportunityRiskItem, ...],
) -> None:
    available = _validated_evidence_ids(project)
    unknown = {
        evidence_id
        for finding in opportunities_and_risks
        for evidence_id in finding.evidence_ids
        if evidence_id not in available
    }
    if unknown:
        raise _citation_validation_error(
            "Opportunity/risk analysis returned unknown evidence IDs: "
            + ", ".join(sorted(unknown))
        )


def _validate_recommendation_candidate_citations(
    project: NormalizedProject,
    recommendation_candidates: tuple[RecommendationCandidate, ...],
) -> None:
    available = _validated_evidence_ids(project)
    unknown = {
        evidence_id
        for candidate in recommendation_candidates
        for evidence_id in candidate.supporting_evidence_ids
        if evidence_id not in available
    }
    if unknown:
        raise _citation_validation_error(
            "Recommendation candidate analysis returned unknown evidence IDs: "
            + ", ".join(sorted(unknown))
        )


def _validate_executive_snapshot_citations(
    project: NormalizedProject,
    executive_snapshot: ExecutiveSnapshot,
) -> None:
    available = _validated_evidence_ids(project)
    unknown = {
        evidence_id
        for item in executive_snapshot.items
        for evidence_id in item.evidence_ids
        if evidence_id not in available
    }
    if unknown:
        raise _citation_validation_error(
            "Executive snapshot returned unknown evidence IDs: "
            + ", ".join(sorted(unknown))
        )


def _run_analysis(
    game: GameInput,
    competitors: tuple[CompetitorInput, ...],
    feedback: tuple[PlayerFeedbackInput, ...],
    *,
    provider: CompetitorSummaryProvider | None = None,
    settings: AppSettings | None = None,
    input_limitation: str,
) -> AnalysisResult:
    """Normalize, analyze, validate, and export one bounded input set."""
    project = normalize_inputs(game, competitors, feedback)
    try:
        selected_provider = provider
        if selected_provider is None:
            selected_provider = create_competitor_summary_provider(
                settings or load_settings()
            )
        summary = selected_provider.summarize(project)
    except ProviderConfigurationError as exc:
        raise AnalysisPipelineError(str(exc), kind="provider_configuration") from None
    except ProviderExecutionError as exc:
        raise AnalysisPipelineError(str(exc), kind="provider_execution") from None
    except ProviderError as exc:
        raise AnalysisPipelineError(str(exc), kind="unknown_internal") from None

    themes = analyze_player_feedback(project.player_feedback)
    _validate_competitor_citations(project, summary)
    _validate_feedback_citations(project, themes)
    if not themes:
        message = (
            "No deterministic player-feedback themes matched the supplied text. "
            "The current analyzer recognizes combat or weapons, narrative or "
            "dialogue, upgrade clarity, and room repetition."
        )
        raise AnalysisPipelineError(
            message,
            kind="input_validation",
            api_message=message,
        )
    opportunities_and_risks = analyze_opportunities_and_risks(project, themes)
    _validate_opportunity_risk_citations(project, opportunities_and_risks)
    recommendation_candidates = analyze_recommendation_candidates(
        project, opportunities_and_risks
    )
    _validate_recommendation_candidate_citations(project, recommendation_candidates)
    executive_snapshot = build_executive_snapshot(
        opportunities_and_risks, recommendation_candidates
    )
    _validate_executive_snapshot_citations(project, executive_snapshot)
    source_register = build_source_register(project)
    generated_at = datetime.now(UTC)
    try:
        markdown = render_markdown_report(
            project,
            summary,
            themes,
            opportunities_and_risks,
            recommendation_candidates,
            executive_snapshot,
            source_register,
            generated_at,
            input_limitation=input_limitation,
        )
        json_export = render_json_export(
            project,
            summary,
            themes,
            opportunities_and_risks,
            recommendation_candidates,
            executive_snapshot,
            source_register,
            generated_at,
            markdown,
        )
        return AnalysisResult(
            project=project,
            summary=summary,
            player_feedback_themes=themes,
            opportunities_and_risks=opportunities_and_risks,
            recommendation_candidates=recommendation_candidates,
            executive_snapshot=executive_snapshot,
            source_register=source_register,
            generated_at=generated_at,
            markdown=markdown,
            json_export=json_export,
        )
    except EvidenceAuditValidationError as exc:
        raise AnalysisPipelineError(str(exc), kind="citation_validation") from None
    except ValueError as exc:
        raise AnalysisPipelineError(str(exc), kind="invalid_export") from None


def run_sample_analysis(
    sample_dir: Path = DEFAULT_SAMPLE_DIR,
    provider: CompetitorSummaryProvider | None = None,
    settings: AppSettings | None = None,
) -> AnalysisResult:
    """Load and analyze the bundled sample through the shared pipeline."""

    return _run_analysis(
        *load_sample_inputs(sample_dir),
        provider=provider,
        settings=settings,
        input_limitation=(
            "Bundled inputs are illustrative and are not statistically representative."
        ),
    )


def run_custom_analysis(
    *,
    project_title: str,
    competitor_csv: bytes,
    competitor_filename: str,
    feedback_txt: bytes,
    feedback_filename: str,
    target_market: str | None = None,
    platforms: str | Sequence[str] | None = None,
    genre: str | None = None,
    audience: str | None = None,
    business_question: str | None = None,
    provider: CompetitorSummaryProvider | None = None,
    settings: AppSettings | None = None,
) -> AnalysisResult:
    """Load and analyze bounded custom uploads through the shared pipeline."""

    inputs = load_custom_inputs(
        project_title,
        competitor_csv,
        feedback_txt,
        competitor_filename=competitor_filename,
        feedback_filename=feedback_filename,
        target_market=target_market,
        platforms=platforms,
        genre=genre,
        audience=audience,
        business_question=business_question,
    )
    return _run_analysis(
        *inputs,
        provider=provider,
        settings=settings,
        input_limitation=CUSTOM_INPUT_LIMITATION,
    )
