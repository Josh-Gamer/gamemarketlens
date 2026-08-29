"""Bounded pre-auth projections and a function-only persistence boundary."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import TracebackType
from typing import Literal, Protocol, Self
from uuid import UUID

from game_market_intel.storage.account_records import UserRole, UserStatus


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Pre-auth projection timestamps must be timezone-aware.")
    return value.astimezone(UTC)


def _optional_utc(value: datetime | None) -> datetime | None:
    return None if value is None else _utc(value)


@dataclass(frozen=True, slots=True)
class PreAuthExternalIdentityProjection:
    external_identity_id: UUID
    user_id: UUID
    user_role: UserRole
    user_status: UserStatus
    user_updated_at: datetime
    user_deleted_at: datetime | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "user_updated_at", _utc(self.user_updated_at))
        object.__setattr__(
            self,
            "user_deleted_at",
            _optional_utc(self.user_deleted_at),
        )


@dataclass(frozen=True, slots=True)
class PreAuthInvitationProjection:
    invitation_id: UUID
    invited_email: str = field(repr=False)
    created_at: datetime
    expires_at: datetime
    consumed_at: datetime | None
    consumed_by_user_id: UUID | None
    revoked_at: datetime | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", _utc(self.created_at))
        object.__setattr__(self, "expires_at", _utc(self.expires_at))
        object.__setattr__(self, "consumed_at", _optional_utc(self.consumed_at))
        object.__setattr__(self, "revoked_at", _optional_utc(self.revoked_at))


@dataclass(frozen=True, slots=True)
class PreAuthApplicationSessionProjection:
    session_id: UUID
    user_id: UUID
    created_at: datetime
    last_seen_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    revoked_at: datetime | None
    user_role: UserRole
    user_status: UserStatus
    user_updated_at: datetime
    user_deleted_at: datetime | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", _utc(self.created_at))
        object.__setattr__(self, "last_seen_at", _utc(self.last_seen_at))
        object.__setattr__(self, "idle_expires_at", _utc(self.idle_expires_at))
        object.__setattr__(
            self,
            "absolute_expires_at",
            _utc(self.absolute_expires_at),
        )
        object.__setattr__(self, "revoked_at", _optional_utc(self.revoked_at))
        object.__setattr__(self, "user_updated_at", _utc(self.user_updated_at))
        object.__setattr__(
            self,
            "user_deleted_at",
            _optional_utc(self.user_deleted_at),
        )


class PreAuthResolver(Protocol):
    def resolve_external_identity(
        self,
        issuer: str,
        subject: str,
    ) -> PreAuthExternalIdentityProjection | None: ...

    def resolve_invitation(
        self,
        token_hash: bytes,
    ) -> PreAuthInvitationProjection | None: ...

    def resolve_application_session(
        self,
        session_token_hash: bytes,
    ) -> PreAuthApplicationSessionProjection | None: ...


class PreAuthPersistenceUnitOfWork(Protocol):
    @property
    def resolver(self) -> PreAuthResolver: ...

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]: ...
