"""Explicit PostgreSQL acceptance for uncomposed OIDC callback orchestration."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import json
import os
import re
import secrets
import sys
import threading
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal, cast
from uuid import UUID

import httpx
import jwt
from alembic.config import Config
from alembic.script import ScriptDirectory
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.engine import URL, Engine

from alembic import command
from game_market_intel.authentication.oidc_callback import (
    OidcAuthorizationCodeCallbackRequest,
    OidcCallbackOrchestrationService,
    OidcCallbackOutcome,
    OidcCallbackResult,
    OidcProviderCallbackError,
    OidcProviderErrorCallbackRequest,
)
from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationInitiationService,
    OidcInitiationOutcome,
    OidcInitiationProviderConfiguration,
    OidcInitiationRequest,
)
from game_market_intel.authentication.oidc_jwt import OidcProviderClaimPolicy
from game_market_intel.authentication.oidc_provider import (
    OidcProviderProtocolAdapter,
    OidcTokenClientCredential,
)
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
)
from game_market_intel.storage.auth import AuthPersistenceUnitOfWork
from game_market_intel.storage.persistence_errors import PersistenceConflictError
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
_DATABASE_PATTERN = re.compile(r"^gmi_g17p_(?P<suffix>[0-9a-f]{12,32})$")
_ADMIN_PATTERN = re.compile(r"^gmi_g17p_admin_(?P<suffix>[0-9a-f]{12,32})$")
_ROLE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
_EXPECTED_HEAD = "g17ai0012"
_EXPECTED_ROOT = "g16b0001"
_EXPECTED_REVISIONS = 12
_CREATED_AT = datetime(2026, 9, 4, 4, 0, tzinfo=UTC)
_CALLBACK_AT = _CREATED_AT + timedelta(minutes=1)
_FAILURE_AT = _CALLBACK_AT + timedelta(seconds=1)
_ISSUER = "https://oidc.example.test/tenant"
_DISCOVERY_PATH = "/tenant/.well-known/openid-configuration"
_TOKEN_PATH = "/oauth/token"
_JWKS_PATH = "/oauth/jwks"
_CLIENT = "synthetic-client"
_RETURN_DESTINATION = "research_home"
_BUNDLE_ID = "bundle01"
_SEALING_KEY_ID = "seal01"
_HANDLE_KEY = b"h" * 32
_STATE_KEY = b"s" * 32
_NONCE_KEY = b"n" * 32
_SEALING_KEY = b"k" * 32
_PROVIDER = OidcInitiationProviderConfiguration(
    provider_issuer=_ISSUER,
    client_identity=_CLIENT,
    redirect_uri="https://app.example.test/auth/callback",
    scope=("openid", "email"),
)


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
class _InitiatedAttempt:
    authorization_attempt_id: UUID
    cookie_value: str
    state: str
    nonce: str
    authorization_code: str
    correlation_id: UUID
    raw_values: tuple[bytes, ...]


@dataclass(slots=True, repr=False)
class _ProviderScenario:
    private_key: rsa.RSAPrivateKey
    nonce: str
    authorization_code: str
    mode: Literal[
        "available",
        "provider_unavailable",
        "provider_rejected",
        "token_validation_failed",
        "configuration_unavailable",
        "nonce_mismatch",
    ]
    requests: list[str]
    lock: threading.Lock


def _require(condition: bool) -> None:
    if not condition:
        raise _AcceptanceFailure()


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
    _require(scripts.get_heads() == [_EXPECTED_HEAD])
    _require(len(revisions) == _EXPECTED_REVISIONS)
    _require(_EXPECTED_ROOT in by_revision)
    _require(by_revision[_EXPECTED_ROOT].down_revision is None)
    _require(not any(item.is_branch_point or item.is_merge_point for item in revisions))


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
        ("authenticated", "gmi_g17p_authenticated"),
        ("pre_auth", "gmi_g17p_preauth"),
        ("operator", "gmi_g17p_operator"),
        ("auth", "gmi_g17p_auth"),
        ("migration", "gmi_g17p_migration"),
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
        _require(current_user == f"gmi_g17p_admin_{suffix}")
        _require(current_database == f"gmi_g17p_{suffix}")
        _require(
            int(connection.exec_driver_sql("SHOW server_version_num").scalar_one())
            == 180006
        )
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
        _require(existing == 0)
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
                    "'gmi.g17p_acceptance_credential', :credential, true)"
                ),
                {"credential": principal.credential},
            )
            connection.exec_driver_sql(
                "DO $gmi_g17p$ DECLARE acceptance_credential text := "
                "pg_catalog.current_setting('gmi.g17p_acceptance_credential', false); "
                "BEGIN EXECUTE pg_catalog.format("
                "'CREATE ROLE %%I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "NOREPLICATION NOBYPASSRLS PASSWORD %%L', "
                f"'{principal.name}', acceptance_credential); END; $gmi_g17p$;"
            )
            connection.exec_driver_sql(
                "SELECT pg_catalog.set_config("
                "'gmi.g17p_acceptance_credential', '', true)"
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
    url: URL,
    principal: _Principal,
    runtime: _Runtime,
) -> AuthPostgresqlSessionFactory:
    runtime.auth_engine = create_postgresql_engine(_role_url(url, principal))
    return AuthPostgresqlSessionFactory(
        create_postgresql_session_factory(runtime.auth_engine)
    )


def _uow_factory(
    session_factory: AuthPostgresqlSessionFactory,
) -> Callable[[], AuthPersistenceUnitOfWork]:
    def create() -> AuthPersistenceUnitOfWork:
        return cast(
            AuthPersistenceUnitOfWork,
            PostgresqlAuthPersistenceUnitOfWork(session_factory),
        )

    return create


def _marker_uuid(marker: int, offset: int) -> UUID:
    return UUID(int=marker * 100 + offset)


def _transaction_keyring(
    *,
    retiring_at: datetime | None = None,
) -> OidcTransactionHmacKeyring:
    if retiring_at is None:
        return OidcTransactionHmacKeyring(
            active_bundle_key_id=_BUNDLE_ID,
            active_handle_key_bytes=_HANDLE_KEY,
            active_state_key_bytes=_STATE_KEY,
            active_nonce_key_bytes=_NONCE_KEY,
        )
    return OidcTransactionHmacKeyring(
        active_bundle_key_id="active01",
        active_handle_key_bytes=b"1" * 32,
        active_state_key_bytes=b"2" * 32,
        active_nonce_key_bytes=b"3" * 32,
        retiring_bundles=(
            (
                _BUNDLE_ID,
                _HANDLE_KEY,
                _STATE_KEY,
                _NONCE_KEY,
                retiring_at,
            ),
        ),
    )


def _pkce_keyring(
    *,
    retiring_at: datetime | None = None,
    expected_key: bytes = _SEALING_KEY,
) -> OidcPkceSealingKeyring:
    if retiring_at is None:
        return OidcPkceSealingKeyring(
            active_key_id=_SEALING_KEY_ID,
            active_key_bytes=expected_key,
        )
    return OidcPkceSealingKeyring(
        active_key_id="active-seal",
        active_key_bytes=b"4" * 32,
        retiring_keys=((_SEALING_KEY_ID, expected_key, retiring_at),),
    )


def _initiate(
    session_factory: AuthPostgresqlSessionFactory,
    *,
    marker: int,
    intent: Literal["sign_in", "sign_up"] = "sign_in",
    created_at: datetime = _CREATED_AT,
) -> _InitiatedAttempt:
    uuid_values = iter(
        (
            _marker_uuid(marker, 1),
            _marker_uuid(marker, 2),
            _marker_uuid(marker, 3),
        )
    )
    entropy_marker = marker % 180 + 10
    entropy = (
        bytes([entropy_marker]) * 32,
        bytes([entropy_marker + 1]) * 32,
        bytes([entropy_marker + 2]) * 32,
        bytes([entropy_marker + 3]) * 32,
        bytes([entropy_marker + 4]) * 12,
    )
    entropy_values = iter(entropy)
    request = OidcInitiationRequest(
        intent=intent,
        return_destination=_RETURN_DESTINATION,
        correlation_id=_marker_uuid(marker, 4),
    )
    service = OidcAuthorizationInitiationService(
        auth_uow_factory=_uow_factory(session_factory),
        uuid_factory=lambda: next(uuid_values),
        entropy_source=lambda _size: next(entropy_values),
        clock=lambda: created_at,
        transaction_hmac_keyring=_transaction_keyring(),
        pkce_sealing_keyring=_pkce_keyring(),
        provider_configuration=_PROVIDER,
        return_destinations=frozenset({_RETURN_DESTINATION}),
    )
    result = service.initiate(request)
    _require(result.outcome is OidcInitiationOutcome.STARTED)
    authorization = result.authorization_request_intent
    cookie = result.transaction_cookie_intent
    if authorization is None or cookie is None:
        raise _AcceptanceFailure()
    return _InitiatedAttempt(
        authorization_attempt_id=_marker_uuid(marker, 1),
        cookie_value=cookie.cookie_value,
        state=authorization.state,
        nonce=authorization.nonce,
        authorization_code=f"synthetic-code-{marker}",
        correlation_id=_marker_uuid(marker, 5),
        raw_values=entropy,
    )


def _uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _discovery(*, valid: bool = True) -> bytes:
    issuer = _ISSUER if valid else "https://other.example.test/tenant"
    return json.dumps(
        {
            "issuer": issuer,
            "authorization_endpoint": "https://oidc.example.test/oauth/authorize",
            "token_endpoint": "https://oidc.example.test/oauth/token",
            "jwks_uri": "https://oidc.example.test/oauth/jwks",
            "response_types_supported": ["code"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": ["RS256"],
            "token_endpoint_auth_methods_supported": ["client_secret_basic"],
            "scopes_supported": ["openid", "email"],
            "code_challenge_methods_supported": ["S256"],
        },
        separators=(",", ":"),
    ).encode("utf-8")


def _jwk(key: rsa.RSAPrivateKey) -> bytes:
    numbers = key.public_key().public_numbers()
    return json.dumps(
        {
            "keys": [
                {
                    "kty": "RSA",
                    "kid": "key-1",
                    "use": "sig",
                    "key_ops": ["verify"],
                    "alg": "RS256",
                    "n": _uint(numbers.n),
                    "e": _uint(numbers.e),
                }
            ]
        },
        separators=(",", ":"),
    ).encode("utf-8")


def _hash_claim(value: str) -> str:
    return (
        base64.urlsafe_b64encode(hashlib.sha256(value.encode("ascii")).digest()[:16])
        .rstrip(b"=")
        .decode("ascii")
    )


def _id_token(scenario: _ProviderScenario) -> str:
    access_token = "synthetic-access"
    now_seconds = int(_CALLBACK_AT.timestamp())
    nonce = (
        base64.urlsafe_b64encode(b"x" * 32).rstrip(b"=").decode("ascii")
        if scenario.mode == "nonce_mismatch"
        else scenario.nonce
    )
    return jwt.encode(
        {
            "iss": _ISSUER,
            "sub": "synthetic-subject",
            "aud": _CLIENT,
            "azp": _CLIENT,
            "exp": now_seconds + 300,
            "iat": now_seconds,
            "auth_time": now_seconds - 10,
            "email": "synthetic@example.test",
            "email_verified": True,
            "nonce": nonce,
            "amr": ["pwd"],
            "at_hash": _hash_claim(access_token),
            "c_hash": _hash_claim(scenario.authorization_code),
        },
        scenario.private_key,
        algorithm="RS256",
        headers={"kid": "key-1", "typ": "JWT"},
    )


def _provider_adapter(scenario: _ProviderScenario) -> OidcProviderProtocolAdapter:
    def handler(request: httpx.Request) -> httpx.Response:
        with scenario.lock:
            scenario.requests.append(request.url.path)
        if scenario.mode == "provider_unavailable":
            return httpx.Response(503, request=request)
        if request.url.path == _DISCOVERY_PATH:
            return httpx.Response(
                200,
                headers={"Content-Type": "application/json"},
                content=_discovery(valid=scenario.mode != "configuration_unavailable"),
                request=request,
            )
        if request.url.path == _TOKEN_PATH:
            if scenario.mode == "provider_rejected":
                body = b'{"error":"access_denied"}'
                return httpx.Response(
                    400,
                    headers={"Content-Type": "application/json"},
                    content=body,
                    request=request,
                )
            id_token = (
                "invalid-token"
                if scenario.mode == "token_validation_failed"
                else _id_token(scenario)
            )
            body = json.dumps(
                {
                    "access_token": "synthetic-access",
                    "token_type": "Bearer",
                    "id_token": id_token,
                    "expires_in": 300,
                    "scope": "openid email",
                },
                separators=(",", ":"),
            ).encode("utf-8")
            return httpx.Response(
                200,
                headers={"Content-Type": "application/json"},
                content=body,
                request=request,
            )
        _require(request.url.path == _JWKS_PATH)
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=_jwk(scenario.private_key),
            request=request,
        )

    return OidcProviderProtocolAdapter(
        provider_configuration=_PROVIDER,
        endpoint_origin_policy=OidcEndpointOriginPolicy(
            frozenset({"https://oidc.example.test", "https://app.example.test"})
        ),
        wall_clock=lambda: _CALLBACK_AT,
        monotonic_clock=lambda: 100.0,
        transport=httpx.MockTransport(handler),
        token_client_credential=OidcTokenClientCredential(
            _CLIENT,
            "synthetic-client-secret",
        ),
        provider_claim_policy=OidcProviderClaimPolicy(validator=lambda _claims: True),
    )


def _run_callback(
    session_factory: AuthPostgresqlSessionFactory,
    attempt: _InitiatedAttempt,
    *,
    callback_marker: int,
    mode: Literal[
        "available",
        "provider_unavailable",
        "provider_rejected",
        "token_validation_failed",
        "configuration_unavailable",
        "nonce_mismatch",
    ] = "available",
    provider_error: OidcProviderCallbackError | None = None,
    state: str | None = None,
    callback_at: datetime = _CALLBACK_AT,
    transaction_keyring: OidcTransactionHmacKeyring | None = None,
    pkce_keyring: OidcPkceSealingKeyring | None = None,
    private_key: rsa.RSAPrivateKey | None = None,
    shared_requests: list[str] | None = None,
    shared_lock: threading.Lock | None = None,
    consume_event_id_override: UUID | None = None,
    failure_event_id_override: UUID | None = None,
) -> tuple[OidcCallbackResult, tuple[str, ...], UUID, UUID]:
    requests = [] if shared_requests is None else shared_requests
    lock = threading.Lock() if shared_lock is None else shared_lock
    scenario = _ProviderScenario(
        private_key=private_key
        or rsa.generate_private_key(public_exponent=65537, key_size=2048),
        nonce=attempt.nonce,
        authorization_code=attempt.authorization_code,
        mode=mode,
        requests=requests,
        lock=lock,
    )
    adapter = _provider_adapter(scenario)
    consume_event_id = consume_event_id_override or _marker_uuid(callback_marker, 20)
    failure_event_id = failure_event_id_override or _marker_uuid(callback_marker, 21)
    uuid_values = iter((consume_event_id, failure_event_id))
    clock_values = iter((callback_at, callback_at + timedelta(seconds=1)))
    service = OidcCallbackOrchestrationService(
        transaction_hmac_keyring=transaction_keyring or _transaction_keyring(),
        pkce_sealing_keyring=pkce_keyring or _pkce_keyring(),
        auth_uow_factory=_uow_factory(session_factory),
        provider_adapter=adapter,
        wall_clock=lambda: next(clock_values),
        uuid_factory=lambda: next(uuid_values),
    )
    request = (
        OidcProviderErrorCallbackRequest(
            attempt.cookie_value,
            state or attempt.state,
            provider_error,
            attempt.correlation_id,
        )
        if provider_error is not None
        else OidcAuthorizationCodeCallbackRequest(
            attempt.cookie_value,
            state or attempt.state,
            attempt.authorization_code,
            attempt.correlation_id,
        )
    )

    async def complete() -> OidcCallbackResult:
        try:
            return await service.complete_callback(request)
        finally:
            await adapter.aclose()

    result = asyncio.run(complete())
    return result, tuple(requests), consume_event_id, failure_event_id


def _clear_rows(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "TRUNCATE TABLE gmi.security_audit_events, "
            "gmi.application_sessions, gmi.external_identities, "
            "gmi.oidc_authorization_attempts, gmi.users CASCADE"
        )


def _attempt_row(engine: Engine, attempt_id: UUID) -> dict[str, object] | None:
    with engine.connect() as connection:
        row = (
            connection.execute(
                text(
                    "SELECT authorization_attempt_id, consumed_at, failed_at, "
                    "failure_category, completed_at, nonce_digest, "
                    "sealed_pkce_verifier FROM gmi.oidc_authorization_attempts "
                    "WHERE authorization_attempt_id = :attempt_id"
                ),
                {"attempt_id": attempt_id},
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else dict(row)


def _audit_rows(engine: Engine) -> list[dict[str, object]]:
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text(
                    "SELECT security_audit_event_id, occurred_at, event_name, "
                    "outcome, reason_code, authorization_attempt_id, "
                    "correlation_id FROM gmi.security_audit_events "
                    "ORDER BY occurred_at, security_audit_event_id"
                )
            ).mappings()
        ]


def _session_count(engine: Engine) -> int:
    with engine.connect() as connection:
        return int(
            connection.exec_driver_sql(
                "SELECT count(*) FROM gmi.application_sessions"
            ).scalar_one()
        )


def _audit_row(engine: Engine, event_id: UUID) -> dict[str, object] | None:
    with engine.connect() as connection:
        row = (
            connection.execute(
                text(
                    "SELECT security_audit_event_id, occurred_at, event_name, "
                    "outcome, reason_code, authorization_attempt_id, intent, "
                    "correlation_id FROM gmi.security_audit_events "
                    "WHERE security_audit_event_id = :event_id"
                ),
                {"event_id": event_id},
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else dict(row)


def _expect_restart(result: OidcCallbackResult) -> None:
    _require(result.outcome is OidcCallbackOutcome.RESTART_REQUIRED)
    _require(result.handoff_material is None)


def _assert_terminal(
    engine: Engine,
    attempt: _InitiatedAttempt,
    *,
    expected_category: str,
    failure_event_id: UUID,
    failure_at: datetime = _FAILURE_AT,
) -> None:
    row = _attempt_row(engine, attempt.authorization_attempt_id)
    if row is None:
        raise _AcceptanceFailure()
    _require(row["consumed_at"] == _CALLBACK_AT)
    _require(row["failed_at"] == failure_at)
    _require(row["failure_category"] == expected_category)
    audit = _audit_row(engine, failure_event_id)
    if audit is None:
        raise _AcceptanceFailure()
    _require(audit["event_name"] == "oidc_callback_failed")
    _require(audit["reason_code"] == expected_category)
    _require(audit["authorization_attempt_id"] == attempt.authorization_attempt_id)
    expected_outcome = (
        "unavailable"
        if expected_category in {"provider_unavailable", "sealed_verifier_unavailable"}
        else "rejected"
    )
    _require(audit["outcome"] == expected_outcome)


def _verify_successful_callbacks(
    engine: Engine,
    session_factory: AuthPostgresqlSessionFactory,
) -> list[_InitiatedAttempt]:
    attempts: list[_InitiatedAttempt] = []
    cases: tuple[tuple[int, Literal["sign_in", "sign_up"]], ...] = (
        (10, "sign_in"),
        (11, "sign_up"),
    )
    for marker, intent in cases:
        _clear_rows(engine)
        attempt = _initiate(session_factory, marker=marker, intent=intent)
        result, requests, consume_event_id, failure_event_id = _run_callback(
            session_factory,
            attempt,
            callback_marker=marker,
        )
        _require(result.outcome is OidcCallbackOutcome.HANDOFF_READY)
        handoff = result.handoff_material
        if handoff is None:
            raise _AcceptanceFailure()
        _require(handoff.authorization_attempt_id == attempt.authorization_attempt_id)
        _require(handoff.intent == intent)
        _require(handoff.identity.issuer == _ISSUER)
        _require(handoff.identity.subject == "synthetic-subject")
        _require(handoff.identity.raw_verified_email == "synthetic@example.test")
        _require(handoff.return_destination == _RETURN_DESTINATION)
        _require(handoff.correlation_id == attempt.correlation_id)
        _require(requests == (_DISCOVERY_PATH, _TOKEN_PATH, _JWKS_PATH))
        row = _attempt_row(engine, attempt.authorization_attempt_id)
        if row is None:
            raise _AcceptanceFailure()
        _require(row["consumed_at"] == _CALLBACK_AT)
        _require(row["failed_at"] is None)
        consume_audit = _audit_row(engine, consume_event_id)
        if consume_audit is None:
            raise _AcceptanceFailure()
        _require(consume_audit["event_name"] == "oidc_authorization_consumed")
        _require(consume_audit["outcome"] == "consumed")
        _require(consume_audit["reason_code"] is None)
        _require(_audit_row(engine, failure_event_id) is None)
        _require(_session_count(engine) == 0)
        attempts.append(attempt)
    return attempts


def _verify_provider_errors(
    engine: Engine,
    session_factory: AuthPostgresqlSessionFactory,
) -> None:
    cases = (
        (20, OidcProviderCallbackError.ACCESS_DENIED, "provider_rejected"),
        (21, OidcProviderCallbackError.LOGIN_REQUIRED, "provider_rejected"),
        (22, OidcProviderCallbackError.INTERACTION_REQUIRED, "provider_rejected"),
        (23, OidcProviderCallbackError.TEMPORARILY_UNAVAILABLE, "provider_unavailable"),
        (24, OidcProviderCallbackError.SERVER_ERROR, "provider_unavailable"),
    )
    for marker, provider_error, category in cases:
        _clear_rows(engine)
        attempt = _initiate(session_factory, marker=marker)
        result, requests, _consume_event_id, failure_event_id = _run_callback(
            session_factory,
            attempt,
            callback_marker=marker,
            provider_error=provider_error,
        )
        _expect_restart(result)
        _require(not requests)
        _assert_terminal(
            engine,
            attempt,
            expected_category=category,
            failure_event_id=failure_event_id,
        )
        _require(_session_count(engine) == 0)


def _valid_other_state(marker: int) -> str:
    return base64.urlsafe_b64encode(bytes([marker]) * 32).rstrip(b"=").decode("ascii")


def _cleanup_attempts(
    session_factory: AuthPostgresqlSessionFactory,
    *,
    observed_at: datetime,
) -> int:
    with _uow_factory(session_factory)() as unit_of_work:
        result = unit_of_work.gateway.cleanup_oidc_authorization_attempts(
            observed_at=observed_at,
            max_rows=500,
        )
        unit_of_work.commit()
    return result.deleted_count


def _verify_consume_unavailable(
    engine: Engine,
    session_factory: AuthPostgresqlSessionFactory,
) -> None:
    _clear_rows(engine)
    absent = _initiate(session_factory, marker=30)
    _clear_rows(engine)
    result, requests, consume_event_id, _ = _run_callback(
        session_factory,
        absent,
        callback_marker=30,
    )
    _expect_restart(result)
    _require(not requests)
    audit = _audit_row(engine, consume_event_id)
    if audit is None:
        raise _AcceptanceFailure()
    _require(audit["reason_code"] == "callback_rejected")
    _require(audit["authorization_attempt_id"] is None)

    _clear_rows(engine)
    mismatch = _initiate(session_factory, marker=31)
    result, requests, consume_event_id, _ = _run_callback(
        session_factory,
        mismatch,
        callback_marker=31,
        state=_valid_other_state(231),
    )
    _expect_restart(result)
    _require(not requests)
    row = _attempt_row(engine, mismatch.authorization_attempt_id)
    _require(row is not None and row["failure_category"] == "state_mismatch")
    audit = _audit_row(engine, consume_event_id)
    _require(audit is not None and audit["reason_code"] == "state_mismatch")

    _clear_rows(engine)
    expired = _initiate(
        session_factory,
        marker=32,
        created_at=_CREATED_AT - timedelta(minutes=9),
    )
    result, requests, consume_event_id, _ = _run_callback(
        session_factory,
        expired,
        callback_marker=32,
    )
    _expect_restart(result)
    _require(not requests)
    row = _attempt_row(engine, expired.authorization_attempt_id)
    _require(row is not None and row["failure_category"] == "expired")
    audit = _audit_row(engine, consume_event_id)
    _require(audit is not None and audit["reason_code"] == "expired")

    _clear_rows(engine)
    consumed = _initiate(session_factory, marker=33)
    winner, winner_requests, _, _ = _run_callback(
        session_factory,
        consumed,
        callback_marker=33,
    )
    _require(winner.outcome is OidcCallbackOutcome.HANDOFF_READY)
    duplicate, duplicate_requests, _, _ = _run_callback(
        session_factory,
        consumed,
        callback_marker=34,
    )
    _expect_restart(duplicate)
    _require(len(winner_requests) == 3 and not duplicate_requests)

    _clear_rows(engine)
    failed = _initiate(session_factory, marker=35)
    first, _, _, _ = _run_callback(
        session_factory,
        failed,
        callback_marker=35,
        provider_error=OidcProviderCallbackError.ACCESS_DENIED,
    )
    _expect_restart(first)
    again, requests, _, _ = _run_callback(
        session_factory,
        failed,
        callback_marker=36,
    )
    _expect_restart(again)
    _require(not requests)

    _clear_rows(engine)
    old = _initiate(
        session_factory,
        marker=37,
        created_at=_CREATED_AT - timedelta(hours=26),
    )
    _require(
        _cleanup_attempts(
            session_factory,
            observed_at=_CALLBACK_AT,
        )
        == 1
    )
    result, requests, _, _ = _run_callback(
        session_factory,
        old,
        callback_marker=37,
    )
    _expect_restart(result)
    _require(not requests)
    _require(_attempt_row(engine, old.authorization_attempt_id) is None)


def _verify_key_boundaries(
    engine: Engine,
    session_factory: AuthPostgresqlSessionFactory,
) -> None:
    _clear_rows(engine)
    active = _initiate(session_factory, marker=40)
    result, requests, _, _ = _run_callback(
        session_factory,
        active,
        callback_marker=40,
    )
    _require(result.outcome is OidcCallbackOutcome.HANDOFF_READY and len(requests) == 3)

    _clear_rows(engine)
    retiring = _initiate(session_factory, marker=41)
    result, requests, _, _ = _run_callback(
        session_factory,
        retiring,
        callback_marker=41,
        transaction_keyring=_transaction_keyring(
            retiring_at=_CALLBACK_AT - timedelta(minutes=1)
        ),
        pkce_keyring=_pkce_keyring(retiring_at=_CALLBACK_AT - timedelta(minutes=1)),
    )
    _require(result.outcome is OidcCallbackOutcome.HANDOFF_READY and len(requests) == 3)

    _clear_rows(engine)
    ineligible_bundle = _initiate(session_factory, marker=42)
    result, requests, _, _ = _run_callback(
        session_factory,
        ineligible_bundle,
        callback_marker=42,
        transaction_keyring=_transaction_keyring(
            retiring_at=_CALLBACK_AT - timedelta(minutes=11)
        ),
    )
    _expect_restart(result)
    _require(not requests)
    row = _attempt_row(engine, ineligible_bundle.authorization_attempt_id)
    _require(row is not None and row["consumed_at"] is None)

    for marker, keyring in (
        (
            43,
            _pkce_keyring(retiring_at=_CALLBACK_AT - timedelta(minutes=11)),
        ),
        (
            44,
            OidcPkceSealingKeyring(
                active_key_id="other-seal",
                active_key_bytes=b"5" * 32,
            ),
        ),
        (45, _pkce_keyring(expected_key=b"z" * 32)),
    ):
        _clear_rows(engine)
        attempt = _initiate(session_factory, marker=marker)
        result, requests, _, failure_event_id = _run_callback(
            session_factory,
            attempt,
            callback_marker=marker,
            pkce_keyring=keyring,
        )
        _expect_restart(result)
        _require(not requests)
        _assert_terminal(
            engine,
            attempt,
            expected_category="sealed_verifier_unavailable",
            failure_event_id=failure_event_id,
        )


def _verify_runtime_failures(
    engine: Engine,
    session_factory: AuthPostgresqlSessionFactory,
) -> None:
    cases = (
        (50, "provider_unavailable", "provider_unavailable"),
        (51, "provider_rejected", "provider_rejected"),
        (52, "token_validation_failed", "token_validation_failed"),
        (53, "configuration_unavailable", "provider_unavailable"),
        (54, "nonce_mismatch", "token_validation_failed"),
    )
    for marker, mode, category in cases:
        _clear_rows(engine)
        attempt = _initiate(session_factory, marker=marker)
        result, requests, _, failure_event_id = _run_callback(
            session_factory,
            attempt,
            callback_marker=marker,
            mode=cast(
                Literal[
                    "available",
                    "provider_unavailable",
                    "provider_rejected",
                    "token_validation_failed",
                    "configuration_unavailable",
                    "nonce_mismatch",
                ],
                mode,
            ),
        )
        _expect_restart(result)
        _require(requests.count(_TOKEN_PATH) <= 1)
        _assert_terminal(
            engine,
            attempt,
            expected_category=category,
            failure_event_id=failure_event_id,
        )
        _require(_session_count(engine) == 0)


def _record_failure_direct(
    session_factory: AuthPostgresqlSessionFactory,
    *,
    attempt_id: UUID,
    category: str,
    observed_at: datetime,
    event_id: UUID,
    correlation_id: UUID,
) -> object:
    with _uow_factory(session_factory)() as unit_of_work:
        result = unit_of_work.gateway.record_oidc_authorization_attempt_failure(
            authorization_attempt_id=attempt_id,
            failure_category=cast(object, category),  # type: ignore[arg-type]
            observed_at=observed_at,
            audit_event_id=event_id,
            correlation_id=correlation_id,
        )
        unit_of_work.commit()
        return result


def _expect_persistence_conflict(operation: Callable[[], object]) -> None:
    try:
        operation()
    except PersistenceConflictError:
        return
    raise _AcceptanceFailure()


def _verify_replay_and_collisions(
    engine: Engine,
    session_factory: AuthPostgresqlSessionFactory,
) -> None:
    _clear_rows(engine)
    attempt = _initiate(session_factory, marker=60)
    result, _, _, failure_event_id = _run_callback(
        session_factory,
        attempt,
        callback_marker=60,
        provider_error=OidcProviderCallbackError.ACCESS_DENIED,
    )
    _expect_restart(result)
    replay = _record_failure_direct(
        session_factory,
        attempt_id=attempt.authorization_attempt_id,
        category="provider_rejected",
        observed_at=_FAILURE_AT,
        event_id=failure_event_id,
        correlation_id=attempt.correlation_id,
    )
    _require(getattr(replay, "outcome", None) == "failed")
    _require(getattr(replay, "replayed", None) is True)
    before = tuple(_audit_rows(engine))
    divergent = (
        (
            "token_validation_failed",
            _FAILURE_AT,
            failure_event_id,
            attempt.correlation_id,
        ),
        (
            "provider_rejected",
            _FAILURE_AT + timedelta(seconds=1),
            failure_event_id,
            attempt.correlation_id,
        ),
        (
            "provider_rejected",
            _FAILURE_AT,
            _marker_uuid(61, 21),
            attempt.correlation_id,
        ),
        ("provider_rejected", _FAILURE_AT, failure_event_id, _marker_uuid(61, 22)),
    )
    for category, observed_at, event_id, correlation_id in divergent:

        def collision_operation(
            category: str = category,
            observed_at: datetime = observed_at,
            event_id: UUID = event_id,
            correlation_id: UUID = correlation_id,
        ) -> object:
            return _record_failure_direct(
                session_factory,
                attempt_id=attempt.authorization_attempt_id,
                category=category,
                observed_at=observed_at,
                event_id=event_id,
                correlation_id=correlation_id,
            )

        _expect_persistence_conflict(collision_operation)
    _require(tuple(_audit_rows(engine)) == before)

    _clear_rows(engine)
    first = _initiate(session_factory, marker=62)
    winner, _, _, _ = _run_callback(
        session_factory,
        first,
        callback_marker=62,
    )
    _require(winner.outcome is OidcCallbackOutcome.HANDOFF_READY)
    second = _initiate(session_factory, marker=63)
    collision, requests, _, _ = _run_callback(
        session_factory,
        second,
        callback_marker=62,
    )
    _expect_restart(collision)
    _require(not requests)
    second_row = _attempt_row(engine, second.authorization_attempt_id)
    _require(second_row is not None and second_row["consumed_at"] is None)

    _clear_rows(engine)
    first = _initiate(session_factory, marker=64)
    first_result, _, _, first_failure_event_id = _run_callback(
        session_factory,
        first,
        callback_marker=64,
        provider_error=OidcProviderCallbackError.ACCESS_DENIED,
    )
    _expect_restart(first_result)
    second = _initiate(session_factory, marker=65)
    second_result, requests, _, _ = _run_callback(
        session_factory,
        second,
        callback_marker=65,
        provider_error=OidcProviderCallbackError.ACCESS_DENIED,
        failure_event_id_override=first_failure_event_id,
    )
    _expect_restart(second_result)
    _require(not requests)
    row = _attempt_row(engine, second.authorization_attempt_id)
    if row is None:
        raise _AcceptanceFailure()
    _require(row["consumed_at"] == _CALLBACK_AT)
    _require(row["failed_at"] is None)


def _concurrent_callbacks(
    session_factory: AuthPostgresqlSessionFactory,
    attempt: _InitiatedAttempt,
    callbacks: tuple[tuple[OidcProviderCallbackError | None, str | None], ...],
    *,
    callback_at: datetime = _CALLBACK_AT,
) -> tuple[list[OidcCallbackResult], list[str]]:
    barrier = threading.Barrier(len(callbacks))
    results: list[OidcCallbackResult] = []
    errors: list[BaseException] = []
    requests: list[str] = []
    lock = threading.Lock()
    provider_lock = threading.Lock()
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def worker(
        provider_error: OidcProviderCallbackError | None, state: str | None
    ) -> None:
        try:
            barrier.wait(timeout=15)
            result, _, _, _ = _run_callback(
                session_factory,
                attempt,
                callback_marker=70,
                provider_error=provider_error,
                state=state,
                callback_at=callback_at,
                private_key=private_key,
                shared_requests=requests,
                shared_lock=provider_lock,
            )
            with lock:
                results.append(result)
        except BaseException as error:
            with lock:
                errors.append(error)

    with ThreadPoolExecutor(max_workers=len(callbacks)) as executor:
        futures = [executor.submit(worker, *callback) for callback in callbacks]
        for future in futures:
            future.result(timeout=30)
    _require(not errors and len(results) == len(callbacks))
    return results, requests


def _verify_concurrency(
    engine: Engine,
    session_factory: AuthPostgresqlSessionFactory,
) -> None:
    cases = (
        ((None, None), (None, None)),
        ((None, None), (OidcProviderCallbackError.ACCESS_DENIED, None)),
        ((None, None), (None, _valid_other_state(232))),
    )
    for marker, callbacks in enumerate(cases, start=70):
        _clear_rows(engine)
        attempt = _initiate(session_factory, marker=marker)
        results, requests = _concurrent_callbacks(
            session_factory,
            attempt,
            cast(
                tuple[tuple[OidcProviderCallbackError | None, str | None], ...],
                callbacks,
            ),
        )
        _require(
            sum(
                result.outcome is OidcCallbackOutcome.HANDOFF_READY
                for result in results
            )
            <= 1
        )
        _require(requests.count(_TOKEN_PATH) <= 1)
        _require(requests.count(_DISCOVERY_PATH) <= 1)
        _require(requests.count(_JWKS_PATH) <= 1)
        row = _attempt_row(engine, attempt.authorization_attempt_id)
        if row is None:
            raise _AcceptanceFailure()
        _require(row["consumed_at"] is not None or row["failed_at"] is not None)

    duplicate, duplicate_requests, _, _ = _run_callback(
        session_factory,
        attempt,
        callback_marker=71,
    )
    _expect_restart(duplicate)
    _require(not duplicate_requests)

    _clear_rows(engine)
    old_created = _CREATED_AT - timedelta(hours=26)
    attempt = _initiate(session_factory, marker=79, created_at=old_created)
    barrier = threading.Barrier(2)
    callback_results: list[OidcCallbackResult] = []
    cleanup_results: list[int] = []
    errors: list[BaseException] = []
    cleanup_requests: list[str] = []
    lock = threading.Lock()

    def callback_worker() -> None:
        try:
            barrier.wait(timeout=15)
            result, _, _, _ = _run_callback(
                session_factory,
                attempt,
                callback_marker=79,
                callback_at=old_created + timedelta(minutes=1),
                shared_requests=cleanup_requests,
                shared_lock=lock,
            )
            callback_results.append(result)
        except BaseException as error:
            errors.append(error)

    def cleanup_worker() -> None:
        try:
            barrier.wait(timeout=15)
            cleanup_results.append(
                _cleanup_attempts(session_factory, observed_at=_CALLBACK_AT)
            )
        except BaseException as error:
            errors.append(error)

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(callback_worker)
        second = executor.submit(cleanup_worker)
        first.result(timeout=30)
        second.result(timeout=30)
    _require(not errors and len(callback_results) == 1 and len(cleanup_results) == 1)
    _require(cleanup_requests.count(_TOKEN_PATH) <= 1)


def _verify_privacy(
    engine: Engine,
    session_factory: AuthPostgresqlSessionFactory,
) -> None:
    _clear_rows(engine)
    attempt = _initiate(session_factory, marker=80)
    result, requests, _, _ = _run_callback(
        session_factory,
        attempt,
        callback_marker=80,
    )
    _require(result.outcome is OidcCallbackOutcome.HANDOFF_READY)
    with engine.connect() as connection:
        attempt_row = connection.execute(
            text(
                "SELECT handle_digest, state_digest, nonce_digest, "
                "sealed_pkce_verifier FROM gmi.oidc_authorization_attempts "
                "WHERE authorization_attempt_id = :attempt_id"
            ),
            {"attempt_id": attempt.authorization_attempt_id},
        ).one()
        audit_text = "\n".join(
            str(value)
            for row in connection.exec_driver_sql(
                "SELECT event_name, outcome, reason_code, correlation_id "
                "FROM gmi.security_audit_events"
            )
            for value in row
        )
    for raw in attempt.raw_values:
        _require(raw not in tuple(bytes(value) for value in attempt_row))
        _require(
            base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") not in audit_text
        )
    private_strings = (
        attempt.cookie_value,
        attempt.state,
        attempt.nonce,
        attempt.authorization_code,
        "synthetic-access",
        "synthetic-client-secret",
    )
    rendered = repr(result) + repr(requests) + audit_text
    _require(not any(value in rendered for value in private_strings))
    _require(_session_count(engine) == 0)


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
            _role_url(runtime.admin_engine.url, migration)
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
            role_names = [principal.name for principal in principals] + [
                specification.name for specification in CAPABILITY_ROLE_SPECIFICATIONS
            ]
            residue = int(
                connection.execute(
                    text(
                        "SELECT count(*) FROM pg_catalog.pg_roles "
                        "WHERE rolname = ANY(CAST(:names AS text[]))"
                    ),
                    {"names": role_names},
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


def verify_oidc_callback_orchestration_postgresql(raw_url: str) -> None:
    """Run G17P callback orchestration acceptance and clean task-owned objects."""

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
            _require(
                connection.exec_driver_sql(
                    "SELECT version_num FROM public.gmi_alembic_version"
                ).scalar_one()
                == _EXPECTED_HEAD
            )
        session_factory = _auth_session_factory(
            url,
            _principal(principals, "auth"),
            runtime,
        )
        stage = "successful_callbacks"
        _verify_successful_callbacks(runtime.admin_engine, session_factory)
        stage = "provider_errors"
        _verify_provider_errors(runtime.admin_engine, session_factory)
        stage = "consume_unavailable"
        _verify_consume_unavailable(runtime.admin_engine, session_factory)
        stage = "key_boundaries"
        _verify_key_boundaries(runtime.admin_engine, session_factory)
        stage = "runtime_failures"
        _verify_runtime_failures(runtime.admin_engine, session_factory)
        stage = "replay_collisions"
        _verify_replay_and_collisions(runtime.admin_engine, session_factory)
        stage = "concurrency"
        _verify_concurrency(runtime.admin_engine, session_factory)
        stage = "privacy"
        _verify_privacy(runtime.admin_engine, session_factory)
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
        "migration graph: g16b0001 -> g17ai0012 (12 revisions)",
        "OIDC sign-in and sign-up callback handoff: passed",
        "OIDC provider-error and no-oracle handling: passed",
        "OIDC active, retiring, and unavailable key boundaries: passed",
        "OIDC Runtime-2 failure and audit parity: passed",
        "OIDC replay and collision safety: passed",
        "OIDC callback and cleanup concurrency: passed",
        "OIDC private-material and session-mutation boundary: passed",
        "provider transport: httpx.MockTransport (zero live requests)",
        "mandatory skips: 0",
        "cleanup: passed",
    )


def main(argv: Sequence[str] | None = None) -> int:
    arguments = tuple(sys.argv[1:] if argv is None else argv)
    if arguments:
        print("OIDC callback orchestration PostgreSQL acceptance failed safely.")
        return 2
    raw_url = os.environ.get("GMI_TEST_DATABASE_URL")
    if raw_url is None or not raw_url.strip():
        print("OIDC callback orchestration PostgreSQL acceptance failed safely.")
        return 2
    try:
        verify_oidc_callback_orchestration_postgresql(raw_url)
    except _AcceptanceFailure as error:
        category = str(error) if str(error) else "acceptance"
        print(
            "OIDC callback orchestration PostgreSQL acceptance failed safely "
            f"at {category}."
        )
        return 1
    except Exception as error:
        print(
            "OIDC callback orchestration PostgreSQL acceptance failed safely "
            f"with {type(error).__name__}."
        )
        return 1
    for line in _success_lines():
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
