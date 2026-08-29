"""Provider-neutral AuthDB-1 persistence contracts and bounded projections."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import TracebackType
from typing import Literal, Protocol, Self
from uuid import UUID

type OidcAuthorizationIntent = Literal["sign_in", "sign_up", "operator_step_up"]
type OidcAuthorizationFailureCategory = Literal[
    "callback_rejected",
    "provider_unavailable",
    "provider_rejected",
    "token_validation_failed",
    "sealed_verifier_unavailable",
]
type OidcAuthorizationConsumeOutcome = Literal["consumed", "unavailable"]
type OidcAuthorizationFailureOutcome = Literal["failed", "unavailable"]


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Auth persistence timestamps must be timezone-aware.")
    return value.astimezone(UTC)


def _optional_utc(value: datetime | None) -> datetime | None:
    return None if value is None else _utc(value)


def _copy_bytes(value: bytes) -> bytes:
    return memoryview(value).tobytes()


def _optional_copy_bytes(value: bytes | None) -> bytes | None:
    return None if value is None else _copy_bytes(value)


@dataclass(frozen=True, slots=True)
class OidcAuthorizationAttemptCreateResult:
    """Safe result of creating or exactly replaying one authorization attempt."""

    authorization_attempt_id: UUID
    created_at: datetime
    expires_at: datetime
    replayed: bool

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", _utc(self.created_at))
        object.__setattr__(self, "expires_at", _utc(self.expires_at))


@dataclass(frozen=True, slots=True)
class OidcAuthorizationAttemptConsumeResult:
    """Private consume projection or one generic unavailable result."""

    outcome: OidcAuthorizationConsumeOutcome
    authorization_attempt_id: UUID | None
    provider_issuer: str | None = field(repr=False)
    client_identity: str | None = field(repr=False)
    intent: OidcAuthorizationIntent | None
    nonce_digest: bytes | None = field(repr=False)
    sealed_pkce_verifier: bytes | None = field(repr=False)
    sealing_key_id: str | None = field(repr=False)
    return_destination: str | None
    created_at: datetime | None
    expires_at: datetime | None
    consumed_at: datetime | None

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "nonce_digest", _optional_copy_bytes(self.nonce_digest)
        )
        object.__setattr__(
            self,
            "sealed_pkce_verifier",
            _optional_copy_bytes(self.sealed_pkce_verifier),
        )
        object.__setattr__(self, "created_at", _optional_utc(self.created_at))
        object.__setattr__(self, "expires_at", _optional_utc(self.expires_at))
        object.__setattr__(self, "consumed_at", _optional_utc(self.consumed_at))
        private_values = (
            self.authorization_attempt_id,
            self.provider_issuer,
            self.client_identity,
            self.intent,
            self.nonce_digest,
            self.sealed_pkce_verifier,
            self.sealing_key_id,
            self.return_destination,
            self.created_at,
            self.expires_at,
            self.consumed_at,
        )
        if self.outcome == "consumed":
            if any(value is None for value in private_values):
                raise ValueError("Consumed auth projection must be complete.")
        elif self.outcome == "unavailable":
            if any(value is not None for value in private_values):
                raise ValueError("Unavailable auth projection must be empty.")
        else:
            raise ValueError("Auth consume outcome is invalid.")


@dataclass(frozen=True, slots=True)
class OidcAuthorizationAttemptFailureResult:
    """Safe result of recording or replaying a bounded terminal failure."""

    outcome: OidcAuthorizationFailureOutcome
    failed_at: datetime | None
    replayed: bool

    def __post_init__(self) -> None:
        object.__setattr__(self, "failed_at", _optional_utc(self.failed_at))
        if self.outcome == "failed":
            if self.failed_at is None:
                raise ValueError("Failed auth result requires a timestamp.")
        elif self.outcome == "unavailable":
            if self.failed_at is not None or self.replayed:
                raise ValueError("Unavailable auth failure result must be empty.")
        else:
            raise ValueError("Auth failure outcome is invalid.")


@dataclass(frozen=True, slots=True)
class OidcAuthorizationAttemptCleanupResult:
    """Bounded count returned by AuthDB-1 attempt cleanup."""

    deleted_count: int

    def __post_init__(self) -> None:
        if (
            isinstance(self.deleted_count, bool)
            or not isinstance(self.deleted_count, int)
            or not 0 <= self.deleted_count <= 500
        ):
            raise ValueError("Auth cleanup count is invalid.")


class AuthPersistenceGateway(Protocol):
    def create_oidc_authorization_attempt(
        self,
        *,
        authorization_attempt_id: UUID,
        handle_digest: bytes,
        provider_issuer: str,
        client_identity: str,
        intent: OidcAuthorizationIntent,
        state_digest: bytes,
        nonce_digest: bytes,
        sealed_pkce_verifier: bytes,
        sealing_key_id: str,
        return_destination: str,
        created_at: datetime,
        expires_at: datetime,
        correlation_id: UUID,
        authorization_started_event_id: UUID,
        self_registration_started_event_id: UUID | None,
    ) -> OidcAuthorizationAttemptCreateResult: ...

    def consume_oidc_authorization_attempt(
        self,
        *,
        handle_digest: bytes,
        state_digest: bytes,
        observed_at: datetime,
        audit_event_id: UUID,
        correlation_id: UUID,
    ) -> OidcAuthorizationAttemptConsumeResult: ...

    def record_oidc_authorization_attempt_failure(
        self,
        *,
        authorization_attempt_id: UUID,
        failure_category: OidcAuthorizationFailureCategory,
        observed_at: datetime,
        audit_event_id: UUID,
        correlation_id: UUID,
    ) -> OidcAuthorizationAttemptFailureResult: ...

    def cleanup_oidc_authorization_attempts(
        self,
        *,
        observed_at: datetime,
        max_rows: int,
    ) -> OidcAuthorizationAttemptCleanupResult: ...


class AuthPersistenceUnitOfWork(Protocol):
    @property
    def gateway(self) -> AuthPersistenceGateway: ...

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...
