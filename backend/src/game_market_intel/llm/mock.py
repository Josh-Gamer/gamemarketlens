"""Deterministic provider used to keep the first slice offline and runnable."""

from game_market_intel.models import (
    CompetitorSummary,
    NormalizedProject,
    SummaryClaim,
)


class MockCompetitorSummaryProvider:
    """Build a predictable summary without credentials or network access."""

    def summarize(self, project: NormalizedProject) -> CompetitorSummary:
        claims = tuple(
            SummaryClaim(
                text=(
                    f"{competitor.name} is positioned as {competitor.positioning}. "
                    "Its supplied differentiators are "
                    f"{', '.join(competitor.differentiators)}."
                ),
                evidence_ids=(competitor.evidence_id,),
            )
            for competitor in project.competitors
        )
        return CompetitorSummary(
            overview=(
                f"The supplied set contains {len(project.competitors)} competitors "
                f"for comparison with {project.game.name}. This mock output only "
                "restates the bounded competitor records."
            ),
            claims=claims,
            provider="mock",
            model="deterministic-mock-v1",
            prompt_version="mock-competitor-summary-v1",
        )
