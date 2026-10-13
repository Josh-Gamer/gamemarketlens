"""Immutable B execution budget tied to an append-only source catalog revision.

This is an internal receipt, never browser-supplied permission. The database
must verify its exact owner/catalog binding at initial reservation. It cannot
extend a session, grant, model slot, fee reservation or an existing attempt.
"""

from __future__ import annotations

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.research_reports.competition_budget import CompetitionBudget


class CompetitionProductBudget(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    version: Literal["competition-product-v1"] = "competition-product-v1"
    authority_revision: int = Field(ge=1, le=2_147_483_647)
    profiles: int = Field(ge=0, le=6)
    histories: int = Field(ge=0, le=6)

    @model_validator(mode="after")
    def finite_inventory(self) -> Self:
        CompetitionBudget(self.profiles, self.histories)
        return self

    @property
    def collection_seconds(self) -> int:
        return CompetitionBudget(self.profiles, self.histories).collection_seconds

    def lease_seconds(self, kind: Literal["report", "translation", "strategy"]) -> int:
        budget = CompetitionBudget(self.profiles, self.histories)
        if kind == "report":
            return budget.report_deadline_seconds
        if kind == "strategy":
            seconds = budget.strategy_seconds + 60
            return ((seconds + 59) // 60) * 60
        raise ValueError("Independent translation has no source collection budget.")
