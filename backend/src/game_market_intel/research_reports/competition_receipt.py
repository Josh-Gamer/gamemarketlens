"""Closed competitive run receipts reuse the exact A model-cost invariants."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.collection_receipt import (
    COLLECTION_TERMINAL,
    CollectionReceipt,
)
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.strategy_receipt import (
    StageState,
    StrategyReceipt,
)
from game_market_intel.sources.itad_projection import Closed


def collection_unresolved(rows: tuple[CollectionReceipt, ...]) -> bool:
    by_id = {row.call.call_id: row for row in rows}
    for row in rows:
        if row.state in {"dispatched", "returned"}:
            return True
        if (
            row.call.stage == "token"
            and row.state == "settled"
            and row.observation is not None
            and row.observation.status_code == 200
        ):
            cleanup = by_id.get(row.call.call_id.removesuffix("-token") + "-revoke")
            if (
                cleanup is None
                or cleanup.state != "settled"
                or cleanup.observation is None
                or cleanup.observation.status_code != 200
            ):
                return True
    return False


class CompetitionReceipt(Closed):
    run_id: UUID
    owner_user_id: UUID
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    binding_sha256: Hash
    plan: CompetitionPlan
    state: Literal["reserved", "running", "completed", "failed", "uncertain"]
    synthesis_state: StageState
    review_state: StageState
    synthesis_reserved: int = Field(gt=0)
    review_reserved: int = Field(gt=0)
    synthesis_spent: int | None = Field(ge=0)
    review_spent: int | None = Field(ge=0)
    slot_released: bool
    # Only an authenticated database result may supply replacement authority.
    replacement_allowed: bool = False
    created_at: datetime
    updated_at: datetime
    artifact_sha256: Hash | None
    collection_receipts: tuple[CollectionReceipt, ...] = Field(
        min_length=1, max_length=30
    )
    _utc = field_validator("created_at", "updated_at")(utc)

    @model_validator(mode="after")
    def accounting(self) -> Self:
        payload = self.model_dump(mode="json", exclude={"collection_receipts"})
        payload["plan"] = self.plan.model_plan.model_dump(mode="json")
        StrategyReceipt.model_validate_json(json.dumps(payload))
        rows = self.collection_receipts
        ready = not collection_unresolved(rows) and all(
            row.state in COLLECTION_TERMINAL for row in rows
        )
        if (
            tuple(row.call for row in rows) != self.plan.calls
            or (self.slot_released and not ready and self.state != "uncertain")
            or (self.synthesis_state in {"dispatched", "settled"} and not ready)
            or (self.state == "failed" and (not self.slot_released or not ready))
        ):
            raise ValueError("Competitive receipt collection or release mismatch.")
        return self
