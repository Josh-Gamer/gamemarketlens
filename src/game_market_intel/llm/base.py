"""Provider protocol for the first structured analysis capability."""

from typing import Protocol

from game_market_intel.models import CompetitorSummary, NormalizedProject


class ProviderError(RuntimeError):
    """Base class for safe errors crossing the provider boundary."""


class ProviderConfigurationError(ProviderError):
    """The selected provider cannot run with the supplied configuration."""


class ProviderExecutionError(ProviderError):
    """A provider request failed without exposing sensitive request details."""


class CompetitorSummaryProvider(Protocol):
    """Generate a validated competitor summary from normalized evidence."""

    def summarize(self, project: NormalizedProject) -> CompetitorSummary:
        """Return structured claims whose evidence IDs exist in the project."""
        ...
