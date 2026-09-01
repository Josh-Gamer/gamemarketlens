"""Immutable internal persistence records for the account foundation."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from math import isfinite
from types import MappingProxyType
from typing import Literal
from uuid import UUID

type UserRole = Literal["user", "operator_admin"]
type UserStatus = Literal["active", "disabled", "deletion_pending", "deleted"]
type ApplicationSessionBrowserFamily = Literal[
    "chrome",
    "edge",
    "firefox",
    "safari",
    "other",
]
type ApplicationSessionOperatingSystemFamily = Literal[
    "windows",
    "macos",
    "linux",
    "ios",
    "android",
    "other",
]
type JsonScalar = str | int | float | bool | None
type JsonValue = (
    JsonScalar | list[JsonValue] | tuple[JsonValue, ...] | Mapping[str, JsonValue]
)
type SafeClientMetadata = Mapping[str, JsonValue]

_APPLICATION_SESSION_BROWSER_FAMILIES = frozenset(
    {"chrome", "edge", "firefox", "safari", "other"}
)
_APPLICATION_SESSION_OPERATING_SYSTEM_FAMILIES = frozenset(
    {"windows", "macos", "linux", "ios", "android", "other"}
)


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Persistence record timestamps must be timezone-aware.")
    return value.astimezone(UTC)


def _optional_utc(value: datetime | None) -> datetime | None:
    return None if value is None else _utc(value)


def _copy_bytes(value: bytes) -> bytes:
    return memoryview(value).tobytes()


def _freeze_json_value(value: object) -> JsonValue:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not isfinite(value):
            raise ValueError("Client metadata must contain JSON-safe values.")
        return value
    if isinstance(value, Mapping):
        copied: dict[str, JsonValue] = {}
        for key, nested in value.items():
            if not isinstance(key, str):
                raise ValueError("Client metadata keys must be strings.")
            copied[key] = _freeze_json_value(nested)
        return MappingProxyType(copied)
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_json_value(nested) for nested in value)
    raise ValueError("Client metadata must contain JSON-safe values.")


def _freeze_metadata(value: SafeClientMetadata) -> SafeClientMetadata:
    frozen = _freeze_json_value(value)
    if not isinstance(frozen, Mapping):
        raise ValueError("Client metadata must be a JSON object.")
    return frozen


def _mutable_json_value(value: JsonValue) -> object:
    if isinstance(value, Mapping):
        return {key: _mutable_json_value(nested) for key, nested in value.items()}
    if isinstance(value, (list, tuple)):
        return [_mutable_json_value(nested) for nested in value]
    return value


def _mutable_metadata(value: SafeClientMetadata) -> dict[str, object]:
    return {key: _mutable_json_value(nested) for key, nested in value.items()}


@dataclass(frozen=True, slots=True)
class UserRecord:
    """Internal durable user lifecycle state."""

    user_id: UUID
    role: UserRole
    status: UserStatus
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", _utc(self.created_at))
        object.__setattr__(self, "updated_at", _utc(self.updated_at))
        object.__setattr__(self, "deleted_at", _optional_utc(self.deleted_at))


@dataclass(frozen=True, slots=True)
class ExternalIdentityRecord:
    """Internal issuer-and-subject identity binding."""

    external_identity_id: UUID
    user_id: UUID
    issuer: str = field(repr=False)
    subject: str = field(repr=False)
    normalized_email: str | None = field(repr=False)
    email_verified: bool
    created_at: datetime
    last_seen_at: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", _utc(self.created_at))
        object.__setattr__(self, "last_seen_at", _utc(self.last_seen_at))


@dataclass(frozen=True, slots=True)
class ApplicationSessionRecord:
    """Internal server-side session state with hash-only token storage."""

    session_id: UUID
    user_id: UUID
    session_token_hash: bytes = field(repr=False)
    created_at: datetime
    last_seen_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    revoked_at: datetime | None
    revocation_reason: str | None
    rotation_counter: int
    safe_client_metadata: SafeClientMetadata = field(repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "session_token_hash",
            _copy_bytes(self.session_token_hash),
        )
        object.__setattr__(self, "created_at", _utc(self.created_at))
        object.__setattr__(self, "last_seen_at", _utc(self.last_seen_at))
        object.__setattr__(self, "idle_expires_at", _utc(self.idle_expires_at))
        object.__setattr__(
            self,
            "absolute_expires_at",
            _utc(self.absolute_expires_at),
        )
        object.__setattr__(self, "revoked_at", _optional_utc(self.revoked_at))
        object.__setattr__(
            self,
            "safe_client_metadata",
            _freeze_metadata(self.safe_client_metadata),
        )


@dataclass(frozen=True, slots=True)
class AuthenticatedApplicationSessionSummary:
    """Owner-safe active-session metadata without token or lifecycle internals."""

    session_id: UUID = field(repr=False)
    created_at: datetime
    last_seen_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    browser_family: ApplicationSessionBrowserFamily | None
    operating_system_family: ApplicationSessionOperatingSystemFamily | None

    def __post_init__(self) -> None:
        if not isinstance(self.session_id, UUID):
            raise ValueError("Application session summary identifier is invalid.")
        for name in (
            "created_at",
            "last_seen_at",
            "idle_expires_at",
            "absolute_expires_at",
        ):
            object.__setattr__(self, name, _utc(getattr(self, name)))
        if (
            self.created_at > self.last_seen_at
            or self.last_seen_at > self.absolute_expires_at
            or self.idle_expires_at <= self.created_at
            or self.idle_expires_at > self.absolute_expires_at
            or self.absolute_expires_at <= self.created_at
        ):
            raise ValueError("Application session summary timestamps are invalid.")
        if self.browser_family is not None and (
            type(self.browser_family) is not str
            or self.browser_family not in _APPLICATION_SESSION_BROWSER_FAMILIES
        ):
            raise ValueError("Application session browser family is invalid.")
        if self.operating_system_family is not None and (
            type(self.operating_system_family) is not str
            or self.operating_system_family
            not in _APPLICATION_SESSION_OPERATING_SYSTEM_FAMILIES
        ):
            raise ValueError("Application session operating system family is invalid.")
