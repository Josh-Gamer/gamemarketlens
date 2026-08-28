"""Synchronous PostgreSQL adapters for the four account repositories."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import TypeVar, cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from game_market_intel.storage.account_records import (
    ApplicationSessionRecord,
    ExternalIdentityRecord,
    InvitationRecord,
    SafeClientMetadata,
    UserRecord,
    UserRole,
    UserStatus,
    _freeze_metadata,
    _mutable_metadata,
    _optional_utc,
    _utc,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceNotFoundError,
    PersistenceValidationError,
)
from game_market_intel.storage.ports import (
    MAX_APPLICATION_SESSIONS_PER_READ,
    MAX_EXTERNAL_IDENTITIES_PER_READ,
)
from game_market_intel.storage.postgresql.account_models import (
    ApplicationSessionRow,
    ExternalIdentityRow,
    InvitationRow,
    UserRow,
)
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)

_T = TypeVar("_T")


def _user_record(row: UserRow) -> UserRecord:
    return UserRecord(
        user_id=row.user_id,
        role=cast(UserRole, row.role),
        status=cast(UserStatus, row.status),
        created_at=row.created_at,
        updated_at=row.updated_at,
        deleted_at=row.deleted_at,
    )


def _identity_record(row: ExternalIdentityRow) -> ExternalIdentityRecord:
    return ExternalIdentityRecord(
        external_identity_id=row.external_identity_id,
        user_id=row.user_id,
        issuer=row.issuer,
        subject=row.subject,
        normalized_email=row.normalized_email,
        email_verified=row.email_verified,
        created_at=row.created_at,
        last_seen_at=row.last_seen_at,
    )


def _invitation_record(row: InvitationRow) -> InvitationRecord:
    return InvitationRecord(
        invitation_id=row.invitation_id,
        invited_email=row.invited_email,
        token_hash=memoryview(row.token_hash).tobytes(),
        created_at=row.created_at,
        expires_at=row.expires_at,
        consumed_at=row.consumed_at,
        consumed_by_user_id=row.consumed_by_user_id,
        revoked_at=row.revoked_at,
    )


def _session_record(row: ApplicationSessionRow) -> ApplicationSessionRecord:
    return ApplicationSessionRecord(
        session_id=row.session_id,
        user_id=row.user_id,
        session_token_hash=memoryview(row.session_token_hash).tobytes(),
        created_at=row.created_at,
        last_seen_at=row.last_seen_at,
        idle_expires_at=row.idle_expires_at,
        absolute_expires_at=row.absolute_expires_at,
        revoked_at=row.revoked_at,
        revocation_reason=row.revocation_reason,
        rotation_counter=row.rotation_counter,
        safe_client_metadata=cast(SafeClientMetadata, row.safe_client_metadata),
    )


def _validated_utc(value: datetime) -> datetime:
    try:
        return _utc(value)
    except ValueError:
        raise PersistenceValidationError() from None


def _validated_optional_utc(value: datetime | None) -> datetime | None:
    try:
        return _optional_utc(value)
    except ValueError:
        raise PersistenceValidationError() from None


def _validated_metadata(value: SafeClientMetadata) -> SafeClientMetadata:
    try:
        return _freeze_metadata(value)
    except ValueError:
        raise PersistenceValidationError() from None


def _validate_limit(limit: int, maximum: int) -> None:
    if (
        isinstance(limit, bool)
        or not isinstance(limit, int)
        or not 1 <= limit <= maximum
    ):
        raise PersistenceValidationError()


class _PostgresqlRepository:
    def __init__(self, session: Session, active_guard: Callable[[], None]) -> None:
        self._session = session
        self._active_guard = active_guard

    def _run(self, operation: Callable[[], _T]) -> _T:
        try:
            return operation()
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def _add_and_flush(self, row: object) -> None:
        def add_and_flush() -> None:
            self._session.add(row)
            self._session.flush()

        self._run(add_and_flush)


class PostgresqlAccountRepository(_PostgresqlRepository):
    """Persist user lifecycle state through one caller-owned Session."""

    def add(self, record: UserRecord) -> None:
        self._active_guard()
        self._add_and_flush(
            UserRow(
                user_id=record.user_id,
                role=record.role,
                status=record.status,
                created_at=record.created_at,
                updated_at=record.updated_at,
                deleted_at=record.deleted_at,
            )
        )

    def get(self, user_id: UUID) -> UserRecord | None:
        self._active_guard()
        row = self._run(
            lambda: self._session.scalar(
                select(UserRow).where(UserRow.user_id == user_id)
            )
        )
        return None if row is None else _user_record(row)

    def update_lifecycle(
        self,
        user_id: UUID,
        *,
        role: UserRole,
        status: UserStatus,
        updated_at: datetime,
        deleted_at: datetime | None,
    ) -> UserRecord:
        self._active_guard()
        normalized_updated_at = _validated_utc(updated_at)
        normalized_deleted_at = _validated_optional_utc(deleted_at)

        def update() -> UserRecord:
            row = self._session.scalar(
                select(UserRow).where(UserRow.user_id == user_id).with_for_update()
            )
            if row is None:
                raise PersistenceNotFoundError()
            row.role = role
            row.status = status
            row.updated_at = normalized_updated_at
            row.deleted_at = normalized_deleted_at
            self._session.flush()
            return _user_record(row)

        return self._run(update)


class PostgresqlExternalIdentityRepository(_PostgresqlRepository):
    """Persist external identity bindings without authenticating a request."""

    def add(self, record: ExternalIdentityRecord) -> None:
        self._active_guard()
        self._add_and_flush(
            ExternalIdentityRow(
                external_identity_id=record.external_identity_id,
                user_id=record.user_id,
                issuer=record.issuer,
                subject=record.subject,
                normalized_email=record.normalized_email,
                email_verified=record.email_verified,
                created_at=record.created_at,
                last_seen_at=record.last_seen_at,
            )
        )

    def get_by_issuer_subject(
        self,
        issuer: str,
        subject: str,
    ) -> ExternalIdentityRecord | None:
        self._active_guard()
        row = self._run(
            lambda: self._session.scalar(
                select(ExternalIdentityRow).where(
                    ExternalIdentityRow.issuer == issuer,
                    ExternalIdentityRow.subject == subject,
                )
            )
        )
        return None if row is None else _identity_record(row)

    def list_for_user(
        self,
        user_id: UUID,
        *,
        limit: int,
    ) -> tuple[ExternalIdentityRecord, ...]:
        self._active_guard()
        _validate_limit(limit, MAX_EXTERNAL_IDENTITIES_PER_READ)

        def read() -> tuple[ExternalIdentityRecord, ...]:
            rows = self._session.scalars(
                select(ExternalIdentityRow)
                .where(ExternalIdentityRow.user_id == user_id)
                .order_by(
                    ExternalIdentityRow.created_at.asc(),
                    ExternalIdentityRow.external_identity_id.asc(),
                )
                .limit(limit)
            ).all()
            return tuple(_identity_record(row) for row in rows)

        return self._run(read)

    def update_observation(
        self,
        external_identity_id: UUID,
        *,
        user_id: UUID,
        normalized_email: str | None,
        email_verified: bool,
        last_seen_at: datetime,
    ) -> ExternalIdentityRecord:
        self._active_guard()
        normalized_last_seen_at = _validated_utc(last_seen_at)

        def update() -> ExternalIdentityRecord:
            row = self._session.scalar(
                select(ExternalIdentityRow)
                .where(
                    ExternalIdentityRow.external_identity_id == external_identity_id,
                    ExternalIdentityRow.user_id == user_id,
                )
                .with_for_update()
            )
            if row is None:
                raise PersistenceNotFoundError()
            if normalized_last_seen_at < row.last_seen_at:
                raise PersistenceConflictError()
            row.normalized_email = normalized_email
            row.email_verified = email_verified
            row.last_seen_at = normalized_last_seen_at
            self._session.flush()
            return _identity_record(row)

        return self._run(update)


class PostgresqlInvitationRepository(_PostgresqlRepository):
    """Persist invitation resolution and terminal lifecycle state."""

    def add(self, record: InvitationRecord) -> None:
        self._active_guard()
        self._add_and_flush(
            InvitationRow(
                invitation_id=record.invitation_id,
                invited_email=record.invited_email,
                token_hash=memoryview(record.token_hash).tobytes(),
                created_at=record.created_at,
                expires_at=record.expires_at,
                consumed_at=record.consumed_at,
                consumed_by_user_id=record.consumed_by_user_id,
                revoked_at=record.revoked_at,
            )
        )

    def get_by_token_hash(self, token_hash: bytes) -> InvitationRecord | None:
        self._active_guard()
        copied_hash = memoryview(token_hash).tobytes()
        row = self._run(
            lambda: self._session.scalar(
                select(InvitationRow).where(InvitationRow.token_hash == copied_hash)
            )
        )
        return None if row is None else _invitation_record(row)

    def consume(
        self,
        invitation_id: UUID,
        *,
        consumed_by_user_id: UUID,
        consumed_at: datetime,
    ) -> InvitationRecord:
        self._active_guard()
        normalized_consumed_at = _validated_utc(consumed_at)

        def consume() -> InvitationRecord:
            row = self._session.scalar(
                select(InvitationRow)
                .where(InvitationRow.invitation_id == invitation_id)
                .with_for_update()
            )
            if row is None:
                raise PersistenceNotFoundError()
            if row.revoked_at is not None:
                raise PersistenceConflictError()
            if row.consumed_at is not None:
                if (
                    row.consumed_by_user_id == consumed_by_user_id
                    and row.consumed_at == normalized_consumed_at
                ):
                    return _invitation_record(row)
                raise PersistenceConflictError()
            row.consumed_by_user_id = consumed_by_user_id
            row.consumed_at = normalized_consumed_at
            self._session.flush()
            return _invitation_record(row)

        return self._run(consume)

    def revoke(
        self,
        invitation_id: UUID,
        *,
        revoked_at: datetime,
    ) -> InvitationRecord:
        self._active_guard()
        normalized_revoked_at = _validated_utc(revoked_at)

        def revoke() -> InvitationRecord:
            row = self._session.scalar(
                select(InvitationRow)
                .where(InvitationRow.invitation_id == invitation_id)
                .with_for_update()
            )
            if row is None:
                raise PersistenceNotFoundError()
            if row.consumed_at is not None:
                raise PersistenceConflictError()
            if row.revoked_at is not None:
                if row.revoked_at == normalized_revoked_at:
                    return _invitation_record(row)
                raise PersistenceConflictError()
            row.revoked_at = normalized_revoked_at
            self._session.flush()
            return _invitation_record(row)

        return self._run(revoke)


class PostgresqlApplicationSessionRepository(_PostgresqlRepository):
    """Persist server-side session resolution and owner-scoped mutations."""

    def add(self, record: ApplicationSessionRecord) -> None:
        self._active_guard()
        self._add_and_flush(
            ApplicationSessionRow(
                session_id=record.session_id,
                user_id=record.user_id,
                session_token_hash=memoryview(record.session_token_hash).tobytes(),
                created_at=record.created_at,
                last_seen_at=record.last_seen_at,
                idle_expires_at=record.idle_expires_at,
                absolute_expires_at=record.absolute_expires_at,
                revoked_at=record.revoked_at,
                revocation_reason=record.revocation_reason,
                rotation_counter=record.rotation_counter,
                safe_client_metadata=_mutable_metadata(record.safe_client_metadata),
            )
        )

    def get_by_token_hash(
        self,
        session_token_hash: bytes,
    ) -> ApplicationSessionRecord | None:
        self._active_guard()
        copied_hash = memoryview(session_token_hash).tobytes()
        row = self._run(
            lambda: self._session.scalar(
                select(ApplicationSessionRow).where(
                    ApplicationSessionRow.session_token_hash == copied_hash
                )
            )
        )
        return None if row is None else _session_record(row)

    def list_for_user(
        self,
        user_id: UUID,
        *,
        limit: int,
    ) -> tuple[ApplicationSessionRecord, ...]:
        self._active_guard()
        _validate_limit(limit, MAX_APPLICATION_SESSIONS_PER_READ)

        def read() -> tuple[ApplicationSessionRecord, ...]:
            rows = self._session.scalars(
                select(ApplicationSessionRow)
                .where(ApplicationSessionRow.user_id == user_id)
                .order_by(
                    ApplicationSessionRow.created_at.desc(),
                    ApplicationSessionRow.session_id.asc(),
                )
                .limit(limit)
            ).all()
            return tuple(_session_record(row) for row in rows)

        return self._run(read)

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
        self._active_guard()
        if (
            isinstance(expected_rotation_counter, bool)
            or not isinstance(expected_rotation_counter, int)
            or expected_rotation_counter < 0
        ):
            raise PersistenceValidationError()
        normalized_last_seen_at = _validated_utc(last_seen_at)
        normalized_idle_expires_at = _validated_utc(idle_expires_at)
        copied_hash = memoryview(new_session_token_hash).tobytes()
        frozen_metadata = _validated_metadata(safe_client_metadata)
        mutable_metadata = _mutable_metadata(frozen_metadata)

        def rotate() -> ApplicationSessionRecord:
            row = self._session.scalar(
                select(ApplicationSessionRow)
                .where(
                    ApplicationSessionRow.session_id == session_id,
                    ApplicationSessionRow.user_id == user_id,
                )
                .with_for_update()
            )
            if row is None:
                raise PersistenceNotFoundError()
            if row.revoked_at is not None:
                raise PersistenceConflictError()
            if row.rotation_counter == expected_rotation_counter + 1:
                if (
                    bytes(row.session_token_hash) == copied_hash
                    and row.last_seen_at == normalized_last_seen_at
                    and row.idle_expires_at == normalized_idle_expires_at
                    and row.safe_client_metadata == mutable_metadata
                ):
                    return _session_record(row)
                raise PersistenceConflictError()
            if row.rotation_counter != expected_rotation_counter:
                raise PersistenceConflictError()
            row.session_token_hash = copied_hash
            row.last_seen_at = normalized_last_seen_at
            row.idle_expires_at = normalized_idle_expires_at
            row.safe_client_metadata = mutable_metadata
            row.rotation_counter = expected_rotation_counter + 1
            self._session.flush()
            return _session_record(row)

        return self._run(rotate)

    def revoke(
        self,
        session_id: UUID,
        *,
        user_id: UUID,
        revoked_at: datetime,
        revocation_reason: str | None,
    ) -> ApplicationSessionRecord:
        self._active_guard()
        normalized_revoked_at = _validated_utc(revoked_at)

        def revoke() -> ApplicationSessionRecord:
            row = self._session.scalar(
                select(ApplicationSessionRow)
                .where(
                    ApplicationSessionRow.session_id == session_id,
                    ApplicationSessionRow.user_id == user_id,
                )
                .with_for_update()
            )
            if row is None:
                raise PersistenceNotFoundError()
            if row.revoked_at is not None:
                if (
                    row.revoked_at == normalized_revoked_at
                    and row.revocation_reason == revocation_reason
                ):
                    return _session_record(row)
                raise PersistenceConflictError()
            row.revoked_at = normalized_revoked_at
            row.revocation_reason = revocation_reason
            self._session.flush()
            return _session_record(row)

        return self._run(revoke)
