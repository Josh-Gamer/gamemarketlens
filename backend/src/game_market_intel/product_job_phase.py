"""Frozen C phase timing in a quote, not checkpoint or dispatch authority.

The SQL admission owner must derive this inventory again from the same policy
and compare it exactly. Parsing an inventory proves only its structure. Neither
it nor a completed-prefix assumption may replace saved source/result evidence.
"""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.product_jobs import JobRecord
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.execution_wait_budget import (
    COMPLETION_SECONDS,
    OPERATION_SECONDS,
    QUEUE_WAIT_SECONDS,
)

ProductExecutionPhase = Literal[
    "research", "competition_collection", "news", "strategy", "translation"
]


class ProductPhaseTiming(JobRecord):
    phase: ProductExecutionPhase
    seconds: int = Field(ge=1, le=14_400)


class ProductJobPhaseInventory(JobRecord):
    version: Literal["product-phase-inventory-v1"] = "product-phase-inventory-v1"
    phases: tuple[ProductPhaseTiming, ...] = Field(min_length=3, max_length=5)
    protected_headroom_seconds: int = Field(ge=60, le=14_400)

    @model_validator(mode="after")
    def coherent_order(self) -> Self:
        names = tuple(row.phase for row in self.phases)
        expected: tuple[ProductExecutionPhase, ...] = ("research",)
        if "competition_collection" in names:
            expected += ("competition_collection",)
        expected += ("news", "strategy")
        if "translation" in names:
            expected += ("translation",)
        if names != expected or self.execution_seconds > 14_400:
            raise ValueError("Product phase order or total duration is invalid.")
        return self

    @property
    def execution_seconds(self) -> int:
        return sum(row.seconds for row in self.phases) + self.protected_headroom_seconds

    @classmethod
    def automatic(cls, plan: AutomaticResearchPlan) -> Self:
        """Derive from the successor's actual bound budget; never rebase time."""
        if (
            plan.version != "automatic-research-plan-v5"
            or plan.policy.version != "uniform-research-policy-v7"
            or plan.budget.version != "automatic-product-v4"
            or plan.policy.news is None
        ):
            raise ValueError("Phase inventory requires the explicit C successor.")
        budget = plan.budget
        overhead = QUEUE_WAIT_SECONDS + COMPLETION_SECONDS
        phases = [
            ProductPhaseTiming(
                phase="research", seconds=overhead + OPERATION_SECONDS["research"]
            )
        ]
        if budget.collection_seconds:
            phases.append(
                ProductPhaseTiming(
                    phase="competition_collection", seconds=budget.collection_seconds
                )
            )
        # News collection and both roles remain one whole phase. The existing
        # shared 270-second operation cap is not split or extended.
        phases += [
            ProductPhaseTiming(phase="news", seconds=budget.news_seconds),
            ProductPhaseTiming(
                phase="strategy", seconds=overhead + budget.strategy_model_seconds
            ),
        ]
        if plan.translation_cost is not None:
            phases.append(
                ProductPhaseTiming(
                    phase="translation",
                    seconds=overhead + OPERATION_SECONDS["translation"],
                )
            )
        return cls(
            phases=tuple(phases),
            protected_headroom_seconds=(
                plan.deadline_seconds - sum(row.seconds for row in phases)
            ),
        )
