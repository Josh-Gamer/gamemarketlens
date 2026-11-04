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
    "commercial_target",
    "research",
    "competition_collection",
    "commercial_comparisons",
    "news",
    "strategy",
    "translation",
]


class ProductPhaseTiming(JobRecord):
    phase: ProductExecutionPhase
    seconds: int = Field(ge=1, le=14_400)


class ProductJobPhaseInventory(JobRecord):
    version: Literal[
        "product-phase-inventory-v1",
        "product-phase-inventory-v2",
        "product-phase-inventory-v3",
    ] = "product-phase-inventory-v1"
    phases: tuple[ProductPhaseTiming, ...] = Field(min_length=3, max_length=7)
    protected_headroom_seconds: int = Field(ge=60, le=14_400)

    @model_validator(mode="after")
    def coherent_order(self) -> Self:
        names = tuple(row.phase for row in self.phases)
        commercial = self.version != "product-phase-inventory-v1"
        expected: tuple[ProductExecutionPhase, ...] = (
            ("commercial_target", "research") if commercial else ("research",)
        )
        if "competition_collection" in names:
            expected += ("competition_collection",)
        if commercial and "commercial_comparisons" in names:
            expected += ("commercial_comparisons",)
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
        versions = (plan.version, plan.policy.version, plan.budget.version)
        web = versions == (
            "automatic-research-plan-v7",
            "uniform-research-policy-v9",
            "automatic-product-v6",
        )
        commercial = web or versions == (
            "automatic-research-plan-v6",
            "uniform-research-policy-v8",
            "automatic-product-v5",
        )
        if (
            versions
            != (
                "automatic-research-plan-v5",
                "uniform-research-policy-v7",
                "automatic-product-v4",
            )
            and not commercial
        ) or plan.policy.news is None:
            raise ValueError("Phase inventory requires the explicit C successor.")
        if commercial and plan.policy.gamalytic is None:
            raise ValueError("Commercial phases require their independent permission.")
        if web and plan.policy.official_web is None:
            raise ValueError("Web collection requires its own permission and quotes.")
        budget = plan.budget
        overhead = QUEUE_WAIT_SECONDS + COMPLETION_SECONDS
        phases = []
        if commercial:
            phases.append(
                ProductPhaseTiming(
                    phase="commercial_target", seconds=budget.gamalytic_target_seconds
                )
            )
        phases.append(
            ProductPhaseTiming(
                phase="research", seconds=overhead + OPERATION_SECONDS["research"]
            )
        )
        if budget.collection_seconds:
            phases.append(
                ProductPhaseTiming(
                    phase="competition_collection", seconds=budget.collection_seconds
                )
            )
        if commercial and budget.gamalytic_comparison_seconds:
            phases.append(
                ProductPhaseTiming(
                    phase="commercial_comparisons",
                    seconds=budget.gamalytic_comparison_seconds,
                )
            )
        # Web acquisition precedes the same news review inside its source phase.
        # Its independent collection budget never extends the 270-second model cap.
        phases += [
            ProductPhaseTiming(
                phase="news",
                seconds=(
                    budget.news_seconds
                    + budget.official_web_seconds
                    + budget.official_web_accounting_seconds
                ),
            ),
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
            version=(
                "product-phase-inventory-v3"
                if web
                else "product-phase-inventory-v2"
                if commercial
                else "product-phase-inventory-v1"
            ),
            phases=tuple(phases),
            protected_headroom_seconds=(
                plan.deadline_seconds - sum(row.seconds for row in phases)
            ),
        )
