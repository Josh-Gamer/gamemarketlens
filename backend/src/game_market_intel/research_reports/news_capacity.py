"""Version-bound news input bytes; tokens, fees and original plans stay exact."""

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.strategy_capacity import (
    C_COST_VERSION,
    C_REVIEW_BYTES,
    C_SYNTHESIS_BYTES,
    C_SYNTHETIC_COST_VERSION,
    LEGACY_REVIEW_BYTES,
    LEGACY_SYNTHESIS_BYTES,
)


def news_input_limits(cost: ResearchCostPolicy | None) -> tuple[int, int]:
    """Legacy callers retain old bounds; the immutable C policy opts in explicitly.

    Input bytes do not estimate tokens or grant dispatch. The metered transport
    still bounds the complete JSON request and verifies usage before settlement.
    """
    if cost is not None:
        cost = ResearchCostPolicy.model_validate_json(cost.model_dump_json())
        cost.check_execution()
        if cost.version in {C_COST_VERSION, C_SYNTHETIC_COST_VERSION}:
            return C_SYNTHESIS_BYTES, C_REVIEW_BYTES
    return LEGACY_SYNTHESIS_BYTES, LEGACY_REVIEW_BYTES
