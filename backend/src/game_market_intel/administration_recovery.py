"""Bounded manual saved-response verification; never a model-generation command.

The candidate policy is separate from automatic recovery's four checks/24 hours.
It stays disabled until independently adopted. Each explicit request consumes one
of four lifetime reviews of the exact stage, at least an hour apart. Unknown
outcomes retain the frozen fee reservation; this is not an allowance adjustment.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.administration_incidents import NonzeroId, OperationKind, Units
from game_market_intel.administration_operation_state import SnapshotRecord

MANUAL_RECOVERY_VERSION: Literal["manual-response-review-v1"] = (
    "manual-response-review-v1"
)
MANUAL_RECOVERY_LIMIT = 4
MANUAL_RECOVERY_COOLDOWN = timedelta(hours=1)
MANUAL_RECOVERY_AUTHORITY = timedelta(minutes=5)

type RecoveryStage = Literal["extraction", "synthesis", "translation"]
type ManualRecoveryReason = Literal["provider_recovered", "support_review"]
type ManualRecoveryRefusal = Literal[
    "disabled",
    "execution_active",
    "no_held_cost",
    "response_unavailable",
    "automatic_recovery_active",
    "already_requested",
    "review_limit",
    "review_cooldown",
]


class ManualRecoveryTarget(AdministrationRecord):
    incident_id: NonzeroId
    operation_kind: OperationKind
    operation_id: NonzeroId
    stage: RecoveryStage

    @model_validator(mode="after")
    def check_stage(self) -> Self:
        if (self.operation_kind == "translation") != (self.stage == "translation"):
            raise ValueError("Manual review stage binding is invalid.")
        return self


class ManualRecoveryPreview(SnapshotRecord):
    target: ManualRecoveryTarget
    owner_user_id: NonzeroId = Field(repr=False)
    policy_version: Literal["manual-response-review-v1"]
    enabled: bool
    observed_at: datetime
    held_units: Units
    slot_released: bool
    response_available: bool
    automatic_active: bool
    manual_requests: int = Field(ge=0, le=MANUAL_RECOVERY_LIMIT)
    pending_request: bool
    next_allowed_at: datetime | None
    snapshot_sha256: str = Field(pattern=r"^[0-9a-f]{64}$", repr=False)

    @model_validator(mode="after")
    def check_history(self) -> Self:
        if (self.manual_requests == 0) != (self.next_allowed_at is None):
            raise ValueError("Manual review history is inconsistent.")
        if self.pending_request and self.manual_requests == 0:
            raise ValueError("Manual review request history is missing.")
        return self

    @property
    def refusal(self) -> ManualRecoveryRefusal | None:
        if not self.enabled:
            return "disabled"
        if not self.slot_released:
            return "execution_active"
        if not self.held_units:
            return "no_held_cost"
        if not self.response_available:
            return "response_unavailable"
        if self.automatic_active:
            return "automatic_recovery_active"
        if self.pending_request:
            return "already_requested"
        if self.manual_requests >= MANUAL_RECOVERY_LIMIT:
            return "review_limit"
        if self.next_allowed_at is not None and self.observed_at < self.next_allowed_at:
            return "review_cooldown"
        return None


class ManualRecoveryRequest(AdministrationRecord):
    request_id: NonzeroId
    target: ManualRecoveryTarget
    snapshot_sha256: str = Field(pattern=r"^[0-9a-f]{64}$", repr=False)
    reason: ManualRecoveryReason


class ManualRecoveryReceipt(SnapshotRecord):
    request_id: NonzeroId
    target: ManualRecoveryTarget
    owner_user_id: NonzeroId = Field(repr=False)
    policy_version: Literal["manual-response-review-v1"]
    reason: ManualRecoveryReason
    attempt: int = Field(ge=1, le=MANUAL_RECOVERY_LIMIT)
    held_units: Units
    requested_at: datetime
    expires_at: datetime

    @model_validator(mode="after")
    def check_authority(self) -> Self:
        if not (
            self.held_units > 0
            and self.requested_at
            < self.expires_at
            <= self.requested_at + MANUAL_RECOVERY_AUTHORITY
        ):
            raise ValueError("Manual review authority is invalid.")
        return self
