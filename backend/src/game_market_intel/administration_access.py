"""Minimal administration authorization values; no email-based elevation.

These records are internal projections of verified identity/session and stored
operator grants. Constructing a record is not authority: delivery adapters must
verify the ordinary session, signed provider reauthentication, current grant
revision and dedicated database principal in the owning transaction. MFA is not
mandatory for administrators under the October 10 user-approved amendment.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.daily_product_usage import require_utc

type AdministrationCapability = Literal[
    "observe", "adjust_allowance", "manual_recovery"
]
type AdministrationRefusal = Literal[
    "access_denied",
    "session_changed",
    "grant_changed",
    "reauthentication_required",
    "step_up_required",
]
CAPABILITIES = frozenset({"observe", "adjust_allowance", "manual_recovery"})
FRESH_REAUTHENTICATION = timedelta(minutes=5)
ADMINISTRATION_CONFIRMATION_LIFETIME = timedelta(hours=24)


class AdministrationRecord(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")


class AdministrationAccessState(AdministrationRecord):
    """Safe menu/entry projection, never a business-data access grant."""

    capabilities: tuple[AdministrationCapability, ...]
    reauthenticated: bool
    notifications_enabled: bool = False
    web_accounting_enabled: bool = False
    risk_inventory_enabled: bool = False
    observed_at: datetime | None = None
    sensitive_expires_at: datetime | None = None
    confirmation_covers_reads: bool = False

    @model_validator(mode="after")
    def check_sensitive_deadline(self) -> Self:
        if self.observed_at is not None:
            require_utc(self.observed_at)
        if self.confirmation_covers_reads and (
            self.observed_at is None
            or self.reauthenticated != (self.sensitive_expires_at is not None)
        ):
            raise ValueError("Administrator read deadline is invalid.")
        if self.sensitive_expires_at is not None:
            require_utc(self.sensitive_expires_at)
            lifetime = (
                ADMINISTRATION_CONFIRMATION_LIFETIME
                if self.confirmation_covers_reads
                else FRESH_REAUTHENTICATION
            )
            if (
                not self.reauthenticated
                or self.observed_at is None
                or not (
                    timedelta(0)
                    < self.sensitive_expires_at - self.observed_at
                    <= lifetime
                )
            ):
                raise ValueError("Administrator sensitive deadline is invalid.")
        return self

    @model_validator(mode="after")
    def check_capabilities(self) -> Self:
        if (
            "observe" not in self.capabilities
            or tuple(sorted(set(self.capabilities))) != self.capabilities
        ):
            raise ValueError("Administrator access projection is invalid.")
        return self


class AdministrationChallengeReference(AdministrationRecord):
    authorization_attempt_id: UUID = Field(repr=False)
    created_at: datetime
    expires_at: datetime

    @model_validator(mode="after")
    def check_lifetime(self) -> Self:
        require_utc(self.created_at)
        require_utc(self.expires_at)
        if not self.authorization_attempt_id.int or not (
            self.created_at
            < self.expires_at
            <= self.created_at + FRESH_REAUTHENTICATION
        ):
            raise ValueError("Administrator challenge reference is invalid.")
        return self


class AdministrationIdentity(AdministrationRecord):
    user_id: UUID = Field(repr=False)
    external_identity_id: UUID = Field(repr=False)
    issuer_sha256: str = Field(pattern=r"^[0-9a-f]{64}$", repr=False)
    subject_sha256: str = Field(pattern=r"^[0-9a-f]{64}$", repr=False)

    @model_validator(mode="after")
    def check_identity(self) -> Self:
        if not self.user_id.int or not self.external_identity_id.int:
            raise ValueError("Administrator identity is invalid.")
        return self


class AdministrationGrant(AdministrationRecord):
    identity: AdministrationIdentity = Field(repr=False)
    revision: int = Field(ge=1, le=2_147_483_647)
    capabilities: tuple[AdministrationCapability, ...]
    changed_at: datetime

    @model_validator(mode="after")
    def check_grant(self) -> Self:
        require_utc(self.changed_at)
        if (
            len(set(self.capabilities)) != len(self.capabilities)
            or tuple(sorted(self.capabilities)) != self.capabilities
            or (self.capabilities and "observe" not in self.capabilities)
        ):
            raise ValueError("Administrator capabilities are invalid.")
        return self


class AdministrationAssurance(AdministrationRecord):
    """Receipt from a consumed, purpose-bound reauthentication challenge.

    Identity, session and grant revision cannot be carried across a rotation,
    account switch, role change or revoked/regranted capability. An unrelated
    login or a browser-provided authentication label cannot create it.
    """

    identity: AdministrationIdentity = Field(repr=False)
    session_id: UUID = Field(repr=False)
    grant_revision: int = Field(ge=1, le=2_147_483_647)
    authenticated_at: datetime
    verified_at: datetime
    expires_at: datetime

    @model_validator(mode="after")
    def check_assurance(self) -> Self:
        for stamp in (self.authenticated_at, self.verified_at, self.expires_at):
            require_utc(stamp)
        if not self.session_id.int or not (
            self.authenticated_at <= self.verified_at < self.expires_at
        ):
            raise ValueError("Administrator assurance is invalid.")
        return self


def administration_refusal(
    *,
    identity: AdministrationIdentity,
    session_id: UUID,
    user_role: Literal["user", "operator_admin"],
    grant: AdministrationGrant | None,
    assurance: AdministrationAssurance | None,
    capability: AdministrationCapability,
    now: datetime,
) -> AdministrationRefusal | None:
    """Pure decision after fresh server projections; never a session lookup."""
    require_utc(now)
    if (
        type(session_id) is not UUID
        or not session_id.int
        or capability not in CAPABILITIES
    ):
        raise ValueError("Administrator request is invalid.")
    if (
        user_role != "operator_admin"
        or grant is None
        or grant.identity != identity
        or grant.changed_at > now
        or capability not in grant.capabilities
    ):
        return "access_denied"
    if assurance is None:
        return "reauthentication_required"
    if assurance.identity != identity or assurance.session_id != session_id:
        return "session_changed"
    if assurance.grant_revision != grant.revision:
        return "grant_changed"
    if (
        not grant.changed_at <= assurance.verified_at <= now < assurance.expires_at
        or now - assurance.authenticated_at >= ADMINISTRATION_CONFIRMATION_LIFETIME
    ):
        return "reauthentication_required"
    return None
