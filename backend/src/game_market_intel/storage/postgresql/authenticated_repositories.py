"""Owner-bound authenticated facades over the broad PostgreSQL adapters."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from game_market_intel.storage.account_records import (
    ApplicationSessionRecord,
    ExternalIdentityRecord,
    SafeClientMetadata,
    UserRecord,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceNotFoundError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.account_repositories import (
    PostgresqlAccountRepository,
    PostgresqlApplicationSessionRepository,
    PostgresqlExternalIdentityRepository,
)


def _validate_owner(owner_user_id: UUID) -> None:
    if not isinstance(owner_user_id, UUID):
        raise PersistenceValidationError()


@dataclass(frozen=True, slots=True)
class PostgresqlAuthenticatedAccountRepository:
    _owner_user_id: UUID = field(repr=False)
    _repository: PostgresqlAccountRepository = field(repr=False)

    def __post_init__(self) -> None:
        _validate_owner(self._owner_user_id)

    def get(self, user_id: UUID) -> UserRecord | None:
        if user_id != self._owner_user_id:
            return None
        return self._repository.get(user_id)


@dataclass(frozen=True, slots=True)
class PostgresqlAuthenticatedExternalIdentityRepository:
    _owner_user_id: UUID = field(repr=False)
    _repository: PostgresqlExternalIdentityRepository = field(repr=False)

    def __post_init__(self) -> None:
        _validate_owner(self._owner_user_id)

    def list_for_user(
        self,
        user_id: UUID,
        *,
        limit: int,
    ) -> tuple[ExternalIdentityRecord, ...]:
        if user_id != self._owner_user_id:
            return ()
        return self._repository.list_for_user(user_id, limit=limit)

    def update_observation(
        self,
        external_identity_id: UUID,
        *,
        user_id: UUID,
        normalized_email: str | None,
        email_verified: bool,
        last_seen_at: datetime,
    ) -> ExternalIdentityRecord:
        if user_id != self._owner_user_id:
            raise PersistenceNotFoundError()
        return self._repository.update_observation(
            external_identity_id,
            user_id=user_id,
            normalized_email=normalized_email,
            email_verified=email_verified,
            last_seen_at=last_seen_at,
        )


@dataclass(frozen=True, slots=True)
class PostgresqlAuthenticatedApplicationSessionRepository:
    _owner_user_id: UUID = field(repr=False)
    _repository: PostgresqlApplicationSessionRepository = field(repr=False)

    def __post_init__(self) -> None:
        _validate_owner(self._owner_user_id)

    def list_for_user(
        self,
        user_id: UUID,
        *,
        limit: int,
    ) -> tuple[ApplicationSessionRecord, ...]:
        if user_id != self._owner_user_id:
            return ()
        return self._repository.list_for_user(user_id, limit=limit)

    def rotate(
        self,
        session_id: UUID,
        *,
        user_id: UUID,
        expected_rotation_counter: int,
        new_session_token_hash: bytes,
        last_seen_at: datetime,
        idle_expires_at: datetime,
        safe_client_metadata: SafeClientMetadata,
    ) -> ApplicationSessionRecord:
        if user_id != self._owner_user_id:
            raise PersistenceNotFoundError()
        return self._repository.rotate(
            session_id,
            user_id=user_id,
            expected_rotation_counter=expected_rotation_counter,
            new_session_token_hash=new_session_token_hash,
            last_seen_at=last_seen_at,
            idle_expires_at=idle_expires_at,
            safe_client_metadata=safe_client_metadata,
        )

    def revoke(
        self,
        session_id: UUID,
        *,
        user_id: UUID,
        revoked_at: datetime,
        revocation_reason: str | None,
    ) -> ApplicationSessionRecord:
        if user_id != self._owner_user_id:
            raise PersistenceNotFoundError()
        return self._repository.revoke(
            session_id,
            user_id=user_id,
            revoked_at=revoked_at,
            revocation_reason=revocation_reason,
        )
