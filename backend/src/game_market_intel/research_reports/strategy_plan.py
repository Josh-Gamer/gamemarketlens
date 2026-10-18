"""Explicit new-purpose plan; ordinary two-stage research is not its authority."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostPolicy,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.sources.itad_projection import Closed


class StrategyPlan(Closed):
    version: Literal["strategic-plan-v1", "strategic-plan-v2", "strategic-plan-v3"] = (
        "strategic-plan-v1"
    )
    owner_user_id: UUID
    authorization_reference: str = Field(min_length=1, max_length=160)
    expires_at: datetime
    cost: ResearchCostPolicy
    source_grants: tuple[StrategySourceGrant, ...] = Field(min_length=1, max_length=6)
    maximum_subjects: Literal[6] = 6
    model_calls: Literal[2] = 2
    source_calls: Literal[0] = 0
    role_concurrency: Literal[1] = 1
    correction_calls: Literal[0] = 0
    # V1 remains byte-compatible; V2 uses the shared model-operation cap.
    # V3 keeps V2's budget and selects the semantic-reference wording protocol.
    deadline_seconds: Literal[120, 270] = 120
    synthesis_input_bytes: Literal[262144] = 262144
    review_input_bytes: Literal[524288] = 524288
    _utc = field_validator("expires_at")(utc)

    @model_validator(mode="after")
    def explicit_plan(self) -> Self:
        expected = (
            ("strategic-core-synthetic-v1", 512, 512)
            if self.cost.synthetic
            else (
                "strategic-core-gpt6-v2"
                if self.cost.bound_method == "responses-max-input-v1"
                else "strategic-core-gpt6-v1",
                16384,
                8192,
            )
        )
        if (
            self.deadline_seconds
            != (120 if self.version == "strategic-plan-v1" else 270)
            or (
                self.cost.version,
                self.cost.extraction_output,
                self.cost.synthesis_output,
            )
            != expected
            or self.cost.translation_output is not None
            or self.cost.request_bytes != 1_048_576
            or self.cost.model
            != ("synthetic-model" if self.cost.synthetic else LUNA_MODEL)
            or any(g.synthetic != self.cost.synthetic for g in self.source_grants)
            or any(g.expires_at > self.expires_at for g in self.source_grants)
            or len({(g.stream, g.original_use_version) for g in self.source_grants})
            != len(self.source_grants)
        ):
            raise ValueError("Unsupported strategic execution plan.")
        self.cost.check_execution()
        return self

    @property
    def reservation_usd_nano(self) -> int:
        """Two separately bounded roles, reserved once against shared accounting."""
        return self.cost.reserve("extraction") + self.cost.reserve("synthesis")

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))

    def require_current(self, owner: UUID, now: datetime) -> None:
        if (
            owner != self.owner_user_id
            or now >= self.expires_at
            or any(now >= grant.expires_at for grant in self.source_grants)
        ):
            raise ValueError("Strategic execution authority is unavailable.")
