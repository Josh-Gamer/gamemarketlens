"""Owner-bound authenticated facades over the broad PostgreSQL adapters."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from game_market_intel.storage.account_records import (
    ApplicationSessionBrowserFamily,
    ApplicationSessionOperatingSystemFamily,
    AuthenticatedApplicationSessionSummary,
    ExternalIdentityRecord,
    UserRecord,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceNotFoundError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.account_models import (
    ApplicationSessionRow,
    UserRow,
)
from game_market_intel.storage.postgresql.account_repositories import (
    PostgresqlAccountRepository,
    PostgresqlExternalIdentityRepository,
)
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)

_BROWSER_FAMILIES = frozenset({"chrome", "edge", "firefox", "safari", "other"})
_OPERATING_SYSTEM_FAMILIES = frozenset(
    {"windows", "macos", "linux", "ios", "android", "other"}
)
_SESSION_SUMMARY_KEYS = (
    "session_id",
    "created_at",
    "last_seen_at",
    "idle_expires_at",
    "absolute_expires_at",
    "client_kind",
    "browser_family",
    "operating_system_family",
)


def _validate_owner(owner_user_id: UUID) -> None:
    if not isinstance(owner_user_id, UUID):
        raise PersistenceValidationError()


def _validated_utc(value: datetime) -> datetime:
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise PersistenceValidationError()
    return value.astimezone(UTC)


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
    _session: Session = field(repr=False)
    _active_guard: Callable[[], None] = field(repr=False)

    def __post_init__(self) -> None:
        _validate_owner(self._owner_user_id)

    def list_active_summaries(
        self,
        user_id: UUID,
        *,
        observed_at: datetime,
    ) -> tuple[AuthenticatedApplicationSessionSummary, ...]:
        self._active_guard()
        _validate_owner(user_id)
        normalized_observed_at = _validated_utc(observed_at)
        if user_id != self._owner_user_id:
            return ()
        statement = (
            select(
                ApplicationSessionRow.session_id.label("session_id"),
                ApplicationSessionRow.created_at.label("created_at"),
                ApplicationSessionRow.last_seen_at.label("last_seen_at"),
                ApplicationSessionRow.idle_expires_at.label("idle_expires_at"),
                ApplicationSessionRow.absolute_expires_at.label("absolute_expires_at"),
                ApplicationSessionRow.safe_client_metadata["client_kind"]
                .as_string()
                .label("client_kind"),
                ApplicationSessionRow.safe_client_metadata["browser_family"]
                .as_string()
                .label("browser_family"),
                ApplicationSessionRow.safe_client_metadata["operating_system_family"]
                .as_string()
                .label("operating_system_family"),
            )
            .join(UserRow, UserRow.user_id == ApplicationSessionRow.user_id)
            .where(
                ApplicationSessionRow.user_id == self._owner_user_id,
                UserRow.user_id == self._owner_user_id,
                UserRow.status == "active",
                ApplicationSessionRow.revoked_at.is_(None),
                ApplicationSessionRow.idle_expires_at > normalized_observed_at,
                ApplicationSessionRow.absolute_expires_at > normalized_observed_at,
            )
            .order_by(
                ApplicationSessionRow.last_seen_at.desc(),
                ApplicationSessionRow.created_at.desc(),
                ApplicationSessionRow.session_id.asc(),
            )
            .limit(11)
        )
        try:
            require_transaction_authorization(self._session, self._owner_user_id)
            rows = self._session.execute(statement).mappings().all()
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None
        if len(rows) > 10:
            raise PersistenceValidationError()
        summaries: list[AuthenticatedApplicationSessionSummary] = []
        try:
            for row in rows:
                if tuple(row.keys()) != _SESSION_SUMMARY_KEYS:
                    raise PersistenceValidationError()
                session_id = row["session_id"]
                if not isinstance(session_id, UUID) or row["client_kind"] != "browser":
                    raise PersistenceValidationError()
                browser_family = row["browser_family"]
                if browser_family is not None and (
                    type(browser_family) is not str
                    or browser_family not in _BROWSER_FAMILIES
                ):
                    raise PersistenceValidationError()
                operating_system_family = row["operating_system_family"]
                if operating_system_family is not None and (
                    type(operating_system_family) is not str
                    or operating_system_family not in _OPERATING_SYSTEM_FAMILIES
                ):
                    raise PersistenceValidationError()
                summary = AuthenticatedApplicationSessionSummary(
                    session_id=session_id,
                    created_at=_validated_utc(row["created_at"]),
                    last_seen_at=_validated_utc(row["last_seen_at"]),
                    idle_expires_at=_validated_utc(row["idle_expires_at"]),
                    absolute_expires_at=_validated_utc(row["absolute_expires_at"]),
                    browser_family=cast(
                        ApplicationSessionBrowserFamily | None,
                        browser_family,
                    ),
                    operating_system_family=cast(
                        ApplicationSessionOperatingSystemFamily | None,
                        operating_system_family,
                    ),
                )
                if (
                    summary.last_seen_at > normalized_observed_at
                    or summary.idle_expires_at <= normalized_observed_at
                    or summary.absolute_expires_at <= normalized_observed_at
                ):
                    raise PersistenceValidationError()
                summaries.append(summary)
        except (KeyError, TypeError, ValueError):
            raise PersistenceValidationError() from None
        return tuple(summaries)
