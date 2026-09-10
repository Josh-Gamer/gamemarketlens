"""Explicit PostgreSQL acceptance for uncomposed SessionSvc-1 through 3C."""

from __future__ import annotations

import io
import json
import os
import re
import secrets
import sys
import threading
from collections.abc import Callable, Sequence
from contextlib import redirect_stderr
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import TracebackType
from typing import Literal, cast
from unittest.mock import patch
from uuid import UUID

from alembic.config import Config
from alembic.script import ScriptDirectory
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.engine import URL, Engine
from sqlalchemy.exc import SQLAlchemyError

from alembic import command
from game_market_intel.authentication import (
    AllSessionsRevocationResult,
    ApplicationSessionTokenCodec,
    CsrfHmacKeyring,
    CurrentSessionRevocationResult,
    CurrentSessionRotationResult,
    CurrentSessionRotationService,
    CurrentSessionService,
    OtherSessionRevocationResult,
    OwnSessionInventoryResult,
    OwnSessionInventoryService,
    OwnSessionRevocationService,
    SafeBrowserClientMetadata,
    SessionCsrfBootstrapService,
    SessionHmacKeyring,
    SessionMutationGuard,
    SessionMutationRequestMetadata,
)
from game_market_intel.storage.account_records import (
    AuthenticatedApplicationSessionSummary,
)
from game_market_intel.storage.auth import (
    AllApplicationSessionsRevocationRequest,
    AllApplicationSessionsRevocationResult,
    ApplicationSessionRotationRequest,
    ApplicationSessionRotationResult,
    AuthPersistenceGateway,
    AuthPersistenceUnitOfWork,
    CurrentApplicationSessionRevocationRequest,
    CurrentApplicationSessionRevocationResult,
    CurrentApplicationSessionTouchRequest,
    OtherApplicationSessionRevocationRequest,
    OtherApplicationSessionRevocationResult,
)
from game_market_intel.storage.authenticated_ports import (
    AuthenticatedApplicationSessionRepository,
)
from game_market_intel.storage.postgresql import (
    CAPABILITY_ROLE_MEMBERSHIPS,
    CAPABILITY_ROLE_SPECIFICATIONS,
    ENVIRONMENT_LOGIN_MEMBERSHIPS,
    AuthenticatedPostgresqlSessionFactory,
    AuthPostgresqlSessionFactory,
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceUnitOfWork,
    PostgresqlPreAuthPersistenceUnitOfWork,
    PostgresqlSecuritySessionFactories,
    PreAuthPostgresqlSessionFactory,
    create_postgresql_engine,
    create_postgresql_security_session_factories,
    parse_postgresql_url,
)
from game_market_intel.storage.unit_of_work import (
    AuthenticatedPersistenceUnitOfWork,
)

_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
_ALEMBIC_INI = os.path.join(_BACKEND_ROOT, "alembic.ini")
_DATABASE_PATTERN = re.compile(r"^gmi_g16w_(?P<suffix>[0-9a-f]{12,32})$")
_ADMIN_PATTERN = re.compile(r"^gmi_g16w_admin_(?P<suffix>[0-9a-f]{12,32})$")
_ROLE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
_EXPECTED_HEAD = "g17ai0012"
_EXPECTED_ROOT = "g16b0001"
_EXPECTED_REVISIONS = 12
_NOW = datetime.now(UTC).replace(microsecond=0)
_KEY = b"k" * 32


class _AcceptanceFailure(Exception):
    pass


@dataclass(slots=True, repr=False)
class _Principal:
    login_class: str
    name: str
    credential: str
    target: str
    inherit: bool
    set_role: bool


@dataclass(slots=True, repr=False)
class _Runtime:
    admin_engine: Engine
    migration_engine: Engine | None = None
    authenticated_engine: Engine | None = None
    pre_auth_engine: Engine | None = None
    auth_engine: Engine | None = None
    operator_engine: Engine | None = None
    factories: PostgresqlSecuritySessionFactories | None = None

    def dispose_capability_engines(self) -> None:
        for name in (
            "authenticated_engine",
            "pre_auth_engine",
            "auth_engine",
            "operator_engine",
            "migration_engine",
        ):
            engine = getattr(self, name)
            if engine is not None:
                engine.dispose()
                setattr(self, name, None)
        self.factories = None


class _CountingAuthUnitOfWork:
    def __init__(self, wrapped: PostgresqlAuthPersistenceUnitOfWork) -> None:
        self._wrapped = wrapped
        self.commits = 0
        self.rollbacks = 0

    @property
    def gateway(self) -> AuthPersistenceGateway:
        return self._wrapped.gateway

    def __enter__(self) -> _CountingAuthUnitOfWork:
        self._wrapped.__enter__()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        self._wrapped.__exit__(exc_type, exc_value, traceback)
        return False

    def commit(self) -> None:
        self.commits += 1
        self._wrapped.commit()

    def rollback(self) -> None:
        self.rollbacks += 1
        self._wrapped.rollback()


class _AuthFactory:
    def __init__(
        self,
        session_factory: AuthPostgresqlSessionFactory,
        *,
        before_first: Callable[[], None] | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._before_first = before_first
        self.instances: list[_CountingAuthUnitOfWork] = []

    def __call__(self) -> _CountingAuthUnitOfWork:
        if self._before_first is not None:
            action = self._before_first
            self._before_first = None
            action()
        unit_of_work = _CountingAuthUnitOfWork(
            PostgresqlAuthPersistenceUnitOfWork(self._session_factory)
        )
        self.instances.append(unit_of_work)
        return unit_of_work


class _RotationGateway:
    def __init__(
        self,
        wrapped: AuthPersistenceGateway,
        *,
        transform: Callable[[ApplicationSessionRotationResult], object] | None = None,
    ) -> None:
        self._wrapped = wrapped
        self._transform = transform
        self.calls = 0
        self.requests: list[ApplicationSessionRotationRequest] = []

    def rotate_application_session(
        self,
        request: ApplicationSessionRotationRequest,
    ) -> ApplicationSessionRotationResult:
        self.calls += 1
        self.requests.append(request)
        result = self._wrapped.rotate_application_session(request)
        if self._transform is None:
            return result
        return cast(ApplicationSessionRotationResult, self._transform(result))


class _RotationAuthUnitOfWork:
    def __init__(
        self,
        wrapped: PostgresqlAuthPersistenceUnitOfWork,
        *,
        transform: Callable[[ApplicationSessionRotationResult], object] | None = None,
        commit_mode: Literal["normal", "raise_before", "raise_after"] = "normal",
        close_failure: bool = False,
    ) -> None:
        self._wrapped = wrapped
        self._transform = transform
        self._commit_mode = commit_mode
        self._close_failure = close_failure
        self.gateway_wrapper: _RotationGateway | None = None
        self.gateway_accesses = 0
        self.commits = 0
        self.rollbacks = 0

    @property
    def gateway(self) -> AuthPersistenceGateway:
        self.gateway_accesses += 1
        if self.gateway_wrapper is not None:
            raise _AcceptanceFailure()
        self.gateway_wrapper = _RotationGateway(
            self._wrapped.gateway,
            transform=self._transform,
        )
        return cast(AuthPersistenceGateway, self.gateway_wrapper)

    def __enter__(self) -> _RotationAuthUnitOfWork:
        self._wrapped.__enter__()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        self._wrapped.__exit__(exc_type, exc_value, traceback)
        if self._close_failure:
            raise RuntimeError("controlled rotation close failure")
        return False

    def commit(self) -> None:
        self.commits += 1
        if self._commit_mode == "raise_before":
            raise RuntimeError("controlled rotation commit failure")
        self._wrapped.commit()
        if self._commit_mode == "raise_after":
            raise RuntimeError("controlled post-durability commit failure")

    def rollback(self) -> None:
        self.rollbacks += 1
        self._wrapped.rollback()


class _RotationAuthFactory:
    def __init__(
        self,
        session_factory: AuthPostgresqlSessionFactory,
        *,
        before_first: Callable[[], None] | None = None,
        barrier: threading.Barrier | None = None,
        transform: Callable[[ApplicationSessionRotationResult], object] | None = None,
        commit_mode: Literal["normal", "raise_before", "raise_after"] = "normal",
        close_failure: bool = False,
    ) -> None:
        self._session_factory = session_factory
        self._before_first = before_first
        self._barrier = barrier
        self._transform = transform
        self._commit_mode = commit_mode
        self._close_failure = close_failure
        self.calls = 0
        self.instances: list[_RotationAuthUnitOfWork] = []

    def __call__(self) -> AuthPersistenceUnitOfWork:
        self.calls += 1
        if self._before_first is not None:
            action = self._before_first
            self._before_first = None
            action()
        if self._barrier is not None:
            self._barrier.wait()
        unit_of_work = _RotationAuthUnitOfWork(
            PostgresqlAuthPersistenceUnitOfWork(self._session_factory),
            transform=self._transform,
            commit_mode=self._commit_mode,
            close_failure=self._close_failure,
        )
        self.instances.append(unit_of_work)
        return cast(AuthPersistenceUnitOfWork, unit_of_work)


type _RevocationPersistenceResult = (
    CurrentApplicationSessionRevocationResult
    | OtherApplicationSessionRevocationResult
    | AllApplicationSessionsRevocationResult
)


class _RevocationGateway:
    def __init__(
        self,
        wrapped: AuthPersistenceGateway,
        *,
        transform: Callable[[_RevocationPersistenceResult], object] | None = None,
    ) -> None:
        self._wrapped = wrapped
        self._transform = transform
        self.calls: list[str] = []
        self.requests: list[object] = []

    def _project(self, value: _RevocationPersistenceResult) -> object:
        if self._transform is None:
            return value
        return self._transform(value)

    def revoke_current_application_session(
        self,
        request: CurrentApplicationSessionRevocationRequest,
    ) -> CurrentApplicationSessionRevocationResult:
        self.calls.append("current")
        self.requests.append(request)
        return cast(
            CurrentApplicationSessionRevocationResult,
            self._project(self._wrapped.revoke_current_application_session(request)),
        )

    def revoke_one_other_own_application_session(
        self,
        request: OtherApplicationSessionRevocationRequest,
    ) -> OtherApplicationSessionRevocationResult:
        self.calls.append("other")
        self.requests.append(request)
        return cast(
            OtherApplicationSessionRevocationResult,
            self._project(
                self._wrapped.revoke_one_other_own_application_session(request)
            ),
        )

    def revoke_all_application_sessions(
        self,
        request: AllApplicationSessionsRevocationRequest,
    ) -> AllApplicationSessionsRevocationResult:
        self.calls.append("all")
        self.requests.append(request)
        return cast(
            AllApplicationSessionsRevocationResult,
            self._project(self._wrapped.revoke_all_application_sessions(request)),
        )


class _RevocationAuthUnitOfWork:
    def __init__(
        self,
        wrapped: PostgresqlAuthPersistenceUnitOfWork,
        *,
        transform: Callable[[_RevocationPersistenceResult], object] | None = None,
        commit_mode: Literal["normal", "raise_before", "raise_after"] = "normal",
        close_failure: bool = False,
    ) -> None:
        self._wrapped = wrapped
        self._transform = transform
        self._commit_mode = commit_mode
        self._close_failure = close_failure
        self.gateway_wrapper: _RevocationGateway | None = None
        self.gateway_accesses = 0
        self.commits = 0
        self.rollbacks = 0

    @property
    def gateway(self) -> AuthPersistenceGateway:
        self.gateway_accesses += 1
        if self.gateway_wrapper is not None:
            raise _AcceptanceFailure()
        self.gateway_wrapper = _RevocationGateway(
            self._wrapped.gateway,
            transform=self._transform,
        )
        return cast(AuthPersistenceGateway, self.gateway_wrapper)

    def __enter__(self) -> _RevocationAuthUnitOfWork:
        self._wrapped.__enter__()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        self._wrapped.__exit__(exc_type, exc_value, traceback)
        if self._close_failure:
            raise RuntimeError("controlled revocation close failure")
        return False

    def commit(self) -> None:
        self.commits += 1
        if self._commit_mode == "raise_before":
            raise RuntimeError("controlled revocation commit failure")
        self._wrapped.commit()
        if self._commit_mode == "raise_after":
            raise RuntimeError("controlled post-durability revocation failure")

    def rollback(self) -> None:
        self.rollbacks += 1
        self._wrapped.rollback()


class _RevocationAuthFactory:
    def __init__(
        self,
        session_factory: AuthPostgresqlSessionFactory,
        *,
        barrier: threading.Barrier | None = None,
        transform: Callable[[_RevocationPersistenceResult], object] | None = None,
        commit_mode: Literal["normal", "raise_before", "raise_after"] = "normal",
        close_failure: bool = False,
    ) -> None:
        self._session_factory = session_factory
        self._barrier = barrier
        self._transform = transform
        self._commit_mode = commit_mode
        self._close_failure = close_failure
        self.calls = 0
        self.instances: list[_RevocationAuthUnitOfWork] = []

    def __call__(self) -> AuthPersistenceUnitOfWork:
        self.calls += 1
        if self._barrier is not None:
            self._barrier.wait()
        unit_of_work = _RevocationAuthUnitOfWork(
            PostgresqlAuthPersistenceUnitOfWork(self._session_factory),
            transform=self._transform,
            commit_mode=self._commit_mode,
            close_failure=self._close_failure,
        )
        self.instances.append(unit_of_work)
        return cast(AuthPersistenceUnitOfWork, unit_of_work)


class _PreAuthFactory:
    def __init__(self, session_factory: PreAuthPostgresqlSessionFactory) -> None:
        self._session_factory = session_factory
        self.calls = 0

    def __call__(self) -> PostgresqlPreAuthPersistenceUnitOfWork:
        self.calls += 1
        return PostgresqlPreAuthPersistenceUnitOfWork(self._session_factory)


class _CountingSummaryRepository:
    def __init__(
        self,
        wrapped: AuthenticatedApplicationSessionRepository,
        *,
        transform: Callable[
            [tuple[AuthenticatedApplicationSessionSummary, ...]],
            object,
        ]
        | None = None,
        after_read_error: Exception | None = None,
    ) -> None:
        self._wrapped = wrapped
        self._transform = transform
        self._after_read_error = after_read_error
        self.calls: list[tuple[UUID, datetime]] = []

    def list_active_summaries(
        self,
        user_id: UUID,
        *,
        observed_at: datetime,
    ) -> tuple[AuthenticatedApplicationSessionSummary, ...]:
        self.calls.append((user_id, observed_at))
        summaries = self._wrapped.list_active_summaries(
            user_id,
            observed_at=observed_at,
        )
        if self._after_read_error is not None:
            raise self._after_read_error
        if self._transform is None:
            return summaries
        return cast(
            tuple[AuthenticatedApplicationSessionSummary, ...],
            self._transform(summaries),
        )


class _CountingAuthenticatedUnitOfWork:
    def __init__(
        self,
        wrapped: PostgresqlAuthenticatedPersistenceUnitOfWork,
        *,
        transform: Callable[
            [tuple[AuthenticatedApplicationSessionSummary, ...]],
            object,
        ]
        | None = None,
        after_read_error: Exception | None = None,
    ) -> None:
        self._wrapped = wrapped
        self._transform = transform
        self._after_read_error = after_read_error
        self.repository: _CountingSummaryRepository | None = None
        self.commits = 0
        self.rollbacks = 0

    @property
    def owner_user_id(self) -> UUID:
        return self._wrapped.owner_user_id

    @property
    def application_sessions(self) -> AuthenticatedApplicationSessionRepository:
        if self.repository is not None:
            raise _AcceptanceFailure()
        self.repository = _CountingSummaryRepository(
            self._wrapped.application_sessions,
            transform=self._transform,
            after_read_error=self._after_read_error,
        )
        return self.repository

    @property
    def users(self) -> object:
        return self._wrapped.users

    @property
    def external_identities(self) -> object:
        return self._wrapped.external_identities

    def __enter__(self) -> _CountingAuthenticatedUnitOfWork:
        self._wrapped.__enter__()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        self._wrapped.__exit__(exc_type, exc_value, traceback)
        return False

    def commit(self) -> None:
        self.commits += 1
        self._wrapped.commit()

    def rollback(self) -> None:
        self.rollbacks += 1
        self._wrapped.rollback()


class _AuthenticatedFactory:
    def __init__(
        self,
        session_factory: AuthenticatedPostgresqlSessionFactory,
        *,
        before_first: Callable[[], None] | None = None,
        override_owner: UUID | None = None,
        transform: Callable[
            [tuple[AuthenticatedApplicationSessionSummary, ...]],
            object,
        ]
        | None = None,
        after_read_error: Exception | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._before_first = before_first
        self._override_owner = override_owner
        self._transform = transform
        self._after_read_error = after_read_error
        self.owner_arguments: list[UUID] = []
        self.instances: list[_CountingAuthenticatedUnitOfWork] = []

    def __call__(self, owner_user_id: UUID) -> AuthenticatedPersistenceUnitOfWork:
        self.owner_arguments.append(owner_user_id)
        if self._before_first is not None:
            action = self._before_first
            self._before_first = None
            action()
        unit_of_work = _CountingAuthenticatedUnitOfWork(
            PostgresqlAuthenticatedPersistenceUnitOfWork(
                self._session_factory,
                owner_user_id=self._override_owner or owner_user_id,
            ),
            transform=self._transform,
            after_read_error=self._after_read_error,
        )
        self.instances.append(unit_of_work)
        return cast(AuthenticatedPersistenceUnitOfWork, unit_of_work)


@dataclass(slots=True, repr=False)
class _InventoryRun:
    result: OwnSessionInventoryResult
    resolve_calls: int
    pre_auth_factory: _PreAuthFactory
    auth_factory: _AuthFactory
    inventory_factory: _AuthenticatedFactory
    inventory_clock_calls: list[str]


@dataclass(slots=True, repr=False)
class _RotationRun:
    result: CurrentSessionRotationResult
    resolve_calls: int
    guard_pre_auth_factory: _PreAuthFactory
    guard_auth_factory: _AuthFactory
    rotation_auth_factory: _RotationAuthFactory
    event_calls: int


@dataclass(slots=True, repr=False)
class _RevocationRun:
    result: (
        CurrentSessionRevocationResult
        | OtherSessionRevocationResult
        | AllSessionsRevocationResult
    )
    resolve_calls: int
    guard_pre_auth_factory: _PreAuthFactory
    guard_auth_factory: _AuthFactory
    revocation_auth_factory: _RevocationAuthFactory
    event_calls: int


def _quoted_role(name: str) -> str:
    if _ROLE_PATTERN.fullmatch(name) is None:
        raise _AcceptanceFailure()
    return f'"{name}"'


def _validate_task_url(raw_url: str) -> tuple[URL, str]:
    try:
        url = parse_postgresql_url(SecretStr(raw_url))
    except Exception:
        raise _AcceptanceFailure() from None
    database_match = (
        None if url.database is None else _DATABASE_PATTERN.fullmatch(url.database)
    )
    admin_match = (
        None if url.username is None else _ADMIN_PATTERN.fullmatch(url.username)
    )
    if (
        database_match is None
        or admin_match is None
        or database_match.group("suffix") != admin_match.group("suffix")
    ):
        raise _AcceptanceFailure()
    return url, database_match.group("suffix")


def _alembic_config(connection: object | None = None) -> Config:
    config = Config(_ALEMBIC_INI)
    config.set_section_option("logger_alembic", "level", "WARNING")
    if connection is not None:
        config.attributes["connection"] = connection
    return config


def _assert_revision_graph() -> None:
    scripts = ScriptDirectory.from_config(_alembic_config())
    revisions = list(scripts.walk_revisions())
    by_revision = {revision.revision: revision for revision in revisions}
    if (
        scripts.get_heads() != [_EXPECTED_HEAD]
        or len(revisions) != _EXPECTED_REVISIONS
        or _EXPECTED_ROOT not in by_revision
        or by_revision[_EXPECTED_ROOT].down_revision is not None
        or any(item.is_branch_point or item.is_merge_point for item in revisions)
    ):
        raise _AcceptanceFailure()


def _principals(suffix: str) -> tuple[_Principal, ...]:
    memberships = {
        membership.login_class: membership
        for membership in ENVIRONMENT_LOGIN_MEMBERSHIPS
    }
    prefixes: tuple[
        tuple[
            Literal["authenticated", "pre_auth", "operator", "auth", "migration"],
            str,
        ],
        ...,
    ] = (
        ("authenticated", "gmi_g16k_authenticated"),
        ("pre_auth", "gmi_g16k_preauth"),
        ("operator", "gmi_g16k_operator"),
        ("auth", "gmi_g16k_auth"),
        ("migration", "gmi_g16k_migration"),
    )
    return tuple(
        _Principal(
            login_class=login_class,
            name=f"{prefix}_{suffix}",
            credential=secrets.token_urlsafe(32),
            target=memberships[login_class].target,
            inherit=memberships[login_class].inherit,
            set_role=memberships[login_class].set_role,
        )
        for login_class, prefix in prefixes
    )


def _principal(principals: tuple[_Principal, ...], login_class: str) -> _Principal:
    for principal in principals:
        if principal.login_class == login_class:
            return principal
    raise _AcceptanceFailure()


def _provision_roles(
    engine: Engine,
    principals: tuple[_Principal, ...],
) -> None:
    with engine.begin() as connection:
        current_user = str(
            connection.exec_driver_sql("SELECT current_user").scalar_one()
        )
        current_database = str(
            connection.exec_driver_sql("SELECT current_database()").scalar_one()
        )
        if current_user != principals[0].name.replace(
            "gmi_g16k_authenticated", "gmi_g16w_admin"
        ) or current_database != principals[0].name.replace(
            "gmi_g16k_authenticated", "gmi_g16w"
        ):
            raise _AcceptanceFailure()
        server_version = int(
            connection.exec_driver_sql("SHOW server_version_num").scalar_one()
        )
        if server_version != 180006:
            raise _AcceptanceFailure()
        existing = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM pg_catalog.pg_roles "
                    "WHERE rolname = ANY(CAST(:names AS text[]))"
                ),
                {
                    "names": [
                        specification.name
                        for specification in CAPABILITY_ROLE_SPECIFICATIONS
                    ]
                },
            ).scalar_one()
        )
        if existing:
            raise _AcceptanceFailure()
        for specification in CAPABILITY_ROLE_SPECIFICATIONS:
            connection.exec_driver_sql(
                f"CREATE ROLE {_quoted_role(specification.name)} "
                "NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "NOREPLICATION NOBYPASSRLS"
            )
        for principal in principals:
            connection.execute(
                text(
                    "SELECT pg_catalog.set_config("
                    "'gmi.g16y_acceptance_credential', :credential, true)"
                ),
                {"credential": principal.credential},
            )
            connection.exec_driver_sql(
                "DO $gmi_g16y$ DECLARE acceptance_credential text := "
                "pg_catalog.current_setting('gmi.g16y_acceptance_credential', false); "
                "BEGIN EXECUTE pg_catalog.format("
                "'CREATE ROLE %%I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "NOREPLICATION NOBYPASSRLS PASSWORD %%L', "
                f"'{principal.name}', acceptance_credential); END; $gmi_g16y$;"
            )
            connection.exec_driver_sql(
                "SELECT pg_catalog.set_config("
                "'gmi.g16y_acceptance_credential', '', true)"
            )
            inherit = "TRUE" if principal.inherit else "FALSE"
            set_role = "TRUE" if principal.set_role else "FALSE"
            connection.exec_driver_sql(
                f"GRANT {_quoted_role(principal.target)} "
                f"TO {_quoted_role(principal.name)} "
                f"WITH INHERIT {inherit}, SET {set_role}, ADMIN FALSE"
            )
        for membership in CAPABILITY_ROLE_MEMBERSHIPS:
            inherit = "TRUE" if membership.inherit else "FALSE"
            set_role = "TRUE" if membership.set_role else "FALSE"
            admin = "TRUE" if membership.admin else "FALSE"
            connection.exec_driver_sql(
                f"GRANT {_quoted_role(membership.granted_role)} "
                f"TO {_quoted_role(membership.member_role)} "
                f"WITH INHERIT {inherit}, SET {set_role}, ADMIN {admin}"
            )
        connection.exec_driver_sql(
            f"REVOKE TEMPORARY ON DATABASE {_quoted_role(current_database)} FROM PUBLIC"
        )
        for principal in principals:
            if principal.login_class != "auth":
                connection.exec_driver_sql(
                    f"GRANT TEMPORARY ON DATABASE {_quoted_role(current_database)} "
                    f"TO {_quoted_role(principal.name)}"
                )
        connection.exec_driver_sql(
            f"GRANT CREATE ON DATABASE {_quoted_role(current_database)} "
            "TO gmi_schema_owner"
        )


def _migration_privileges(
    engine: Engine,
    migration: _Principal,
    *,
    enabled: bool,
) -> None:
    action = "GRANT" if enabled else "REVOKE"
    connector = "TO" if enabled else "FROM"
    with engine.begin() as connection:
        database = str(
            connection.exec_driver_sql("SELECT current_database()").scalar_one()
        )
        connection.exec_driver_sql(
            f"{action} CREATE ON DATABASE {_quoted_role(database)} {connector} "
            f"{_quoted_role(migration.name)}"
        )
        connection.exec_driver_sql(
            f"{action} CREATE ON SCHEMA public {connector} "
            f"{_quoted_role(migration.name)}"
        )


def _role_url(url: URL, principal: _Principal) -> URL:
    return url.set(username=principal.name, password=principal.credential)


def _migrate(engine: Engine, direction: str, revision: str) -> None:
    with engine.connect() as connection:
        try:
            with redirect_stderr(io.StringIO()):
                if direction == "upgrade":
                    command.upgrade(_alembic_config(connection), revision)
                elif direction == "downgrade":
                    command.downgrade(_alembic_config(connection), revision)
                else:
                    raise _AcceptanceFailure()
        except _AcceptanceFailure:
            raise
        except Exception:
            raise _AcceptanceFailure() from None


def _build_runtime(
    url: URL,
    principals: tuple[_Principal, ...],
    runtime: _Runtime,
) -> None:
    runtime.authenticated_engine = create_postgresql_engine(
        _role_url(url, _principal(principals, "authenticated"))
    )
    runtime.pre_auth_engine = create_postgresql_engine(
        _role_url(url, _principal(principals, "pre_auth"))
    )
    runtime.auth_engine = create_postgresql_engine(
        _role_url(url, _principal(principals, "auth"))
    )
    runtime.operator_engine = create_postgresql_engine(
        _role_url(url, _principal(principals, "operator"))
    )
    runtime.factories = create_postgresql_security_session_factories(
        runtime.authenticated_engine,
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
    )


def _insert_user(
    engine: Engine,
    user_id: UUID,
    role: str,
    status: str,
    *,
    deleted_at: datetime | None = None,
) -> None:
    created_at = _NOW - timedelta(days=5)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO gmi.users "
                "(user_id, role, status, created_at, updated_at, deleted_at) "
                "VALUES (:user_id, :role, :status, :created_at, :updated_at, "
                ":deleted_at)"
            ),
            {
                "user_id": user_id,
                "role": role,
                "status": status,
                "created_at": created_at,
                "updated_at": _NOW - timedelta(days=1),
                "deleted_at": deleted_at,
            },
        )


def _insert_session(
    engine: Engine,
    *,
    session_id: UUID,
    user_id: UUID,
    digest: bytes,
    last_seen_at: datetime,
    idle_expires_at: datetime,
    absolute_expires_at: datetime,
    created_at: datetime | None = None,
    browser_family: str | None = None,
    operating_system_family: str | None = None,
    revoked_at: datetime | None = None,
    revocation_reason: str | None = None,
) -> None:
    metadata = {"client_kind": "browser"}
    if browser_family is not None:
        metadata["browser_family"] = browser_family
    if operating_system_family is not None:
        metadata["operating_system_family"] = operating_system_family
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO gmi.application_sessions "
                "(session_id, user_id, session_token_hash, created_at, "
                "last_seen_at, idle_expires_at, absolute_expires_at, revoked_at, "
                "revocation_reason, rotation_counter, safe_client_metadata) "
                "VALUES (:session_id, :user_id, :digest, :created_at, "
                ":last_seen_at, :idle_expires_at, :absolute_expires_at, "
                ":revoked_at, :revocation_reason, 0, "
                "CAST(:metadata AS jsonb))"
            ),
            {
                "session_id": session_id,
                "user_id": user_id,
                "digest": digest,
                "created_at": created_at or _NOW - timedelta(days=1),
                "last_seen_at": last_seen_at,
                "idle_expires_at": idle_expires_at,
                "absolute_expires_at": absolute_expires_at,
                "revoked_at": revoked_at,
                "revocation_reason": revocation_reason,
                "metadata": json.dumps(metadata, separators=(",", ":")),
            },
        )


def _token(raw: bytes) -> tuple[str, bytes]:
    deterministic = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="key_1", active_key_bytes=_KEY),
        entropy=lambda: raw,
    )
    issued = deterministic.issue()
    return issued.wire_token, issued.session_digest


def _service(
    codec: ApplicationSessionTokenCodec,
    factories: PostgresqlSecuritySessionFactories,
    event_id: UUID,
    *,
    auth_factory: _AuthFactory | None = None,
    pre_auth_factory: _PreAuthFactory | None = None,
) -> tuple[CurrentSessionService, _AuthFactory]:
    selected_auth_factory = auth_factory or _AuthFactory(factories.auth)
    selected_pre_auth_factory = pre_auth_factory or _PreAuthFactory(factories.pre_auth)
    return (
        CurrentSessionService(
            codec,
            pre_auth_uow_factory=selected_pre_auth_factory,
            auth_uow_factory=selected_auth_factory,
            clock=lambda: _NOW,
            uuid_factory=lambda: event_id,
        ),
        selected_auth_factory,
    )


def _bootstrap_csrf_token(
    codec: ApplicationSessionTokenCodec,
    factories: PostgresqlSecuritySessionFactories,
    session_cookie: str,
    *,
    event_id: UUID,
    correlation_id: UUID,
) -> str:
    current, _ = _service(codec, factories, event_id)
    result = SessionCsrfBootstrapService(
        current,
        csrf_keyring=CsrfHmacKeyring(
            active_key_id="csrf_1",
            active_key_bytes=b"\x02" * 32,
        ),
    ).bootstrap(session_cookie, correlation_id=correlation_id)
    if (
        result.session_resolution.outcome != "authenticated"
        or result.csrf_token is None
    ):
        raise _AcceptanceFailure()
    return result.csrf_token


def _rotation_run(
    codec: ApplicationSessionTokenCodec,
    factories: PostgresqlSecuritySessionFactories,
    *,
    session_cookie: str,
    csrf_token: str,
    touch_event_id: UUID,
    rotation_event_id: UUID,
    correlation_id: UUID,
    rotation_auth_factory: _RotationAuthFactory,
    client_metadata: SafeBrowserClientMetadata | None = None,
) -> _RotationRun:
    guard_pre_auth_factory = _PreAuthFactory(factories.pre_auth)
    guard_auth_factory = _AuthFactory(factories.auth)
    current, _ = _service(
        codec,
        factories,
        touch_event_id,
        auth_factory=guard_auth_factory,
        pre_auth_factory=guard_pre_auth_factory,
    )
    guard = SessionMutationGuard(
        current,
        csrf_keyring=CsrfHmacKeyring(
            active_key_id="csrf_1",
            active_key_bytes=b"\x02" * 32,
        ),
        expected_origin="https://app.example.test",
        clock=lambda: _NOW,
    )
    event_calls = 0

    def event_factory() -> UUID:
        nonlocal event_calls
        event_calls += 1
        return rotation_event_id

    service = CurrentSessionRotationService(
        guard,
        token_codec=codec,
        auth_uow_factory=rotation_auth_factory,
        uuid_factory=event_factory,
    )
    request = SessionMutationRequestMetadata(
        method="POST",
        origin="https://app.example.test",
        referer=None,
        sec_fetch_site="same-origin",
        content_type="application/json",
        csrf_token=csrf_token,
        session_cookie=session_cookie,
        correlation_id=correlation_id,
    )
    original_resolution = CurrentSessionService._resolve_with_proof
    resolve_calls = 0

    def counting_resolution(
        selected_service: CurrentSessionService,
        selected_cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> object:
        nonlocal resolve_calls
        resolve_calls += 1
        return original_resolution(
            selected_service,
            selected_cookie,
            correlation_id=correlation_id,
        )

    with patch.object(
        CurrentSessionService,
        "_resolve_with_proof",
        counting_resolution,
    ):
        result = service.rotate_current_session(
            request,
            client_metadata=client_metadata
            or SafeBrowserClientMetadata("edge", "windows"),
        )
    return _RotationRun(
        result=result,
        resolve_calls=resolve_calls,
        guard_pre_auth_factory=guard_pre_auth_factory,
        guard_auth_factory=guard_auth_factory,
        rotation_auth_factory=rotation_auth_factory,
        event_calls=event_calls,
    )


def _revocation_run(
    codec: ApplicationSessionTokenCodec,
    factories: PostgresqlSecuritySessionFactories,
    *,
    operation: Literal["current", "other", "all"],
    session_cookie: str,
    csrf_token: str,
    touch_event_id: UUID,
    revocation_event_id: UUID,
    correlation_id: UUID,
    revocation_auth_factory: _RevocationAuthFactory,
    target_session_id: UUID | None = None,
) -> _RevocationRun:
    guard_pre_auth_factory = _PreAuthFactory(factories.pre_auth)
    guard_auth_factory = _AuthFactory(factories.auth)
    current, _ = _service(
        codec,
        factories,
        touch_event_id,
        auth_factory=guard_auth_factory,
        pre_auth_factory=guard_pre_auth_factory,
    )
    guard = SessionMutationGuard(
        current,
        csrf_keyring=CsrfHmacKeyring(
            active_key_id="csrf_1",
            active_key_bytes=b"\x02" * 32,
        ),
        expected_origin="https://app.example.test",
        clock=lambda: _NOW,
    )
    event_calls = 0

    def event_factory() -> UUID:
        nonlocal event_calls
        event_calls += 1
        return revocation_event_id

    service = OwnSessionRevocationService(
        guard,
        auth_uow_factory=revocation_auth_factory,
        uuid_factory=event_factory,
    )
    request = SessionMutationRequestMetadata(
        method="POST",
        origin="https://app.example.test",
        referer=None,
        sec_fetch_site="same-origin",
        content_type="application/json",
        csrf_token=csrf_token,
        session_cookie=session_cookie,
        correlation_id=correlation_id,
    )
    original_resolution = CurrentSessionService._resolve_with_proof
    resolve_calls = 0

    def counting_resolution(
        selected_service: CurrentSessionService,
        selected_cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> object:
        nonlocal resolve_calls
        resolve_calls += 1
        return original_resolution(
            selected_service,
            selected_cookie,
            correlation_id=correlation_id,
        )

    with patch.object(
        CurrentSessionService,
        "_resolve_with_proof",
        counting_resolution,
    ):
        result: (
            CurrentSessionRevocationResult
            | OtherSessionRevocationResult
            | AllSessionsRevocationResult
        )
        if operation == "current":
            result = service.revoke_current_session(request)
        elif operation == "other":
            if type(target_session_id) is not UUID:
                raise _AcceptanceFailure()
            result = service.revoke_other_session(
                request,
                target_session_id=target_session_id,
            )
        else:
            result = service.revoke_all_sessions(request)
    return _RevocationRun(
        result=result,
        resolve_calls=resolve_calls,
        guard_pre_auth_factory=guard_pre_auth_factory,
        guard_auth_factory=guard_auth_factory,
        revocation_auth_factory=revocation_auth_factory,
        event_calls=event_calls,
    )


def _assert_resolution(
    service: CurrentSessionService,
    token: str,
    expected_outcome: str,
    correlation_id: UUID,
) -> None:
    result = service.resolve(token, correlation_id=correlation_id)
    if result.outcome != expected_outcome:
        raise _AcceptanceFailure()


def _assert_material_absent_from_database(
    engine: Engine,
    *,
    forbidden_bytes: tuple[bytes, ...],
    forbidden_text: tuple[str, ...],
) -> None:
    with engine.connect() as connection:
        columns = tuple(
            connection.execute(
                text(
                    "SELECT table_name, column_name, data_type "
                    "FROM information_schema.columns "
                    "WHERE table_schema = 'gmi' "
                    "AND data_type = ANY(CAST(:types AS text[])) "
                    "ORDER BY table_name, ordinal_position"
                ),
                {"types": ["bytea", "text", "character varying", "jsonb"]},
            )
        )
        if not columns:
            raise _AcceptanceFailure()
        for table_name, column_name, data_type in columns:
            if (
                type(table_name) is not str
                or type(column_name) is not str
                or type(data_type) is not str
            ):
                raise _AcceptanceFailure()
            table = _quoted_role(table_name)
            column = _quoted_role(column_name)
            if data_type == "bytea":
                count = int(
                    connection.execute(
                        text(
                            f"SELECT count(*) FROM gmi.{table} "
                            f"WHERE {column} = ANY(CAST(:values AS bytea[]))"
                        ),
                        {"values": list(forbidden_bytes)},
                    ).scalar_one()
                )
            else:
                count = int(
                    connection.execute(
                        text(
                            f"SELECT count(*) FROM gmi.{table} "
                            f"WHERE {column} IS NOT NULL "
                            f"AND CAST({column} AS text) = ANY(CAST(:values AS text[]))"
                        ),
                        {"values": list(forbidden_text)},
                    ).scalar_one()
                )
            if count:
                raise _AcceptanceFailure()


def _verify_service_matrix(
    runtime: _Runtime,
    codec: ApplicationSessionTokenCodec,
) -> None:
    if runtime.factories is None:
        raise _AcceptanceFailure()
    factories = runtime.factories
    users = {
        "ordinary": UUID("10000000-0000-0000-0000-000000000001"),
        "operator": UUID("10000000-0000-0000-0000-000000000002"),
        "disabled": UUID("10000000-0000-0000-0000-000000000003"),
        "pending": UUID("10000000-0000-0000-0000-000000000004"),
        "deleted": UUID("10000000-0000-0000-0000-000000000005"),
        "foreign": UUID("10000000-0000-0000-0000-000000000006"),
    }
    _insert_user(runtime.admin_engine, users["ordinary"], "user", "active")
    _insert_user(
        runtime.admin_engine,
        users["operator"],
        "operator_admin",
        "active",
    )
    _insert_user(runtime.admin_engine, users["disabled"], "user", "disabled")
    _insert_user(runtime.admin_engine, users["pending"], "user", "deletion_pending")
    _insert_user(
        runtime.admin_engine,
        users["deleted"],
        "user",
        "deleted",
        deleted_at=_NOW - timedelta(hours=1),
    )
    _insert_user(runtime.admin_engine, users["foreign"], "user", "active")

    scenarios = (
        (
            "ordinary",
            1,
            "authenticated",
            _NOW - timedelta(minutes=10),
            _NOW + timedelta(hours=1),
            _NOW + timedelta(days=1),
            None,
            None,
        ),
        (
            "operator",
            2,
            "authenticated",
            _NOW - timedelta(minutes=10),
            _NOW + timedelta(hours=1),
            _NOW + timedelta(days=1),
            None,
            None,
        ),
        (
            "ordinary",
            3,
            "authenticated",
            _NOW - timedelta(minutes=1),
            _NOW + timedelta(hours=3),
            _NOW + timedelta(days=1),
            None,
            None,
        ),
        (
            "ordinary",
            4,
            "authenticated",
            _NOW - timedelta(minutes=10),
            _NOW + timedelta(hours=1),
            _NOW + timedelta(hours=2),
            None,
            None,
        ),
        (
            "ordinary",
            5,
            "invalid_session",
            _NOW - timedelta(minutes=10),
            _NOW + timedelta(hours=1),
            _NOW + timedelta(days=1),
            _NOW - timedelta(minutes=1),
            "user_logout",
        ),
        (
            "ordinary",
            6,
            "invalid_session",
            _NOW - timedelta(minutes=10),
            _NOW,
            _NOW + timedelta(days=1),
            None,
            None,
        ),
        (
            "ordinary",
            7,
            "invalid_session",
            _NOW - timedelta(minutes=10),
            _NOW,
            _NOW,
            None,
            None,
        ),
        (
            "disabled",
            8,
            "account_unavailable",
            _NOW - timedelta(minutes=10),
            _NOW + timedelta(hours=1),
            _NOW + timedelta(days=1),
            None,
            None,
        ),
        (
            "pending",
            9,
            "deletion_pending",
            _NOW - timedelta(minutes=10),
            _NOW + timedelta(hours=1),
            _NOW + timedelta(days=1),
            None,
            None,
        ),
        (
            "deleted",
            10,
            "account_unavailable",
            _NOW - timedelta(minutes=10),
            _NOW + timedelta(hours=1),
            _NOW + timedelta(days=1),
            None,
            None,
        ),
    )
    tokens: dict[int, tuple[str, bytes, UUID]] = {}
    for (
        user_key,
        marker,
        expected,
        last_seen,
        idle,
        absolute,
        revoked,
        reason,
    ) in scenarios:
        raw = bytes([marker]) * 32
        wire_token, digest = _token(raw)
        session_id = UUID(int=marker)
        _insert_session(
            runtime.admin_engine,
            session_id=session_id,
            user_id=users[user_key],
            digest=digest,
            last_seen_at=last_seen,
            idle_expires_at=idle,
            absolute_expires_at=absolute,
            revoked_at=revoked,
            revocation_reason=reason,
        )
        service, auth_factory = _service(codec, factories, UUID(int=1000 + marker))
        _assert_resolution(service, wire_token, expected, UUID(int=2000 + marker))
        if expected == "authenticated":
            if len(auth_factory.instances) != 1:
                raise _AcceptanceFailure()
            instance = auth_factory.instances[0]
            if instance.commits != 1 or instance.rollbacks != 0:
                raise _AcceptanceFailure()
        elif auth_factory.instances:
            raise _AcceptanceFailure()
        tokens[marker] = (wire_token, digest, session_id)

    with runtime.admin_engine.connect() as connection:
        persisted = connection.execute(
            text(
                "SELECT last_seen_at, idle_expires_at FROM gmi.application_sessions "
                "WHERE session_id = :session_id"
            ),
            {"session_id": UUID(int=1)},
        ).one()
        if persisted != (_NOW, _NOW + timedelta(hours=12)):
            raise _AcceptanceFailure()
        coalesced = connection.execute(
            text(
                "SELECT last_seen_at, idle_expires_at FROM gmi.application_sessions "
                "WHERE session_id = :session_id"
            ),
            {"session_id": UUID(int=3)},
        ).one()
        if coalesced != (_NOW - timedelta(minutes=1), _NOW + timedelta(hours=3)):
            raise _AcceptanceFailure()
        ceiling = connection.execute(
            text(
                "SELECT idle_expires_at FROM gmi.application_sessions "
                "WHERE session_id = :session_id"
            ),
            {"session_id": UUID(int=4)},
        ).scalar_one()
        if ceiling != _NOW + timedelta(hours=2):
            raise _AcceptanceFailure()
        audit_rows = tuple(
            connection.execute(
                text(
                    "SELECT event_name, provider_alias, application_session_id "
                    "FROM gmi.security_audit_events ORDER BY occurred_at, "
                    "security_audit_event_id"
                )
            )
        )
        if len(audit_rows) != 3 or any(
            row[0] != "session_touched" or row[1] != "auth0" for row in audit_rows
        ):
            raise _AcceptanceFailure()
        if UUID(int=3) in {row[2] for row in audit_rows}:
            raise _AcceptanceFailure()
        raw_values = [bytes([marker]) * 32 for marker in range(1, 11)] + [_KEY]
        raw_count = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM gmi.application_sessions "
                    "WHERE session_token_hash = ANY(CAST(:values AS bytea[]))"
                ),
                {"values": raw_values},
            ).scalar_one()
        )
        if raw_count:
            raise _AcceptanceFailure()

    bootstrap_raw = bytes(range(32))
    bootstrap_token, bootstrap_digest = _token(bootstrap_raw)
    bootstrap_session = UUID(int=30)
    _insert_session(
        runtime.admin_engine,
        session_id=bootstrap_session,
        user_id=users["ordinary"],
        digest=bootstrap_digest,
        last_seen_at=_NOW - timedelta(minutes=10),
        idle_expires_at=_NOW + timedelta(hours=1),
        absolute_expires_at=_NOW + timedelta(days=1),
    )
    bootstrap_pre_auth_factory = _PreAuthFactory(factories.pre_auth)
    bootstrap_auth_factory = _AuthFactory(factories.auth)
    bootstrap_current_service, _ = _service(
        codec,
        factories,
        UUID(int=1030),
        auth_factory=bootstrap_auth_factory,
        pre_auth_factory=bootstrap_pre_auth_factory,
    )
    bootstrap_service = SessionCsrfBootstrapService(
        bootstrap_current_service,
        csrf_keyring=CsrfHmacKeyring(
            active_key_id="csrf_1",
            active_key_bytes=b"\x02" * 32,
        ),
    )
    bootstrap = bootstrap_service.bootstrap(
        bootstrap_token,
        correlation_id=UUID(int=2030),
    )
    expected_csrf_hmac = bytes.fromhex(
        "521b048d493a0bbcb14d34d2fc90997d1d49d3d1b39fc99c3ea4038530a5f5ea"
    )
    expected_csrf_token = "c1.csrf_1.UhsEjUk6C7yxTTTS_JCZfR1J09Gzn8mcPqQDhTCl9eo"
    if (
        bootstrap.session_resolution.outcome != "authenticated"
        or bootstrap.session_resolution.cookie_disposition != "retain_cookie"
        or bootstrap.session_resolution.context is None
        or bootstrap.csrf_token != expected_csrf_token
        or bootstrap_pre_auth_factory.calls != 1
        or len(bootstrap_auth_factory.instances) != 1
    ):
        raise _AcceptanceFailure()
    bootstrap_uow = bootstrap_auth_factory.instances[0]
    if bootstrap_uow.commits != 1 or bootstrap_uow.rollbacks != 0:
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        persisted_bootstrap = connection.execute(
            text(
                "SELECT last_seen_at, idle_expires_at, revocation_reason "
                "FROM gmi.application_sessions WHERE session_id = :session_id"
            ),
            {"session_id": bootstrap_session},
        ).one()
        if persisted_bootstrap != (_NOW, _NOW + timedelta(hours=12), None):
            raise _AcceptanceFailure()
        bootstrap_audit = tuple(
            tuple(row)
            for row in connection.execute(
                text(
                    "SELECT event_name, outcome, reason_code, provider_alias "
                    "FROM gmi.security_audit_events "
                    "WHERE application_session_id = :session_id"
                ),
                {"session_id": bootstrap_session},
            )
        )
        if bootstrap_audit != (("session_touched", "succeeded", None, "auth0"),):
            raise _AcceptanceFailure()
        audit_vocabulary = tuple(
            tuple(row)
            for row in connection.execute(
                text(
                    "SELECT DISTINCT event_name, reason_code "
                    "FROM gmi.security_audit_events "
                    "ORDER BY event_name, reason_code NULLS FIRST"
                )
            )
        )
        if audit_vocabulary != (("session_touched", None),):
            raise _AcceptanceFailure()
    _assert_material_absent_from_database(
        runtime.admin_engine,
        forbidden_bytes=(bootstrap_raw, b"\x02" * 32, expected_csrf_hmac),
        forbidden_text=(bootstrap_token, expected_csrf_token, "csrf_1"),
    )

    mutation_audit_before: int
    with runtime.admin_engine.connect() as connection:
        mutation_audit_before = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM gmi.security_audit_events "
                    "WHERE application_session_id = :session_id"
                ),
                {"session_id": bootstrap_session},
            ).scalar_one()
        )

    def mutation_request(
        *,
        origin: str | None = "https://app.example.test",
        csrf_token: str = expected_csrf_token,
        session_cookie: str | None = bootstrap_token,
        correlation_id: UUID = UUID(int=12030),
    ) -> SessionMutationRequestMetadata:
        return SessionMutationRequestMetadata(
            method="POST",
            origin=origin,
            referer=None,
            sec_fetch_site="same-origin",
            content_type="application/json",
            csrf_token=csrf_token,
            session_cookie=session_cookie,
            correlation_id=correlation_id,
        )

    def mutation_guard(
        *,
        pre_auth_factory: _PreAuthFactory,
        auth_factory: _AuthFactory,
        csrf_keyring: CsrfHmacKeyring | None = None,
        clock_calls: list[str],
        event_id: UUID,
    ) -> SessionMutationGuard:
        current, _ = _service(
            codec,
            factories,
            event_id,
            auth_factory=auth_factory,
            pre_auth_factory=pre_auth_factory,
        )

        def guard_clock() -> datetime:
            clock_calls.append("clock")
            return _NOW

        return SessionMutationGuard(
            current,
            csrf_keyring=csrf_keyring
            or CsrfHmacKeyring(
                active_key_id="csrf_1",
                active_key_bytes=b"\x02" * 32,
            ),
            expected_origin="https://app.example.test",
            clock=guard_clock,
        )

    mutation_pre_auth = _PreAuthFactory(factories.pre_auth)
    mutation_auth = _AuthFactory(factories.auth)
    mutation_clock: list[str] = []
    authorized = mutation_guard(
        pre_auth_factory=mutation_pre_auth,
        auth_factory=mutation_auth,
        clock_calls=mutation_clock,
        event_id=UUID(int=11030),
    ).authorize(mutation_request())
    if (
        authorized.outcome != "authorized"
        or authorized.cookie_disposition != "retain_cookie"
        or authorized.context is None
        or authorized.context.session_id != bootstrap_session
        or mutation_pre_auth.calls != 1
        or len(mutation_auth.instances) != 1
        or mutation_clock != ["clock"]
    ):
        raise _AcceptanceFailure()
    mutation_uow = mutation_auth.instances[0]
    if mutation_uow.commits != 1 or mutation_uow.rollbacks != 0:
        raise _AcceptanceFailure()

    preflight_pre_auth = _PreAuthFactory(factories.pre_auth)
    preflight_auth = _AuthFactory(factories.auth)
    preflight_clock: list[str] = []
    preflight = mutation_guard(
        pre_auth_factory=preflight_pre_auth,
        auth_factory=preflight_auth,
        clock_calls=preflight_clock,
        event_id=UUID(int=11031),
    ).authorize(mutation_request(origin="https://foreign.example.test"))
    if (
        preflight.outcome != "rejected"
        or preflight.cookie_disposition != "no_cookie_action"
        or preflight.context is not None
        or preflight_pre_auth.calls != 0
        or preflight_auth.instances
        or preflight_clock
    ):
        raise _AcceptanceFailure()

    for cookie, expected_outcome, expected_cookie in (
        (None, "anonymous", "no_cookie_action"),
        ("malformed-selected-cookie", "invalid_session", "clear_cookie"),
    ):
        non_auth_pre_auth = _PreAuthFactory(factories.pre_auth)
        non_auth_auth = _AuthFactory(factories.auth)
        non_auth_clock: list[str] = []
        non_auth = mutation_guard(
            pre_auth_factory=non_auth_pre_auth,
            auth_factory=non_auth_auth,
            clock_calls=non_auth_clock,
            event_id=UUID(int=11032),
        ).authorize(mutation_request(session_cookie=cookie))
        if (
            non_auth.outcome != expected_outcome
            or non_auth.cookie_disposition != expected_cookie
            or non_auth.context is not None
            or non_auth_pre_auth.calls != 0
            or non_auth_auth.instances
            or non_auth_clock
        ):
            raise _AcceptanceFailure()

    for marker, expected_outcome, expected_cookie in (
        (5, "invalid_session", "clear_cookie"),
        (6, "invalid_session", "clear_cookie"),
        (7, "invalid_session", "clear_cookie"),
        (8, "account_unavailable", "clear_cookie"),
        (9, "deletion_pending", "clear_cookie"),
        (10, "account_unavailable", "clear_cookie"),
    ):
        state_token, _digest, _session_id = tokens[marker]
        state_pre_auth = _PreAuthFactory(factories.pre_auth)
        state_auth = _AuthFactory(factories.auth)
        state_clock: list[str] = []
        state = mutation_guard(
            pre_auth_factory=state_pre_auth,
            auth_factory=state_auth,
            clock_calls=state_clock,
            event_id=UUID(int=11100 + marker),
        ).authorize(
            mutation_request(
                session_cookie=state_token,
                correlation_id=UUID(int=12100 + marker),
            )
        )
        if (
            state.outcome != expected_outcome
            or state.cookie_disposition != expected_cookie
            or state.context is not None
            or state_pre_auth.calls != 1
            or state_auth.instances
            or state_clock
        ):
            raise _AcceptanceFailure()

    def unavailable_pre_auth() -> PostgresqlPreAuthPersistenceUnitOfWork:
        raise RuntimeError("synthetic unavailable pre-auth")

    unavailable_current = CurrentSessionService(
        codec,
        pre_auth_uow_factory=unavailable_pre_auth,
        auth_uow_factory=lambda: PostgresqlAuthPersistenceUnitOfWork(factories.auth),
        clock=lambda: _NOW,
        uuid_factory=lambda: UUID(int=11200),
    )
    unavailable_clock: list[str] = []

    def unavailable_guard_clock() -> datetime:
        unavailable_clock.append("clock")
        return _NOW

    unavailable = SessionMutationGuard(
        unavailable_current,
        csrf_keyring=CsrfHmacKeyring(
            active_key_id="csrf_1",
            active_key_bytes=b"\x02" * 32,
        ),
        expected_origin="https://app.example.test",
        clock=unavailable_guard_clock,
    ).authorize(mutation_request(correlation_id=UUID(int=12200)))
    if (
        unavailable.outcome != "service_unavailable"
        or unavailable.cookie_disposition != "retain_cookie"
        or unavailable.context is not None
        or unavailable_clock
    ):
        raise _AcceptanceFailure()

    other_token, _other_digest, _other_session = tokens[2]
    wrong_bootstrap_service, _ = _service(codec, factories, UUID(int=11300))
    wrong_csrf = (
        SessionCsrfBootstrapService(
            wrong_bootstrap_service,
            csrf_keyring=CsrfHmacKeyring(
                active_key_id="csrf_1",
                active_key_bytes=b"\x02" * 32,
            ),
        )
        .bootstrap(other_token, correlation_id=UUID(int=12300))
        .csrf_token
    )
    if wrong_csrf is None:
        raise _AcceptanceFailure()

    expired_keyring = CsrfHmacKeyring(
        active_key_id="new",
        active_key_bytes=b"n" * 32,
        retiring_keys=(("csrf_1", b"\x02" * 32, _NOW - timedelta(days=31)),),
    )
    for csrf_value, selected_keyring in (
        ("x" * len(expected_csrf_token), None),
        (wrong_csrf, None),
        (expected_csrf_token, expired_keyring),
    ):
        denied_pre_auth = _PreAuthFactory(factories.pre_auth)
        denied_auth = _AuthFactory(factories.auth)
        denied_clock: list[str] = []
        denied = mutation_guard(
            pre_auth_factory=denied_pre_auth,
            auth_factory=denied_auth,
            csrf_keyring=selected_keyring,
            clock_calls=denied_clock,
            event_id=UUID(int=11400 + len(denied_auth.instances)),
        ).authorize(mutation_request(csrf_token=csrf_value))
        if (
            denied.outcome != "rejected"
            or denied.cookie_disposition != "retain_cookie"
            or denied.context is not None
            or denied_pre_auth.calls != 1
            or len(denied_auth.instances) != 1
            or denied_clock != ["clock"]
            or denied_auth.instances[0].commits != 1
            or denied_auth.instances[0].rollbacks != 0
        ):
            raise _AcceptanceFailure()

    with runtime.admin_engine.connect() as connection:
        mutation_audit_after = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM gmi.security_audit_events "
                    "WHERE application_session_id = :session_id"
                ),
                {"session_id": bootstrap_session},
            ).scalar_one()
        )
    if mutation_audit_after != mutation_audit_before:
        raise _AcceptanceFailure()
    _assert_material_absent_from_database(
        runtime.admin_engine,
        forbidden_bytes=(
            bootstrap_raw,
            b"\x02" * 32,
            expected_csrf_hmac,
        ),
        forbidden_text=(
            bootstrap_token,
            expected_csrf_token,
            wrong_csrf,
            "csrf_1",
        ),
    )

    for marker in (5, 6, 7, 8, 9, 10):
        invalid_token, _digest, _session_id = tokens[marker]
        invalid_service, invalid_auth_factory = _service(
            codec,
            factories,
            UUID(int=6000 + marker),
        )
        invalid_bootstrap = SessionCsrfBootstrapService(
            invalid_service,
            csrf_keyring=CsrfHmacKeyring(
                active_key_id="csrf_1",
                active_key_bytes=b"\x02" * 32,
            ),
        ).bootstrap(
            invalid_token,
            correlation_id=UUID(int=7000 + marker),
        )
        if invalid_bootstrap.csrf_token is not None or invalid_auth_factory.instances:
            raise _AcceptanceFailure()

    race_token, race_digest = _token(b"r" * 32)
    race_session = UUID(int=20)
    _insert_session(
        runtime.admin_engine,
        session_id=race_session,
        user_id=users["ordinary"],
        digest=race_digest,
        last_seen_at=_NOW - timedelta(minutes=10),
        idle_expires_at=_NOW + timedelta(hours=1),
        absolute_expires_at=_NOW + timedelta(days=1),
    )

    def revoke_race() -> None:
        with runtime.admin_engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions SET revoked_at = :observed, "
                    "revocation_reason = 'user_logout' WHERE session_id = :session_id"
                ),
                {"observed": _NOW, "session_id": race_session},
            )

    race_factory = _AuthFactory(factories.auth, before_first=revoke_race)
    race_service, _ = _service(
        codec,
        factories,
        UUID(int=3020),
        auth_factory=race_factory,
    )
    _assert_resolution(race_service, race_token, "invalid_session", UUID(int=4020))
    if len(race_factory.instances) != 1:
        raise _AcceptanceFailure()
    race_uow = race_factory.instances[0]
    if race_uow.rollbacks != 1 or race_uow.commits != 0:
        raise _AcceptanceFailure()

    collision_token, collision_digest = _token(b"c" * 32)
    collision_session = UUID(int=21)
    _insert_session(
        runtime.admin_engine,
        session_id=collision_session,
        user_id=users["ordinary"],
        digest=collision_digest,
        last_seen_at=_NOW - timedelta(minutes=10),
        idle_expires_at=_NOW + timedelta(hours=1),
        absolute_expires_at=_NOW + timedelta(days=1),
    )
    collision_service, collision_factory = _service(
        codec,
        factories,
        UUID(int=1001),
    )
    _assert_resolution(
        collision_service,
        collision_token,
        "service_unavailable",
        UUID(int=4021),
    )
    if len(collision_factory.instances) != 1:
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        collision_state = connection.execute(
            text(
                "SELECT last_seen_at, idle_expires_at FROM gmi.application_sessions "
                "WHERE session_id = :session_id"
            ),
            {"session_id": collision_session},
        ).one()
        if collision_state != (
            _NOW - timedelta(minutes=10),
            _NOW + timedelta(hours=1),
        ):
            raise _AcceptanceFailure()

    bootstrap_race_token, bootstrap_race_digest = _token(b"b" * 32)
    bootstrap_race_session = UUID(int=40)
    _insert_session(
        runtime.admin_engine,
        session_id=bootstrap_race_session,
        user_id=users["ordinary"],
        digest=bootstrap_race_digest,
        last_seen_at=_NOW - timedelta(minutes=10),
        idle_expires_at=_NOW + timedelta(hours=1),
        absolute_expires_at=_NOW + timedelta(days=1),
    )

    def revoke_bootstrap_race() -> None:
        with runtime.admin_engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions SET revoked_at = :observed, "
                    "revocation_reason = 'user_logout' WHERE session_id = :session_id"
                ),
                {"observed": _NOW, "session_id": bootstrap_race_session},
            )

    bootstrap_race_pre_auth = _PreAuthFactory(factories.pre_auth)
    bootstrap_race_auth = _AuthFactory(
        factories.auth,
        before_first=revoke_bootstrap_race,
    )
    bootstrap_race_current, _ = _service(
        codec,
        factories,
        UUID(int=8040),
        auth_factory=bootstrap_race_auth,
        pre_auth_factory=bootstrap_race_pre_auth,
    )
    bootstrap_race = SessionCsrfBootstrapService(
        bootstrap_race_current,
        csrf_keyring=CsrfHmacKeyring(
            active_key_id="csrf_1",
            active_key_bytes=b"\x02" * 32,
        ),
    ).bootstrap(
        bootstrap_race_token,
        correlation_id=UUID(int=9040),
    )
    if (
        bootstrap_race.session_resolution.outcome != "invalid_session"
        or bootstrap_race.session_resolution.cookie_disposition != "clear_cookie"
        or bootstrap_race.csrf_token is not None
        or bootstrap_race_pre_auth.calls != 1
        or len(bootstrap_race_auth.instances) != 1
        or bootstrap_race_auth.instances[0].rollbacks != 1
        or bootstrap_race_auth.instances[0].commits != 0
    ):
        raise _AcceptanceFailure()

    bootstrap_collision_token, bootstrap_collision_digest = _token(b"z" * 32)
    bootstrap_collision_session = UUID(int=41)
    _insert_session(
        runtime.admin_engine,
        session_id=bootstrap_collision_session,
        user_id=users["ordinary"],
        digest=bootstrap_collision_digest,
        last_seen_at=_NOW - timedelta(minutes=10),
        idle_expires_at=_NOW + timedelta(hours=1),
        absolute_expires_at=_NOW + timedelta(days=1),
    )
    bootstrap_collision_pre_auth = _PreAuthFactory(factories.pre_auth)
    bootstrap_collision_auth = _AuthFactory(factories.auth)
    bootstrap_collision_current, _ = _service(
        codec,
        factories,
        UUID(int=1001),
        auth_factory=bootstrap_collision_auth,
        pre_auth_factory=bootstrap_collision_pre_auth,
    )
    bootstrap_collision = SessionCsrfBootstrapService(
        bootstrap_collision_current,
        csrf_keyring=CsrfHmacKeyring(
            active_key_id="csrf_1",
            active_key_bytes=b"\x02" * 32,
        ),
    ).bootstrap(
        bootstrap_collision_token,
        correlation_id=UUID(int=9041),
    )
    if (
        bootstrap_collision.session_resolution.outcome != "service_unavailable"
        or bootstrap_collision.session_resolution.cookie_disposition != "retain_cookie"
        or bootstrap_collision.csrf_token is not None
        or bootstrap_collision_pre_auth.calls != 1
        or len(bootstrap_collision_auth.instances) != 1
        or bootstrap_collision_auth.instances[0].commits != 0
    ):
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        bootstrap_collision_state = connection.execute(
            text(
                "SELECT last_seen_at, idle_expires_at FROM gmi.application_sessions "
                "WHERE session_id = :session_id"
            ),
            {"session_id": bootstrap_collision_session},
        ).one()
        if bootstrap_collision_state != (
            _NOW - timedelta(minutes=10),
            _NOW + timedelta(hours=1),
        ):
            raise _AcceptanceFailure()

    _, foreign_digest, foreign_session = tokens[2]
    mismatch_uow = PostgresqlAuthPersistenceUnitOfWork(factories.auth)
    with mismatch_uow:
        mismatch = mismatch_uow.gateway.touch_current_application_session(
            CurrentApplicationSessionTouchRequest(
                expected_user_id=users["foreign"],
                current_session_id=foreign_session,
                current_session_token_hash=foreign_digest,
                user_session_set_lock_key=-7568818703673959662,
                observed_at=_NOW,
                session_touched_event_id=UUID(int=5000),
                correlation_id=UUID(int=5001),
            )
        )
        if mismatch.outcome != "unavailable":
            raise _AcceptanceFailure()
        mismatch_uow.rollback()

    if runtime.authenticated_engine is None:
        raise _AcceptanceFailure()
    try:
        with runtime.authenticated_engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions SET last_seen_at = :observed "
                    "WHERE session_id = :session_id"
                ),
                {"observed": _NOW, "session_id": UUID(int=1)},
            )
    except SQLAlchemyError:
        pass
    else:
        raise _AcceptanceFailure()


def _verify_rotation_matrix(
    runtime: _Runtime,
    base_codec: ApplicationSessionTokenCodec,
) -> None:
    if runtime.factories is None:
        raise _AcceptanceFailure()
    factories = runtime.factories
    users = {
        name: UUID(int=500000 + marker)
        for marker, name in enumerate(
            (
                "success",
                "later_touch",
                "digest_collision",
                "event_collision",
                "counter_ceiling",
                "lifecycle",
                "malformed",
                "commit_before",
                "commit_after",
                "close_after",
                "concurrent",
            ),
            start=1,
        )
    }
    for user_id in users.values():
        _insert_user(runtime.admin_engine, user_id, "user", "active")

    def insert_rotation_session(
        name: str,
        marker: int,
        raw: bytes,
    ) -> tuple[str, bytes, UUID]:
        token, digest = _token(raw)
        session_id = UUID(int=510000 + marker)
        _insert_session(
            runtime.admin_engine,
            session_id=session_id,
            user_id=users[name],
            digest=digest,
            created_at=_NOW - timedelta(days=1),
            last_seen_at=_NOW - timedelta(minutes=10),
            idle_expires_at=_NOW + timedelta(hours=1),
            absolute_expires_at=_NOW + timedelta(days=1),
        )
        return token, digest, session_id

    def rotating_codec(raw: bytes) -> ApplicationSessionTokenCodec:
        return ApplicationSessionTokenCodec(
            SessionHmacKeyring(active_key_id="key_1", active_key_bytes=_KEY),
            entropy=lambda: raw,
        )

    success_old_raw = b"A" * 32
    success_new_raw = b"B" * 32
    success_token, success_old_digest, success_session = insert_rotation_session(
        "success",
        1,
        success_old_raw,
    )
    success_csrf = _bootstrap_csrf_token(
        base_codec,
        factories,
        success_token,
        event_id=UUID(int=520001),
        correlation_id=UUID(int=530001),
    )
    success_rotation_factory = _RotationAuthFactory(factories.auth)
    success = _rotation_run(
        rotating_codec(success_new_raw),
        factories,
        session_cookie=success_token,
        csrf_token=success_csrf,
        touch_event_id=UUID(int=520002),
        rotation_event_id=UUID(int=520003),
        correlation_id=UUID(int=530002),
        rotation_auth_factory=success_rotation_factory,
    )
    if (
        success.result.outcome != "rotated"
        or success.result.cookie_action != "replace_cookie"
        or success.result.context is None
        or success.result.replacement_intent is None
        or success.result.context.user_id != users["success"]
        or success.result.context.session_id != success_session
        or success.result.context.created_at != _NOW - timedelta(days=1)
        or success.result.context.last_seen_at != _NOW
        or success.result.context.idle_expires_at != _NOW + timedelta(hours=12)
        or success.result.context.absolute_expires_at != _NOW + timedelta(days=1)
        or success.resolve_calls != 1
        or success.guard_pre_auth_factory.calls != 1
        or len(success.guard_auth_factory.instances) != 1
        or success.event_calls != 1
        or success.rotation_auth_factory.calls != 1
        or len(success.rotation_auth_factory.instances) != 1
    ):
        raise _AcceptanceFailure()
    success_uow = success.rotation_auth_factory.instances[0]
    if (
        success_uow.gateway_accesses != 1
        or success_uow.gateway_wrapper is None
        or success_uow.gateway_wrapper.calls != 1
        or success_uow.commits != 1
        or success_uow.rollbacks != 0
    ):
        raise _AcceptanceFailure()
    success_request = success_uow.gateway_wrapper.requests[0]
    success_new_digest = success_request.new_session_token_hash
    if (
        success_request.expected_user_id != users["success"]
        or success_request.current_session_id != success_session
        or success_request.current_session_token_hash != success_old_digest
        or success_new_digest == success_old_digest
        or success_request.observed_at != _NOW
        or success_request.session_rotated_event_id != UUID(int=520003)
        or success_request.correlation_id != UUID(int=530002)
        or dict(success_request.safe_client_metadata)
        != {
            "client_kind": "browser",
            "browser_family": "edge",
            "operating_system_family": "windows",
        }
    ):
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        persisted = tuple(
            connection.execute(
                text(
                    "SELECT user_id, session_id, session_token_hash, created_at, "
                    "last_seen_at, idle_expires_at, absolute_expires_at, "
                    "rotation_counter, safe_client_metadata "
                    "FROM gmi.application_sessions WHERE session_id = :session_id"
                ),
                {"session_id": success_session},
            ).one()
        )
        if (
            persisted[0] != users["success"]
            or persisted[1] != success_session
            or bytes(persisted[2]) != success_new_digest
            or persisted[3] != _NOW - timedelta(days=1)
            or persisted[4] != _NOW
            or persisted[5] != _NOW + timedelta(hours=12)
            or persisted[6] != _NOW + timedelta(days=1)
            or persisted[7] != 1
            or persisted[8]
            != {
                "client_kind": "browser",
                "browser_family": "edge",
                "operating_system_family": "windows",
            }
        ):
            raise _AcceptanceFailure()
        rotated_audit = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM gmi.security_audit_events "
                    "WHERE application_session_id = :session_id "
                    "AND event_name = 'session_rotated'"
                ),
                {"session_id": success_session},
            ).scalar_one()
        )
        if rotated_audit != 1:
            raise _AcceptanceFailure()

    old_probe, _ = _service(base_codec, factories, UUID(int=520004))
    old_result = old_probe.resolve(success_token, correlation_id=UUID(int=530004))
    if (
        old_result.outcome != "invalid_session"
        or old_result.cookie_disposition != "clear_cookie"
    ):
        raise _AcceptanceFailure()
    replacement = success.result.replacement_intent
    new_probe, _ = _service(base_codec, factories, UUID(int=520005))
    new_result = new_probe.resolve(
        replacement.session_cookie_value,
        correlation_id=UUID(int=530005),
    )
    if (
        new_result.outcome != "authenticated"
        or new_result.context is None
        or new_result.context.session_id != success_session
    ):
        raise _AcceptanceFailure()
    new_guard_current, _ = _service(base_codec, factories, UUID(int=520006))
    new_guard = SessionMutationGuard(
        new_guard_current,
        csrf_keyring=CsrfHmacKeyring(
            active_key_id="csrf_1",
            active_key_bytes=b"\x02" * 32,
        ),
        expected_origin="https://app.example.test",
        clock=lambda: _NOW,
    )
    new_authorization = new_guard.authorize(
        SessionMutationRequestMetadata(
            method="POST",
            origin="https://app.example.test",
            referer=None,
            sec_fetch_site="same-origin",
            content_type="application/json",
            csrf_token=replacement.csrf_token,
            session_cookie=replacement.session_cookie_value,
            correlation_id=UUID(int=530006),
        )
    )
    if new_authorization.outcome != "authorized":
        raise _AcceptanceFailure()
    _assert_material_absent_from_database(
        runtime.admin_engine,
        forbidden_bytes=(
            success_old_raw,
            success_new_raw,
            b"\x02" * 32,
        ),
        forbidden_text=(
            success_token,
            replacement.session_cookie_value,
            success_csrf,
            replacement.csrf_token,
            "csrf_1",
        ),
    )

    later_token, later_digest, later_session = insert_rotation_session(
        "later_touch",
        2,
        b"C" * 32,
    )
    later_csrf = _bootstrap_csrf_token(
        base_codec,
        factories,
        later_token,
        event_id=UUID(int=520020),
        correlation_id=UUID(int=530020),
    )

    def later_lawful_touch() -> None:
        with runtime.admin_engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions "
                    "SET last_seen_at = :last_seen, idle_expires_at = :idle "
                    "WHERE session_id = :session_id"
                ),
                {
                    "last_seen": _NOW + timedelta(minutes=1),
                    "idle": _NOW + timedelta(hours=13),
                    "session_id": later_session,
                },
            )

    later_factory = _RotationAuthFactory(
        factories.auth,
        before_first=later_lawful_touch,
    )
    later = _rotation_run(
        rotating_codec(b"D" * 32),
        factories,
        session_cookie=later_token,
        csrf_token=later_csrf,
        touch_event_id=UUID(int=520021),
        rotation_event_id=UUID(int=520022),
        correlation_id=UUID(int=530021),
        rotation_auth_factory=later_factory,
    )
    if (
        later.result.outcome != "service_unavailable"
        or later.result.cookie_action != "retain_cookie"
        or later.result.context is not None
        or later.result.replacement_intent is not None
        or later.resolve_calls != 1
        or later_factory.calls != 1
        or later_factory.instances[0].rollbacks != 1
        or later_factory.instances[0].commits != 0
    ):
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        retained_digest = bytes(
            connection.execute(
                text(
                    "SELECT session_token_hash FROM gmi.application_sessions "
                    "WHERE session_id = :session_id"
                ),
                {"session_id": later_session},
            ).scalar_one()
        )
        if retained_digest != later_digest:
            raise _AcceptanceFailure()

    collision_token, collision_old_digest, collision_session = insert_rotation_session(
        "digest_collision", 3, b"E" * 32
    )
    collision_new_token, collision_new_digest = _token(b"F" * 32)
    del collision_new_token
    _insert_session(
        runtime.admin_engine,
        session_id=UUID(int=510103),
        user_id=users["digest_collision"],
        digest=collision_new_digest,
        last_seen_at=_NOW - timedelta(minutes=5),
        idle_expires_at=_NOW + timedelta(hours=2),
        absolute_expires_at=_NOW + timedelta(days=1),
    )
    collision_csrf = _bootstrap_csrf_token(
        base_codec,
        factories,
        collision_token,
        event_id=UUID(int=520030),
        correlation_id=UUID(int=530030),
    )
    collision_factory = _RotationAuthFactory(factories.auth)
    collision = _rotation_run(
        rotating_codec(b"F" * 32),
        factories,
        session_cookie=collision_token,
        csrf_token=collision_csrf,
        touch_event_id=UUID(int=520031),
        rotation_event_id=UUID(int=520032),
        correlation_id=UUID(int=530031),
        rotation_auth_factory=collision_factory,
    )
    if (
        collision.result.outcome != "service_unavailable"
        or collision.result.cookie_action != "retain_cookie"
        or collision.result.replacement_intent is not None
        or collision_factory.instances[0].rollbacks != 0
    ):
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        if (
            bytes(
                connection.execute(
                    text(
                        "SELECT session_token_hash FROM gmi.application_sessions "
                        "WHERE session_id = :session_id"
                    ),
                    {"session_id": collision_session},
                ).scalar_one()
            )
            != collision_old_digest
        ):
            raise _AcceptanceFailure()

    event_token, event_old_digest, event_session = insert_rotation_session(
        "event_collision",
        4,
        b"G" * 32,
    )
    repeated_event_id = UUID(int=520040)
    event_csrf = _bootstrap_csrf_token(
        base_codec,
        factories,
        event_token,
        event_id=repeated_event_id,
        correlation_id=UUID(int=530040),
    )
    event_factory = _RotationAuthFactory(factories.auth)
    event_collision = _rotation_run(
        rotating_codec(b"H" * 32),
        factories,
        session_cookie=event_token,
        csrf_token=event_csrf,
        touch_event_id=UUID(int=520041),
        rotation_event_id=repeated_event_id,
        correlation_id=UUID(int=530041),
        rotation_auth_factory=event_factory,
    )
    if (
        event_collision.result.outcome != "service_unavailable"
        or event_collision.result.cookie_action != "retain_cookie"
        or event_factory.instances[0].rollbacks != 0
    ):
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        if (
            bytes(
                connection.execute(
                    text(
                        "SELECT session_token_hash FROM gmi.application_sessions "
                        "WHERE session_id = :session_id"
                    ),
                    {"session_id": event_session},
                ).scalar_one()
            )
            != event_old_digest
        ):
            raise _AcceptanceFailure()

    ceiling_token, ceiling_digest, ceiling_session = insert_rotation_session(
        "counter_ceiling",
        5,
        b"I" * 32,
    )
    ceiling_csrf = _bootstrap_csrf_token(
        base_codec,
        factories,
        ceiling_token,
        event_id=UUID(int=520050),
        correlation_id=UUID(int=530050),
    )
    with runtime.admin_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.application_sessions SET rotation_counter = 2147483647 "
                "WHERE session_id = :session_id"
            ),
            {"session_id": ceiling_session},
        )
    ceiling_factory = _RotationAuthFactory(factories.auth)
    ceiling = _rotation_run(
        rotating_codec(b"J" * 32),
        factories,
        session_cookie=ceiling_token,
        csrf_token=ceiling_csrf,
        touch_event_id=UUID(int=520051),
        rotation_event_id=UUID(int=520052),
        correlation_id=UUID(int=530051),
        rotation_auth_factory=ceiling_factory,
    )
    if (
        ceiling.result.outcome != "service_unavailable"
        or ceiling.result.cookie_action != "retain_cookie"
        or ceiling_factory.instances[0].rollbacks != 0
    ):
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        ceiling_state = connection.execute(
            text(
                "SELECT session_token_hash, rotation_counter "
                "FROM gmi.application_sessions WHERE session_id = :session_id"
            ),
            {"session_id": ceiling_session},
        ).one()
        if bytes(ceiling_state[0]) != ceiling_digest or ceiling_state[1] != 2147483647:
            raise _AcceptanceFailure()

    lifecycle_token, _lifecycle_digest, lifecycle_session = insert_rotation_session(
        "lifecycle",
        6,
        b"K" * 32,
    )
    lifecycle_csrf = _bootstrap_csrf_token(
        base_codec,
        factories,
        lifecycle_token,
        event_id=UUID(int=520060),
        correlation_id=UUID(int=530060),
    )
    with runtime.admin_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.application_sessions "
                "SET revoked_at = :observed, revocation_reason = 'user_logout' "
                "WHERE session_id = :session_id"
            ),
            {"observed": _NOW, "session_id": lifecycle_session},
        )
    lifecycle_factory = _RotationAuthFactory(factories.auth)
    lifecycle = _rotation_run(
        rotating_codec(b"L" * 32),
        factories,
        session_cookie=lifecycle_token,
        csrf_token=lifecycle_csrf,
        touch_event_id=UUID(int=520061),
        rotation_event_id=UUID(int=520062),
        correlation_id=UUID(int=530061),
        rotation_auth_factory=lifecycle_factory,
    )
    if (
        lifecycle.result.outcome != "invalid_session"
        or lifecycle.result.cookie_action != "clear_cookie"
        or lifecycle_factory.calls != 0
        or lifecycle.event_calls != 0
    ):
        raise _AcceptanceFailure()

    malformed_token, malformed_digest, malformed_session = insert_rotation_session(
        "malformed",
        7,
        b"M" * 32,
    )
    malformed_csrf = _bootstrap_csrf_token(
        base_codec,
        factories,
        malformed_token,
        event_id=UUID(int=520070),
        correlation_id=UUID(int=530070),
    )
    malformed_factory = _RotationAuthFactory(
        factories.auth,
        transform=lambda _result: object(),
    )
    malformed = _rotation_run(
        rotating_codec(b"N" * 32),
        factories,
        session_cookie=malformed_token,
        csrf_token=malformed_csrf,
        touch_event_id=UUID(int=520071),
        rotation_event_id=UUID(int=520072),
        correlation_id=UUID(int=530071),
        rotation_auth_factory=malformed_factory,
    )
    if (
        malformed.result.outcome != "service_unavailable"
        or malformed.result.cookie_action != "retain_cookie"
        or malformed_factory.instances[0].commits != 0
        or malformed_factory.instances[0].rollbacks != 0
    ):
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        if (
            bytes(
                connection.execute(
                    text(
                        "SELECT session_token_hash FROM gmi.application_sessions "
                        "WHERE session_id = :session_id"
                    ),
                    {"session_id": malformed_session},
                ).scalar_one()
            )
            != malformed_digest
        ):
            raise _AcceptanceFailure()

    for offset, name, commit_mode, close_failure, durable in (
        (80, "commit_before", "raise_before", False, False),
        (90, "commit_after", "raise_after", False, True),
        (100, "close_after", "normal", True, True),
    ):
        old_raw = bytes([offset]) * 32
        new_raw = bytes([offset + 1]) * 32
        token, old_digest, session_id = insert_rotation_session(
            name,
            offset,
            old_raw,
        )
        old_csrf = _bootstrap_csrf_token(
            base_codec,
            factories,
            token,
            event_id=UUID(int=520000 + offset),
            correlation_id=UUID(int=530000 + offset),
        )
        transaction_factory = _RotationAuthFactory(
            factories.auth,
            commit_mode=cast(
                Literal["normal", "raise_before", "raise_after"],
                commit_mode,
            ),
            close_failure=close_failure,
        )
        transaction = _rotation_run(
            rotating_codec(new_raw),
            factories,
            session_cookie=token,
            csrf_token=old_csrf,
            touch_event_id=UUID(int=521000 + offset),
            rotation_event_id=UUID(int=522000 + offset),
            correlation_id=UUID(int=531000 + offset),
            rotation_auth_factory=transaction_factory,
        )
        if (
            transaction.result.outcome != "reauthentication_required"
            or transaction.result.cookie_action != "clear_cookie"
            or transaction.result.context is not None
            or transaction.result.replacement_intent is not None
            or transaction_factory.instances[0].commits != 1
            or transaction_factory.instances[0].rollbacks != 0
            or transaction_factory.instances[0].gateway_wrapper is None
        ):
            raise _AcceptanceFailure()
        attempted_digest = (
            transaction_factory.instances[0]
            .gateway_wrapper.requests[0]
            .new_session_token_hash
        )
        with runtime.admin_engine.connect() as connection:
            persisted_digest = bytes(
                connection.execute(
                    text(
                        "SELECT session_token_hash FROM gmi.application_sessions "
                        "WHERE session_id = :session_id"
                    ),
                    {"session_id": session_id},
                ).scalar_one()
            )
            audit_count = int(
                connection.execute(
                    text(
                        "SELECT count(*) FROM gmi.security_audit_events "
                        "WHERE application_session_id = :session_id "
                        "AND event_name = 'session_rotated'"
                    ),
                    {"session_id": session_id},
                ).scalar_one()
            )
        expected_digest = attempted_digest if durable else old_digest
        if persisted_digest != expected_digest or audit_count != (1 if durable else 0):
            raise _AcceptanceFailure()

    concurrent_token, _concurrent_digest, concurrent_session = insert_rotation_session(
        "concurrent", 110, b"O" * 32
    )
    concurrent_csrf = _bootstrap_csrf_token(
        base_codec,
        factories,
        concurrent_token,
        event_id=UUID(int=520110),
        correlation_id=UUID(int=530110),
    )
    barrier = threading.Barrier(2, timeout=30)
    concurrent_results: list[CurrentSessionRotationResult] = []
    concurrent_errors: list[BaseException] = []

    def concurrent_worker(marker: int, raw: bytes) -> None:
        try:
            selected_codec = rotating_codec(raw)
            current, _ = _service(
                selected_codec,
                factories,
                UUID(int=521100 + marker),
            )
            guard = SessionMutationGuard(
                current,
                csrf_keyring=CsrfHmacKeyring(
                    active_key_id="csrf_1",
                    active_key_bytes=b"\x02" * 32,
                ),
                expected_origin="https://app.example.test",
                clock=lambda: _NOW,
            )
            rotation_factory = _RotationAuthFactory(
                factories.auth,
                barrier=barrier,
            )
            service = CurrentSessionRotationService(
                guard,
                token_codec=selected_codec,
                auth_uow_factory=rotation_factory,
                uuid_factory=lambda: UUID(int=522100 + marker),
            )
            concurrent_results.append(
                service.rotate_current_session(
                    SessionMutationRequestMetadata(
                        method="POST",
                        origin="https://app.example.test",
                        referer=None,
                        sec_fetch_site="same-origin",
                        content_type="application/json",
                        csrf_token=concurrent_csrf,
                        session_cookie=concurrent_token,
                        correlation_id=UUID(int=532100 + marker),
                    ),
                    client_metadata=SafeBrowserClientMetadata("chrome", "linux"),
                )
            )
        except BaseException as error:
            concurrent_errors.append(error)

    threads = (
        threading.Thread(target=concurrent_worker, args=(1, b"P" * 32)),
        threading.Thread(target=concurrent_worker, args=(2, b"Q" * 32)),
    )
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=45)
    if (
        any(thread.is_alive() for thread in threads)
        or concurrent_errors
        or len(concurrent_results) != 2
        or sum(result.outcome == "rotated" for result in concurrent_results) != 1
        or sum(
            result.outcome == "service_unavailable"
            and result.cookie_action == "retain_cookie"
            and result.context is None
            and result.replacement_intent is None
            for result in concurrent_results
        )
        != 1
    ):
        raise _AcceptanceFailure()
    concurrent_probe, _ = _service(base_codec, factories, UUID(int=523110))
    concurrent_old = concurrent_probe.resolve(
        concurrent_token,
        correlation_id=UUID(int=533110),
    )
    if (
        concurrent_old.outcome != "invalid_session"
        or concurrent_old.cookie_disposition != "clear_cookie"
    ):
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        concurrent_audit = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM gmi.security_audit_events "
                    "WHERE application_session_id = :session_id "
                    "AND event_name = 'session_rotated'"
                ),
                {"session_id": concurrent_session},
            ).scalar_one()
        )
        if concurrent_audit != 1:
            raise _AcceptanceFailure()

    with runtime.admin_engine.connect() as connection:
        unsafe_audit = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM gmi.security_audit_events AS audit "
                    "WHERE CAST(to_jsonb(audit) AS text) "
                    "ILIKE ANY(CAST(:markers AS text[]))"
                ),
                {"markers": ["%cookie%", "%user-agent%", "%127.0.0.1%"]},
            ).scalar_one()
        )
        if unsafe_audit:
            raise _AcceptanceFailure()


def _verify_inventory_matrix(
    runtime: _Runtime,
    codec: ApplicationSessionTokenCodec,
) -> None:
    if runtime.factories is None:
        raise _AcceptanceFailure()
    factories = runtime.factories
    observed_at = _NOW + timedelta(minutes=1)
    users = {
        "one": UUID(int=200001),
        "ten": UUID(int=200002),
        "eleven": UUID(int=200003),
        "isolation": UUID(int=200004),
        "foreign": UUID(int=200005),
        "advance": UUID(int=200006),
        "future": UUID(int=200007),
        "revoked_race": UUID(int=200008),
        "expiry_race": UUID(int=200009),
        "duplicate": UUID(int=200010),
        "invalid_clock": UUID(int=200011),
        "unavailable": UUID(int=200012),
        "disabled": UUID(int=200013),
        "pending": UUID(int=200014),
        "parity": UUID(int=200015),
    }
    for name, user_id in users.items():
        status = (
            "disabled"
            if name == "disabled"
            else "deletion_pending"
            if name == "pending"
            else "active"
        )
        _insert_user(runtime.admin_engine, user_id, "user", status)

    def insert_session(
        user_id: UUID,
        marker: int,
        *,
        created_at: datetime | None = None,
        last_seen_at: datetime | None = None,
        browser_family: str | None = "chrome",
        operating_system_family: str | None = "windows",
    ) -> tuple[str, bytes, UUID, bytes]:
        raw = marker.to_bytes(2, "big") * 16
        token, digest = _token(raw)
        session_id = UUID(int=300000 + marker)
        _insert_session(
            runtime.admin_engine,
            session_id=session_id,
            user_id=user_id,
            digest=digest,
            created_at=created_at,
            last_seen_at=last_seen_at or _NOW - timedelta(minutes=10),
            idle_expires_at=_NOW + timedelta(hours=1),
            absolute_expires_at=_NOW + timedelta(days=1),
            browser_family=browser_family,
            operating_system_family=operating_system_family,
        )
        return token, digest, session_id, raw

    event_counter = 400000

    def run_inventory(
        session_cookie: str | None,
        *,
        inventory_observed_at: datetime = observed_at,
        before_inventory: Callable[[], None] | None = None,
        override_owner: UUID | None = None,
        transform: Callable[
            [tuple[AuthenticatedApplicationSessionSummary, ...]],
            object,
        ]
        | None = None,
        after_read_error: Exception | None = None,
    ) -> _InventoryRun:
        nonlocal event_counter
        event_counter += 1
        pre_auth_factory = _PreAuthFactory(factories.pre_auth)
        auth_factory = _AuthFactory(factories.auth)
        current_service, _ = _service(
            codec,
            factories,
            UUID(int=event_counter),
            auth_factory=auth_factory,
            pre_auth_factory=pre_auth_factory,
        )
        inventory_factory = _AuthenticatedFactory(
            factories.authenticated,
            before_first=before_inventory,
            override_owner=override_owner,
            transform=transform,
            after_read_error=after_read_error,
        )
        inventory_clock_calls: list[str] = []

        def inventory_clock() -> datetime:
            inventory_clock_calls.append("clock")
            return inventory_observed_at

        inventory_service = OwnSessionInventoryService(
            current_service,
            authenticated_uow_factory=inventory_factory,
            clock=inventory_clock,
        )
        original_resolve = CurrentSessionService.resolve
        resolve_calls = 0

        def counting_resolve(
            self: CurrentSessionService,
            selected_cookie: str | None,
            *,
            correlation_id: UUID,
        ) -> object:
            nonlocal resolve_calls
            resolve_calls += 1
            return original_resolve(
                self,
                selected_cookie,
                correlation_id=correlation_id,
            )

        with patch.object(CurrentSessionService, "resolve", counting_resolve):
            result = inventory_service.list_active_sessions(
                session_cookie,
                correlation_id=UUID(int=event_counter + 100000),
            )
        return _InventoryRun(
            result=result,
            resolve_calls=resolve_calls,
            pre_auth_factory=pre_auth_factory,
            auth_factory=auth_factory,
            inventory_factory=inventory_factory,
            inventory_clock_calls=inventory_clock_calls,
        )

    one_token, _one_digest, one_session, one_raw = insert_session(
        users["one"],
        100,
        browser_family="edge",
        operating_system_family="macos",
    )
    one = run_inventory(one_token)
    if (
        one.result.outcome != "available"
        or one.result.cookie_disposition != "retain_cookie"
        or len(one.result.sessions) != 1
        or one.result.sessions[0].session_id != one_session
        or one.result.sessions[0].is_current is not True
        or one.result.sessions[0].browser_family != "edge"
        or one.result.sessions[0].operating_system_family != "macos"
        or one.resolve_calls != 1
        or one.pre_auth_factory.calls != 1
        or len(one.auth_factory.instances) != 1
        or one.auth_factory.instances[0].commits != 1
        or one.auth_factory.instances[0].rollbacks != 0
        or one.inventory_clock_calls != ["clock"]
        or one.inventory_factory.owner_arguments != [users["one"]]
        or len(one.inventory_factory.instances) != 1
    ):
        raise _AcceptanceFailure()
    one_uow = one.inventory_factory.instances[0]
    if (
        one_uow.commits != 0
        or one_uow.rollbacks != 1
        or one_uow.repository is None
        or one_uow.repository.calls != [(users["one"], observed_at)]
        or one.result.sessions[0].created_at != _NOW - timedelta(days=1)
        or one.result.sessions[0].last_seen_at != _NOW
        or one.result.sessions[0].idle_expires_at != _NOW + timedelta(hours=12)
        or one.result.sessions[0].absolute_expires_at != _NOW + timedelta(days=1)
    ):
        raise _AcceptanceFailure()
    safe_rendering = repr(one.result) + str(one.result)
    if any(
        marker in safe_rendering
        for marker in (
            one_token,
            str(users["one"]),
            str(one_session),
            one_raw.hex(),
        )
    ):
        raise _AcceptanceFailure()

    ten_token, _ten_digest, ten_current, ten_raw = insert_session(users["ten"], 101)
    expected_ten_ids = [ten_current]
    for offset in range(9):
        marker = 102 + offset
        if offset == 0:
            last_seen = _NOW - timedelta(minutes=2)
            created = _NOW - timedelta(days=1)
        elif offset in {1, 2}:
            last_seen = _NOW - timedelta(minutes=2)
            created = _NOW - timedelta(days=2)
        else:
            last_seen = _NOW - timedelta(minutes=offset + 1)
            created = _NOW - timedelta(days=2)
        _, _, session_id, _ = insert_session(
            users["ten"],
            marker,
            created_at=created,
            last_seen_at=last_seen,
            browser_family=None if offset == 8 else "firefox",
            operating_system_family=None if offset == 8 else "linux",
        )
        expected_ten_ids.append(session_id)
    ten = run_inventory(ten_token)
    if (
        ten.result.outcome != "available"
        or len(ten.result.sessions) != 10
        or [summary.session_id for summary in ten.result.sessions] != expected_ten_ids
        or sum(summary.is_current for summary in ten.result.sessions) != 1
        or ten.result.sessions[-1].browser_family is not None
        or ten.result.sessions[-1].operating_system_family is not None
        or len(set(summary.session_id for summary in ten.result.sessions)) != 10
        or len(ten.inventory_factory.instances) != 1
        or ten.inventory_factory.instances[0].rollbacks != 1
        or ten.inventory_factory.instances[0].commits != 0
    ):
        raise _AcceptanceFailure()

    eleven_token, _eleven_digest, _eleven_current, eleven_raw = insert_session(
        users["eleven"],
        111,
    )
    for marker in range(112, 122):
        insert_session(
            users["eleven"],
            marker,
            last_seen_at=_NOW - timedelta(minutes=marker - 109),
        )
    eleven = run_inventory(eleven_token)
    if (
        eleven.result.outcome != "service_unavailable"
        or eleven.result.cookie_disposition != "retain_cookie"
        or eleven.result.sessions
        or len(eleven.inventory_factory.instances) != 1
        or eleven.inventory_factory.instances[0].repository is None
        or len(eleven.inventory_factory.instances[0].repository.calls) != 1
        or eleven.inventory_factory.instances[0].rollbacks != 0
        or eleven.inventory_factory.instances[0].commits != 0
    ):
        raise _AcceptanceFailure()

    isolation_token, _isolation_digest, isolation_session, isolation_raw = (
        insert_session(users["isolation"], 122)
    )
    _, _, foreign_session, foreign_raw = insert_session(users["foreign"], 123)
    isolation = run_inventory(isolation_token)
    if (
        isolation.result.outcome != "available"
        or tuple(summary.session_id for summary in isolation.result.sessions)
        != (isolation_session,)
        or foreign_session
        in {summary.session_id for summary in isolation.result.sessions}
    ):
        raise _AcceptanceFailure()

    for cookie, expected, pre_auth_calls in (
        (None, "anonymous", 0),
        ("synthetic-malformed-cookie", "invalid_session", 0),
    ):
        denied = run_inventory(cookie)
        if (
            denied.result.outcome != expected
            or denied.result.sessions
            or denied.resolve_calls != 1
            or denied.pre_auth_factory.calls != pre_auth_calls
            or denied.auth_factory.instances
            or denied.inventory_clock_calls
            or denied.inventory_factory.owner_arguments
            or denied.inventory_factory.instances
        ):
            raise _AcceptanceFailure()

    for name, marker, expected in (
        ("disabled", 124, "account_unavailable"),
        ("pending", 125, "deletion_pending"),
    ):
        state_token, _, _, _ = insert_session(users[name], marker)
        denied = run_inventory(state_token)
        if (
            denied.result.outcome != expected
            or denied.result.cookie_disposition != "clear_cookie"
            or denied.result.sessions
            or denied.resolve_calls != 1
            or denied.pre_auth_factory.calls != 1
            or denied.auth_factory.instances
            or denied.inventory_clock_calls
            or denied.inventory_factory.instances
        ):
            raise _AcceptanceFailure()

    invalid_clock_token, _, _, invalid_clock_raw = insert_session(
        users["invalid_clock"],
        126,
    )
    invalid_clock = run_inventory(
        invalid_clock_token,
        inventory_observed_at=datetime(2026, 9, 3, 12, 1),
    )
    if (
        invalid_clock.result.outcome != "service_unavailable"
        or invalid_clock.result.cookie_disposition != "retain_cookie"
        or invalid_clock.result.sessions
        or invalid_clock.inventory_clock_calls != ["clock"]
        or invalid_clock.inventory_factory.owner_arguments
    ):
        raise _AcceptanceFailure()

    unavailable_token, _, _, unavailable_raw = insert_session(
        users["unavailable"],
        127,
    )

    def unavailable_factory() -> None:
        raise RuntimeError("synthetic inventory factory unavailable")

    unavailable = run_inventory(
        unavailable_token,
        before_inventory=unavailable_factory,
    )
    if (
        unavailable.result.outcome != "service_unavailable"
        or unavailable.result.cookie_disposition != "retain_cookie"
        or unavailable.result.sessions
        or unavailable.inventory_factory.owner_arguments != [users["unavailable"]]
        or unavailable.inventory_factory.instances
    ):
        raise _AcceptanceFailure()

    owner_mismatch = run_inventory(
        one_token,
        override_owner=users["foreign"],
    )
    if (
        owner_mismatch.result.outcome != "service_unavailable"
        or owner_mismatch.result.sessions
        or len(owner_mismatch.inventory_factory.instances) != 1
        or owner_mismatch.inventory_factory.instances[0].repository is not None
        or owner_mismatch.inventory_factory.instances[0].rollbacks != 0
        or owner_mismatch.inventory_factory.instances[0].commits != 0
    ):
        raise _AcceptanceFailure()

    repository_unavailable = run_inventory(
        one_token,
        after_read_error=RuntimeError("synthetic inventory repository unavailable"),
    )
    if (
        repository_unavailable.result.outcome != "service_unavailable"
        or repository_unavailable.result.sessions
        or len(repository_unavailable.inventory_factory.instances) != 1
        or repository_unavailable.inventory_factory.instances[0].repository is None
        or len(repository_unavailable.inventory_factory.instances[0].repository.calls)
        != 1
        or repository_unavailable.inventory_factory.instances[0].rollbacks != 0
        or repository_unavailable.inventory_factory.instances[0].commits != 0
    ):
        raise _AcceptanceFailure()

    advance_token, _, advance_session, advance_raw = insert_session(
        users["advance"],
        128,
    )

    def advance_current() -> None:
        with runtime.admin_engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions SET last_seen_at = :advanced "
                    "WHERE session_id = :session_id"
                ),
                {
                    "advanced": _NOW + timedelta(seconds=30),
                    "session_id": advance_session,
                },
            )

    advance = run_inventory(advance_token, before_inventory=advance_current)
    if (
        advance.result.outcome != "available"
        or advance.result.sessions[0].last_seen_at != _NOW + timedelta(seconds=30)
        or advance.result.sessions[0].is_current is not True
        or len(advance.inventory_factory.instances) != 1
        or advance.inventory_factory.instances[0].rollbacks != 1
    ):
        raise _AcceptanceFailure()

    future_token, _, future_session, future_raw = insert_session(
        users["future"],
        129,
    )

    def advance_after_observation() -> None:
        with runtime.admin_engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions SET last_seen_at = :advanced "
                    "WHERE session_id = :session_id"
                ),
                {
                    "advanced": observed_at + timedelta(seconds=1),
                    "session_id": future_session,
                },
            )

    future = run_inventory(future_token, before_inventory=advance_after_observation)
    if (
        future.result.outcome != "service_unavailable"
        or future.result.cookie_disposition != "retain_cookie"
        or future.result.sessions
        or len(future.inventory_factory.instances) != 1
        or future.inventory_factory.instances[0].rollbacks != 0
    ):
        raise _AcceptanceFailure()

    revoked_token, _, revoked_session, revoked_raw = insert_session(
        users["revoked_race"],
        130,
    )

    def revoke_after_resolution() -> None:
        with runtime.admin_engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions SET revoked_at = :revoked_at, "
                    "revocation_reason = 'user_logout' WHERE session_id = :session_id"
                ),
                {
                    "revoked_at": _NOW + timedelta(seconds=30),
                    "session_id": revoked_session,
                },
            )

    revoked = run_inventory(revoked_token, before_inventory=revoke_after_resolution)
    if (
        revoked.result.outcome != "service_unavailable"
        or revoked.result.cookie_disposition != "retain_cookie"
        or revoked.result.sessions
        or revoked.resolve_calls != 1
        or len(revoked.inventory_factory.instances) != 1
        or revoked.inventory_factory.instances[0].rollbacks != 1
    ):
        raise _AcceptanceFailure()

    expiry_token, _, expiry_session, expiry_raw = insert_session(
        users["expiry_race"],
        131,
    )

    def expire_after_resolution() -> None:
        with runtime.admin_engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions SET idle_expires_at = :expired "
                    "WHERE session_id = :session_id"
                ),
                {"expired": observed_at, "session_id": expiry_session},
            )

    expired = run_inventory(expiry_token, before_inventory=expire_after_resolution)
    if (
        expired.result.outcome != "service_unavailable"
        or expired.result.cookie_disposition != "retain_cookie"
        or expired.result.sessions
        or expired.resolve_calls != 1
        or len(expired.inventory_factory.instances) != 1
        or expired.inventory_factory.instances[0].rollbacks != 1
    ):
        raise _AcceptanceFailure()

    duplicate_token, _, duplicate_session, duplicate_raw = insert_session(
        users["duplicate"],
        132,
    )

    def duplicate_current(
        summaries: tuple[AuthenticatedApplicationSessionSummary, ...],
    ) -> object:
        if len(summaries) != 1 or summaries[0].session_id != duplicate_session:
            raise _AcceptanceFailure()
        return (summaries[0], summaries[0])

    duplicate = run_inventory(duplicate_token, transform=duplicate_current)
    if (
        duplicate.result.outcome != "service_unavailable"
        or duplicate.result.cookie_disposition != "retain_cookie"
        or duplicate.result.sessions
        or duplicate.resolve_calls != 1
        or len(duplicate.inventory_factory.instances) != 1
        or duplicate.inventory_factory.instances[0].rollbacks != 1
    ):
        raise _AcceptanceFailure()

    parity_token, _, parity_session, parity_raw = insert_session(
        users["parity"],
        133,
    )

    def change_creation_after_resolution() -> None:
        with runtime.admin_engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions SET created_at = :created_at "
                    "WHERE session_id = :session_id"
                ),
                {
                    "created_at": _NOW - timedelta(days=2),
                    "session_id": parity_session,
                },
            )

    parity = run_inventory(
        parity_token,
        before_inventory=change_creation_after_resolution,
    )
    if (
        parity.result.outcome != "service_unavailable"
        or parity.result.sessions
        or len(parity.inventory_factory.instances) != 1
        or parity.inventory_factory.instances[0].rollbacks != 1
    ):
        raise _AcceptanceFailure()

    with runtime.admin_engine.connect() as connection:
        one_audit = tuple(
            tuple(row)
            for row in connection.execute(
                text(
                    "SELECT event_name, outcome, reason_code "
                    "FROM gmi.security_audit_events "
                    "WHERE application_session_id = :session_id"
                ),
                {"session_id": one_session},
            )
        )
        event_names = tuple(
            connection.execute(
                text(
                    "SELECT DISTINCT event_name FROM gmi.security_audit_events "
                    "ORDER BY event_name"
                )
            ).scalars()
        )
    if one_audit != (("session_touched", "succeeded", None),) or event_names != (
        "session_touched",
    ):
        raise _AcceptanceFailure()

    _assert_material_absent_from_database(
        runtime.admin_engine,
        forbidden_bytes=(
            one_raw,
            ten_raw,
            eleven_raw,
            isolation_raw,
            foreign_raw,
            invalid_clock_raw,
            unavailable_raw,
            advance_raw,
            future_raw,
            revoked_raw,
            expiry_raw,
            duplicate_raw,
            parity_raw,
            _KEY,
        ),
        forbidden_text=(
            one_token,
            ten_token,
            eleven_token,
            isolation_token,
            invalid_clock_token,
            unavailable_token,
            advance_token,
            future_token,
            revoked_token,
            expiry_token,
            duplicate_token,
            parity_token,
        ),
    )


def _verify_revocation_matrix(
    runtime: _Runtime,
    codec: ApplicationSessionTokenCodec,
) -> None:
    factories = runtime.factories
    if factories is None:
        raise _AcceptanceFailure()

    private_raw_values: list[bytes] = []
    private_tokens: list[str] = []

    def insert_actor(
        marker: int,
        raw: bytes,
        *,
        active_sessions: int = 1,
    ) -> tuple[UUID, str, UUID, tuple[UUID, ...]]:
        del raw
        user_id = UUID(int=700000 + marker)
        current_id = UUID(int=710000 + marker * 20)
        actor_raw = b"\xfe" + marker.to_bytes(2, "big") + b"\xa5" * 29
        token, digest = _token(actor_raw)
        private_raw_values.append(actor_raw)
        private_tokens.append(token)
        _insert_user(runtime.admin_engine, user_id, "user", "active")
        _insert_session(
            runtime.admin_engine,
            session_id=current_id,
            user_id=user_id,
            digest=digest,
            last_seen_at=_NOW - timedelta(minutes=10),
            idle_expires_at=_NOW + timedelta(hours=2),
            absolute_expires_at=_NOW + timedelta(days=1),
        )
        others: list[UUID] = []
        for offset in range(1, active_sessions):
            target_id = UUID(int=710000 + marker * 20 + offset)
            target_raw = (
                b"\xfd"
                + marker.to_bytes(2, "big")
                + offset.to_bytes(2, "big")
                + b"\x5a" * 27
            )
            _target_token, target_digest = _token(target_raw)
            private_raw_values.append(target_raw)
            private_tokens.append(_target_token)
            _insert_session(
                runtime.admin_engine,
                session_id=target_id,
                user_id=user_id,
                digest=target_digest,
                last_seen_at=_NOW - timedelta(minutes=10 + offset),
                idle_expires_at=_NOW + timedelta(hours=2),
                absolute_expires_at=_NOW + timedelta(days=1),
            )
            others.append(target_id)
        return user_id, token, current_id, tuple(others)

    current_user, current_token, current_id, _ = insert_actor(1, b"r" * 32)
    current_csrf = _bootstrap_csrf_token(
        codec,
        factories,
        current_token,
        event_id=UUID(int=720001),
        correlation_id=UUID(int=730001),
    )
    current_factory = _RevocationAuthFactory(factories.auth)
    current_run = _revocation_run(
        codec,
        factories,
        operation="current",
        session_cookie=current_token,
        csrf_token=current_csrf,
        touch_event_id=UUID(int=720002),
        revocation_event_id=UUID(int=720003),
        correlation_id=UUID(int=730002),
        revocation_auth_factory=current_factory,
    )
    if (
        current_run.result != CurrentSessionRevocationResult("revoked", "clear_cookie")
        or current_run.resolve_calls != 1
        or current_run.event_calls != 1
        or current_factory.calls != 1
        or len(current_factory.instances) != 1
        or current_factory.instances[0].gateway_accesses != 1
        or current_factory.instances[0].commits != 1
        or current_factory.instances[0].rollbacks != 0
        or current_factory.instances[0].gateway_wrapper is None
        or current_factory.instances[0].gateway_wrapper.calls != ["current"]
    ):
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        current_state = connection.execute(
            text(
                "SELECT revoked_at, revocation_reason FROM gmi.application_sessions "
                "WHERE session_id = :session_id"
            ),
            {"session_id": current_id},
        ).one()
        current_audit = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM gmi.security_audit_events "
                    "WHERE event_name = 'session_revoked' "
                    "AND application_session_id = :session_id"
                ),
                {"session_id": current_id},
            ).scalar_one()
        )
    if current_state != (_NOW, "user_logout") or current_audit != 1:
        raise _AcceptanceFailure()
    current_probe, _ = _service(codec, factories, UUID(int=720004))
    _assert_resolution(
        current_probe,
        current_token,
        "invalid_session",
        UUID(int=730003),
    )

    other_user, other_token, other_current, other_targets = insert_actor(
        2, b"s" * 32, active_sessions=2
    )
    other_target = other_targets[0]
    other_csrf = _bootstrap_csrf_token(
        codec,
        factories,
        other_token,
        event_id=UUID(int=720010),
        correlation_id=UUID(int=730010),
    )
    other_factory = _RevocationAuthFactory(factories.auth)
    other_run = _revocation_run(
        codec,
        factories,
        operation="other",
        session_cookie=other_token,
        csrf_token=other_csrf,
        touch_event_id=UUID(int=720011),
        revocation_event_id=UUID(int=720012),
        correlation_id=UUID(int=730011),
        revocation_auth_factory=other_factory,
        target_session_id=other_target,
    )
    if (
        other_run.result != OtherSessionRevocationResult("revoked", "retain_cookie")
        or hasattr(other_run.result, "session_id")
        or other_run.resolve_calls != 1
        or other_run.event_calls != 1
        or other_factory.calls != 1
        or other_factory.instances[0].commits != 1
        or other_factory.instances[0].rollbacks != 0
    ):
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        target_state = connection.execute(
            text(
                "SELECT revoked_at, revocation_reason FROM gmi.application_sessions "
                "WHERE session_id = :session_id"
            ),
            {"session_id": other_target},
        ).one()
        actor_state = connection.execute(
            text(
                "SELECT revoked_at FROM gmi.application_sessions "
                "WHERE session_id = :session_id"
            ),
            {"session_id": other_current},
        ).scalar_one_or_none()
        target_audit = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM gmi.security_audit_events "
                    "WHERE event_name = 'session_revoked' "
                    "AND application_session_id = :session_id"
                ),
                {"session_id": other_target},
            ).scalar_one()
        )
    if (
        target_state != (_NOW, "user_revoked_session")
        or actor_state is not None
        or target_audit != 1
    ):
        raise _AcceptanceFailure()
    other_probe, _ = _service(codec, factories, UUID(int=720013))
    _assert_resolution(other_probe, other_token, "authenticated", UUID(int=730012))

    reject_factory = _RevocationAuthFactory(factories.auth)
    rejected = _revocation_run(
        codec,
        factories,
        operation="other",
        session_cookie=other_token,
        csrf_token=other_csrf,
        touch_event_id=UUID(int=720014),
        revocation_event_id=UUID(int=720015),
        correlation_id=UUID(int=730013),
        revocation_auth_factory=reject_factory,
        target_session_id=other_current,
    )
    if (
        rejected.result != OtherSessionRevocationResult("rejected", "retain_cookie")
        or rejected.resolve_calls != 1
        or rejected.event_calls != 0
        or reject_factory.calls != 0
    ):
        raise _AcceptanceFailure()

    foreign_user = UUID(int=700099)
    _insert_user(runtime.admin_engine, foreign_user, "user", "active")
    missing_target = UUID(int=719991)
    foreign_target = UUID(int=719992)
    expired_target = UUID(int=719993)
    revoked_target = UUID(int=719994)
    for target_id, user_id, idle, revoked_at, reason, raw in (
        (
            foreign_target,
            foreign_user,
            _NOW + timedelta(hours=1),
            None,
            None,
            b"t" * 32,
        ),
        (
            expired_target,
            other_user,
            _NOW - timedelta(seconds=1),
            None,
            None,
            b"u" * 32,
        ),
        (
            revoked_target,
            other_user,
            _NOW + timedelta(hours=1),
            _NOW - timedelta(hours=1),
            "user_logout",
            b"v" * 32,
        ),
    ):
        _target_token, target_digest = _token(raw)
        private_raw_values.append(raw)
        private_tokens.append(_target_token)
        _insert_session(
            runtime.admin_engine,
            session_id=target_id,
            user_id=user_id,
            digest=target_digest,
            last_seen_at=_NOW - timedelta(minutes=20),
            idle_expires_at=idle,
            absolute_expires_at=_NOW + timedelta(days=1),
            revoked_at=revoked_at,
            revocation_reason=reason,
        )
    for offset, target_id in enumerate(
        (missing_target, foreign_target, expired_target, revoked_target), start=20
    ):
        unavailable_factory = _RevocationAuthFactory(factories.auth)
        unavailable = _revocation_run(
            codec,
            factories,
            operation="other",
            session_cookie=other_token,
            csrf_token=other_csrf,
            touch_event_id=UUID(int=720000 + offset),
            revocation_event_id=UUID(int=721000 + offset),
            correlation_id=UUID(int=730000 + offset),
            revocation_auth_factory=unavailable_factory,
            target_session_id=target_id,
        )
        if (
            unavailable.result
            != OtherSessionRevocationResult("service_unavailable", "retain_cookie")
            or unavailable.event_calls != 1
            or unavailable_factory.calls != 1
            or unavailable_factory.instances[0].commits != 0
            or unavailable_factory.instances[0].rollbacks != 1
        ):
            raise _AcceptanceFailure()

    all_user, all_token, all_current, all_targets = insert_actor(
        3, b"w" * 32, active_sessions=10
    )
    all_csrf = _bootstrap_csrf_token(
        codec,
        factories,
        all_token,
        event_id=UUID(int=720030),
        correlation_id=UUID(int=730030),
    )
    all_factory = _RevocationAuthFactory(factories.auth)
    all_run = _revocation_run(
        codec,
        factories,
        operation="all",
        session_cookie=all_token,
        csrf_token=all_csrf,
        touch_event_id=UUID(int=720031),
        revocation_event_id=UUID(int=720032),
        correlation_id=UUID(int=730031),
        revocation_auth_factory=all_factory,
    )
    if (
        all_run.result != AllSessionsRevocationResult("revoked", "clear_cookie")
        or hasattr(all_run.result, "revoked_count")
        or all_run.resolve_calls != 1
        or all_run.event_calls != 1
        or all_factory.calls != 1
        or all_factory.instances[0].commits != 1
        or all_factory.instances[0].rollbacks != 0
    ):
        raise _AcceptanceFailure()
    with runtime.admin_engine.connect() as connection:
        revoked_count = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM gmi.application_sessions "
                    "WHERE user_id = :user_id AND revoked_at = :observed"
                ),
                {"user_id": all_user, "observed": _NOW},
            ).scalar_one()
        )
        active_count = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM gmi.application_sessions "
                    "WHERE user_id = :user_id AND revoked_at IS NULL"
                ),
                {"user_id": all_user},
            ).scalar_one()
        )
        aggregate_audit = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM gmi.security_audit_events "
                    "WHERE event_name = 'all_sessions_revoked' "
                    "AND subject_user_id = :user_id"
                ),
                {"user_id": all_user},
            ).scalar_one()
        )
    if revoked_count != 10 or active_count != 0 or aggregate_audit != 1:
        raise _AcceptanceFailure()
    all_probe, _ = _service(codec, factories, UUID(int=720033))
    _assert_resolution(all_probe, all_token, "invalid_session", UUID(int=730032))
    if len(all_targets) != 9 or all_current in all_targets:
        raise _AcceptanceFailure()

    malformed_user, malformed_token, malformed_current, _ = insert_actor(4, b"x" * 32)
    malformed_csrf = _bootstrap_csrf_token(
        codec,
        factories,
        malformed_token,
        event_id=UUID(int=720040),
        correlation_id=UUID(int=730040),
    )

    def partial_unavailable(
        value: _RevocationPersistenceResult,
    ) -> object:
        if type(value) is not CurrentApplicationSessionRevocationResult:
            raise _AcceptanceFailure()
        forged = object.__new__(CurrentApplicationSessionRevocationResult)
        object.__setattr__(forged, "outcome", "unavailable")
        object.__setattr__(forged, "user_id", malformed_user)
        object.__setattr__(forged, "session_id", None)
        object.__setattr__(forged, "revoked_at", None)
        object.__setattr__(forged, "revocation_reason", None)
        return forged

    transforms: tuple[Callable[[_RevocationPersistenceResult], object], ...] = (
        lambda _value: object(),
        lambda _value: CurrentApplicationSessionRevocationResult(
            "revoked",
            UUID(int=799999),
            malformed_current,
            _NOW,
            "user_logout",
        ),
        lambda _value: CurrentApplicationSessionRevocationResult(
            "revoked",
            malformed_user,
            malformed_current,
            _NOW + timedelta(seconds=1),
            "user_logout",
        ),
        partial_unavailable,
    )
    for offset, transform in enumerate(transforms, start=41):
        malformed_factory = _RevocationAuthFactory(
            factories.auth,
            transform=transform,
        )
        malformed = _revocation_run(
            codec,
            factories,
            operation="current",
            session_cookie=malformed_token,
            csrf_token=malformed_csrf,
            touch_event_id=UUID(int=720000 + offset),
            revocation_event_id=UUID(int=721000 + offset),
            correlation_id=UUID(int=730000 + offset),
            revocation_auth_factory=malformed_factory,
        )
        if (
            malformed.result
            != CurrentSessionRevocationResult("service_unavailable", "retain_cookie")
            or malformed_factory.instances[0].commits != 0
            or malformed_factory.instances[0].rollbacks != 0
        ):
            raise _AcceptanceFailure()
        with runtime.admin_engine.connect() as connection:
            state = connection.execute(
                text(
                    "SELECT revoked_at, revocation_reason "
                    "FROM gmi.application_sessions WHERE session_id = :session_id"
                ),
                {"session_id": malformed_current},
            ).one()
            audit = int(
                connection.execute(
                    text(
                        "SELECT count(*) FROM gmi.security_audit_events "
                        "WHERE event_name = 'session_revoked' "
                        "AND application_session_id = :session_id"
                    ),
                    {"session_id": malformed_current},
                ).scalar_one()
            )
        if state != (None, None) or audit != 0:
            raise _AcceptanceFailure()

    for marker, operation in enumerate(("current", "other", "all"), start=50):
        _event_user, event_token, event_current, event_targets = insert_actor(
            marker,
            bytes([marker]) * 32,
            active_sessions=2,
        )
        collision_id = UUID(int=722000 + marker)
        event_csrf = _bootstrap_csrf_token(
            codec,
            factories,
            event_token,
            event_id=collision_id,
            correlation_id=UUID(int=732000 + marker),
        )
        collision_factory = _RevocationAuthFactory(factories.auth)
        collision = _revocation_run(
            codec,
            factories,
            operation=cast(Literal["current", "other", "all"], operation),
            session_cookie=event_token,
            csrf_token=event_csrf,
            touch_event_id=UUID(int=723000 + marker),
            revocation_event_id=collision_id,
            correlation_id=UUID(int=733000 + marker),
            revocation_auth_factory=collision_factory,
            target_session_id=event_targets[0] if operation == "other" else None,
        )
        if (
            collision.result.outcome != "service_unavailable"
            or collision.result.cookie_disposition != "retain_cookie"
            or collision_factory.calls != 1
            or collision_factory.instances[0].commits != 0
        ):
            raise _AcceptanceFailure()
        with runtime.admin_engine.connect() as connection:
            rows = tuple(
                connection.execute(
                    text(
                        "SELECT session_id, revoked_at FROM gmi.application_sessions "
                        "WHERE user_id = :user_id ORDER BY session_id"
                    ),
                    {"user_id": _event_user},
                )
            )
        if any(row[1] is not None for row in rows) or event_current not in {
            row[0] for row in rows
        }:
            raise _AcceptanceFailure()

    ambiguity_expectations = {
        "current": ("reauthentication_required", "clear_cookie"),
        "other": ("service_unavailable", "retain_cookie"),
        "all": ("reauthentication_required", "clear_cookie"),
    }
    for operation_index, operation in enumerate(("current", "other", "all")):
        for mode_index, (commit_mode, close_failure, durable) in enumerate(
            (
                ("raise_before", False, False),
                ("raise_after", False, True),
                ("normal", True, True),
            )
        ):
            marker = 60 + operation_index * 3 + mode_index
            ambiguity_user, ambiguity_token, ambiguity_current, ambiguity_targets = (
                insert_actor(
                    marker,
                    bytes([marker]) * 32,
                    active_sessions=2,
                )
            )
            ambiguity_csrf = _bootstrap_csrf_token(
                codec,
                factories,
                ambiguity_token,
                event_id=UUID(int=724000 + marker),
                correlation_id=UUID(int=734000 + marker),
            )
            ambiguity_factory = _RevocationAuthFactory(
                factories.auth,
                commit_mode=cast(
                    Literal["normal", "raise_before", "raise_after"],
                    commit_mode,
                ),
                close_failure=close_failure,
            )
            ambiguity = _revocation_run(
                codec,
                factories,
                operation=cast(Literal["current", "other", "all"], operation),
                session_cookie=ambiguity_token,
                csrf_token=ambiguity_csrf,
                touch_event_id=UUID(int=725000 + marker),
                revocation_event_id=UUID(int=726000 + marker),
                correlation_id=UUID(int=735000 + marker),
                revocation_auth_factory=ambiguity_factory,
                target_session_id=(
                    ambiguity_targets[0] if operation == "other" else None
                ),
            )
            if (
                (
                    ambiguity.result.outcome,
                    ambiguity.result.cookie_disposition,
                )
                != ambiguity_expectations[operation]
                or ambiguity_factory.calls != 1
                or ambiguity_factory.instances[0].commits != 1
                or ambiguity_factory.instances[0].rollbacks != 0
            ):
                raise _AcceptanceFailure()
            expected_session = (
                ambiguity_targets[0] if operation == "other" else ambiguity_current
            )
            with runtime.admin_engine.connect() as connection:
                observed_revocation = connection.execute(
                    text(
                        "SELECT revoked_at FROM gmi.application_sessions "
                        "WHERE session_id = :session_id"
                    ),
                    {"session_id": expected_session},
                ).scalar_one_or_none()
                active_own = int(
                    connection.execute(
                        text(
                            "SELECT count(*) FROM gmi.application_sessions "
                            "WHERE user_id = :user_id AND revoked_at IS NULL"
                        ),
                        {"user_id": ambiguity_user},
                    ).scalar_one()
                )
            if durable:
                if observed_revocation != _NOW:
                    raise _AcceptanceFailure()
                if operation == "all" and active_own != 0:
                    raise _AcceptanceFailure()
            elif observed_revocation is not None:
                raise _AcceptanceFailure()

    def concurrent_pair(
        marker: int,
        first: Literal["current", "other", "all", "rotation"],
        second: Literal["current", "other", "all", "rotation"],
    ) -> None:
        _user_id, token, _current_id, targets = insert_actor(
            marker,
            bytes([marker]) * 32,
            active_sessions=2,
        )
        csrf_token = _bootstrap_csrf_token(
            codec,
            factories,
            token,
            event_id=UUID(int=727000 + marker),
            correlation_id=UUID(int=737000 + marker),
        )
        barrier = threading.Barrier(2, timeout=30)
        results: list[object] = []
        failures: list[BaseException] = []
        factory_calls: list[Callable[[], int]] = []

        def worker(
            operation: Literal["current", "other", "all", "rotation"],
            offset: int,
        ) -> None:
            try:
                selected_codec = codec
                if operation == "rotation":
                    selected_codec = ApplicationSessionTokenCodec(
                        SessionHmacKeyring(
                            active_key_id="key_1",
                            active_key_bytes=_KEY,
                        ),
                        entropy=lambda: bytes([150 + offset]) * 32,
                    )
                current, _ = _service(
                    selected_codec,
                    factories,
                    UUID(int=728000 + marker * 10 + offset),
                )
                guard = SessionMutationGuard(
                    current,
                    csrf_keyring=CsrfHmacKeyring(
                        active_key_id="csrf_1",
                        active_key_bytes=b"\x02" * 32,
                    ),
                    expected_origin="https://app.example.test",
                    clock=lambda: _NOW,
                )
                request = SessionMutationRequestMetadata(
                    method="POST",
                    origin="https://app.example.test",
                    referer=None,
                    sec_fetch_site="same-origin",
                    content_type="application/json",
                    csrf_token=csrf_token,
                    session_cookie=token,
                    correlation_id=UUID(int=738000 + marker * 10 + offset),
                )
                if operation == "rotation":
                    rotation_factory = _RotationAuthFactory(
                        factories.auth,
                        barrier=barrier,
                    )
                    factory_calls.append(lambda: rotation_factory.calls)
                    rotation_service = CurrentSessionRotationService(
                        guard,
                        token_codec=selected_codec,
                        auth_uow_factory=rotation_factory,
                        uuid_factory=lambda: UUID(int=729000 + marker * 10 + offset),
                    )
                    results.append(
                        rotation_service.rotate_current_session(
                            request,
                            client_metadata=SafeBrowserClientMetadata(
                                "edge", "windows"
                            ),
                        )
                    )
                else:
                    revocation_factory = _RevocationAuthFactory(
                        factories.auth,
                        barrier=barrier,
                    )
                    factory_calls.append(lambda: revocation_factory.calls)
                    revocation_service = OwnSessionRevocationService(
                        guard,
                        auth_uow_factory=revocation_factory,
                        uuid_factory=lambda: UUID(int=729000 + marker * 10 + offset),
                    )
                    if operation == "current":
                        results.append(
                            revocation_service.revoke_current_session(request)
                        )
                    elif operation == "other":
                        results.append(
                            revocation_service.revoke_other_session(
                                request,
                                target_session_id=targets[0],
                            )
                        )
                    else:
                        results.append(revocation_service.revoke_all_sessions(request))
            except BaseException as error:
                failures.append(error)

        threads = (
            threading.Thread(target=worker, args=(first, 1)),
            threading.Thread(target=worker, args=(second, 2)),
        )
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=45)
        if (
            any(thread.is_alive() for thread in threads)
            or failures
            or len(results) != 2
            or len(factory_calls) != 2
            or any(call_count() != 1 for call_count in factory_calls)
        ):
            raise _AcceptanceFailure()
        success_count = sum(
            getattr(result, "outcome", None) in {"revoked", "rotated"}
            for result in results
        )
        if success_count not in ({1, 2} if "other" in {first, second} else {1}):
            raise _AcceptanceFailure()
        if success_count == 2 and "other" not in {first, second}:
            raise _AcceptanceFailure()
        for result in results:
            outcome = getattr(result, "outcome", None)
            if outcome not in {"revoked", "rotated", "service_unavailable"}:
                raise _AcceptanceFailure()
            if outcome == "service_unavailable":
                disposition = getattr(
                    result,
                    "cookie_disposition",
                    getattr(result, "cookie_action", None),
                )
                if disposition != "retain_cookie":
                    raise _AcceptanceFailure()

    for marker, pair in enumerate(
        (
            ("current", "current"),
            ("current", "other"),
            ("current", "all"),
            ("other", "all"),
            ("all", "all"),
            ("rotation", "current"),
            ("rotation", "other"),
            ("rotation", "all"),
        ),
        start=80,
    ):
        concurrent_pair(
            marker,
            cast(Literal["current", "other", "all", "rotation"], pair[0]),
            cast(Literal["current", "other", "all", "rotation"], pair[1]),
        )

    _assert_material_absent_from_database(
        runtime.admin_engine,
        forbidden_bytes=tuple(private_raw_values) + (_KEY, b"\x02" * 32),
        forbidden_text=tuple(private_tokens),
    )


def _cleanup(
    runtime: _Runtime,
    principals: tuple[_Principal, ...],
) -> bool:
    cleanup_ok = True
    migration = _principal(principals, "migration")
    try:
        runtime.dispose_capability_engines()
    except Exception:
        cleanup_ok = False
    try:
        with runtime.admin_engine.begin() as connection:
            connection.exec_driver_sql(
                "TRUNCATE TABLE gmi.security_audit_events, "
                "gmi.application_sessions, gmi.external_identities, "
                "gmi.oidc_authorization_attempts, gmi.users CASCADE"
            )
    except Exception:
        cleanup_ok = False
    try:
        _migration_privileges(runtime.admin_engine, migration, enabled=True)
        cleanup_engine = create_postgresql_engine(
            runtime.admin_engine.url.set(
                username=migration.name,
                password=migration.credential,
            )
        )
        try:
            _migrate(cleanup_engine, "downgrade", "base")
        finally:
            cleanup_engine.dispose()
    except Exception:
        cleanup_ok = False
    try:
        with runtime.admin_engine.begin() as connection:
            database = str(
                connection.exec_driver_sql("SELECT current_database()").scalar_one()
            )
            connection.exec_driver_sql(
                f"REVOKE CREATE ON DATABASE {_quoted_role(database)} "
                f"FROM {_quoted_role(migration.name)}"
            )
            connection.exec_driver_sql(
                f"REVOKE CREATE ON SCHEMA public FROM {_quoted_role(migration.name)}"
            )
            connection.exec_driver_sql(
                f"REVOKE CREATE ON DATABASE {_quoted_role(database)} "
                "FROM gmi_schema_owner"
            )
            for principal in principals:
                connection.exec_driver_sql(
                    f"REVOKE TEMPORARY ON DATABASE {_quoted_role(database)} "
                    f"FROM {_quoted_role(principal.name)}"
                )
            connection.exec_driver_sql(
                "DROP TABLE IF EXISTS public.gmi_alembic_version"
            )
            connection.exec_driver_sql("DROP SCHEMA IF EXISTS gmi")
            for principal in reversed(principals):
                connection.exec_driver_sql(f"DROP ROLE {_quoted_role(principal.name)}")
            for specification in reversed(CAPABILITY_ROLE_SPECIFICATIONS):
                connection.exec_driver_sql(
                    f"DROP ROLE {_quoted_role(specification.name)}"
                )
        with runtime.admin_engine.connect() as connection:
            residue = int(
                connection.execute(
                    text(
                        "SELECT count(*) FROM pg_catalog.pg_roles "
                        "WHERE rolname = ANY(CAST(:names AS text[]))"
                    ),
                    {
                        "names": [principal.name for principal in principals]
                        + [
                            specification.name
                            for specification in CAPABILITY_ROLE_SPECIFICATIONS
                        ]
                    },
                ).scalar_one()
            )
            schema = connection.exec_driver_sql(
                "SELECT to_regnamespace('gmi') IS NOT NULL"
            ).scalar_one()
            version_table = connection.exec_driver_sql(
                "SELECT to_regclass('public.gmi_alembic_version') IS NOT NULL"
            ).scalar_one()
            if residue or schema or version_table:
                cleanup_ok = False
    except Exception:
        cleanup_ok = False
    for principal in principals:
        principal.credential = ""
    runtime.admin_engine.dispose()
    return cleanup_ok


def verify_current_session_service_postgresql(raw_url: str) -> None:
    """Run SessionSvc-1/2A/2B/3A/3B/3C acceptance and clean task-owned objects."""

    url, suffix = _validate_task_url(raw_url)
    _assert_revision_graph()
    principals = _principals(suffix)
    runtime = _Runtime(admin_engine=create_postgresql_engine(url))
    acceptance_ok = False
    cleanup_ok = False
    try:
        _provision_roles(runtime.admin_engine, principals)
        migration = _principal(principals, "migration")
        _migration_privileges(runtime.admin_engine, migration, enabled=True)
        runtime.migration_engine = create_postgresql_engine(_role_url(url, migration))
        _migrate(runtime.migration_engine, "upgrade", _EXPECTED_HEAD)
        _migration_privileges(runtime.admin_engine, migration, enabled=False)
        with runtime.admin_engine.connect() as connection:
            head = connection.exec_driver_sql(
                "SELECT version_num FROM public.gmi_alembic_version"
            ).scalar_one()
            if head != _EXPECTED_HEAD:
                raise _AcceptanceFailure()
        _build_runtime(url, principals, runtime)
        codec = ApplicationSessionTokenCodec(
            SessionHmacKeyring(active_key_id="key_1", active_key_bytes=_KEY)
        )
        _verify_service_matrix(runtime, codec)
        _verify_inventory_matrix(runtime, codec)
        _verify_rotation_matrix(runtime, codec)
        _verify_revocation_matrix(runtime, codec)
        acceptance_ok = True
    except Exception:
        acceptance_ok = False
    finally:
        cleanup_ok = _cleanup(runtime, principals)
    if not acceptance_ok or not cleanup_ok:
        raise _AcceptanceFailure()


def _success_lines() -> tuple[str, ...]:
    return (
        "PostgreSQL version: 18.6",
        "current database head: g17ai0012",
        "session token/digest boundary: passed",
        "current-session resolve/touch: passed",
        "session-bound CSRF bootstrap: passed",
        "same-origin session mutation guard: passed",
        "owner-safe active-session inventory: passed",
        "current-session rotation and replacement credential: passed",
        "rotation no-oracle and transaction ambiguity: passed",
        "same-session concurrent rotation: passed",
        "own-session revocation orchestration: passed",
        "revocation no-oracle and transaction ambiguity: passed",
        "revocation concurrency: passed",
        "lifecycle classification: passed",
        "transaction rollback: passed",
        "safe output: passed",
        "mandatory skips: 0",
        "cleanup: passed",
    )


def main(argv: Sequence[str] | None = None) -> int:
    arguments = tuple(sys.argv[1:] if argv is None else argv)
    if arguments:
        print("SessionSvc-1/2A/2B/3A/3B/3C PostgreSQL acceptance failed safely.")
        return 2
    raw_url = os.environ.get("GMI_TEST_DATABASE_URL")
    if raw_url is None or not raw_url.strip():
        print("SessionSvc-1/2A/2B/3A/3B/3C PostgreSQL acceptance failed safely.")
        return 2
    try:
        verify_current_session_service_postgresql(raw_url)
    except Exception:
        print("SessionSvc-1/2A/2B/3A/3B/3C PostgreSQL acceptance failed safely.")
        return 1
    for line in _success_lines():
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
