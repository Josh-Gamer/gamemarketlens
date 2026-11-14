"""Explicit root role clocks, bound once to a new product cost operation.

These are protocol ceilings, not provider latency estimates. Omission leaves
all historical clocks and source/identity hashes unchanged.
"""

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc

RootWaitProfile = Literal["root-role-wait-v1"]
ROOT_SOURCE_SECONDS = 120
ROOT_SOURCE_HANDOFF_SECONDS = 30
ROOT_EXTRACTION_SECONDS = 600
ROOT_BETWEEN_ROLES_SECONDS = 30
ROOT_SYNTHESIS_SECONDS = 300
ROOT_AFTER_SYNTHESIS_SECONDS = 30
ROOT_OPERATION_SECONDS: Literal[1110] = 1110
ROOT_PERMIT_SECONDS = 1140
ROOT_PRODUCT_EXTRA_SECONDS = 840
ROOT_SYNTHESIS_HEADROOM_SECONDS = (
    ROOT_BETWEEN_ROLES_SECONDS + ROOT_SYNTHESIS_SECONDS + ROOT_AFTER_SYNTHESIS_SECONDS
)


class RootExecutionWindow(BaseModel):
    """Internal SQL reservation receipt, never user-supplied timing authority."""

    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")
    profile: RootWaitProfile
    owner_user_id: UUID
    request_id: UUID
    request_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    operation_id: UUID
    plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    started_at: datetime
    deadline_at: datetime

    _utc = field_validator("started_at", "deadline_at")(utc)

    @model_validator(mode="after")
    def fixed_clock(self) -> Self:
        if self.deadline_at != self.started_at + timedelta(
            seconds=ROOT_OPERATION_SECONDS
        ):
            raise ValueError("Root execution requires its original fixed clock.")
        if not all(
            value.int
            for value in (self.owner_user_id, self.request_id, self.operation_id)
        ):
            raise ValueError("Root execution requires exact nonzero bindings.")
        return self
