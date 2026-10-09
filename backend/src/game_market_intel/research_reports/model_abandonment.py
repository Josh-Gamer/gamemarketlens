"""Internal proof that the owning worker stopped before calling create.

This is never a provider usage receipt or a client-supplied cancellation. Only
the transport's pre-call branch may attest this fact; missing observations alone
are insufficient. A durable adapter binds it to the exact registered request.
"""

from datetime import datetime, timedelta
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.research_reports.cost_policy import MAX_MONEY
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelRequestBinding,
)


class ModelRequestAbandonment(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    kind: ExecutionKind
    binding: ModelRequestBinding
    reason: Literal["deadline_before_create"]
    registered_at: datetime
    permit_dispatched_at: datetime | None
    abandoned_at: datetime
    prior_state_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    released_units: int = Field(gt=0, le=MAX_MONEY)

    @model_validator(mode="after")
    def check_receipt(self) -> Self:
        if not self.binding.operation_id.int or (
            (self.kind == "translation") != (self.binding.stage == "translation")
        ):
            raise ValueError("Abandonment request binding is invalid.")
        for stamp in (self.registered_at, self.permit_dispatched_at, self.abandoned_at):
            if stamp is not None and (
                type(stamp) is not datetime or stamp.utcoffset() != timedelta(0)
            ):
                raise ValueError("Abandonment requires UTC database timestamps.")
        if self.abandoned_at < self.registered_at or (
            self.permit_dispatched_at is not None
            and self.permit_dispatched_at > self.registered_at
        ):
            raise ValueError("Abandonment chronology is invalid.")
        if (self.kind == "translation") != (self.permit_dispatched_at is not None):
            raise ValueError("Translation's original permit timestamp is required.")
        return self
