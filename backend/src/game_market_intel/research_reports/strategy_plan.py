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
from game_market_intel.research_reports.strategy_capacity import (
    C_COST_VERSION,
    C_REVIEW_BYTES,
    C_SAVED_BYTES,
    C_SYNTHESIS_BYTES,
    C_SYNTHETIC_COST_VERSION,
    C_WIRE_BYTES,
    LEGACY_REVIEW_BYTES,
    LEGACY_SAVED_BYTES,
    LEGACY_SYNTHESIS_BYTES,
    LEGACY_WIRE_BYTES,
)
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    fingerprint,
)
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.research_reports.strategy_wait_budget import (
    STRATEGY_OPERATION_SECONDS,
    StrategyWaitProfile,
)
from game_market_intel.sources.itad_projection import Closed


class StrategyPlan(Closed):
    version: Literal[
        "strategic-plan-v1",
        "strategic-plan-v2",
        "strategic-plan-v3",
        "strategic-plan-v4",
    ] = "strategic-plan-v1"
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
    # V3 selects semantic wording. V4 retains its original time unless the
    # complete expanded plan explicitly selects the versioned role wait.
    strategic_wait: StrategyWaitProfile | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    deadline_seconds: Literal[120, 270, 960] = 120
    synthesis_input_bytes: Literal[262144, 2097152] = 262144
    review_input_bytes: Literal[524288, 4194304] = 524288
    _utc = field_validator("expires_at")(utc)

    @model_validator(mode="after")
    def explicit_plan(self) -> Self:
        expanded = self.version == "strategic-plan-v4"
        expected = (
            (
                C_SYNTHETIC_COST_VERSION if expanded else "strategic-core-synthetic-v1",
                512,
                512,
            )
            if self.cost.synthetic
            else (
                C_COST_VERSION
                if expanded
                else "strategic-core-gpt6-v2"
                if self.cost.bound_method == "responses-max-input-v1"
                else "strategic-core-gpt6-v1",
                16384,
                8192,
            )
        )
        if (
            (self.strategic_wait is not None and not expanded)
            or self.deadline_seconds
            != (
                STRATEGY_OPERATION_SECONDS
                if self.strategic_wait is not None
                else 120
                if self.version == "strategic-plan-v1"
                else 270
            )
            or (
                self.cost.version,
                self.cost.extraction_output,
                self.cost.synthesis_output,
            )
            != expected
            or self.cost.translation_output is not None
            or (
                self.synthesis_input_bytes,
                self.review_input_bytes,
                self.cost.request_bytes,
            )
            != (
                (C_SYNTHESIS_BYTES, C_REVIEW_BYTES, C_WIRE_BYTES)
                if expanded
                else (LEGACY_SYNTHESIS_BYTES, LEGACY_REVIEW_BYTES, LEGACY_WIRE_BYTES)
            )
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
    def semantic(self) -> bool:
        return self.version in {"strategic-plan-v3", "strategic-plan-v4"}

    @property
    def saved_artifact_bytes(self) -> int:
        return (
            C_SAVED_BYTES if self.version == "strategic-plan-v4" else LEGACY_SAVED_BYTES
        )

    @property
    def reservation_usd_nano(self) -> int:
        """Reserve two roles independently of their serialized byte envelopes."""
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
