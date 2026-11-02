"""Independent Gamalytic application allowance; no supplier reset-time claim."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed

GAMALYTIC_ALLOWANCE_WINDOW = 86_400


class GamalyticAllowancePolicy(Closed):
    """Operator-reviewed rolling application cap, separate from source rights.

    This is not the supplier's daily billing counter. Production adoption must
    independently establish remaining entitlement and off-application usage.
    Revision changes never erase prior reservations or finished request usage.
    """

    version: Literal["gamalytic-allowance-v1"] = "gamalytic-allowance-v1"
    revision: int = Field(ge=1, le=2_147_483_647)
    enabled: bool
    request_limit: int = Field(ge=1, le=2500)
    window_seconds: Literal[86_400] = 86_400
    authorization_reference: str = Field(min_length=1, max_length=160)

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))


class GamalyticAllowanceReservation(Closed):
    """A quota receipt, not permission to dispatch or proof of supplier receipt.

    Unresolved reservations/dispatched calls stay occupied. Known finished calls
    age from completion, conservatively later than the actual HTTP dispatch.
    Audit rows survive ageing and configuration revisions; no money is inferred.
    """

    operation_id: UUID
    owner_user_id: UUID
    attempt_id: UUID
    binding_sha256: Hash
    allowance_sha256: Hash
    state: Literal["reserved", "dispatched", "finished", "released", "denied"]
    revision: int = Field(ge=1, le=3)
    created_at: datetime
    updated_at: datetime
    dispatched_at: datetime | None
    closed_at: datetime | None
    _utc = field_validator("created_at", "updated_at")(utc)

    @field_validator("dispatched_at", "closed_at")
    @classmethod
    def optional_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @model_validator(mode="after")
    def coherent(self) -> Self:
        terminal = self.state in {"finished", "released", "denied"}
        sent = self.state in {"dispatched", "finished"}
        expected_revision = {
            "reserved": 1,
            "denied": 1,
            "dispatched": 2,
            "released": 2,
            "finished": 3,
        }[self.state]
        if (
            any(
                not value.int
                for value in (self.operation_id, self.owner_user_id, self.attempt_id)
            )
            or self.updated_at < self.created_at
            or terminal != (self.closed_at is not None)
            or sent != (self.dispatched_at is not None)
            or self.revision != expected_revision
            or (
                self.state in {"reserved", "denied"}
                and self.updated_at != self.created_at
            )
            or (self.state == "dispatched" and self.updated_at != self.dispatched_at)
            or (
                self.dispatched_at is not None
                and not self.created_at <= self.dispatched_at <= self.updated_at
            )
            or (self.closed_at is not None and self.closed_at != self.updated_at)
        ):
            raise ValueError("Gamalytic allowance receipt is inconsistent.")
        return self

    def occupies(self, now: datetime) -> bool:
        utc(now)
        if now < self.updated_at:
            raise ValueError("Allowance readback cannot precede its receipt.")
        if self.state in {"reserved", "dispatched"}:
            return True
        return (
            self.state == "finished"
            and self.closed_at is not None
            and self.closed_at > now - timedelta(seconds=GAMALYTIC_ALLOWANCE_WINDOW)
        )
