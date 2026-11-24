"""Closed, credential-free public projections for the session HTTP component."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.session_inventory import (
    OwnApplicationSessionSummary,
)


class _ClosedModel(BaseModel):
    model_config = ConfigDict(
        strict=True, frozen=True, extra="forbid", hide_input_in_errors=True
    )


class BffSessionSummary(_ClosedModel):
    session_id: UUID
    created_at: datetime
    last_seen_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime

    @model_validator(mode="after")
    def validate_chronology(self) -> Self:
        dates = (
            self.created_at,
            self.last_seen_at,
            self.idle_expires_at,
            self.absolute_expires_at,
        )
        if any(d.tzinfo is None or d.utcoffset() is None for d in dates) or not (
            dates[0] <= dates[1] < dates[2] <= dates[3]
        ):
            raise ValueError("Session summary is invalid.")
        return self


class BffInventorySummary(BffSessionSummary):
    browser_family: Literal["chrome", "edge", "firefox", "safari", "other"] | None
    operating_system_family: (
        Literal["windows", "macos", "linux", "ios", "android", "other"] | None
    )
    is_current: bool


type CsrfToken = Annotated[
    str, Field(pattern=r"^c1\.[A-Za-z0-9_-]{1,16}\.[A-Za-z0-9_-]{43}$")
]


class BffAnonymousData(_ClosedModel):
    authenticated: Literal[False] = False
    session: None = None
    csrf_token: None = None


type SessionPolicy = Literal[
    "r5-fresh-auth-300-v1",
    "r5-research-idle1800-absolute14400-v2",
    "r5-research-idle3600-absolute14400-v3",
    "r5-device-absolute604800-v4",
]


class BffAuthenticatedData(_ClosedModel):
    authenticated: Literal[True] = True
    session: BffSessionSummary
    csrf_token: CsrfToken = Field(repr=False)
    session_policy: SessionPolicy = "r5-fresh-auth-300-v1"
    revocation_intents_enabled: bool = False
    account_email: Annotated[str, Field(min_length=3, max_length=254)] | None = Field(
        default=None, repr=False
    )


class BffInventoryData(_ClosedModel):
    sessions: Annotated[
        tuple[BffInventorySummary, ...], Field(min_length=1, max_length=10)
    ]

    @model_validator(mode="after")
    def validate_inventory(self) -> Self:
        if sum(s.is_current for s in self.sessions) != 1 or len(
            {s.session_id for s in self.sessions}
        ) != len(self.sessions):
            raise ValueError("Session inventory is invalid.")
        ordered = tuple(
            sorted(
                self.sessions,
                key=lambda s: (
                    -s.last_seen_at.timestamp(),
                    -s.created_at.timestamp(),
                    s.session_id.int,
                ),
            )
        )
        if self.sessions != ordered:
            raise ValueError("Session inventory is invalid.")
        return self


class BffCompletedData(_ClosedModel):
    outcome: Literal["completed"] = "completed"
    operation: Literal["logout", "revoke_other", "revoke_all"]


type BffErrorCode = Literal[
    "invalid_request",
    "forbidden",
    "authentication_required",
    "reauthentication_required",
    "service_unavailable",
    "not_found",
    "method_not_allowed",
]


class BffError(_ClosedModel):
    code: BffErrorCode


class BffPendingRevocationIntent(_ClosedModel):
    intent_id: UUID
    purpose: Literal["revoke_other", "revoke_all"]
    target_session_id: UUID | None
    expires_at: datetime
    recent_authentication: bool


class BffRevocationIntentData(_ClosedModel):
    outcome: Literal["pending", "empty", "cancelled"]
    intent: BffPendingRevocationIntent | None


type BffSessionData = (
    BffAnonymousData
    | BffAuthenticatedData
    | BffInventoryData
    | BffCompletedData
    | BffRevocationIntentData
)


class BffSessionEnvelope(_ClosedModel):
    data: BffSessionData | None
    warnings: tuple[()] = ()
    errors: tuple[BffError, ...] = ()

    @model_validator(mode="before")
    @classmethod
    def validate_closed_data(cls, value: object) -> object:
        if isinstance(value, dict):
            data = value.get("data")
            if data is not None and type(data) not in (
                BffAnonymousData,
                BffAuthenticatedData,
                BffInventoryData,
                BffCompletedData,
                BffRevocationIntentData,
            ):
                raise ValueError("Session response data is invalid.")
        return value

    @model_validator(mode="after")
    def validate_envelope(self) -> Self:
        if (self.data is None and len(self.errors) != 1) or (
            self.data is not None and self.errors
        ):
            raise ValueError("Session response is invalid.")
        return self


def session_summary(context: SafeAuthenticatedSessionContext) -> BffSessionSummary:
    return BffSessionSummary(
        session_id=context.session_id,
        created_at=context.created_at,
        last_seen_at=context.last_seen_at,
        idle_expires_at=context.idle_expires_at,
        absolute_expires_at=context.absolute_expires_at,
    )


def inventory_summary(item: OwnApplicationSessionSummary) -> BffInventorySummary:
    return BffInventorySummary(
        session_id=item.session_id,
        created_at=item.created_at,
        last_seen_at=item.last_seen_at,
        idle_expires_at=item.idle_expires_at,
        absolute_expires_at=item.absolute_expires_at,
        browser_family=item.browser_family,
        operating_system_family=item.operating_system_family,
        is_current=item.is_current,
    )
