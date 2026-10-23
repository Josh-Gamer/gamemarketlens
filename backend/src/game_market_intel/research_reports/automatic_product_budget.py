"""Immutable normal-flow budget; SQL must bind its hash before admission."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.research_reports.competition_budget import CompetitionBudget


class AutomaticProductBudget(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    version: Literal[
        "automatic-product-v1",
        "automatic-product-v2",
        "automatic-product-v3",
        "automatic-product-v4",
    ] = "automatic-product-v1"
    policy_revision: int = Field(ge=1, le=2_147_483_647)
    plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    profiles: int = Field(ge=0, le=6)
    histories: int = Field(ge=0, le=1)
    news_subjects: int | None = Field(
        default=None, ge=1, le=6, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def exact_version(self) -> Self:
        if (self.version in {"automatic-product-v2", "automatic-product-v4"}) != (
            self.news_subjects is not None
        ) or (
            self.news_subjects is not None
            and self.news_subjects > max(1, self.profiles)
        ):
            raise ValueError("News stages require their complete successor budget.")
        return self

    @property
    def strategy_model_seconds(self) -> Literal[120, 270]:
        # V4 combines explicit news with V3 timing; V2 retains its old bounds.
        return (
            270
            if self.version in {"automatic-product-v3", "automatic-product-v4"}
            else 120
        )

    @property
    def news_seconds(self) -> int:
        if self.news_subjects is None:
            return 0
        # V2/V4 news bound: each source queue90 + service8, then model queue330,
        # two roles sharing operation270 and completion30. Tests compare the
        # source/model owners. This never extends an already bound request.
        return self.news_subjects * 98 + 630

    @property
    def collection_seconds(self) -> int:
        if self.profiles + self.histories == 0:
            return 0
        return CompetitionBudget(self.profiles, self.histories).collection_seconds

    def lease_seconds(self, kind: Literal["report", "translation", "strategy"]) -> int:
        if kind != "report":
            raise ValueError("Automatic planning applies only to a new report.")
        if self.profiles + self.histories == 0:
            seconds = 1800 + self.strategy_model_seconds - 120
            return ((seconds + 59) // 60) * 60 + self.news_seconds
        return (
            CompetitionBudget(
                self.profiles, self.histories, self.strategy_model_seconds
            ).report_deadline_seconds
            + self.news_seconds
        )
