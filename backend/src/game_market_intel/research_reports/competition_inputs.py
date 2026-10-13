"""Reader-selected scope and bounded, disclosed competitive selection."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.competition_bundle import CandidateDecision
from game_market_intel.research_reports.strategy_inputs import StrategyRequest


class CompetitionRequest(StrategyRequest):
    version: Literal["strategic-competition-request-v1"] = (
        "strategic-competition-request-v1"
    )
    maximum_comparisons: int = Field(default=3, ge=0, le=5)
    # Empty means a deterministic shared-platform/genre/mode selection.
    # Explicit choices still require a current exact-ID grant and discovery hit.
    choices: tuple[CandidateDecision, ...] = Field(default=(), max_length=20)

    @model_validator(mode="after")
    def bounded_choices(self) -> Self:
        selected = [row for row in self.choices if row.role is not None]
        if (
            len({row.igdb_id for row in self.choices}) != len(self.choices)
            or len(selected) > self.maximum_comparisons
            or len(selected) + len(self.selections) > 6
        ):
            raise ValueError("Competitive choices exceed the selected scope.")
        return self
