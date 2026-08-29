"""Lookup-only PostgreSQL pre-auth projections through exact database functions."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import TypeVar, cast
from uuid import UUID

from sqlalchemy import DateTime, LargeBinary, Text, bindparam, text
from sqlalchemy.dialects.postgresql import UUID as POSTGRESQL_UUID
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.sql.selectable import TextualSelect

from game_market_intel.storage.account_records import UserRole, UserStatus
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)
from game_market_intel.storage.pre_auth import (
    PreAuthApplicationSessionProjection,
    PreAuthExternalIdentityProjection,
    PreAuthInvitationProjection,
)

_USER_ROLES = frozenset(("user", "operator_admin"))
_USER_STATUSES = frozenset(("active", "disabled", "deletion_pending", "deleted"))

_EXTERNAL_IDENTITY_KEYS = (
    "external_identity_id",
    "user_id",
    "user_role",
    "user_status",
    "user_updated_at",
    "user_deleted_at",
)
_INVITATION_KEYS = (
    "invitation_id",
    "invited_email",
    "created_at",
    "expires_at",
    "consumed_at",
    "consumed_by_user_id",
    "revoked_at",
)
_APPLICATION_SESSION_KEYS = (
    "session_id",
    "user_id",
    "created_at",
    "last_seen_at",
    "idle_expires_at",
    "absolute_expires_at",
    "revoked_at",
    "user_role",
    "user_status",
    "user_updated_at",
    "user_deleted_at",
)

_EXTERNAL_IDENTITY_STATEMENT = (
    text(
        """
SELECT
    external_identity_id,
    user_id,
    user_role,
    user_status,
    user_updated_at,
    user_deleted_at
FROM gmi.preauth_resolve_external_identity(:p_issuer, :p_subject)
"""
    )
    .bindparams(
        bindparam("p_issuer", type_=Text()),
        bindparam("p_subject", type_=Text()),
    )
    .columns(
        external_identity_id=POSTGRESQL_UUID(as_uuid=True),
        user_id=POSTGRESQL_UUID(as_uuid=True),
        user_role=Text(),
        user_status=Text(),
        user_updated_at=DateTime(timezone=True),
        user_deleted_at=DateTime(timezone=True),
    )
)

_INVITATION_STATEMENT = (
    text(
        """
SELECT
    invitation_id,
    invited_email,
    created_at,
    expires_at,
    consumed_at,
    consumed_by_user_id,
    revoked_at
FROM gmi.preauth_resolve_invitation(:p_token_hash)
"""
    )
    .bindparams(bindparam("p_token_hash", type_=LargeBinary(32)))
    .columns(
        invitation_id=POSTGRESQL_UUID(as_uuid=True),
        invited_email=Text(),
        created_at=DateTime(timezone=True),
        expires_at=DateTime(timezone=True),
        consumed_at=DateTime(timezone=True),
        consumed_by_user_id=POSTGRESQL_UUID(as_uuid=True),
        revoked_at=DateTime(timezone=True),
    )
)

_APPLICATION_SESSION_STATEMENT = (
    text(
        """
SELECT
    session_id,
    user_id,
    created_at,
    last_seen_at,
    idle_expires_at,
    absolute_expires_at,
    revoked_at,
    user_role,
    user_status,
    user_updated_at,
    user_deleted_at
FROM gmi.preauth_resolve_application_session(:p_session_token_hash)
"""
    )
    .bindparams(bindparam("p_session_token_hash", type_=LargeBinary(32)))
    .columns(
        session_id=POSTGRESQL_UUID(as_uuid=True),
        user_id=POSTGRESQL_UUID(as_uuid=True),
        created_at=DateTime(timezone=True),
        last_seen_at=DateTime(timezone=True),
        idle_expires_at=DateTime(timezone=True),
        absolute_expires_at=DateTime(timezone=True),
        revoked_at=DateTime(timezone=True),
        user_role=Text(),
        user_status=Text(),
        user_updated_at=DateTime(timezone=True),
        user_deleted_at=DateTime(timezone=True),
    )
)

_Projection = TypeVar(
    "_Projection",
    PreAuthExternalIdentityProjection,
    PreAuthInvitationProjection,
    PreAuthApplicationSessionProjection,
)


def _validate_issuer(value: object) -> str:
    if (
        type(value) is not str
        or value != value.strip()
        or not 1 <= len(value) <= 2048
        or "\x00" in value
    ):
        raise PersistenceValidationError()
    return value


def _validate_subject(value: object) -> str:
    if type(value) is not str or not 1 <= len(value) <= 512 or "\x00" in value:
        raise PersistenceValidationError()
    return value


def _validate_digest(value: object) -> bytes:
    if type(value) is not bytes or len(value) != 32:
        raise PersistenceValidationError()
    return memoryview(value).tobytes()


def _required_uuid(value: object) -> UUID:
    if not isinstance(value, UUID):
        raise PersistenceValidationError()
    return value


def _optional_uuid(value: object) -> UUID | None:
    if value is not None and not isinstance(value, UUID):
        raise PersistenceValidationError()
    return value


def _required_datetime(value: object) -> datetime:
    if not isinstance(value, datetime):
        raise PersistenceValidationError()
    return value


def _optional_datetime(value: object) -> datetime | None:
    if value is not None and not isinstance(value, datetime):
        raise PersistenceValidationError()
    return value


def _user_role(value: object) -> UserRole:
    if type(value) is not str or value not in _USER_ROLES:
        raise PersistenceValidationError()
    return cast(UserRole, value)


def _user_status(value: object) -> UserStatus:
    if type(value) is not str or value not in _USER_STATUSES:
        raise PersistenceValidationError()
    return cast(UserStatus, value)


def _external_identity_projection(
    row: RowMapping,
) -> PreAuthExternalIdentityProjection:
    return PreAuthExternalIdentityProjection(
        external_identity_id=_required_uuid(row["external_identity_id"]),
        user_id=_required_uuid(row["user_id"]),
        user_role=_user_role(row["user_role"]),
        user_status=_user_status(row["user_status"]),
        user_updated_at=_required_datetime(row["user_updated_at"]),
        user_deleted_at=_optional_datetime(row["user_deleted_at"]),
    )


def _invitation_projection(row: RowMapping) -> PreAuthInvitationProjection:
    invited_email = row["invited_email"]
    if type(invited_email) is not str:
        raise PersistenceValidationError()
    return PreAuthInvitationProjection(
        invitation_id=_required_uuid(row["invitation_id"]),
        invited_email=invited_email,
        created_at=_required_datetime(row["created_at"]),
        expires_at=_required_datetime(row["expires_at"]),
        consumed_at=_optional_datetime(row["consumed_at"]),
        consumed_by_user_id=_optional_uuid(row["consumed_by_user_id"]),
        revoked_at=_optional_datetime(row["revoked_at"]),
    )


def _application_session_projection(
    row: RowMapping,
) -> PreAuthApplicationSessionProjection:
    return PreAuthApplicationSessionProjection(
        session_id=_required_uuid(row["session_id"]),
        user_id=_required_uuid(row["user_id"]),
        created_at=_required_datetime(row["created_at"]),
        last_seen_at=_required_datetime(row["last_seen_at"]),
        idle_expires_at=_required_datetime(row["idle_expires_at"]),
        absolute_expires_at=_required_datetime(row["absolute_expires_at"]),
        revoked_at=_optional_datetime(row["revoked_at"]),
        user_role=_user_role(row["user_role"]),
        user_status=_user_status(row["user_status"]),
        user_updated_at=_required_datetime(row["user_updated_at"]),
        user_deleted_at=_optional_datetime(row["user_deleted_at"]),
    )


class PostgresqlPreAuthResolver:
    """Resolve bounded lookup data without making an authentication decision."""

    __slots__ = ("_active_guard", "_session")

    def __init__(self, session: Session, active_guard: Callable[[], None]) -> None:
        self._session = session
        self._active_guard = active_guard

    def __repr__(self) -> str:
        return "PostgresqlPreAuthResolver()"

    def _resolve(
        self,
        statement: TextualSelect,
        parameters: Mapping[str, object],
        expected_keys: tuple[str, ...],
        projector: Callable[[RowMapping], _Projection],
    ) -> _Projection | None:
        try:
            rows = self._session.execute(statement, parameters).mappings().all()
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None
        if not rows:
            return None
        if len(rows) != 1 or tuple(rows[0].keys()) != expected_keys:
            raise PersistenceValidationError()
        try:
            return projector(rows[0])
        except (KeyError, TypeError, ValueError):
            raise PersistenceValidationError() from None

    def resolve_external_identity(
        self,
        issuer: str,
        subject: str,
    ) -> PreAuthExternalIdentityProjection | None:
        self._active_guard()
        validated_issuer = _validate_issuer(issuer)
        validated_subject = _validate_subject(subject)
        return self._resolve(
            _EXTERNAL_IDENTITY_STATEMENT,
            {"p_issuer": validated_issuer, "p_subject": validated_subject},
            _EXTERNAL_IDENTITY_KEYS,
            _external_identity_projection,
        )

    def resolve_invitation(
        self,
        token_hash: bytes,
    ) -> PreAuthInvitationProjection | None:
        self._active_guard()
        copied_hash = _validate_digest(token_hash)
        return self._resolve(
            _INVITATION_STATEMENT,
            {"p_token_hash": copied_hash},
            _INVITATION_KEYS,
            _invitation_projection,
        )

    def resolve_application_session(
        self,
        session_token_hash: bytes,
    ) -> PreAuthApplicationSessionProjection | None:
        self._active_guard()
        copied_hash = _validate_digest(session_token_hash)
        return self._resolve(
            _APPLICATION_SESSION_STATEMENT,
            {"p_session_token_hash": copied_hash},
            _APPLICATION_SESSION_KEYS,
            _application_session_projection,
        )
