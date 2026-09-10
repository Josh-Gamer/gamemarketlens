"""Real-PostgreSQL acceptance for provider-neutral OIDC authentication handoff."""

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
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import TracebackType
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
from game_market_intel.authentication.auth_mutation_security import (
    AuthMutationHmacKeyring,
)
from game_market_intel.authentication.oidc_callback import (
    OidcAuthorizationCodeCallbackRequest,
    OidcCallbackHandoffMaterial,
    OidcCallbackOrchestrationService,
    OidcCallbackOutcome,
    OidcTransactionBoundIdentity,
)
from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_handoff import (
    OidcAuthenticationHandoffOutcome,
    OidcAuthenticationHandoffRequest,
    OidcAuthenticationHandoffService,
)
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
from game_market_intel.authentication.session_client_metadata import (
    SafeBrowserClientMetadata,
)
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    SessionHmacKeyring,
)
from game_market_intel.storage.auth import (
    AuthPersistenceGateway,
    AuthPersistenceUnitOfWork,
    ExistingBindingSignInSessionRequest,
    ExistingBindingSignInSessionResult,
    VerifiedSelfRegistrationActivationRequest,
    VerifiedSelfRegistrationActivationResult,
)
from game_market_intel.storage.postgresql import (
    CAPABILITY_ROLE_MEMBERSHIPS,
    CAPABILITY_ROLE_SPECIFICATIONS,
    ENVIRONMENT_LOGIN_MEMBERSHIPS,
    AuthPostgresqlSessionFactory,
    PostgresqlAuthPersistenceUnitOfWork,
    PostgresqlPreAuthPersistenceUnitOfWork,
    PreAuthPostgresqlSessionFactory,
    create_postgresql_engine,
    parse_postgresql_url,
)
from game_market_intel.storage.postgresql.session import (
    create_postgresql_session_factory,
)
from game_market_intel.storage.pre_auth import (
    PreAuthApplicationSessionProjection,
    PreAuthExternalIdentityProjection,
    PreAuthPersistenceUnitOfWork,
    PreAuthResolver,
)

_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
_ALEMBIC_INI = os.path.join(_BACKEND_ROOT, "alembic.ini")
_DATABASE_PATTERN = re.compile(r"^gmi_g17s_(?P<suffix>[0-9a-f]{12,32})$")
_ADMIN_PATTERN = re.compile(r"^gmi_g17s_admin_(?P<suffix>[0-9a-f]{12,32})$")
_ROLE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
_EXPECTED_ROOT = "g16b0001"
_EXPECTED_HEAD = "g17ai0012"
_EXPECTED_REVISIONS = 12
_OBSERVED_AT = datetime(2026, 9, 4, 6, 0, tzinfo=UTC)
_CREATED_AT = _OBSERVED_AT - timedelta(minutes=2)
_CALLBACK_AT = _OBSERVED_AT - timedelta(minutes=1)
_ISSUER = "https://oidc.example.test/tenant"
_SUBJECT = "synthetic-subject"
_EMAIL = "synthetic@example.test"
_RETURN_DESTINATION = "research_home"
_CLIENT = "synthetic-client"
_DISCOVERY_PATH = "/tenant/.well-known/openid-configuration"
_TOKEN_PATH = "/oauth/token"
_JWKS_PATH = "/oauth/jwks"
_BUNDLE_ID = "bundle01"
_SEALING_KEY_ID = "seal01"
_HANDLE_KEY = b"h" * 32
_STATE_KEY = b"s" * 32
_NONCE_KEY = b"n" * 32
_SEALING_KEY = b"k" * 32
_MUTATION_KEY = b"m" * 32
_SESSION_KEY = b"t" * 32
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
    pre_auth_engine: Engine | None = None

    def dispose_capability_engines(self) -> None:
        for name in ("pre_auth_engine", "auth_engine", "migration_engine"):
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


@dataclass(slots=True, repr=False)
class _ProviderScenario:
    private_key: rsa.RSAPrivateKey
    nonce: str
    authorization_code: str
    requests: list[str]
    lock: threading.Lock


@dataclass(slots=True, repr=False)
class _TransactionTracker:
    active_pre_auth: int = 0
    active_auth: int = 0
    pre_auth_factories: int = 0
    auth_factories: int = 0
    resolver_calls: int = 0
    activation_calls: int = 0
    sign_in_calls: int = 0
    overlaps: int = 0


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
    database = (
        None if url.database is None else _DATABASE_PATTERN.fullmatch(url.database)
    )
    admin = None if url.username is None else _ADMIN_PATTERN.fullmatch(url.username)
    if (
        database is None
        or admin is None
        or database.group("suffix") != admin.group("suffix")
    ):
        raise _AcceptanceFailure()
    return url, database.group("suffix")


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
        ("authenticated", "gmi_g17s_authenticated"),
        ("pre_auth", "gmi_g17s_preauth"),
        ("operator", "gmi_g17s_operator"),
        ("auth", "gmi_g17s_auth"),
        ("migration", "gmi_g17s_migration"),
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
    return next(item for item in principals if item.login_class == login_class)


def _provision_roles(
    engine: Engine, principals: tuple[_Principal, ...], *, suffix: str
) -> None:
    with engine.begin() as connection:
        _require(
            str(connection.exec_driver_sql("SELECT current_user").scalar_one())
            == f"gmi_g17s_admin_{suffix}"
        )
        database = str(
            connection.exec_driver_sql("SELECT current_database()").scalar_one()
        )
        _require(database == f"gmi_g17s_{suffix}")
        _require(
            int(connection.exec_driver_sql("SHOW server_version_num").scalar_one())
            == 180006
        )
        role_names = [item.name for item in CAPABILITY_ROLE_SPECIFICATIONS]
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
                    "'gmi.g17s_acceptance_credential', :credential, true)"
                ),
                {"credential": principal.credential},
            )
            connection.exec_driver_sql(
                "DO $gmi_g17s$ DECLARE acceptance_credential text := "
                "pg_catalog.current_setting('gmi.g17s_acceptance_credential', false); "
                "BEGIN EXECUTE pg_catalog.format("
                "'CREATE ROLE %%I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "NOREPLICATION NOBYPASSRLS PASSWORD %%L', "
                f"'{principal.name}', acceptance_credential); END; $gmi_g17s$;"
            )
            connection.exec_driver_sql(
                "SELECT pg_catalog.set_config("
                "'gmi.g17s_acceptance_credential', '', true)"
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
            f"REVOKE TEMPORARY ON DATABASE {_quoted_role(database)} FROM PUBLIC"
        )
        for principal in principals:
            if principal.login_class != "auth":
                connection.exec_driver_sql(
                    f"GRANT TEMPORARY ON DATABASE {_quoted_role(database)} "
                    f"TO {_quoted_role(principal.name)}"
                )
        connection.exec_driver_sql(
            f"GRANT CREATE ON DATABASE {_quoted_role(database)} TO gmi_schema_owner"
        )


def _migration_privileges(
    engine: Engine, migration: _Principal, *, enabled: bool
) -> None:
    action, connector = ("GRANT", "TO") if enabled else ("REVOKE", "FROM")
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


def _marker_uuid(marker: int, offset: int) -> UUID:
    return UUID(int=marker * 100 + offset)


def _auth_uow_factory(
    factory: AuthPostgresqlSessionFactory,
) -> Callable[[], AuthPersistenceUnitOfWork]:
    def create() -> AuthPersistenceUnitOfWork:
        return cast(
            AuthPersistenceUnitOfWork, PostgresqlAuthPersistenceUnitOfWork(factory)
        )

    return create


def _transaction_keyring() -> OidcTransactionHmacKeyring:
    return OidcTransactionHmacKeyring(
        active_bundle_key_id=_BUNDLE_ID,
        active_handle_key_bytes=_HANDLE_KEY,
        active_state_key_bytes=_STATE_KEY,
        active_nonce_key_bytes=_NONCE_KEY,
    )


def _pkce_keyring() -> OidcPkceSealingKeyring:
    return OidcPkceSealingKeyring(
        active_key_id=_SEALING_KEY_ID,
        active_key_bytes=_SEALING_KEY,
    )


def _initiate(
    session_factory: AuthPostgresqlSessionFactory,
    *,
    marker: int,
    intent: Literal["sign_in", "sign_up"],
) -> _InitiatedAttempt:
    uuid_values = iter(
        (_marker_uuid(marker, 1), _marker_uuid(marker, 2), _marker_uuid(marker, 3))
    )
    entropy_marker = marker % 180 + 10
    entropy_values = iter(
        (
            bytes([entropy_marker]) * 32,
            bytes([entropy_marker + 1]) * 32,
            bytes([entropy_marker + 2]) * 32,
            bytes([entropy_marker + 3]) * 32,
            bytes([entropy_marker + 4]) * 12,
        )
    )
    service = OidcAuthorizationInitiationService(
        auth_uow_factory=_auth_uow_factory(session_factory),
        uuid_factory=lambda: next(uuid_values),
        entropy_source=lambda _size: next(entropy_values),
        clock=lambda: _CREATED_AT,
        transaction_hmac_keyring=_transaction_keyring(),
        pkce_sealing_keyring=_pkce_keyring(),
        provider_configuration=_PROVIDER,
        return_destinations=frozenset({_RETURN_DESTINATION}),
    )
    result = service.initiate(
        OidcInitiationRequest(intent, _RETURN_DESTINATION, _marker_uuid(marker, 4))
    )
    _require(result.outcome is OidcInitiationOutcome.STARTED)
    authorization = result.authorization_request_intent
    cookie = result.transaction_cookie_intent
    _require(authorization is not None and cookie is not None)
    assert authorization is not None and cookie is not None
    return _InitiatedAttempt(
        _marker_uuid(marker, 1),
        cookie.cookie_value,
        authorization.state,
        authorization.nonce,
        f"synthetic-code-{marker}",
        _marker_uuid(marker, 5),
    )


def _uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _hash_claim(value: str) -> str:
    return (
        base64.urlsafe_b64encode(hashlib.sha256(value.encode("ascii")).digest()[:16])
        .rstrip(b"=")
        .decode("ascii")
    )


def _provider_adapter(scenario: _ProviderScenario) -> OidcProviderProtocolAdapter:
    def id_token() -> str:
        seconds = int(_CALLBACK_AT.timestamp())
        return jwt.encode(
            {
                "iss": _ISSUER,
                "sub": _SUBJECT,
                "aud": _CLIENT,
                "azp": _CLIENT,
                "exp": seconds + 300,
                "iat": seconds,
                "auth_time": seconds - 10,
                "email": _EMAIL,
                "email_verified": True,
                "nonce": scenario.nonce,
                "amr": ["pwd"],
                "at_hash": _hash_claim("synthetic-access"),
                "c_hash": _hash_claim(scenario.authorization_code),
            },
            scenario.private_key,
            algorithm="RS256",
            headers={"kid": "key-1", "typ": "JWT"},
        )

    def handler(request: httpx.Request) -> httpx.Response:
        with scenario.lock:
            scenario.requests.append(request.url.path)
        if request.url.path == _DISCOVERY_PATH:
            body: dict[str, object] = {
                "issuer": _ISSUER,
                "authorization_endpoint": "https://oidc.example.test/oauth/authorize",
                "token_endpoint": "https://oidc.example.test/oauth/token",
                "jwks_uri": "https://oidc.example.test/oauth/jwks",
                "response_types_supported": ["code"],
                "subject_types_supported": ["public"],
                "id_token_signing_alg_values_supported": ["RS256"],
                "token_endpoint_auth_methods_supported": ["client_secret_basic"],
                "scopes_supported": ["openid", "email"],
                "code_challenge_methods_supported": ["S256"],
            }
        elif request.url.path == _TOKEN_PATH:
            body = {
                "access_token": "synthetic-access",
                "token_type": "Bearer",
                "id_token": id_token(),
                "expires_in": 300,
                "scope": "openid email",
            }
        else:
            _require(request.url.path == _JWKS_PATH)
            numbers = scenario.private_key.public_key().public_numbers()
            body = {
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
            }
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=json.dumps(body, separators=(",", ":")).encode(),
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
            _CLIENT, "synthetic-client-secret"
        ),
        provider_claim_policy=OidcProviderClaimPolicy(validator=lambda _claims: True),
    )


def _runtime_three_handoff(
    session_factory: AuthPostgresqlSessionFactory,
    *,
    marker: int,
    intent: Literal["sign_in", "sign_up"],
) -> tuple[OidcCallbackHandoffMaterial, list[str]]:
    attempt = _initiate(session_factory, marker=marker, intent=intent)
    requests: list[str] = []
    adapter = _provider_adapter(
        _ProviderScenario(
            rsa.generate_private_key(public_exponent=65537, key_size=2048),
            attempt.nonce,
            attempt.authorization_code,
            requests,
            threading.Lock(),
        )
    )
    uuid_values = iter((_marker_uuid(marker, 20), _marker_uuid(marker, 21)))
    clock_values = iter((_CALLBACK_AT, _CALLBACK_AT + timedelta(seconds=1)))
    service = OidcCallbackOrchestrationService(
        transaction_hmac_keyring=_transaction_keyring(),
        pkce_sealing_keyring=_pkce_keyring(),
        auth_uow_factory=_auth_uow_factory(session_factory),
        provider_adapter=adapter,
        wall_clock=lambda: next(clock_values),
        uuid_factory=lambda: next(uuid_values),
    )

    async def complete() -> object:
        try:
            return await service.complete_callback(
                OidcAuthorizationCodeCallbackRequest(
                    attempt.cookie_value,
                    attempt.state,
                    attempt.authorization_code,
                    attempt.correlation_id,
                )
            )
        finally:
            await adapter.aclose()

    result = asyncio.run(complete())
    _require(type(result).__name__ == "OidcCallbackResult")
    _require(getattr(result, "outcome") is OidcCallbackOutcome.HANDOFF_READY)
    handoff = getattr(result, "handoff_material")
    _require(type(handoff) is OidcCallbackHandoffMaterial)
    return cast(OidcCallbackHandoffMaterial, handoff), requests


class _TrackingResolver:
    __slots__ = ("_inner", "_tracker")

    def __init__(self, inner: PreAuthResolver, tracker: _TransactionTracker) -> None:
        self._inner = inner
        self._tracker = tracker

    def resolve_external_identity(
        self, issuer: str, subject: str
    ) -> PreAuthExternalIdentityProjection | None:
        self._tracker.resolver_calls += 1
        return self._inner.resolve_external_identity(issuer, subject)

    def resolve_application_session(
        self, session_token_hash: bytes
    ) -> PreAuthApplicationSessionProjection | None:
        return self._inner.resolve_application_session(session_token_hash)


class _TrackingPreAuthUow:
    __slots__ = ("_hook", "_inner", "_tracker")

    def __init__(
        self,
        inner: PostgresqlPreAuthPersistenceUnitOfWork,
        tracker: _TransactionTracker,
        hook: Callable[[], None] | None,
    ) -> None:
        self._inner = inner
        self._tracker = tracker
        self._hook = hook

    @property
    def resolver(self) -> PreAuthResolver:
        return cast(
            PreAuthResolver, _TrackingResolver(self._inner.resolver, self._tracker)
        )

    def __enter__(self) -> _TrackingPreAuthUow:
        self._inner.__enter__()
        self._tracker.active_pre_auth += 1
        if self._tracker.active_auth:
            self._tracker.overlaps += 1
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        try:
            result = self._inner.__exit__(exc_type, exc_value, traceback)
        finally:
            self._tracker.active_pre_auth -= 1
        if exc_type is None and self._hook is not None:
            self._hook()
        return result


class _TrackingGateway:
    __slots__ = ("_inner", "_tracker")

    def __init__(
        self, inner: AuthPersistenceGateway, tracker: _TransactionTracker
    ) -> None:
        self._inner = inner
        self._tracker = tracker

    def activate_verified_self_registered_account(
        self, request: VerifiedSelfRegistrationActivationRequest
    ) -> VerifiedSelfRegistrationActivationResult:
        self._tracker.activation_calls += 1
        return self._inner.activate_verified_self_registered_account(request)

    def sign_in_existing_binding_and_issue_application_session(
        self, request: ExistingBindingSignInSessionRequest
    ) -> ExistingBindingSignInSessionResult:
        self._tracker.sign_in_calls += 1
        return self._inner.sign_in_existing_binding_and_issue_application_session(
            request
        )


class _TrackingAuthUow:
    __slots__ = ("_inner", "_tracker")

    def __init__(
        self,
        inner: PostgresqlAuthPersistenceUnitOfWork,
        tracker: _TransactionTracker,
    ) -> None:
        self._inner = inner
        self._tracker = tracker

    @property
    def gateway(self) -> AuthPersistenceGateway:
        return cast(
            AuthPersistenceGateway, _TrackingGateway(self._inner.gateway, self._tracker)
        )

    def __enter__(self) -> _TrackingAuthUow:
        self._inner.__enter__()
        self._tracker.active_auth += 1
        if self._tracker.active_pre_auth:
            self._tracker.overlaps += 1
        return self

    def commit(self) -> None:
        self._inner.commit()

    def rollback(self) -> None:
        self._inner.rollback()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        try:
            return self._inner.__exit__(exc_type, exc_value, traceback)
        finally:
            self._tracker.active_auth -= 1


def _tracked_pre_auth_factory(
    factory: PreAuthPostgresqlSessionFactory,
    tracker: _TransactionTracker,
    hook: Callable[[], None] | None = None,
) -> Callable[[], PreAuthPersistenceUnitOfWork]:
    def create() -> PreAuthPersistenceUnitOfWork:
        tracker.pre_auth_factories += 1
        return cast(
            PreAuthPersistenceUnitOfWork,
            _TrackingPreAuthUow(
                PostgresqlPreAuthPersistenceUnitOfWork(factory), tracker, hook
            ),
        )

    return create


def _tracked_auth_factory(
    factory: AuthPostgresqlSessionFactory,
    tracker: _TransactionTracker,
) -> Callable[[], AuthPersistenceUnitOfWork]:
    def create() -> AuthPersistenceUnitOfWork:
        tracker.auth_factories += 1
        return cast(
            AuthPersistenceUnitOfWork,
            _TrackingAuthUow(PostgresqlAuthPersistenceUnitOfWork(factory), tracker),
        )

    return create


def _clear_rows(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "TRUNCATE TABLE gmi.security_audit_events, "
            "gmi.application_sessions, gmi.external_identities, "
            "gmi.oidc_authorization_attempts, gmi.users CASCADE"
        )
        connection.exec_driver_sql(
            "UPDATE gmi.authentication_control_state "
            "SET registration_enabled = true, version = 1, changed_at = created_at, "
            "changed_by = NULL, change_reason = NULL WHERE singleton_id = 1"
        )


def _direct_handoff(
    auth_factory: AuthPostgresqlSessionFactory,
    *,
    marker: int,
    intent: Literal["sign_in", "sign_up"],
    subject: str = _SUBJECT,
    email: str = _EMAIL,
    correlation_id: UUID | None = None,
) -> OidcCallbackHandoffMaterial:
    attempt_id = _marker_uuid(marker, 1)
    correlation = correlation_id or _marker_uuid(marker, 2)
    handle = hashlib.sha256(f"handle-{marker}".encode()).digest()
    state = hashlib.sha256(f"state-{marker}".encode()).digest()
    nonce = hashlib.sha256(f"nonce-{marker}".encode()).digest()
    with PostgresqlAuthPersistenceUnitOfWork(auth_factory) as uow:
        result = uow.gateway.create_oidc_authorization_attempt(
            authorization_attempt_id=attempt_id,
            handle_digest=handle,
            provider_issuer=_ISSUER,
            client_identity=_CLIENT,
            intent=intent,
            state_digest=state,
            nonce_digest=nonce,
            sealed_pkce_verifier=b"\x01" + bytes([marker % 200 + 20]) * 60,
            sealing_key_id=_SEALING_KEY_ID,
            return_destination=_RETURN_DESTINATION,
            created_at=_CREATED_AT,
            expires_at=_CREATED_AT + timedelta(minutes=8),
            correlation_id=correlation,
            authorization_started_event_id=_marker_uuid(marker, 3),
            self_registration_started_event_id=(
                _marker_uuid(marker, 4) if intent == "sign_up" else None
            ),
        )
        _require(result.authorization_attempt_id == attempt_id)
        uow.commit()
    with PostgresqlAuthPersistenceUnitOfWork(auth_factory) as uow:
        consumed = uow.gateway.consume_oidc_authorization_attempt(
            handle_digest=handle,
            state_digest=state,
            observed_at=_CALLBACK_AT,
            audit_event_id=_marker_uuid(marker, 5),
            correlation_id=correlation,
        )
        _require(consumed.outcome == "consumed")
        uow.commit()
    return OidcCallbackHandoffMaterial(
        attempt_id,
        intent,
        OidcTransactionBoundIdentity(_ISSUER, subject, email),
        _RETURN_DESTINATION,
        correlation,
    )


def _seed_binding(
    engine: Engine,
    *,
    marker: int,
    subject: str = _SUBJECT,
    email: str = _EMAIL,
    role: Literal["user", "operator_admin"] = "user",
    status: Literal["active", "disabled", "deletion_pending", "deleted"] = "active",
) -> tuple[UUID, UUID]:
    user_id = _marker_uuid(marker, 80)
    identity_id = _marker_uuid(marker, 81)
    deleted_at = _OBSERVED_AT if status == "deleted" else None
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
                "created_at": _CREATED_AT,
                "updated_at": _OBSERVED_AT,
                "deleted_at": deleted_at,
            },
        )
        connection.execute(
            text(
                "INSERT INTO gmi.external_identities "
                "(external_identity_id, user_id, issuer, subject, normalized_email, "
                "email_verified, created_at, last_seen_at) "
                "VALUES (:identity_id, :user_id, :issuer, :subject, :email, true, "
                ":created_at, :last_seen_at)"
            ),
            {
                "identity_id": identity_id,
                "user_id": user_id,
                "issuer": _ISSUER,
                "subject": subject,
                "email": email,
                "created_at": _CREATED_AT,
                "last_seen_at": _CREATED_AT,
            },
        )
    return user_id, identity_id


def _metadata() -> SafeBrowserClientMetadata:
    return SafeBrowserClientMetadata("chrome", "linux")


def _service_result(
    handoff: OidcCallbackHandoffMaterial,
    pre_auth_factory: PreAuthPostgresqlSessionFactory,
    auth_factory: AuthPostgresqlSessionFactory,
    *,
    marker: int,
    entropy: bytes | None = None,
    observed_at: datetime = _OBSERVED_AT,
    metadata: SafeBrowserClientMetadata | None = None,
    hook: Callable[[], None] | None = None,
) -> tuple[object, _TransactionTracker]:
    tracker = _TransactionTracker()
    raw_token = entropy or bytes([marker % 180 + 30]) * 32
    count = 7 if handoff.intent == "sign_up" else 8
    uuid_values: Iterator[UUID] = iter(
        tuple(_marker_uuid(marker, 20 + offset) for offset in range(count))
    )
    service = OidcAuthenticationHandoffService(
        pre_auth_uow_factory=_tracked_pre_auth_factory(pre_auth_factory, tracker, hook),
        auth_uow_factory=_tracked_auth_factory(auth_factory, tracker),
        session_token_codec=ApplicationSessionTokenCodec(
            SessionHmacKeyring(
                active_key_id="session01", active_key_bytes=_SESSION_KEY
            ),
            entropy=lambda: raw_token,
        ),
        auth_mutation_hmac_keyring=AuthMutationHmacKeyring(
            current_key_id="mutation01",
            current_key_bytes=_MUTATION_KEY,
            current_effective_from=datetime(2026, 1, 1, tzinfo=UTC),
        ),
        wall_clock=lambda: observed_at,
        uuid_factory=lambda: next(uuid_values),
    )
    result = service.complete_handoff(
        OidcAuthenticationHandoffRequest(handoff, metadata or _metadata())
    )
    _require(tracker.active_pre_auth == tracker.active_auth == tracker.overlaps == 0)
    _require(tracker.pre_auth_factories == tracker.resolver_calls == 1)
    _require(tracker.auth_factories == 1)
    _require(tracker.activation_calls + tracker.sign_in_calls == 1)
    return result, tracker


def _expect_ready(result: object) -> str:
    _require(
        getattr(result, "outcome", None)
        is OidcAuthenticationHandoffOutcome.SESSION_READY
    )
    credential = getattr(result, "session_credential_intent", None)
    _require(credential is not None)
    _require(getattr(result, "return_destination", None) == _RETURN_DESTINATION)
    token = getattr(credential, "session_cookie_value", None)
    _require(type(token) is str)
    return cast(str, token)


def _expect_restart(result: object) -> None:
    _require(
        getattr(result, "outcome", None)
        is OidcAuthenticationHandoffOutcome.RESTART_REQUIRED
    )
    _require(getattr(result, "session_credential_intent", object()) is None)
    _require(getattr(result, "return_destination", object()) is None)


def _count(engine: Engine, table: str, where: str = "true") -> int:
    if table not in {
        "users",
        "external_identities",
        "application_sessions",
        "security_audit_events",
    }:
        raise _AcceptanceFailure()
    with engine.connect() as connection:
        return int(
            connection.exec_driver_sql(
                f"SELECT count(*) FROM gmi.{table} WHERE {where}"
            ).scalar_one()
        )


def _failure_reason(engine: Engine, attempt_id: UUID) -> str | None:
    with engine.connect() as connection:
        value = connection.execute(
            text(
                "SELECT failure_category FROM gmi.oidc_authorization_attempts "
                "WHERE authorization_attempt_id = :attempt_id"
            ),
            {"attempt_id": attempt_id},
        ).scalar_one()
    return cast(str | None, value)


def _verify_runtime_three_successes(
    engine: Engine,
    auth_factory: AuthPostgresqlSessionFactory,
    pre_auth_factory: PreAuthPostgresqlSessionFactory,
) -> None:
    _clear_rows(engine)
    sign_up_handoff, sign_up_provider_requests = _runtime_three_handoff(
        auth_factory, marker=100, intent="sign_up"
    )
    provider_snapshot = tuple(sign_up_provider_requests)
    sign_up_result, tracker = _service_result(
        sign_up_handoff, pre_auth_factory, auth_factory, marker=101
    )
    _expect_ready(sign_up_result)
    _require(tuple(sign_up_provider_requests) == provider_snapshot)
    _require(tracker.activation_calls == 1 and tracker.sign_in_calls == 0)
    _require(_count(engine, "users") == _count(engine, "external_identities") == 1)
    _require(_count(engine, "application_sessions", "revoked_at IS NULL") == 1)

    sign_in_handoff, sign_in_provider_requests = _runtime_three_handoff(
        auth_factory, marker=102, intent="sign_in"
    )
    provider_snapshot = tuple(sign_in_provider_requests)
    sign_in_result, tracker = _service_result(
        sign_in_handoff, pre_auth_factory, auth_factory, marker=103
    )
    _expect_ready(sign_in_result)
    _require(tuple(sign_in_provider_requests) == provider_snapshot)
    _require(tracker.activation_calls == 0 and tracker.sign_in_calls == 1)
    _require(_count(engine, "application_sessions", "revoked_at IS NULL") == 2)


def _verify_routing_and_lifecycle(
    engine: Engine,
    auth_factory: AuthPostgresqlSessionFactory,
    pre_auth_factory: PreAuthPostgresqlSessionFactory,
) -> None:
    sign_up_states = (
        ("user", "active", "identity_conflict"),
        ("operator_admin", "active", "identity_conflict"),
        ("user", "disabled", "account_unavailable"),
        ("user", "deletion_pending", "account_unavailable"),
        ("user", "deleted", "account_unavailable"),
    )
    for index, (role, status, reason) in enumerate(sign_up_states, start=110):
        case_step = "clear"
        try:
            _clear_rows(engine)
            case_step = "seed"
            _seed_binding(
                engine,
                marker=index,
                role=cast(Literal["user", "operator_admin"], role),
                status=cast(
                    Literal["active", "disabled", "deletion_pending", "deleted"],
                    status,
                ),
            )
            case_step = "handoff"
            handoff = _direct_handoff(auth_factory, marker=index, intent="sign_up")
            case_step = "service"
            result, tracker = _service_result(
                handoff, pre_auth_factory, auth_factory, marker=index + 1000
            )
            case_step = "assert"
            _expect_restart(result)
            _require(tracker.activation_calls == 1 and tracker.sign_in_calls == 0)
            _require(
                _failure_reason(engine, handoff.authorization_attempt_id) == reason
            )
        except Exception as error:
            raise _AcceptanceFailure(
                f"sign_up_{role}_{status}_{case_step}_{type(error).__name__}"
            ) from None

    sign_in_states = (
        ("user", "active", True, None),
        ("operator_admin", "active", True, None),
        ("user", "disabled", False, "account_unavailable"),
        ("user", "deletion_pending", False, "account_unavailable"),
        ("user", "deleted", False, "account_unavailable"),
    )
    for index, (role, status, ready, failure_reason) in enumerate(
        sign_in_states, start=120
    ):
        try:
            _clear_rows(engine)
            _seed_binding(
                engine,
                marker=index,
                role=cast(Literal["user", "operator_admin"], role),
                status=cast(
                    Literal["active", "disabled", "deletion_pending", "deleted"],
                    status,
                ),
            )
            handoff = _direct_handoff(auth_factory, marker=index, intent="sign_in")
            result, tracker = _service_result(
                handoff, pre_auth_factory, auth_factory, marker=index + 1000
            )
            _require(tracker.activation_calls == 0 and tracker.sign_in_calls == 1)
            if ready:
                _expect_ready(result)
                _require(
                    _failure_reason(engine, handoff.authorization_attempt_id) is None
                )
                _require(
                    _count(
                        engine,
                        "security_audit_events",
                        "event_name = 'login_succeeded'",
                    )
                    == 1
                )
            else:
                _expect_restart(result)
                _require(
                    _failure_reason(engine, handoff.authorization_attempt_id)
                    == failure_reason
                )
        except Exception as error:
            raise _AcceptanceFailure(
                f"sign_in_{role}_{status}_{type(error).__name__}"
            ) from None

    _clear_rows(engine)
    absent = _direct_handoff(auth_factory, marker=130, intent="sign_in")
    result, tracker = _service_result(
        absent, pre_auth_factory, auth_factory, marker=1130
    )
    _expect_restart(result)
    _require(tracker.sign_in_calls == 1)
    _require(
        _failure_reason(engine, absent.authorization_attempt_id) == "identity_not_found"
    )
    _require(_count(engine, "users") == 0)

    _clear_rows(engine)
    paused = _direct_handoff(auth_factory, marker=131, intent="sign_up")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE gmi.authentication_control_state SET registration_enabled = false"
        )
    result, _ = _service_result(paused, pre_auth_factory, auth_factory, marker=1131)
    _expect_restart(result)
    _require(
        _failure_reason(engine, paused.authorization_attempt_id)
        == "registration_paused"
    )

    _clear_rows(engine)
    _seed_binding(engine, marker=132, subject="different-subject")
    conflict = _direct_handoff(auth_factory, marker=132, intent="sign_up")
    result, _ = _service_result(conflict, pre_auth_factory, auth_factory, marker=1132)
    _expect_restart(result)
    _require(
        _failure_reason(engine, conflict.authorization_attempt_id)
        == "normalized_email_conflict"
    )


def _seed_sessions(
    engine: Engine, user_id: UUID, *, count: int, marker: int
) -> list[UUID]:
    session_ids: list[UUID] = []
    with engine.begin() as connection:
        for index in range(count):
            session_id = _marker_uuid(marker, index + 1)
            session_ids.append(session_id)
            created_at = _OBSERVED_AT - timedelta(days=2) + timedelta(minutes=index)
            connection.execute(
                text(
                    "INSERT INTO gmi.application_sessions "
                    "(session_id, user_id, session_token_hash, created_at, "
                    "last_seen_at, idle_expires_at, absolute_expires_at, revoked_at, "
                    "revocation_reason, "
                    "rotation_counter, safe_client_metadata) VALUES "
                    "(:session_id, :user_id, :digest, :created_at, :last_seen_at, "
                    ":idle_expires_at, :absolute_expires_at, NULL, NULL, 0, "
                    "CAST(:metadata AS jsonb))"
                ),
                {
                    "session_id": session_id,
                    "user_id": user_id,
                    "digest": hashlib.sha256(
                        f"session-{marker}-{index}".encode()
                    ).digest(),
                    "created_at": created_at,
                    "last_seen_at": created_at,
                    "idle_expires_at": _OBSERVED_AT + timedelta(hours=6),
                    "absolute_expires_at": _OBSERVED_AT + timedelta(days=10),
                    "metadata": '{"client_kind":"browser"}',
                },
            )
    return session_ids


def _verify_session_capacity_and_collisions(
    engine: Engine,
    auth_factory: AuthPostgresqlSessionFactory,
    pre_auth_factory: PreAuthPostgresqlSessionFactory,
) -> None:
    for active_count in (0, 3, 9):
        marker = 140 + active_count
        _clear_rows(engine)
        user_id, _ = _seed_binding(engine, marker=marker)
        _seed_sessions(engine, user_id, count=active_count, marker=marker + 3000)
        handoff = _direct_handoff(auth_factory, marker=marker, intent="sign_in")
        result, _ = _service_result(
            handoff, pre_auth_factory, auth_factory, marker=marker + 1000
        )
        _expect_ready(result)
        _require(
            _count(engine, "application_sessions", "revoked_at IS NULL")
            == active_count + 1
        )

    _clear_rows(engine)
    user_id, _ = _seed_binding(engine, marker=150)
    victims = _seed_sessions(engine, user_id, count=10, marker=3150)
    handoff = _direct_handoff(auth_factory, marker=150, intent="sign_in")
    result, _ = _service_result(handoff, pre_auth_factory, auth_factory, marker=1150)
    _expect_ready(result)
    _require(_count(engine, "application_sessions", "revoked_at IS NULL") == 10)
    _require(_count(engine, "application_sessions", "revoked_at IS NOT NULL") == 1)
    with engine.connect() as connection:
        evicted = connection.execute(
            text(
                "SELECT session_id FROM gmi.application_sessions "
                "WHERE revocation_reason = 'session_capacity_eviction'"
            )
        ).scalar_one()
    _require(evicted == victims[0])
    _require(
        _count(engine, "security_audit_events", "event_name = 'session_evicted'") == 1
    )

    _clear_rows(engine)
    user_id, _ = _seed_binding(engine, marker=151)
    _seed_sessions(engine, user_id, count=11, marker=3151)
    handoff = _direct_handoff(auth_factory, marker=151, intent="sign_in")
    result, _ = _service_result(handoff, pre_auth_factory, auth_factory, marker=1151)
    _expect_restart(result)
    _require(_count(engine, "application_sessions", "revoked_at IS NULL") == 11)

    _clear_rows(engine)
    user_id, _ = _seed_binding(engine, marker=152)
    handoff = _direct_handoff(auth_factory, marker=152, intent="sign_in")
    colliding_session_id = _marker_uuid(1152, 20)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO gmi.application_sessions "
                "(session_id, user_id, session_token_hash, created_at, last_seen_at, "
                "idle_expires_at, absolute_expires_at, revoked_at, revocation_reason, "
                "rotation_counter, safe_client_metadata) VALUES "
                "(:session_id, :user_id, :digest, :created_at, :created_at, "
                ":idle, :absolute, NULL, NULL, 0, CAST(:metadata AS jsonb))"
            ),
            {
                "session_id": colliding_session_id,
                "user_id": user_id,
                "digest": b"c" * 32,
                "created_at": _CREATED_AT,
                "idle": _OBSERVED_AT + timedelta(hours=1),
                "absolute": _OBSERVED_AT + timedelta(days=1),
                "metadata": '{"client_kind":"browser"}',
            },
        )
    result, _ = _service_result(handoff, pre_auth_factory, auth_factory, marker=1152)
    _expect_restart(result)
    _require(
        _failure_reason(engine, handoff.authorization_attempt_id)
        == "session_issuance_conflict"
    )

    _clear_rows(engine)
    user_id, _ = _seed_binding(engine, marker=153)
    handoff = _direct_handoff(auth_factory, marker=153, intent="sign_in")
    raw = b"d" * 32
    issued = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="session01", active_key_bytes=_SESSION_KEY),
        entropy=lambda: raw,
    ).issue()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO gmi.application_sessions "
                "(session_id, user_id, session_token_hash, created_at, last_seen_at, "
                "idle_expires_at, absolute_expires_at, revoked_at, revocation_reason, "
                "rotation_counter, safe_client_metadata) VALUES "
                "(:session_id, :user_id, :digest, :created_at, :created_at, "
                ":idle, :absolute, NULL, NULL, 0, CAST(:metadata AS jsonb))"
            ),
            {
                "session_id": _marker_uuid(4153, 1),
                "user_id": user_id,
                "digest": issued.session_digest,
                "created_at": _CREATED_AT,
                "idle": _OBSERVED_AT + timedelta(hours=1),
                "absolute": _OBSERVED_AT + timedelta(days=1),
                "metadata": '{"client_kind":"browser"}',
            },
        )
    result, _ = _service_result(
        handoff,
        pre_auth_factory,
        auth_factory,
        marker=1153,
        entropy=raw,
    )
    _expect_restart(result)
    _require(
        _failure_reason(engine, handoff.authorization_attempt_id)
        == "session_issuance_conflict"
    )

    for marker, offset in ((154, 21), (155, 23)):
        _clear_rows(engine)
        _seed_binding(engine, marker=marker)
        handoff = _direct_handoff(auth_factory, marker=marker, intent="sign_in")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.security_audit_events "
                    "SET security_audit_event_id = :event_id "
                    "WHERE authorization_attempt_id = :attempt_id "
                    "AND event_name = 'oidc_authorization_consumed'"
                ),
                {
                    "event_id": _marker_uuid(marker + 1000, offset),
                    "attempt_id": handoff.authorization_attempt_id,
                },
            )
        result, _ = _service_result(
            handoff, pre_auth_factory, auth_factory, marker=marker + 1000
        )
        _expect_restart(result)


def _verify_replay_and_divergence(
    engine: Engine,
    auth_factory: AuthPostgresqlSessionFactory,
    pre_auth_factory: PreAuthPostgresqlSessionFactory,
) -> None:
    _clear_rows(engine)
    activation = _direct_handoff(auth_factory, marker=160, intent="sign_up")
    first, _ = _service_result(activation, pre_auth_factory, auth_factory, marker=1160)
    first_token = _expect_ready(first)
    counts = (
        _count(engine, "users"),
        _count(engine, "external_identities"),
        _count(engine, "application_sessions"),
        _count(engine, "security_audit_events"),
    )
    replay, _ = _service_result(activation, pre_auth_factory, auth_factory, marker=1160)
    _require(_expect_ready(replay) == first_token)
    _require(
        counts
        == (
            _count(engine, "users"),
            _count(engine, "external_identities"),
            _count(engine, "application_sessions"),
            _count(engine, "security_audit_events"),
        )
    )

    divergent_calls = (
        {"entropy": b"z" * 32},
        {"marker": 1161},
        {"observed_at": _OBSERVED_AT + timedelta(seconds=1)},
        {"metadata": SafeBrowserClientMetadata("firefox", "linux")},
    )
    for overrides in divergent_calls:
        arguments: dict[str, object] = {
            "marker": 1160,
            "entropy": None,
            "observed_at": _OBSERVED_AT,
            "metadata": None,
        }
        arguments.update(overrides)
        result, _ = _service_result(
            activation,
            pre_auth_factory,
            auth_factory,
            marker=cast(int, arguments["marker"]),
            entropy=cast(bytes | None, arguments["entropy"]),
            observed_at=cast(datetime, arguments["observed_at"]),
            metadata=cast(SafeBrowserClientMetadata | None, arguments["metadata"]),
        )
        _expect_restart(result)
    altered_correlation = OidcCallbackHandoffMaterial(
        activation.authorization_attempt_id,
        activation.intent,
        activation.identity,
        activation.return_destination,
        _marker_uuid(9160, 1),
    )
    result, _ = _service_result(
        altered_correlation, pre_auth_factory, auth_factory, marker=1160
    )
    _expect_restart(result)
    _require(
        counts
        == (
            _count(engine, "users"),
            _count(engine, "external_identities"),
            _count(engine, "application_sessions"),
            _count(engine, "security_audit_events"),
        )
    )

    _clear_rows(engine)
    failure = _direct_handoff(auth_factory, marker=161, intent="sign_in")
    first, _ = _service_result(failure, pre_auth_factory, auth_factory, marker=1161)
    _expect_restart(first)
    audit_count = _count(engine, "security_audit_events")
    replay, _ = _service_result(failure, pre_auth_factory, auth_factory, marker=1161)
    _expect_restart(replay)
    _require(_count(engine, "security_audit_events") == audit_count)

    _clear_rows(engine)
    user_id, _ = _seed_binding(engine, marker=162)
    sign_in = _direct_handoff(auth_factory, marker=162, intent="sign_in")
    first, _ = _service_result(sign_in, pre_auth_factory, auth_factory, marker=1162)
    first_token = _expect_ready(first)
    replay, _ = _service_result(sign_in, pre_auth_factory, auth_factory, marker=1162)
    _require(_expect_ready(replay) == first_token)
    _require(_count(engine, "application_sessions") == 1)
    _require(_count(engine, "application_sessions", f"user_id = '{user_id}'") == 1)

    _clear_rows(engine)
    user_id, _ = _seed_binding(engine, marker=163)
    _seed_sessions(engine, user_id, count=10, marker=3163)
    eviction = _direct_handoff(auth_factory, marker=163, intent="sign_in")
    first, _ = _service_result(eviction, pre_auth_factory, auth_factory, marker=1163)
    token = _expect_ready(first)
    replay, _ = _service_result(eviction, pre_auth_factory, auth_factory, marker=1163)
    _require(_expect_ready(replay) == token)
    _require(_count(engine, "application_sessions", "revoked_at IS NULL") == 10)
    _require(_count(engine, "application_sessions", "revoked_at IS NOT NULL") == 1)
    _require(
        _count(engine, "security_audit_events", "event_name = 'session_evicted'") == 1
    )


def _run_concurrent(
    calls: tuple[Callable[[], object], Callable[[], object]],
) -> tuple[object, object]:
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = tuple(executor.submit(call) for call in calls)
        return futures[0].result(timeout=30), futures[1].result(timeout=30)


def _verify_races_and_concurrency(
    engine: Engine,
    auth_factory: AuthPostgresqlSessionFactory,
    pre_auth_factory: PreAuthPostgresqlSessionFactory,
) -> None:
    _clear_rows(engine)
    handoff = _direct_handoff(auth_factory, marker=170, intent="sign_in")

    def create_binding_after_read() -> None:
        _seed_binding(engine, marker=170)

    result, _ = _service_result(
        handoff,
        pre_auth_factory,
        auth_factory,
        marker=1170,
        hook=create_binding_after_read,
    )
    _expect_restart(result)

    _clear_rows(engine)
    user_id, identity_id = _seed_binding(engine, marker=171)
    handoff = _direct_handoff(auth_factory, marker=171, intent="sign_in")

    def change_binding() -> None:
        replacement = _marker_uuid(171, 82)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO gmi.users "
                    "(user_id, role, status, created_at, updated_at, deleted_at) "
                    "VALUES (:user_id, 'user', 'active', :created_at, "
                    ":updated_at, NULL)"
                ),
                {
                    "user_id": replacement,
                    "created_at": _CREATED_AT,
                    "updated_at": _OBSERVED_AT,
                },
            )
            connection.execute(
                text(
                    "UPDATE gmi.external_identities SET user_id = :replacement "
                    "WHERE external_identity_id = :identity_id"
                ),
                {"replacement": replacement, "identity_id": identity_id},
            )

    result, _ = _service_result(
        handoff,
        pre_auth_factory,
        auth_factory,
        marker=1171,
        hook=change_binding,
    )
    _expect_restart(result)
    _require(_count(engine, "application_sessions", f"user_id = '{user_id}'") == 0)

    _clear_rows(engine)
    user_id, _ = _seed_binding(engine, marker=172)
    handoff = _direct_handoff(auth_factory, marker=172, intent="sign_in")

    def disable_user() -> None:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.users SET status = 'disabled' WHERE user_id = :user_id"
                ),
                {"user_id": user_id},
            )

    result, _ = _service_result(
        handoff,
        pre_auth_factory,
        auth_factory,
        marker=1172,
        hook=disable_user,
    )
    _expect_restart(result)

    _clear_rows(engine)
    handoff = _direct_handoff(auth_factory, marker=173, intent="sign_up")

    def pause_registration() -> None:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE gmi.authentication_control_state "
                "SET registration_enabled = false"
            )

    result, _ = _service_result(
        handoff,
        pre_auth_factory,
        auth_factory,
        marker=1173,
        hook=pause_registration,
    )
    _expect_restart(result)

    def concurrent_sign_up(*, same_subject: bool, marker: int) -> tuple[object, object]:
        _clear_rows(engine)
        first_subject = f"subject-{marker}-a"
        second_subject = first_subject if same_subject else f"subject-{marker}-b"
        first_email = f"first-{marker}@example.test"
        second_email = f"second-{marker}@example.test" if same_subject else first_email
        first_handoff = _direct_handoff(
            auth_factory,
            marker=marker,
            intent="sign_up",
            subject=first_subject,
            email=first_email,
        )
        second_handoff = _direct_handoff(
            auth_factory,
            marker=marker + 1,
            intent="sign_up",
            subject=second_subject,
            email=second_email,
        )
        barrier = threading.Barrier(2)

        def await_barrier() -> None:
            barrier.wait(timeout=15)

        def invoke(
            handoff_value: OidcCallbackHandoffMaterial, service_marker: int
        ) -> object:
            result_value, _ = _service_result(
                handoff_value,
                pre_auth_factory,
                auth_factory,
                marker=service_marker,
                hook=await_barrier,
            )
            return result_value

        return _run_concurrent(
            (
                lambda: invoke(first_handoff, marker + 1000),
                lambda: invoke(second_handoff, marker + 1001),
            )
        )

    for same_subject, marker in ((True, 180), (False, 182)):
        results = concurrent_sign_up(same_subject=same_subject, marker=marker)
        _require(
            sum(
                getattr(item, "outcome", None)
                is OidcAuthenticationHandoffOutcome.SESSION_READY
                for item in results
            )
            == 1
        )
        _require(_count(engine, "users") == 1)
        _require(_count(engine, "application_sessions") == 1)

    _clear_rows(engine)
    _seed_binding(engine, marker=184)
    handoffs = (
        _direct_handoff(auth_factory, marker=184, intent="sign_in"),
        _direct_handoff(auth_factory, marker=185, intent="sign_in"),
    )
    barrier = threading.Barrier(2)

    def await_sign_in_barrier() -> None:
        barrier.wait(timeout=15)

    def sign_in_worker(index: int) -> object:
        result, _ = _service_result(
            handoffs[index],
            pre_auth_factory,
            auth_factory,
            marker=1184 + index,
            hook=await_sign_in_barrier,
        )
        return result

    results = _run_concurrent((lambda: sign_in_worker(0), lambda: sign_in_worker(1)))
    _expect_ready(results[0])
    _expect_ready(results[1])
    _require(_count(engine, "application_sessions") == 2)

    _clear_rows(engine)
    _seed_binding(engine, marker=186)
    same_attempt = _direct_handoff(auth_factory, marker=186, intent="sign_in")
    barrier = threading.Barrier(2)

    def await_same_attempt_barrier() -> None:
        barrier.wait(timeout=15)

    def same_attempt_worker() -> object:
        result, _ = _service_result(
            same_attempt,
            pre_auth_factory,
            auth_factory,
            marker=1186,
            hook=await_same_attempt_barrier,
        )
        return result

    results = _run_concurrent((same_attempt_worker, same_attempt_worker))
    _require(_expect_ready(results[0]) == _expect_ready(results[1]))
    _require(_count(engine, "application_sessions") == 1)


def _verify_privacy_and_parity(
    engine: Engine,
    auth_factory: AuthPostgresqlSessionFactory,
    pre_auth_factory: PreAuthPostgresqlSessionFactory,
) -> None:
    _clear_rows(engine)
    handoff = _direct_handoff(auth_factory, marker=190, intent="sign_up")
    result, _ = _service_result(handoff, pre_auth_factory, auth_factory, marker=1190)
    wire_token = _expect_ready(result)
    decoded_wire = wire_token.encode("utf-8")
    raw_payload = base64.urlsafe_b64decode(wire_token.rsplit(".", 1)[1] + "=")
    with engine.connect() as connection:
        session_rows = connection.exec_driver_sql(
            "SELECT session_token_hash, safe_client_metadata::text "
            "FROM gmi.application_sessions"
        ).all()
        audit_rows = connection.exec_driver_sql(
            "SELECT event_name, outcome, reason_code, provider_alias, intent, "
            "correlation_id::text FROM gmi.security_audit_events"
        ).all()
        forbidden_columns = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM information_schema.columns "
                    "WHERE table_schema = 'gmi' "
                    "AND (column_name ILIKE '%cookie%' OR column_name ILIKE '%header%' "
                    "OR column_name ILIKE '%csrf%')"
                )
            ).scalar_one()
        )
        attempt = connection.execute(
            text(
                "SELECT completed_at, failed_at, failure_category, "
                "activation_user_id, activation_external_identity_id, "
                "activation_session_id FROM gmi.oidc_authorization_attempts "
                "WHERE authorization_attempt_id = :attempt_id"
            ),
            {"attempt_id": handoff.authorization_attempt_id},
        ).one()
    _require(len(session_rows) == 1)
    stored_digest = bytes(session_rows[0][0])
    _require(len(stored_digest) == 32)
    _require(stored_digest != raw_payload and stored_digest != decoded_wire)
    rendered = repr(session_rows) + repr(audit_rows)
    _require(wire_token not in rendered)
    _require(_SUBJECT not in rendered and _EMAIL not in rendered)
    _require(raw_payload.hex() not in rendered)
    _require(forbidden_columns == 0)
    _require(attempt[0] == _OBSERVED_AT and attempt[1] is None and attempt[2] is None)
    _require(all(value is not None for value in attempt[3:]))
    _require([row[0] for row in audit_rows].count("self_registration_completed") == 1)
    _require([row[0] for row in audit_rows].count("account_activated") == 1)
    _require([row[0] for row in audit_rows].count("session_issued") == 1)


def _cleanup(runtime: _Runtime, principals: tuple[_Principal, ...]) -> bool:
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


def verify_oidc_authentication_handoff_postgresql(raw_url: str) -> None:
    """Run G17S Runtime-4B acceptance and clean all task-owned objects."""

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
        runtime.auth_engine = create_postgresql_engine(
            _role_url(url, _principal(principals, "auth"))
        )
        runtime.pre_auth_engine = create_postgresql_engine(
            _role_url(url, _principal(principals, "pre_auth"))
        )
        auth_factory = AuthPostgresqlSessionFactory(
            create_postgresql_session_factory(runtime.auth_engine)
        )
        pre_auth_factory = PreAuthPostgresqlSessionFactory(
            create_postgresql_session_factory(runtime.pre_auth_engine)
        )
        stage = "runtime_three_successes"
        _verify_runtime_three_successes(
            runtime.admin_engine, auth_factory, pre_auth_factory
        )
        stage = "routing_lifecycle"
        _verify_routing_and_lifecycle(
            runtime.admin_engine, auth_factory, pre_auth_factory
        )
        stage = "capacity_collisions"
        _verify_session_capacity_and_collisions(
            runtime.admin_engine, auth_factory, pre_auth_factory
        )
        stage = "replay_divergence"
        _verify_replay_and_divergence(
            runtime.admin_engine, auth_factory, pre_auth_factory
        )
        stage = "races_concurrency"
        _verify_races_and_concurrency(
            runtime.admin_engine, auth_factory, pre_auth_factory
        )
        stage = "privacy_parity"
        _verify_privacy_and_parity(runtime.admin_engine, auth_factory, pre_auth_factory)
        acceptance_ok = True
    except _AcceptanceFailure as error:
        if str(error):
            stage = f"{stage}_{error}"
        acceptance_ok = False
    except Exception as error:
        stage = f"{stage}_{type(error).__name__}"
        acceptance_ok = False
    finally:
        cleanup_ok = _cleanup(runtime, principals)
    if not acceptance_ok or not cleanup_ok:
        raise _AcceptanceFailure(stage if not acceptance_ok else "cleanup")


def _success_lines() -> tuple[str, ...]:
    return (
        "PostgreSQL version: 18.6",
        "migration graph: g16b0001 -> g17ai0012 (12 revisions)",
        "actual Runtime-3 MockTransport handoff production: passed",
        "sign-up and sign-in lifecycle routing matrix: passed",
        "R1 absent sign-in and S1 existing sign-up: passed",
        "session capacity, stable-LRS eviction, and collisions: passed",
        "activation-v1 and sign-in-v2 exact replay/divergence: passed",
        "pre-auth versus mutation races and concurrency: passed",
        "transaction separation and zero Runtime-4 provider calls: passed",
        "digest-only persistence and closed audit parity: passed",
        "mandatory skips: 0",
        "cleanup: passed",
    )


def main(argv: Sequence[str] | None = None) -> int:
    arguments = tuple(sys.argv[1:] if argv is None else argv)
    if arguments:
        print("OIDC authentication handoff PostgreSQL acceptance failed safely.")
        return 2
    raw_url = os.environ.get("GMI_TEST_DATABASE_URL")
    if raw_url is None or not raw_url.strip():
        print("OIDC authentication handoff PostgreSQL acceptance failed safely.")
        return 2
    try:
        verify_oidc_authentication_handoff_postgresql(raw_url)
    except _AcceptanceFailure as error:
        category = str(error) if str(error) else "acceptance"
        print(
            "OIDC authentication handoff PostgreSQL acceptance failed safely "
            f"at {category}."
        )
        return 1
    except Exception as error:
        print(
            "OIDC authentication handoff PostgreSQL acceptance failed safely "
            f"with {type(error).__name__}."
        )
        return 1
    for line in _success_lines():
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
