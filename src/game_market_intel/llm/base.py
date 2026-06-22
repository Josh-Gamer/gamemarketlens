"""Provider protocol for the first structured analysis capability."""

from typing import Protocol

from game_market_intel.models import CompetitorSummary, NormalizedProject


class CompetitorSummaryProvider(Protocol):
    """Generate a validated competitor summary from normalized evidence."""

    def summarize(self, project: NormalizedProject) -> CompetitorSummary:
        """Return structured claims whose evidence IDs exist in the project."""
        ...
