"""Server-selected B authority captured before any product dispatch."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.competition_product_budget import (
    CompetitionProductBudget,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.sources.itad_projection import Closed


class CompetitionProductAuthority(Closed):
    """One append-only catalog revision, never a browser-supplied grant."""

    revision: int = Field(strict=True, ge=1, le=2_147_483_647)
    plan: CompetitionPlan

    @property
    def budget(self) -> CompetitionProductBudget:
        return CompetitionProductBudget(
            authority_revision=self.revision,
            profiles=len(self.plan.profiles),
            histories=len(self.plan.histories),
        )

    def require_current(
        self,
        owner: UUID,
        now: datetime,
        kind: Literal["report", "strategy"],
        model_plan: StrategyPlan,
    ) -> None:
        utc(now)
        if (
            self.plan.version != "strategic-competition-plan-v2"
            or self.plan.model_plan != model_plan
        ):
            raise ValueError("Competitive product authority differs.")
        self.plan.require_current(owner, now)
        end = now + timedelta(seconds=self.budget.lease_seconds(kind))
        deadlines = (
            model_plan.expires_at,
            *(row.expires_at for row in model_plan.source_grants),
            *(row.expires_at for row in self.plan.profiles),
            *(row.use.expires_at for row in self.plan.histories),
        )
        if any(deadline <= end for deadline in deadlines):
            raise ValueError("Competitive authority expires before completion.")
