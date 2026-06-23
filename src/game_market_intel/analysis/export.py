"""Build a schema-validated JSON export from explicit safe fields."""

from datetime import datetime

from game_market_intel.models import (
    AnalysisExport,
    CompetitorSummary,
    NormalizedProject,
    PlayerFeedbackTheme,
    ProviderMetadata,
)


def render_json_export(
    project: NormalizedProject,
    summary: CompetitorSummary,
    themes: tuple[PlayerFeedbackTheme, ...],
    generated_at: datetime,
    markdown: str,
) -> str:
    """Serialize the validated Phase 2A contract without reading environment."""

    export = AnalysisExport(
        normalized_inputs=project,
        competitor_summary=summary,
        player_feedback_themes=themes,
        provider_metadata=ProviderMetadata(
            provider=summary.provider,
            model=summary.model,
            prompt_version=summary.prompt_version,
            mode="offline" if summary.provider == "mock" else "online",
        ),
        generated_at=generated_at,
        markdown=markdown,
    )
    return export.model_dump_json(indent=2)
