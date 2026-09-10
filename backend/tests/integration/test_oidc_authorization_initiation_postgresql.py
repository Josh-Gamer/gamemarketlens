"""Explicit PostgreSQL acceptance for uncomposed OIDC initiation."""

from __future__ import annotations

import io
import json
import os
import re
import secrets
import sys
import threading
from collections.abc import Sequence
from contextlib import redirect_stderr
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import TracebackType
from typing import Literal, Self, cast
from uuid import UUID

from alembic.config import Config
from alembic.script import ScriptDirectory
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.engine import URL, Engine

from alembic import command
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationInitiationService,
    OidcInitiationOutcome,
    OidcInitiationProviderConfiguration,
    OidcInitiationRequest,
    OidcInitiationResult,
)
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
    _derive_handle_digest,
    _derive_nonce_digest,
    _derive_state_digest,
    _encode_pkce_verifier,
    _encode_transaction_cookie,
)
from game_market_intel.storage.auth import (
    AuthPersistenceGateway,
    AuthPersistenceUnitOfWork,
    OidcAuthorizationAttemptCreateResult,
)
from game_market_intel.storage.postgresql import (
    CAPABILITY_ROLE_MEMBERSHIPS,
    CAPABILITY_ROLE_SPECIFICATIONS,
    ENVIRONMENT_LOGIN_MEMBERSHIPS,
    AuthPostgresqlSessionFactory,
    PostgresqlAuthPersistenceUnitOfWork,
    create_postgresql_engine,
    parse_postgresql_url,
)
from game_market_intel.storage.postgresql.session import (
    create_postgresql_session_factory,
)

_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
_ALEMBIC_INI = os.path.join(_BACKEND_ROOT, "alembic.ini")
_DATABASE_PATTERN = re.compile(r"^gmi_g17k_(?P<suffix>[0-9a-f]{12,32})$")
_ADMIN_PATTERN = re.compile(r"^gmi_g17k_admin_(?P<suffix>[0-9a-f]{12,32})$")
_ROLE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
_IDENTIFIER_PATTERN = re.compile(r"^[a-z_][a-z0-9_]*$")
_EXPECTED_HEAD = "g17ai0012"
_EXPECTED_ROOT = "g16b0001"
_EXPECTED_REVISIONS = 12
_OBSERVED = datetime(2026, 9, 3, 12, tzinfo=UTC)
_PROVIDER = OidcInitiationProviderConfiguration(
    provider_issuer="https://issuer.example/",
    client_identity="gmi-client",
    redirect_uri="https://app.example/auth/callback",
    scope=("openid", "email"),
)
_HANDLE_KEY = b"h" * 32
_STATE_KEY = b"s" * 32
_NONCE_KEY = b"n" * 32
_SEALING_KEY = b"k" * 32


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
    auth_engine: Engine | None = None

    def dispose_capability_engines(self) -> None:
        for name in ("auth_engine", "migration_engine"):
            engine = getattr(self, name)
            if engine is not None:
                engine.dispose()
                setattr(self, name, None)


@dataclass(frozen=True, slots=True, repr=False)
class _Material:
    request: OidcInitiationRequest
    uuids: tuple[UUID, ...]
    entropy: tuple[bytes, bytes, bytes, bytes, bytes]


class _ObservedGateway:
    def __init__(
        self,
        wrapped: AuthPersistenceGateway,
        *,
        fail_create: bool = False,
        barrier: threading.Barrier | None = None,
    ) -> None:
        self._wrapped = wrapped
        self._fail_create = fail_create
        self._barrier = barrier
        self.create_calls = 0
        self.results: list[OidcAuthorizationAttemptCreateResult] = []

    def create_oidc_authorization_attempt(
        self,
        *,
        authorization_attempt_id: UUID,
        handle_digest: bytes,
        provider_issuer: str,
        client_identity: str,
        intent: Literal["sign_in", "sign_up", "operator_step_up"],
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
    ) -> OidcAuthorizationAttemptCreateResult:
        self.create_calls += 1
        if self._barrier is not None:
            self._barrier.wait(timeout=20)
        if self._fail_create:
            raise RuntimeError("controlled create failure")
        result = self._wrapped.create_oidc_authorization_attempt(
            authorization_attempt_id=authorization_attempt_id,
            handle_digest=handle_digest,
            provider_issuer=provider_issuer,
            client_identity=client_identity,
            intent=intent,
            state_digest=state_digest,
            nonce_digest=nonce_digest,
            sealed_pkce_verifier=sealed_pkce_verifier,
            sealing_key_id=sealing_key_id,
            return_destination=return_destination,
            created_at=created_at,
            expires_at=expires_at,
            correlation_id=correlation_id,
            authorization_started_event_id=authorization_started_event_id,
            self_registration_started_event_id=self_registration_started_event_id,
        )
        self.results.append(result)
        return result


class _ObservedUnitOfWork:
    def __init__(
        self,
        wrapped: PostgresqlAuthPersistenceUnitOfWork,
        *,
        mode: Literal[
            "normal",
            "create_failure",
            "commit_before",
            "commit_after",
            "close_after",
        ] = "normal",
        barrier: threading.Barrier | None = None,
    ) -> None:
        self._wrapped = wrapped
        self._mode = mode
        self._barrier = barrier
        self._gateway: _ObservedGateway | None = None
        self.commits = 0
        self.rollbacks = 0
        self.exits = 0

    @property
    def gateway(self) -> AuthPersistenceGateway:
        if self._gateway is None:
            self._gateway = _ObservedGateway(
                self._wrapped.gateway,
                fail_create=self._mode == "create_failure",
                barrier=self._barrier,
            )
        return cast(AuthPersistenceGateway, self._gateway)

    def __enter__(self) -> Self:
        self._wrapped.__enter__()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        self.exits += 1
        self._wrapped.__exit__(exc_type, exc_value, traceback)
        if self._mode == "close_after":
            raise RuntimeError("controlled close failure")
        return False

    def commit(self) -> None:
        self.commits += 1
        if self._mode == "commit_before":
            raise RuntimeError("controlled pre-commit failure")
        self._wrapped.commit()
        if self._mode == "commit_after":
            raise RuntimeError("controlled post-commit failure")

    def rollback(self) -> None:
        self.rollbacks += 1
        self._wrapped.rollback()


class _AuthFactory:
    def __init__(
        self,
        session_factory: AuthPostgresqlSessionFactory,
        *,
        mode: Literal[
            "normal",
            "create_failure",
            "commit_before",
            "commit_after",
            "close_after",
        ] = "normal",
        barrier: threading.Barrier | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._mode = mode
        self._barrier = barrier
        self.instances: list[_ObservedUnitOfWork] = []

    def __call__(self) -> AuthPersistenceUnitOfWork:
        instance = _ObservedUnitOfWork(
            PostgresqlAuthPersistenceUnitOfWork(self._session_factory),
            mode=self._mode,
            barrier=self._barrier,
        )
        self.instances.append(instance)
        return cast(AuthPersistenceUnitOfWork, instance)


def _quoted_role(name: str) -> str:
    if _ROLE_PATTERN.fullmatch(name) is None:
        raise _AcceptanceFailure()
    return f'"{name}"'


def _quoted_identifier(name: str) -> str:
    if _IDENTIFIER_PATTERN.fullmatch(name) is None:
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
    *,
    suffix: str,
) -> None:
    with engine.begin() as connection:
        current_user = str(
            connection.exec_driver_sql("SELECT current_user").scalar_one()
        )
        current_database = str(
            connection.exec_driver_sql("SELECT current_database()").scalar_one()
        )
        if (
            current_user != f"gmi_g17k_admin_{suffix}"
            or current_database != f"gmi_g17k_{suffix}"
            or int(connection.exec_driver_sql("SHOW server_version_num").scalar_one())
            != 180006
        ):
            raise _AcceptanceFailure()
        role_names = [
            specification.name for specification in CAPABILITY_ROLE_SPECIFICATIONS
        ]
        existing = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM pg_catalog.pg_roles "
                    "WHERE rolname = ANY(CAST(:names AS text[]))"
                ),
                {"names": role_names},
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
                    "'gmi.g17k_acceptance_credential', :credential, true)"
                ),
                {"credential": principal.credential},
            )
            connection.exec_driver_sql(
                "DO $gmi_g17k$ DECLARE acceptance_credential text := "
                "pg_catalog.current_setting('gmi.g17k_acceptance_credential', false); "
                "BEGIN EXECUTE pg_catalog.format("
                "'CREATE ROLE %%I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "NOREPLICATION NOBYPASSRLS PASSWORD %%L', "
                f"'{principal.name}', acceptance_credential); END; $gmi_g17k$;"
            )
            connection.exec_driver_sql(
                "SELECT pg_catalog.set_config("
                "'gmi.g17k_acceptance_credential', '', true)"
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


def _auth_session_factory(
    url: URL, principal: _Principal, runtime: _Runtime
) -> AuthPostgresqlSessionFactory:
    runtime.auth_engine = create_postgresql_engine(_role_url(url, principal))
    return AuthPostgresqlSessionFactory(
        create_postgresql_session_factory(runtime.auth_engine)
    )


def _material(
    marker: int,
    *,
    intent: Literal["sign_in", "sign_up"] = "sign_in",
    entropy_marker: int | None = None,
) -> _Material:
    selected = marker if entropy_marker is None else entropy_marker
    base = marker * 10
    uuids = (
        UUID(int=base + 1),
        UUID(int=base + 2),
        UUID(int=base + 3),
    )
    byte = selected % 220 + 1
    return _Material(
        request=OidcInitiationRequest(
            intent=intent,
            return_destination="home",
            correlation_id=UUID(int=base + 4),
        ),
        uuids=uuids[: 3 if intent == "sign_up" else 2],
        entropy=(
            bytes([byte]) * 32,
            bytes([byte + 1]) * 32,
            bytes([byte + 2]) * 32,
            bytes([byte + 3]) * 32,
            bytes([byte + 4]) * 12,
        ),
    )


def _run_service(
    session_factory: AuthPostgresqlSessionFactory,
    material: _Material,
    *,
    mode: Literal[
        "normal",
        "create_failure",
        "commit_before",
        "commit_after",
        "close_after",
    ] = "normal",
    barrier: threading.Barrier | None = None,
) -> tuple[OidcInitiationResult, _AuthFactory, int, tuple[int, ...]]:
    uuid_values = iter(material.uuids)
    entropy_values = iter(material.entropy)
    uuid_calls = 0
    entropy_calls: list[int] = []

    def uuid_factory() -> UUID:
        nonlocal uuid_calls
        uuid_calls += 1
        return next(uuid_values)

    def entropy_source(size: int) -> bytes:
        entropy_calls.append(size)
        return next(entropy_values)

    factory = _AuthFactory(session_factory, mode=mode, barrier=barrier)
    service = OidcAuthorizationInitiationService(
        auth_uow_factory=factory,
        uuid_factory=uuid_factory,
        entropy_source=entropy_source,
        clock=lambda: _OBSERVED,
        transaction_hmac_keyring=OidcTransactionHmacKeyring(
            active_bundle_key_id="bundle_1",
            active_handle_key_bytes=_HANDLE_KEY,
            active_state_key_bytes=_STATE_KEY,
            active_nonce_key_bytes=_NONCE_KEY,
        ),
        pkce_sealing_keyring=OidcPkceSealingKeyring(
            active_key_id="seal_1",
            active_key_bytes=_SEALING_KEY,
        ),
        provider_configuration=_PROVIDER,
        return_destinations=frozenset({"home"}),
    )
    result = service.initiate(material.request)
    return result, factory, uuid_calls, tuple(entropy_calls)


def _clear_rows(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "TRUNCATE TABLE gmi.security_audit_events, "
            "gmi.oidc_authorization_attempts CASCADE"
        )


def _attempt_rows(engine: Engine) -> list[dict[str, object]]:
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text(
                    "SELECT authorization_attempt_id, handle_digest, provider_issuer, "
                    "client_identity, intent, state_digest, nonce_digest, "
                    "sealed_pkce_verifier, sealing_key_id, return_destination, "
                    "created_at, expires_at, correlation_id "
                    "FROM gmi.oidc_authorization_attempts "
                    "ORDER BY authorization_attempt_id"
                )
            ).mappings()
        ]


def _audit_rows(engine: Engine) -> list[dict[str, object]]:
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text(
                    "SELECT security_audit_event_id, occurred_at, event_name, outcome, "
                    "reason_code, authorization_attempt_id, provider_alias, intent, "
                    "correlation_id FROM gmi.security_audit_events "
                    "ORDER BY event_name, security_audit_event_id"
                )
            ).mappings()
        ]


def _assert_started_run(
    runtime: _Runtime,
    material: _Material,
    result: OidcInitiationResult,
    factory: _AuthFactory,
) -> None:
    if (
        result.outcome is not OidcInitiationOutcome.STARTED
        or result.authorization_request_intent is None
        or result.transaction_cookie_intent is None
        or len(factory.instances) != 1
        or factory.instances[0].commits != 1
        or factory.instances[0].rollbacks != 0
        or factory.instances[0].exits != 1
        or factory.instances[0]._gateway is None
        or factory.instances[0]._gateway.create_calls != 1
    ):
        raise _AcceptanceFailure()
    rows = _attempt_rows(runtime.admin_engine)
    if len(rows) != 1:
        raise _AcceptanceFailure()
    row = rows[0]
    raw_handle, raw_state, raw_nonce, raw_verifier, _aes_nonce = material.entropy
    expected = {
        "authorization_attempt_id": material.uuids[0],
        "handle_digest": _derive_handle_digest(_HANDLE_KEY, raw_handle),
        "provider_issuer": _PROVIDER.provider_issuer,
        "client_identity": _PROVIDER.client_identity,
        "intent": material.request.intent,
        "state_digest": _derive_state_digest(_STATE_KEY, raw_state),
        "nonce_digest": _derive_nonce_digest(_NONCE_KEY, raw_nonce),
        "sealing_key_id": "seal_1",
        "return_destination": material.request.return_destination,
        "created_at": _OBSERVED,
        "expires_at": _OBSERVED + timedelta(minutes=8),
        "correlation_id": material.request.correlation_id,
    }
    if any(row[name] != value for name, value in expected.items()):
        raise _AcceptanceFailure()
    sealed = row["sealed_pkce_verifier"]
    if type(sealed) is not bytes or len(sealed) != 61 or sealed[0] != 1:
        raise _AcceptanceFailure()
    authorization = result.authorization_request_intent
    cookie = result.transaction_cookie_intent
    if (
        authorization.intent != material.request.intent
        or authorization.state != _encode_pkce_verifier(raw_state)
        or authorization.nonce != _encode_pkce_verifier(raw_nonce)
        or cookie.cookie_value != _encode_transaction_cookie("bundle_1", raw_handle)
        or cookie.expires_at != _OBSERVED + timedelta(minutes=8)
    ):
        raise _AcceptanceFailure()
    audits = _audit_rows(runtime.admin_engine)
    expected_names = (
        ["oidc_authorization_started", "self_registration_started"]
        if material.request.intent == "sign_up"
        else ["oidc_authorization_started"]
    )
    if [row["event_name"] for row in audits] != expected_names:
        raise _AcceptanceFailure()
    events = {row["event_name"]: row for row in audits}
    if (
        events["oidc_authorization_started"]["security_audit_event_id"]
        != material.uuids[1]
        or events["oidc_authorization_started"]["authorization_attempt_id"]
        != material.uuids[0]
        or any(row["outcome"] != "started" for row in audits)
    ):
        raise _AcceptanceFailure()
    if material.request.intent == "sign_up" and (
        events["self_registration_started"]["security_audit_event_id"]
        != material.uuids[2]
    ):
        raise _AcceptanceFailure()


def _database_counts(engine: Engine) -> tuple[int, int]:
    with engine.connect() as connection:
        return (
            int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM gmi.oidc_authorization_attempts"
                ).scalar_one()
            ),
            int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM gmi.security_audit_events"
                ).scalar_one()
            ),
        )


def _assert_private_material_absent(
    engine: Engine,
    materials: Sequence[_Material],
) -> None:
    forbidden_bytes = (
        _HANDLE_KEY,
        _STATE_KEY,
        _NONCE_KEY,
        _SEALING_KEY,
        *(value for material in materials for value in material.entropy),
    )
    forbidden_text = tuple(
        value
        for material in materials
        for value in (
            _encode_transaction_cookie("bundle_1", material.entropy[0]),
            _encode_pkce_verifier(material.entropy[1]),
            _encode_pkce_verifier(material.entropy[2]),
            _encode_pkce_verifier(material.entropy[3]),
        )
    )
    with engine.connect() as connection:
        columns = connection.execute(
            text(
                "SELECT table_name, column_name FROM information_schema.columns "
                "WHERE table_schema = 'gmi' ORDER BY table_name, ordinal_position"
            )
        ).all()
        for table_name, column_name in columns:
            table = _quoted_identifier(str(table_name))
            column = _quoted_identifier(str(column_name))
            values = connection.exec_driver_sql(
                f"SELECT {column} FROM gmi.{table}"
            ).scalars()
            for value in values:
                if type(value) is bytes and any(
                    value == private for private in forbidden_bytes
                ):
                    raise _AcceptanceFailure()
                if type(value) is str and any(
                    private in value for private in forbidden_text
                ):
                    raise _AcceptanceFailure()
                if isinstance(value, (dict, list)):
                    rendered = json.dumps(value, sort_keys=True, separators=(",", ":"))
                    if any(private in rendered for private in forbidden_text):
                        raise _AcceptanceFailure()


def _verify_creation_replay_and_collision(
    runtime: _Runtime,
    session_factory: AuthPostgresqlSessionFactory,
) -> list[_Material]:
    observed_materials: list[_Material] = []
    for marker, intent in ((1, "sign_in"), (2, "sign_up")):
        _clear_rows(runtime.admin_engine)
        material = _material(marker, intent=cast(Literal["sign_in", "sign_up"], intent))
        observed_materials.append(material)
        result, factory, uuid_calls, entropy_calls = _run_service(
            session_factory, material
        )
        _assert_started_run(runtime, material, result, factory)
        if uuid_calls != (3 if intent == "sign_up" else 2) or entropy_calls != (
            32,
            32,
            32,
            32,
            12,
        ):
            raise _AcceptanceFailure()

    _clear_rows(runtime.admin_engine)
    replay = _material(3)
    observed_materials.append(replay)
    first, first_factory, _, _ = _run_service(session_factory, replay)
    _assert_started_run(runtime, replay, first, first_factory)
    second, second_factory, _, _ = _run_service(session_factory, replay)
    if (
        second != first
        or second_factory.instances[0]._gateway is None
        or len(second_factory.instances[0]._gateway.results) != 1
        or second_factory.instances[0]._gateway.results[0].replayed is not True
        or _database_counts(runtime.admin_engine) != (1, 1)
    ):
        raise _AcceptanceFailure()

    original_row = _attempt_rows(runtime.admin_engine)[0]
    divergent = _material(3, entropy_marker=30)
    observed_materials.append(divergent)
    collision, collision_factory, _, _ = _run_service(session_factory, divergent)
    if (
        collision.outcome is not OidcInitiationOutcome.SERVICE_UNAVAILABLE
        or collision.authorization_request_intent is not None
        or collision.transaction_cookie_intent is not None
        or collision_factory.instances[0].rollbacks != 1
        or collision_factory.instances[0].commits != 0
        or _attempt_rows(runtime.admin_engine)[0] != original_row
        or _database_counts(runtime.admin_engine) != (1, 1)
    ):
        raise _AcceptanceFailure()
    return observed_materials


def _verify_failure_ambiguity(
    runtime: _Runtime,
    session_factory: AuthPostgresqlSessionFactory,
) -> list[_Material]:
    observed: list[_Material] = []
    for marker, mode, expected_counts, expected_rollback in (
        (4, "create_failure", (0, 0), 1),
        (5, "commit_before", (0, 0), 0),
        (6, "commit_after", (1, 1), 0),
        (7, "close_after", (1, 1), 0),
    ):
        _clear_rows(runtime.admin_engine)
        material = _material(marker)
        observed.append(material)
        result, factory, _, _ = _run_service(
            session_factory,
            material,
            mode=cast(
                Literal[
                    "normal",
                    "create_failure",
                    "commit_before",
                    "commit_after",
                    "close_after",
                ],
                mode,
            ),
        )
        instance = factory.instances[0]
        if (
            result.outcome is not OidcInitiationOutcome.SERVICE_UNAVAILABLE
            or result.authorization_request_intent is not None
            or result.transaction_cookie_intent is not None
            or instance.rollbacks != expected_rollback
            or instance.commits != (0 if mode == "create_failure" else 1)
            or instance.exits != 1
            or _database_counts(runtime.admin_engine) != expected_counts
        ):
            raise _AcceptanceFailure()
    return observed


def _concurrent_runs(
    session_factory: AuthPostgresqlSessionFactory,
    materials: tuple[_Material, _Material],
) -> tuple[list[OidcInitiationResult], list[_AuthFactory]]:
    barrier = threading.Barrier(2)
    results: list[OidcInitiationResult] = []
    factories: list[_AuthFactory] = []
    lock = threading.Lock()

    def worker(material: _Material) -> None:
        result, factory, _, _ = _run_service(
            session_factory,
            material,
            barrier=barrier,
        )
        with lock:
            results.append(result)
            factories.append(factory)

    threads = [
        threading.Thread(target=worker, args=(material,)) for material in materials
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    if any(thread.is_alive() for thread in threads) or len(results) != 2:
        raise _AcceptanceFailure()
    return results, factories


def _verify_concurrency(
    runtime: _Runtime,
    session_factory: AuthPostgresqlSessionFactory,
) -> list[_Material]:
    _clear_rows(runtime.admin_engine)
    identical = _material(8)
    exact_results, exact_factories = _concurrent_runs(
        session_factory,
        (identical, identical),
    )
    exact_outcomes = [result.outcome for result in exact_results]
    if (
        any(
            outcome
            not in {
                OidcInitiationOutcome.STARTED,
                OidcInitiationOutcome.SERVICE_UNAVAILABLE,
            }
            for outcome in exact_outcomes
        )
        or OidcInitiationOutcome.STARTED not in exact_outcomes
        or _database_counts(runtime.admin_engine) != (1, 1)
        or any(len(factory.instances) != 1 for factory in exact_factories)
    ):
        raise _AcceptanceFailure()

    _clear_rows(runtime.admin_engine)
    first = _material(9)
    second = _material(9, entropy_marker=90)
    divergent_results, divergent_factories = _concurrent_runs(
        session_factory,
        (first, second),
    )
    divergent_outcomes = [result.outcome for result in divergent_results]
    if (
        divergent_outcomes.count(OidcInitiationOutcome.STARTED) != 1
        or divergent_outcomes.count(OidcInitiationOutcome.SERVICE_UNAVAILABLE) != 1
        or _database_counts(runtime.admin_engine) != (1, 1)
        or any(len(factory.instances) != 1 for factory in divergent_factories)
    ):
        raise _AcceptanceFailure()
    return [identical, first, second]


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


def verify_oidc_authorization_initiation_postgresql(raw_url: str) -> None:
    """Run G17K real-PostgreSQL acceptance and clean task-owned objects."""

    url, suffix = _validate_task_url(raw_url)
    _assert_revision_graph()
    principals = _principals(suffix)
    runtime = _Runtime(admin_engine=create_postgresql_engine(url))
    acceptance_ok = False
    cleanup_ok = False
    stage = "provision"
    try:
        _provision_roles(runtime.admin_engine, principals, suffix=suffix)
        stage = "migration"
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
        session_factory = _auth_session_factory(
            url,
            _principal(principals, "auth"),
            runtime,
        )
        stage = "creation_replay_collision"
        materials = _verify_creation_replay_and_collision(runtime, session_factory)
        stage = "transaction_ambiguity"
        materials.extend(_verify_failure_ambiguity(runtime, session_factory))
        stage = "concurrency"
        materials.extend(_verify_concurrency(runtime, session_factory))
        stage = "privacy"
        _assert_private_material_absent(runtime.admin_engine, materials)
        acceptance_ok = True
    except Exception:
        acceptance_ok = False
    finally:
        cleanup_ok = _cleanup(runtime, principals)
    if not acceptance_ok or not cleanup_ok:
        raise _AcceptanceFailure(stage if not acceptance_ok else "cleanup")


def _success_lines() -> tuple[str, ...]:
    return (
        "PostgreSQL version: 18.6",
        "current database head: g17ai0012",
        "OIDC sign-in and sign-up creation: passed",
        "OIDC durable field and audit parity: passed",
        "OIDC exact replay and divergent collision: passed",
        "OIDC persistence and transaction ambiguity: passed",
        "OIDC bounded concurrency: passed",
        "OIDC raw-material privacy: passed",
        "mandatory skips: 0",
        "cleanup: passed",
    )


def main(argv: Sequence[str] | None = None) -> int:
    arguments = tuple(sys.argv[1:] if argv is None else argv)
    if arguments:
        print("OIDC authorization-initiation PostgreSQL acceptance failed safely.")
        return 2
    raw_url = os.environ.get("GMI_TEST_DATABASE_URL")
    if raw_url is None or not raw_url.strip():
        print("OIDC authorization-initiation PostgreSQL acceptance failed safely.")
        return 2
    try:
        verify_oidc_authorization_initiation_postgresql(raw_url)
    except _AcceptanceFailure as error:
        category = str(error) if str(error) else "acceptance"
        print(
            "OIDC authorization-initiation PostgreSQL acceptance failed safely "
            f"at {category}."
        )
        return 1
    except Exception as error:
        print(
            "OIDC authorization-initiation PostgreSQL acceptance failed safely "
            f"with {type(error).__name__}."
        )
        return 1
    for line in _success_lines():
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
