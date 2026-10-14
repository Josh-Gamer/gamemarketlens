"""Immutable normal-flow budget; SQL must bind its hash before admission."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from game_market_intel.research_reports.competition_budget import CompetitionBudget


class AutomaticProductBudget(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    version: Literal["automatic-product-v1"] = "automatic-product-v1"
    policy_revision: int = Field(ge=1, le=2_147_483_647)
    plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    profiles: int = Field(ge=0, le=6)
    histories: int = Field(ge=0, le=1)

    @property
    def collection_seconds(self) -> int:
        if self.profiles + self.histories == 0:
            return 0
        return CompetitionBudget(self.profiles, self.histories).collection_seconds

    def lease_seconds(self, kind: Literal["report", "translation", "strategy"]) -> int:
        if kind != "report":
            raise ValueError("Automatic planning applies only to a new report.")
        if self.profiles + self.histories == 0:
            return 1800
        return CompetitionBudget(self.profiles, self.histories).report_deadline_seconds
