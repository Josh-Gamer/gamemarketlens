"""Approved public-account parameters; importing this module activates nothing.

October 10, 2026 approval covers versioned configuration and offline acceptance.
Production activation, account grants and public registration remain separate.
The maximum covers the existing five-stage plan, not future quality pipelines.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from game_market_intel.daily_product_usage import (
    DailyProductLimits,
    ProductStage,
    StageCharge,
)
from game_market_intel.public_product_cooldown import PublicCooldownRule
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy

PUBLIC_POLICY_VERSION: Final = "public-five-stage-2026-10-10-v1"
PUBLIC_DAILY_LIMITS: Final = DailyProductLimits(
    version=PUBLIC_POLICY_VERSION,
    timezone="UTC",
    successful_reports=5,
    paid_attempts=8,
    risk_units=10_000_000_000,
)
PUBLIC_COOLDOWN: Final = PublicCooldownRule(
    version=PUBLIC_POLICY_VERSION,
    window_seconds=3600,
    distinct_products=3,
    duration_seconds=10800,
)
FULL_PRODUCT_RESERVE: Final = 1_203_188_000

# Freeze approval bytes independently of mutable future execution factories.
_ROOT = ResearchCostPolicy(
    version="r1r4-gpt6-luna-max-input-v2",
    model="gpt-6-luna",
    currency="USD",
    unit="usd_nano",
    synthetic=False,
    bound_method="responses-max-input-v1",
    settlement="openai-direct-gpt6-luna-standard-2026-09-23-v1",
    input_ceiling=922000,
    extraction_output=4096,
    synthesis_output=6144,
    request_bytes=262144,
    input_rate=250,
    cached_input_rate=20,
    output_rate=750,
    service_tier="default",
    source_policy="existing-free-sources-v1",
)
_LANGUAGE = ResearchCostPolicy.model_validate(
    {
        **_ROOT.model_dump(),
        "version": _ROOT.version + ".translation-v1",
        "translation_output": 32768,
    }
)
_STRATEGY = ResearchCostPolicy.model_validate(
    {
        **_ROOT.model_dump(),
        "version": "strategic-core-gpt6-v2",
        "extraction_output": 16384,
        "synthesis_output": 8192,
        "request_bytes": 1048576,
    }
)
APPROVED_STAGE_POLICIES: Final[MappingProxyType[ProductStage, ResearchCostPolicy]] = (
    MappingProxyType(
        {
            "extraction": _ROOT,
            "synthesis": _ROOT,
            "strategic_synthesis": _STRATEGY,
            "strategic_review": _STRATEGY,
            "language": _LANGUAGE,
        }
    )
)


def require_approved_public_plan(
    policy_version: str, stages: tuple[StageCharge, ...]
) -> None:
    """Freeze this approval's model/price/size bounds before new reservation.

    Existing operation replay occurs before this check. Other explicitly adopted
    historical/synthetic policies keep their contracts. ProductAttempt validates
    kind and stage order; this additional guard prevents a future model/cost
    change from silently inheriting the approved five-stage daily envelope.
    """
    if policy_version != PUBLIC_POLICY_VERSION:
        return
    if not stages or len(stages) > 5:
        raise ValueError("Public product plan requires renewed policy approval.")
    for stage in stages:
        if stage.cost_policy != APPROVED_STAGE_POLICIES.get(stage.stage):
            raise ValueError("Public product cost policy is outside its approved plan.")
    if sum(stage.reserved_units for stage in stages) > FULL_PRODUCT_RESERVE:
        raise ValueError("Public product reservation exceeds its approved plan.")
