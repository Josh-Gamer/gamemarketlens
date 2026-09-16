"""Phase 6G — R4 strict private request and safe public receipts."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.account_export import PrivateModel

REVISION = "r4ad0015"
ACTION = "disable_preserve_data"
REASON = "author_verified_request"


class DisablementError(RuntimeError):
    def __init__(self, outcome: str) -> None:
        self.outcome = outcome
        super().__init__(outcome)


class DisablementTarget(PrivateModel):
    host: str = Field(min_length=1, max_length=253)
    port: int = Field(ge=1, le=65535)
    database: str = Field(min_length=1, max_length=63)
    operator: str = Field(min_length=1, max_length=63)
    ca_file: Path


class DisablementRequest(PrivateModel):
    operation_id: UUID
    owner: UUID
    target: DisablementTarget
    action: Literal["disable_preserve_data"]
    reason: Literal["author_verified_request"]
    authorization_basis: str = Field(min_length=1, max_length=1000)
    valid_from: datetime
    valid_until: datetime

    def validate_at(self, now: datetime) -> None:
        if (
            any(
                value.tzinfo is None or value.utcoffset() != timedelta(0)
                for value in (now, self.valid_from, self.valid_until)
            )
            or not self.valid_from <= now < self.valid_until
            or not timedelta(0)
            < self.valid_until - self.valid_from
            <= timedelta(minutes=30)
            or not self.authorization_basis.strip()
            or any(ord(c) < 32 for c in self.authorization_basis)
            or any(
                re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", value) is None
                for value in (self.target.database, self.target.operator)
            )
            or re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9.-]*\.[A-Za-z]{2,63}", self.target.host
            )
            is None
            or "pooler" in self.target.host.lower()
            or self.target.host.lower().endswith((".localhost", ".local"))
            or not self.target.ca_file.is_absolute()
        ):
            raise DisablementError("invalid_request")


class DisablementResult(PrivateModel):
    operation_id: UUID
    outcome: Literal[
        "disabled", "repaired", "already_disabled", "not_found", "rejected"
    ]
    occurred_at: datetime
    disabled_at: datetime | None
    status_changed: bool
    revoked_count: int = Field(ge=0, le=10_000)
    eligibility_changed: bool
    replayed: bool


class InspectionResult(PrivateModel):
    operation_id: UUID
    outcome: Literal["observed"]
    historical_outcome: Literal[
        "disabled",
        "repaired",
        "already_disabled",
        "not_found",
        "rejected",
        "uncertain",
        "conflict",
    ]
    invariants_satisfied: bool
    retained_sessions: int = Field(ge=0, le=10_001)
    unrevoked_sessions: int = Field(ge=0, le=10_001)


def utc_now() -> datetime:
    return datetime.now(UTC)
