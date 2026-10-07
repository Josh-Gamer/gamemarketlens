"""Safe owner-bound receipts; session secrets never enter reader payloads."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.sources.itad_projection import Closed

type StrategyStage = Literal["synthesis", "review"]
type StrategyAction = Literal[
    "reserve", "dispatch", "settle", "complete", "fail", "inspect"
]
type StageState = Literal["reserved", "dispatched", "settled", "released"]


class StrategyReceipt(Closed):
    run_id: UUID
    owner_user_id: UUID
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    binding_sha256: Hash
    plan: StrategyPlan
    state: Literal["reserved", "running", "completed", "failed", "uncertain"]
    synthesis_state: StageState
    review_state: StageState
    synthesis_reserved: int = Field(gt=0)
    review_reserved: int = Field(gt=0)
    synthesis_spent: int | None = Field(ge=0)
    review_spent: int | None = Field(ge=0)
    slot_released: bool
    # An authenticated read may offer a new attempt; this is no dispatch permit.
    replacement_allowed: bool = False
    created_at: datetime
    updated_at: datetime
    artifact_sha256: Hash | None
    _utc = field_validator("created_at", "updated_at")(utc)

    @model_validator(mode="after")
    def accounting(self) -> Self:
        if (
            self.plan.owner_user_id != self.owner_user_id
            or self.synthesis_reserved != self.plan.cost.reserve("extraction")
            or self.review_reserved != self.plan.cost.reserve("synthesis")
            or self.updated_at < self.created_at
            or (self.state == "completed") != (self.artifact_sha256 is not None)
        ):
            raise ValueError("Strategic receipt identity or reservation mismatch.")
        if self.replacement_allowed and (
            self.state != "uncertain" or not self.slot_released
        ):
            raise ValueError("Replacement proof requires isolated uncertain execution.")
        for state, spent, reserved in (
            (self.synthesis_state, self.synthesis_spent, self.synthesis_reserved),
            (self.review_state, self.review_spent, self.review_reserved),
        ):
            if (state == "settled") != (spent is not None) or (
                spent is not None and spent > reserved
            ):
                raise ValueError("Strategic receipt settlement mismatch.")
        if self.state == "completed" and (
            self.synthesis_state != "settled"
            or self.review_state != "settled"
            or not self.slot_released
        ):
            raise ValueError("Strategic publication lacks settled roles.")
        return self
