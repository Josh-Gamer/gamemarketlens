"""Real OIDC/SessionSvc HTTP composition; fakes exist only at transport and UoWs."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import timedelta
from threading import get_ident
from types import TracebackType
from typing import TYPE_CHECKING, Any, Literal, cast
from unittest.mock import patch
from urllib.parse import parse_qsl, urlencode, urlsplit
from uuid import UUID

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI

from game_market_intel.api.bff_auth_app import create_authentication_bff_app
from game_market_intel.api.bff_auth_runtime import (
    BffAuthenticationHttpConfig,
    BffAuthenticationRuntime,
    build_bff_authentication_runtime,
)
from game_market_intel.authentication.auth0_profile import (
    Auth0ProviderProfileConfiguration,
)
from game_market_intel.authentication.auth_mutation_security import (
    AuthMutationHmacKeyring,
)
from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_initiation import (
    OidcInitiationProviderConfiguration,
)
from game_market_intel.authentication.oidc_provider import OidcTokenClientCredential
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
)
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.storage.auth import (
    AuthPersistenceUnitOfWork,
    ExistingBindingSignInSessionRequest,
    ExistingBindingSignInSessionResult,
    OidcAuthorizationAttemptConsumeResult,
    OidcAuthorizationAttemptCreateResult,
    OidcAuthorizationAttemptFailureResult,
    VerifiedSelfRegistrationActivationRequest,
    VerifiedSelfRegistrationActivationResult,
)
from game_market_intel.storage.pre_auth import (
    PreAuthApplicationSessionProjection,
    PreAuthExternalIdentityProjection,
    PreAuthPersistenceUnitOfWork,
)
from game_market_intel.storage.unit_of_work import AuthenticatedPersistenceUnitOfWork

if TYPE_CHECKING:
    from test_bff_session_api import (
        COOKIE as COOKIE,
    )
    from test_bff_session_api import (
        NOW,
        _Memory,
        _Row,
        _Uow,
    )
    from test_bff_session_api import (
        ORIGIN as ORIGIN,
    )
else:
    from tests.integration.test_bff_session_api import (
        COOKIE,
        NOW,
        ORIGIN,
        _Memory,
        _Row,
        _Uow,
    )

ISSUER = "https://synthetic-auth.example.test"
CLIENT = "synthetic-client"
SECRET = "synthetic-g18b-secret"
CLAIM = "https://claims.example.test/claims/auth0-session-attestation"
TX = "__Host-gmi_oidc_tx"
SAME_ORIGIN = {"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}
NAVIGATION = {
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Site": "cross-site",
}


def require(
    condition: bool, message: str = "Synthetic protocol contract failed."
) -> None:
    if not condition:
        raise AssertionError(message)


def config() -> BffAuthenticationHttpConfig:
    return BffAuthenticationHttpConfig(
        "auth0",
        ORIGIN,
        OidcInitiationProviderConfiguration(
            ISSUER, CLIENT, ORIGIN + "/api/v1/auth/callback", ("openid", "email")
        ),
        Auth0ProviderProfileConfiguration(
            CLIENT, "synthetic-connection", "Synthetic-Database", CLAIM
        ),
    )


def b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


class ProtocolTransport(httpx.MockTransport):
    def __init__(self, key: rsa.RSAPrivateKey, memory: AuthMemory) -> None:
        self.key = key
        self.memory = memory
        self.codes: dict[str, dict[str, Any]] = {}
        self.calls: list[tuple[str, str, int]] = []
        self.close_count = 0
        self.outage = False
        self.token_kid = "synthetic-key"
        self.refresh_kid: str | None = None
        self.token_count = 0
        self.loop: asyncio.AbstractEventLoop | None = None
        super().__init__(self.handle)

    async def handle(self, request: httpx.Request) -> httpx.Response:
        loop = asyncio.get_running_loop()
        if self.loop is None:
            self.loop = loop
        require(self.loop is loop)
        require(self.memory.active == 0, "Provider called during a DB transaction.")
        self.calls.append((request.method, request.url.path, get_ident()))
        if self.outage:
            return httpx.Response(503)
        value: object
        if request.url.path == "/.well-known/openid-configuration":
            value = {
                "issuer": ISSUER,
                "authorization_endpoint": ISSUER + "/authorize",
                "token_endpoint": ISSUER + "/oauth/token",
                "jwks_uri": ISSUER + "/jwks",
                "response_types_supported": ["code"],
                "subject_types_supported": ["public"],
                "id_token_signing_alg_values_supported": ["RS256"],
                "token_endpoint_auth_methods_supported": ["client_secret_basic"],
                "code_challenge_methods_supported": ["S256"],
            }
        elif request.url.path == "/jwks":
            numbers = self.key.public_key().public_numbers()
            value = {
                "keys": [
                    {
                        "kty": "RSA",
                        "kid": (
                            self.refresh_kid
                            if self.refresh_kid is not None
                            and sum(path == "/jwks" for _, path, _ in self.calls) > 1
                            else "synthetic-key"
                        ),
                        "alg": "RS256",
                        "use": "sig",
                        "n": b64(
                            numbers.n.to_bytes((numbers.n.bit_length() + 7) // 8, "big")
                        ),
                        "e": b64(numbers.e.to_bytes(3, "big")),
                    }
                ]
            }
        elif request.url.path == "/oauth/token":
            self.token_count += 1
            require(request.method == "POST")
            expected = (
                "Basic " + base64.b64encode((CLIENT + ":" + SECRET).encode()).decode()
            )
            require(
                request.headers.get("authorization") == expected,
                "Synthetic Basic mismatch.",
            )
            form = dict(parse_qsl(request.content.decode("ascii")))
            require(
                set(form) == {"grant_type", "code", "redirect_uri", "code_verifier"}
            )
            require(
                form["grant_type"] == "authorization_code"
                and form["redirect_uri"] == ORIGIN + "/api/v1/auth/callback"
            )
            captured = self.codes[form["code"]]
            require(
                b64(hashlib.sha256(form["code_verifier"].encode("ascii")).digest())
                == captured["challenge"],
                "Synthetic PKCE mismatch.",
            )
            claims = dict(captured["claims"])
            token = jwt.encode(
                claims, self.key, algorithm="RS256", headers={"kid": self.token_kid}
            )
            if captured["case"] == "signature":
                parts = token.split(".")
                parts[-1] = ("A" if parts[-1][0] != "A" else "B") + parts[-1][1:]
                token = ".".join(parts)
            value = {
                "access_token": "synthetic-access",
                "token_type": "Bearer",
                "id_token": token,
            }
        else:
            raise AssertionError("Unexpected synthetic provider path.")
        return httpx.Response(
            200,
            headers={
                "content-type": "application/json",
                "cache-control": "max-age=300",
            },
            stream=httpx.ByteStream(json.dumps(value).encode("utf-8")),
        )

    def authorize(
        self,
        response: httpx.Response,
        *,
        subject: str = "synthetic-a",
        email: str = "a@example.test",
        case: str = "valid",
    ) -> bytes:
        require(response.status_code == 200, "Initiation did not start.")
        url = response.json()["data"]["authorization_url"]
        pairs = dict(parse_qsl(urlsplit(url).query))
        code = "synthetic-code-" + str(len(self.codes) + 1)
        now = int(self.memory.now.timestamp())
        claims: dict[str, Any] = {
            "iss": ISSUER,
            "sub": subject,
            "aud": CLIENT,
            "iat": now,
            "exp": now + 300,
            "nonce": pairs["nonce"],
            "email": email,
            "email_verified": True,
            CLAIM: {
                "v": 1,
                "connection_id": "synthetic-connection",
                "connection_strategy": "auth0",
                "password_method_present": True,
            },
        }
        changes: dict[str, tuple[str, object]] = {
            "issuer": ("iss", "https://wrong.example"),
            "audience": ("aud", "wrong-client"),
            "nonce": ("nonce", b64(b"x" * 32)),
            "email_verified": ("email_verified", False),
            "c1": (CLAIM, {"v": 1}),
            "expired": ("exp", now - 60),
        }
        if case in changes:
            field, value = changes[case]
            claims[field] = value
        self.codes[code] = {
            "claims": claims,
            "challenge": pairs["code_challenge"],
            "case": case,
        }
        return urlencode({"state": pairs["state"], "code": code, "iss": ISSUER}).encode(
            "ascii"
        )

    async def aclose(self) -> None:
        self.close_count += 1
        self.memory.lifecycle.append("adapter.close")
        await super().aclose()


class AuthMemory(_Memory):
    def __init__(self) -> None:
        super().__init__()
        self.attempts: dict[UUID, dict[str, Any]] = {}
        self.bindings: dict[
            tuple[str, str], tuple[PreAuthExternalIdentityProjection, str]
        ] = {}
        self.active = 0
        self.monotonic = 0.0
        self.lifecycle: list[str] = []
        self.current_runtime: BffAuthenticationRuntime | None = None
        self.nonce_key = b"3" * 32
        self.enter_hook: Callable[[], None] | None = None

    def factory(self, family: str, owner: UUID | None = None) -> AuthUow:
        self.uow_count += 1
        return AuthUow(self, self.uow_count, family, owner)

    async def auth_runtime(
        self, transport: ProtocolTransport
    ) -> BffAuthenticationRuntime:
        runtime = await build_bff_authentication_runtime(
            config(),
            token_codec=self.codec,
            csrf_keyring=self.csrf,
            transaction_hmac_keyring=OidcTransactionHmacKeyring(
                active_bundle_key_id="bundle01",
                active_handle_key_bytes=b"1" * 32,
                active_state_key_bytes=b"2" * 32,
                active_nonce_key_bytes=self.nonce_key,
            ),
            pkce_sealing_keyring=OidcPkceSealingKeyring(
                active_key_id="seal01", active_key_bytes=b"4" * 32
            ),
            auth_mutation_hmac_keyring=AuthMutationHmacKeyring(
                current_key_id="mutation01",
                current_key_bytes=b"m" * 32,
                current_effective_from=NOW - timedelta(days=1),
            ),
            pre_auth_uow_factory=lambda: cast(
                PreAuthPersistenceUnitOfWork, self.factory("pre")
            ),
            auth_uow_factory=lambda: cast(
                AuthPersistenceUnitOfWork, self.factory("auth")
            ),
            authenticated_uow_factory=lambda owner: cast(
                AuthenticatedPersistenceUnitOfWork, self.factory("inventory", owner)
            ),
            clock=lambda: self.now,
            monotonic_clock=lambda: self.monotonic,
            uuid_factory=self.uuid,
            entropy_source=lambda size: self.entropy()[-size:],
            endpoint_origin_policy=OidcEndpointOriginPolicy(frozenset({ISSUER})),
            token_client_credential=OidcTokenClientCredential(CLIENT, SECRET),
            transport=transport,
        )
        self.current_runtime = runtime
        return runtime

    def auth_app(self, transport: ProtocolTransport) -> FastAPI:
        @asynccontextmanager
        async def resources() -> AsyncIterator[BffAuthenticationRuntime]:
            self.lifecycle.append("resources.enter")
            try:
                yield await self.auth_runtime(transport)
            finally:
                require(self.active == 0)
                self.lifecycle.append("engines.close")

        return create_authentication_bff_app(config(), runtime_factory=resources)


class AuthUow(_Uow):
    def __init__(
        self, memory: AuthMemory, identifier: int, family: str, owner: UUID | None
    ) -> None:
        super().__init__(memory, identifier, family, owner)
        self.memory: AuthMemory = memory
        self.pending_attempts: dict[UUID, dict[str, Any]] = {}
        self.pending_bindings: dict[
            tuple[str, str], tuple[PreAuthExternalIdentityProjection, str]
        ] = {}

    def __enter__(self) -> AuthUow:
        super().__enter__()
        self.memory.active += 1
        if self.memory.enter_hook is not None:
            self.memory.enter_hook()
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        try:
            return super().__exit__(kind, value, traceback)
        finally:
            self.memory.active -= 1

    def commit(self) -> None:
        self.mark("commit")
        self.fail("commit")
        self.memory.rows.update(self.pending)
        self.memory.attempts.update(self.pending_attempts)
        self.memory.bindings.update(self.pending_bindings)
        self.terminal = True
        self.fail("commit_after")

    def rollback(self) -> None:
        super().rollback()
        self.pending_attempts.clear()
        self.pending_bindings.clear()

    def create_oidc_authorization_attempt(
        self, **values: Any
    ) -> OidcAuthorizationAttemptCreateResult:
        self.action = "create"
        self.mark("operation")
        self.fail("operation")
        self.pending_attempts[values["authorization_attempt_id"]] = dict(
            values, consumed_at=None, failed=False
        )
        return OidcAuthorizationAttemptCreateResult(
            values["authorization_attempt_id"],
            values["created_at"],
            values["expires_at"],
            False,
        )

    def consume_oidc_authorization_attempt(
        self, **values: Any
    ) -> OidcAuthorizationAttemptConsumeResult:
        self.action = "consume"
        self.mark("operation")
        self.fail("operation")
        match = next(
            (
                a
                for a in self.memory.attempts.values()
                if a["handle_digest"] == values["handle_digest"]
                and a["state_digest"] == values["state_digest"]
                and a["consumed_at"] is None
                and values["observed_at"] < a["expires_at"]
            ),
            None,
        )
        if match is None:
            return OidcAuthorizationAttemptConsumeResult("unavailable", *([None] * 11))
        a = dict(match, consumed_at=values["observed_at"])
        self.pending_attempts[a["authorization_attempt_id"]] = a
        return OidcAuthorizationAttemptConsumeResult(
            "consumed",
            a["authorization_attempt_id"],
            a["provider_issuer"],
            a["client_identity"],
            a["intent"],
            a["nonce_digest"],
            a["sealed_pkce_verifier"],
            a["sealing_key_id"],
            a["return_destination"],
            a["created_at"],
            a["expires_at"],
            a["consumed_at"],
        )

    def record_oidc_authorization_attempt_failure(
        self, **values: Any
    ) -> OidcAuthorizationAttemptFailureResult:
        self.action = "failure"
        self.mark("operation")
        self.fail("operation")
        identifier = values["authorization_attempt_id"]
        self.pending_attempts[identifier] = dict(
            self.memory.attempts[identifier], failed=True
        )
        return OidcAuthorizationAttemptFailureResult(
            "failed", values["observed_at"], False
        )

    def resolve_external_identity(
        self, issuer: str, subject: str
    ) -> PreAuthExternalIdentityProjection | None:
        self.action = "resolve_identity"
        self.mark("operation")
        self.fail("operation")
        binding = self.memory.bindings.get((issuer, subject))
        return binding[0] if binding is not None else None

    def issue(self, request: Any, owner: UUID) -> None:
        now = request.observed_at
        self.pending[request.session_id] = _Row(
            request.session_token_hash,
            PreAuthApplicationSessionProjection(
                request.session_id,
                owner,
                now,
                now,
                now + timedelta(hours=12),
                now + timedelta(days=30),
                None,
                "user",
                "active",
                now,
                None,
            ),
        )

    def activate_verified_self_registered_account(
        self, request: VerifiedSelfRegistrationActivationRequest
    ) -> VerifiedSelfRegistrationActivationResult:
        self.action = "activate"
        self.mark("operation")
        self.fail("operation")
        a = self.memory.attempts[request.authorization_attempt_id]
        key = (a["provider_issuer"], request.provider_subject)
        if key in self.memory.bindings or any(
            email == request.normalized_email
            for _, email in self.memory.bindings.values()
        ):
            return VerifiedSelfRegistrationActivationResult(
                "unavailable", None, None, None, None, None, None, None, None, False
            )
        self.pending_bindings[key] = (
            PreAuthExternalIdentityProjection(
                request.external_identity_id,
                request.user_id,
                "user",
                "active",
                request.observed_at,
                None,
            ),
            request.normalized_email,
        )
        self.issue(request, request.user_id)
        return VerifiedSelfRegistrationActivationResult(
            "activated",
            request.authorization_attempt_id,
            request.user_id,
            request.external_identity_id,
            request.session_id,
            request.observed_at,
            request.observed_at,
            request.observed_at + timedelta(hours=12),
            request.observed_at + timedelta(days=30),
            False,
        )

    def sign_in_existing_binding_and_issue_application_session(
        self, request: ExistingBindingSignInSessionRequest
    ) -> ExistingBindingSignInSessionResult:
        self.action = "sign_in"
        self.mark("operation")
        self.fail("operation")
        a = self.memory.attempts[request.authorization_attempt_id]
        binding = self.memory.bindings.get(
            (a["provider_issuer"], request.provider_subject)
        )
        if binding is None:
            return ExistingBindingSignInSessionResult(
                "unavailable", None, None, None, None, None, None, None, None, False
            )
        require(binding[0].user_id == request.expected_user_id)
        self.issue(request, request.expected_user_id)
        return ExistingBindingSignInSessionResult(
            "issued",
            request.authorization_attempt_id,
            request.expected_user_id,
            request.expected_external_identity_id,
            request.session_id,
            request.observed_at,
            request.observed_at,
            request.observed_at + timedelta(hours=12),
            request.observed_at + timedelta(days=30),
            False,
        )


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@asynccontextmanager
async def client_for(
    memory: AuthMemory, transport: ProtocolTransport
) -> AsyncIterator[httpx.AsyncClient]:
    app = memory.auth_app(transport)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=ORIGIN, follow_redirects=False
        ) as client:
            yield client


async def login(
    client: httpx.AsyncClient,
    transport: ProtocolTransport,
    path: str = "sign-up",
    ui_locale: str = "en",
    **kwargs: str,
) -> httpx.Response:
    started = await client.post(
        "/api/v1/auth/" + path, headers=SAME_ORIGIN, json={"ui_locale": ui_locale}
    )
    values = dict(
        parse_qsl(urlsplit(started.json()["data"]["authorization_url"]).query)
    )
    assert values["ui_locales"] == ui_locale
    query = transport.authorize(started, **kwargs)
    return await client.get(
        "/api/v1/auth/callback?" + query.decode("ascii"), headers=NAVIGATION
    )


async def bootstrap(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/v1/session", headers=SAME_ORIGIN)
    require(response.status_code == 200)
    return cast(dict[str, Any], response.json()["data"])


def test_seven_day_choice_is_bound_to_an_ordinary_login_attempt(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run(enabled: bool) -> None:
        selected = replace(
            config(),
            password_candidate=True,
            research_session_policy=V3,
            device_login_enabled=enabled,
        )
        memory = AuthMemory()
        with patch(__name__ + ".config", return_value=selected):
            async with client_for(memory, ProtocolTransport(key, memory)) as client:
                route = "/api/v1/auth/"
                capabilities = await client.get(
                    route + "capabilities", headers=SAME_ORIGIN
                )
                assert (
                    capabilities.json()["data"].get("device_login_enabled", False)
                    is enabled
                )
                for purpose, payload in (
                    ("sign-in", {"session_duration": True}),
                    ("sign-in", {"session_duration": None}),
                    ("sign-up", {"session_duration": "seven_days"}),
                    (
                        "sign-in",
                        {
                            "session_duration": "seven_days",
                            "revocation_intent_id": None,
                        },
                    ),
                ):
                    reply = await client.post(
                        route + purpose, headers=SAME_ORIGIN, json=payload
                    )
                    assert reply.status_code == 400
                assert not memory.attempts
                remembered = await client.post(
                    route + "sign-in",
                    headers=SAME_ORIGIN,
                    json={"session_duration": "seven_days"},
                )
                assert remembered.status_code == (200 if enabled else 400)
                ordinary = await client.post(
                    route + "sign-in", headers=SAME_ORIGIN, json={}
                )
                assert ordinary.status_code == 200
                destinations = [
                    attempt["return_destination"]
                    for attempt in memory.attempts.values()
                ]
                assert destinations == (
                    ["research_device", "research"] if enabled else ["research"]
                )

    asyncio.run(run(False))
    asyncio.run(run(True))


@pytest.mark.parametrize("point", ["operation", "commit", "commit_after", "close"])
@pytest.mark.parametrize(
    "action", ["create", "consume", "failure", "activate", "sign_in"]
)
def test_fault_durability_and_safe_publication(
    key: rsa.RSAPrivateKey, action: str, point: str, caplog: pytest.LogCaptureFixture
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            if action == "sign_in":
                await login(client, provider)
            before_rows = len(memory.rows)
            previous = client.cookies.get(COOKIE)
            if action == "create":
                memory.fault = (action, point)
            started = await client.post(
                "/api/v1/auth/" + ("sign-in" if action == "sign_in" else "sign-up"),
                headers=SAME_ORIGIN,
                json={},
            )
            if action == "create":
                assert (
                    started.status_code == 503 and "set-cookie" not in started.headers
                )
                assert len(memory.attempts) == int(point in ("commit_after", "close"))
                assert provider.token_count == 0
            else:
                query = provider.authorize(
                    started, case="nonce" if action == "failure" else "valid"
                )
                memory.fault = (action, point)
                count = provider.token_count
                response = await client.get(
                    "/api/v1/auth/callback?" + query.decode(), headers=NAVIGATION
                )
                assert response.status_code == (401 if action == "failure" else 503)
                assert len(response.headers.get_list("set-cookie")) == 1
                assert "location" not in response.headers
                require(client.cookies.get(COOKIE) == previous)
                attempt = list(memory.attempts.values())[-1]
                if action == "consume":
                    assert (attempt["consumed_at"] is not None) == (
                        point in ("commit_after", "close")
                    )
                    assert provider.token_count == count
                else:
                    assert (
                        attempt["consumed_at"] is not None
                        and provider.token_count == count + 1
                    )
                if action == "failure":
                    assert attempt["failed"] == (point in ("commit_after", "close"))
                durable = action in ("activate", "sign_in") and point in (
                    "commit_after",
                    "close",
                )
                assert len(memory.rows) == before_rows + int(durable)
            assert memory.active == 0
            for identifier in {row[0] for row in memory.calls}:
                rows = [
                    (event, thread)
                    for serial, event, thread in memory.calls
                    if serial == identifier
                ]
                assert len({thread for _, thread in rows}) == 1
                assert rows[-1][0].endswith(".close") and rows[0][1] != get_ident()
        assert "private SQL" not in caplog.text
        assert "synthetic-code" not in caplog.text and "?state=" not in caplog.text

    asyncio.run(run())


@pytest.mark.parametrize("point", ["entry", "operation", "close"])
def test_handoff_preauth_failure_cannot_issue(
    key: rsa.RSAPrivateKey, point: str
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            memory.fault = ("pre" if point == "entry" else "resolve_identity", point)
            response = await login(client, provider)
            assert response.status_code == 503 and COOKIE not in client.cookies
            assert (
                not memory.rows
                and not memory.bindings
                and memory.active == 0
                and provider.token_count == 1
            )

    asyncio.run(run())


@pytest.mark.parametrize("refresh_success", [False, True])
def test_unknown_kid_one_refresh(key: rsa.RSAPrivateKey, refresh_success: bool) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        provider.token_kid = "rotated-key"
        provider.refresh_kid = "rotated-key" if refresh_success else None
        async with client_for(memory, provider) as client:
            response = await login(client, provider)
            assert (
                response.status_code == (303 if refresh_success else 401)
                and (COOKIE in client.cookies) is refresh_success
            )
            assert provider.token_count == 1
            assert sum(path == "/jwks" for _, path, _ in provider.calls) == 2

    asyncio.run(run())


def test_changed_k2_rejects_valid_cookie_state(key: rsa.RSAPrivateKey) -> None:
    async def run() -> None:
        memory = AuthMemory()
        first = ProtocolTransport(key, memory)
        async with client_for(memory, first) as client:
            started = await client.post(
                "/api/v1/auth/sign-up", headers=SAME_ORIGIN, json={}
            )
            cookie = client.cookies[TX]
        memory.nonce_key = b"n" * 32
        second = ProtocolTransport(key, memory)
        query = second.authorize(started)
        async with client_for(memory, second) as client:
            response = await client.get(
                "/api/v1/auth/callback?" + query.decode(),
                headers={**NAVIGATION, "Cookie": TX + "=" + cookie},
            )
            assert response.status_code == 401 and COOKIE not in client.cookies
            assert second.token_count == 1 and not memory.rows

    asyncio.run(run())


@pytest.mark.parametrize("route", ["sign-up", "callback"])
def test_response_assembly_failure_preserves_durable_work(
    key: rsa.RSAPrivateKey, route: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from game_market_intel.api import bff_auth_http

    def unavailable(*args: Any, **kwargs: Any) -> Any:
        raise ValueError("synthetic-private-publication")

    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            if route == "callback":
                started = await client.post(
                    "/api/v1/auth/sign-up", headers=SAME_ORIGIN, json={}
                )
                query = provider.authorize(started)
            monkeypatch.setattr(bff_auth_http, "_response", unavailable)
            if route == "callback":
                response = await client.get(
                    "/api/v1/auth/callback?" + query.decode(), headers=NAVIGATION
                )
                assert (
                    response.status_code == 503
                    and len(memory.rows) == 1
                    and provider.token_count == 1
                )
            else:
                response = await client.post(
                    "/api/v1/auth/sign-up", headers=SAME_ORIGIN, json={}
                )
                assert response.status_code == 503 and not memory.rows
            assert len(memory.attempts) == 1 and COOKIE not in client.cookies
            assert "synthetic-private" not in response.text

    asyncio.run(run())


def test_concurrent_callback_consumes_once(key: rsa.RSAPrivateKey) -> None:
    async def run() -> None:
        entered, release = asyncio.Event(), asyncio.Event()

        class PausedProvider(ProtocolTransport):
            async def handle(self, request: httpx.Request) -> httpx.Response:
                if request.url.path == "/oauth/token":
                    entered.set()
                    await release.wait()
                return await super().handle(request)

        memory = AuthMemory()
        provider = PausedProvider(key, memory)
        async with client_for(memory, provider) as client:
            started = await client.post(
                "/api/v1/auth/sign-up", headers=SAME_ORIGIN, json={}
            )
            query = provider.authorize(started)
            headers = {**NAVIGATION, "Cookie": TX + "=" + client.cookies[TX]}
            url = "/api/v1/auth/callback?" + query.decode()
            first = asyncio.create_task(client.get(url, headers=headers))
            try:
                await asyncio.wait_for(entered.wait(), 3)
                second = await client.get(url, headers=headers)
                assert (
                    second.status_code == 401
                    and len(second.headers.get_list("set-cookie")) == 1
                )
                assert memory.active == 0 and not memory.rows
            finally:
                release.set()
            completed = await first
            assert len(completed.headers.get_list("set-cookie")) == 2
            assert provider.token_count == 1 and len(memory.rows) == 1

    asyncio.run(run())


@pytest.mark.parametrize("ui_locale", ["en", "zh-CN", "zh-TW"])
def test_full_signup_signin_and_session_roundtrip(
    key: rsa.RSAPrivateKey, ui_locale: str
) -> None:
    """Exercise HTTP-issued credentials through all six session operations."""

    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            assert not memory.rows and not memory.attempts
            response = await login(client, provider, ui_locale=ui_locale)
            assert response.status_code == 303 and response.headers["location"] == "/"
            assert len(response.headers.get_list("set-cookie")) == 2
            assert TX not in client.cookies
            first = await bootstrap(client)
            assert first["authenticated"] and first["csrf_token"].startswith("c1.")
            first_cookie = client.cookies[COOKIE]
            response = await login(client, provider, "sign-in", ui_locale=ui_locale)
            assert (
                response.status_code == 303
                and len(memory.bindings) == 1
                and len(memory.rows) == 2
            )
            current = await bootstrap(client)
            inventory = await client.get("/api/v1/sessions", headers=SAME_ORIGIN)
            assert len(inventory.json()["data"]["sessions"]) == 2
            old = client.cookies[COOKIE]
            rotated = await client.post(
                "/api/v1/session/rotate",
                headers={**SAME_ORIGIN, "X-GMI-CSRF": current["csrf_token"]},
                json={},
            )
            assert rotated.status_code == 200
            fresh = client.cookies[COOKIE]
            require(old != fresh)
            rejected = await client.get(
                "/api/v1/session", headers={**SAME_ORIGIN, "Cookie": COOKIE + "=" + old}
            )
            assert not rejected.json()["data"]["authenticated"]
            client.cookies.set(COOKIE, fresh, domain="app.example.test", path="/")
            current = await bootstrap(client)
            other = await client.request(
                "DELETE",
                "/api/v1/sessions/" + first["session"]["session_id"],
                headers={
                    **SAME_ORIGIN,
                    "X-GMI-CSRF": current["csrf_token"],
                    "content-type": "application/json",
                },
                content=b"{}",
            )
            assert other.status_code == 200
            revoked = await client.get(
                "/api/v1/session",
                headers={**SAME_ORIGIN, "Cookie": COOKIE + "=" + first_cookie},
            )
            assert not revoked.json()["data"]["authenticated"]
            client.cookies.set(COOKIE, fresh, domain="app.example.test", path="/")
            logout = await client.post(
                "/api/v1/auth/logout",
                headers={**SAME_ORIGIN, "X-GMI-CSRF": current["csrf_token"]},
                json={},
            )
            assert logout.status_code == 200
            assert not (await bootstrap(client))["authenticated"]
            assert (await login(client, provider, "sign-in")).status_code == 303
            current = await bootstrap(client)
            all_response = await client.post(
                "/api/v1/sessions/revoke-all",
                headers={**SAME_ORIGIN, "X-GMI-CSRF": current["csrf_token"]},
                json={},
            )
            assert (
                all_response.status_code == 200
                and not (await bootstrap(client))["authenticated"]
            )
            assert provider.token_count == 3
            for identifier in {item[0] for item in memory.calls}:
                assert (
                    len(
                        {
                            thread
                            for serial, _, thread in memory.calls
                            if serial == identifier
                        }
                    )
                    == 1
                )
            assert all(thread != get_ident() for _, _, thread in memory.calls)
        assert provider.close_count == 1
        assert memory.lifecycle == ["resources.enter", "adapter.close", "engines.close"]

    asyncio.run(run())


@pytest.mark.parametrize(
    "case",
    ["issuer", "audience", "nonce", "email_verified", "c1", "expired", "signature"],
)
def test_invalid_signed_claims_never_publish_session(
    key: rsa.RSAPrivateKey, case: str
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            response = await login(client, provider, case=case)
            assert response.status_code == 401 and "location" not in response.headers
            assert len(response.headers.get_list("set-cookie")) == 1
            assert (
                COOKIE not in client.cookies and not memory.rows and not memory.bindings
            )
            assert (
                provider.token_count == 1
                and not (await bootstrap(client))["authenticated"]
            )

    asyncio.run(run())


def test_replay_cookie_swap_expiry_and_provider_denial(key: rsa.RSAPrivateKey) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            a = await client.post("/api/v1/auth/sign-up", headers=SAME_ORIGIN, json={})
            cookie_a = client.cookies[TX]
            query_a = provider.authorize(a)
            b = await client.post("/api/v1/auth/sign-up", headers=SAME_ORIGIN, json={})
            cookie_b = client.cookies[TX]
            query_b = provider.authorize(b)
            require(cookie_a != cookie_b)
            swapped = await client.get(
                "/api/v1/auth/callback?" + query_a.decode(), headers=NAVIGATION
            )
            assert swapped.status_code == 401 and provider.token_count == 0
            client.cookies.set(TX, cookie_b, domain="app.example.test", path="/")
            success = await client.get(
                "/api/v1/auth/callback?" + query_b.decode(), headers=NAVIGATION
            )
            assert (
                success.status_code == 303
                and (await bootstrap(client))["authenticated"]
            )
            original_session = client.cookies[COOKIE]
            for _ in range(2):
                replay = await client.get(
                    "/api/v1/auth/callback?" + query_b.decode(),
                    headers={
                        **NAVIGATION,
                        "Cookie": TX
                        + "="
                        + cookie_b
                        + "; "
                        + COOKIE
                        + "="
                        + original_session,
                    },
                )
                assert (
                    replay.status_code == 401
                    and len(replay.headers.get_list("set-cookie")) == 1
                )
            assert provider.token_count == 1 and len(memory.rows) == 1
            c = await client.post("/api/v1/auth/sign-in", headers=SAME_ORIGIN, json={})
            query_c = provider.authorize(c)
            memory.now += timedelta(minutes=8)
            expired = await client.get(
                "/api/v1/auth/callback?" + query_c.decode(), headers=NAVIGATION
            )
            assert expired.status_code == 401 and provider.token_count == 1
            d = await client.post("/api/v1/auth/sign-in", headers=SAME_ORIGIN, json={})
            state = dict(
                parse_qsl(urlsplit(d.json()["data"]["authorization_url"]).query)
            )["state"]
            denial = await client.get(
                "/api/v1/auth/callback?"
                + urlencode({"state": state, "error": "access_denied"}),
                headers=NAVIGATION,
            )
            assert denial.status_code == 401 and provider.token_count == 1
            require(client.cookies[COOKIE] == original_session)

    asyncio.run(run())


def test_signin_cannot_register_and_email_conflict_does_not_link(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            assert (await login(client, provider, "sign-in")).status_code == 401
            assert not memory.bindings and not memory.rows
            await login(client, provider)
            original = client.cookies[COOKIE]
            await login(client, provider, subject="synthetic-b", email="a@example.test")
            assert len(memory.bindings) == 1 and len(memory.rows) == 1
            require(client.cookies[COOKIE] == original)
            await login(client, provider, subject="synthetic-b", email="b@example.test")
            assert len(memory.bindings) == 2
            inventory = await client.get("/api/v1/sessions", headers=SAME_ORIGIN)
            assert len(inventory.json()["data"]["sessions"]) == 1

    asyncio.run(run())
