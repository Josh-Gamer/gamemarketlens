"""Signed synthetic OIDC through the real BFF, session services and task PostgreSQL."""

from __future__ import annotations

import base64
import hashlib
import secrets
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit
from uuid import UUID, uuid4

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import text
from sqlalchemy.engine import Engine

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
from game_market_intel.authentication.csrf import CsrfHmacKeyring
from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_initiation import (
    OidcInitiationProviderConfiguration,
)
from game_market_intel.authentication.oidc_provider import OidcTokenClientCredential
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    SessionHmacKeyring,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceUnitOfWork,
    PostgresqlPreAuthPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.password_session_scenarios import CONFIG

ORIGIN = CONFIG.target_origin
ISSUER = CONFIG.issuer
CLIENT = "synthetic-r5-client"
SECRET = "synthetic-r5-secret"
CLAIM = "https://synthetic-gmi.example.invalid/claims/auth0-session-attestation"
SAME = {"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}
NAV = {
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Site": "cross-site",
}


def b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


class SignedProvider(httpx.MockTransport):
    def __init__(self) -> None:
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.codes: dict[str, dict[str, Any]] = {}
        self.calls: list[str] = []
        super().__init__(self.handle)

    def handle(self, request: httpx.Request) -> httpx.Response:
        assert str(request.url).startswith(ISSUER)
        path = request.url.path
        self.calls.append(path)
        if path == "/.well-known/openid-configuration":
            value = {
                "issuer": ISSUER,
                "authorization_endpoint": ISSUER + "authorize",
                "token_endpoint": ISSUER + "oauth/token",
                "jwks_uri": ISSUER + "jwks",
                "response_types_supported": ["code"],
                "subject_types_supported": ["public"],
                "id_token_signing_alg_values_supported": ["RS256"],
                "token_endpoint_auth_methods_supported": ["client_secret_basic"],
                "code_challenge_methods_supported": ["S256"],
            }
        elif path == "/jwks":
            public = self.key.public_key().public_numbers()
            value = {
                "keys": [
                    {
                        "kty": "RSA",
                        "alg": "RS256",
                        "use": "sig",
                        "kid": "synthetic-r5",
                        "n": b64(
                            public.n.to_bytes((public.n.bit_length() + 7) // 8, "big")
                        ),
                        "e": b64(public.e.to_bytes(3, "big")),
                    }
                ]
            }
        elif path == "/oauth/token":
            assert request.method == "POST"
            assert request.headers["authorization"] == "Basic " + base64.b64encode(
                (CLIENT + ":" + SECRET).encode("ascii")
            ).decode("ascii")
            form = dict(parse_qsl(request.content.decode("ascii")))
            assert set(form) == {"grant_type", "code", "redirect_uri", "code_verifier"}
            assert form["grant_type"] == "authorization_code"
            assert form["redirect_uri"] == ORIGIN + "/api/v1/auth/callback"
            code = self.codes.pop(form["code"])
            assert (
                b64(hashlib.sha256(form["code_verifier"].encode()).digest())
                == code["challenge"]
            )
            value = {
                "access_token": "synthetic-access",
                "token_type": "Bearer",
                "id_token": jwt.encode(
                    code["claims"],
                    self.key,
                    algorithm="RS256",
                    headers={"kid": "synthetic-r5"},
                ),
            }
        else:
            raise AssertionError("Unexpected synthetic OIDC path.")
        return httpx.Response(200, json=value)

    def authorize(
        self, response: httpx.Response, *, seed: int, auth_age: int = 0
    ) -> str:
        assert response.status_code == 200
        query = dict(
            parse_qsl(urlsplit(response.json()["data"]["authorization_url"]).query)
        )
        assert query["max_age"] == "0"
        assert query["code_challenge_method"] == "S256"
        now = int(datetime.now(UTC).timestamp())
        code = "synthetic-" + uuid4().hex
        self.codes[code] = {
            "challenge": query["code_challenge"],
            "claims": {
                "iss": ISSUER,
                "sub": f"synthetic-existing-subject-{seed}",
                "aud": CLIENT,
                "iat": now,
                "exp": now + 300,
                "auth_time": now - auth_age,
                "nonce": query["nonce"],
                "email": f"existing-{seed}@example.invalid",
                "email_verified": True,
                CLAIM: {
                    "v": 1,
                    "connection_id": CONFIG.connection_id,
                    "connection_strategy": "auth0",
                    "password_method_present": True,
                },
            },
        }
        return urlencode({"state": query["state"], "code": code, "iss": ISSUER})


def config() -> BffAuthenticationHttpConfig:
    return BffAuthenticationHttpConfig(
        "auth0",
        ORIGIN,
        OidcInitiationProviderConfiguration(
            ISSUER, CLIENT, ORIGIN + "/api/v1/auth/callback", ("openid", "email")
        ),
        Auth0ProviderProfileConfiguration(
            CLIENT, CONFIG.connection_id, "Synthetic-Database", CLAIM
        ),
        password_candidate=True,
        research_session_policy=V2,
    )


def make_app(runtime: pg._RoleSpecificRuntime, provider: SignedProvider) -> Any:
    codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="r5synthetic", active_key_bytes=b"S" * 32)
    )
    csrf = CsrfHmacKeyring(active_key_id="r5synthetic", active_key_bytes=b"C" * 32)

    @asynccontextmanager
    async def resources() -> AsyncIterator[BffAuthenticationRuntime]:
        yield await build_bff_authentication_runtime(
            config(),
            token_codec=codec,
            csrf_keyring=csrf,
            transaction_hmac_keyring=OidcTransactionHmacKeyring(
                active_bundle_key_id="r5bundle",
                active_handle_key_bytes=b"H" * 32,
                active_state_key_bytes=b"T" * 32,
                active_nonce_key_bytes=b"N" * 32,
            ),
            pkce_sealing_keyring=OidcPkceSealingKeyring(
                active_key_id="r5synthetic", active_key_bytes=b"K" * 32
            ),
            auth_mutation_hmac_keyring=AuthMutationHmacKeyring(
                current_key_id="r5synthetic",
                current_key_bytes=b"M" * 32,
                current_effective_from=datetime.now(UTC) - timedelta(days=1),
            ),
            pre_auth_uow_factory=lambda: PostgresqlPreAuthPersistenceUnitOfWork(
                runtime.factories.pre_auth
            ),
            auth_uow_factory=lambda: PostgresqlAuthPersistenceUnitOfWork(
                runtime.factories.auth,
                password_candidate=True,
                research_session_policy=V2,
            ),
            authenticated_uow_factory=lambda owner: (
                PostgresqlAuthenticatedPersistenceUnitOfWork(
                    runtime.factories.authenticated, owner_user_id=owner
                )
            ),
            clock=lambda: datetime.now(UTC),
            monotonic_clock=time.monotonic,
            uuid_factory=uuid4,
            entropy_source=secrets.token_bytes,
            endpoint_origin_policy=OidcEndpointOriginPolicy(
                frozenset({ISSUER.rstrip("/")})
            ),
            token_client_credential=OidcTokenClientCredential(CLIENT, SECRET),
            transport=provider,
        )

    return create_authentication_bff_app(config(), runtime_factory=resources)


async def verify(
    admin: Engine, runtime: pg._RoleSpecificRuntime, passed: Callable[[str], None]
) -> None:
    owner, _ = pg._seed_sign_in_identity(
        admin, seed=830, now=datetime.now(UTC) - timedelta(hours=1)
    )
    provider = SignedProvider()
    app = make_app(runtime, provider)
    routes = {
        (path, method.upper())
        for path, methods in app.openapi()["paths"].items()
        for method in methods
    }
    assert len(routes) == 11
    assert ("/api/v1/sessions/revocation-intent", "POST") in routes
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url=ORIGIN,
            follow_redirects=False,
        ) as client:

            async def login(body: dict[str, str], headers: dict[str, str]) -> None:
                started = await client.post(
                    "/api/v1/auth/sign-in", headers=headers, json=body
                )
                query = provider.authorize(started, seed=830)
                returned = await client.get(
                    "/api/v1/auth/callback?" + query, headers=NAV
                )
                assert returned.status_code == 303

            async def bootstrap() -> dict[str, Any]:
                result = await client.get("/api/v1/session", headers=SAME)
                assert result.status_code == 200
                data = result.json()["data"]
                assert data["authenticated"] and data["session_policy"] == V2
                return data

            await login({}, SAME)
            first = await bootstrap()
            first_cookie = client.cookies.get("__Host-gmi_session")
            # A second existing-owner session supplies a concrete other-session target.
            await login({}, SAME)
            second = await bootstrap()
            second_cookie = client.cookies.get("__Host-gmi_session")
            headers = {**SAME, "X-GMI-CSRF": second["csrf_token"]}
            target = first["session"]["session_id"]
            created = await client.post(
                "/api/v1/sessions/revocation-intent",
                headers=headers,
                json={
                    "action": "create",
                    "purpose": "revoke_other",
                    "target_session_id": target,
                },
            )
            assert created.status_code == 200
            intent_id = created.json()["data"]["intent"]["intent_id"]
            # Explicit fresh OIDC on the chosen intent; no notification or cutoff.
            await login({"revocation_intent_id": intent_id}, headers)
            fresh = await bootstrap()
            assert fresh["session"]["session_id"] not in {
                first["session"]["session_id"],
                second["session"]["session_id"],
            }
            headers = {**SAME, "X-GMI-CSRF": fresh["csrf_token"]}
            pending = await client.post(
                "/api/v1/sessions/revocation-intent",
                headers=headers,
                json={"action": "read"},
            )
            assert pending.status_code == 200
            assert pending.json()["data"]["intent"]["intent_id"] == intent_id
            with admin.connect() as connection:
                assert (
                    connection.scalar(
                        text("SELECT count(*) FROM gmi.password_change_receipts")
                    )
                    == 0
                )
                assert (
                    connection.scalar(
                        text("SELECT count(*) FROM gmi.owner_password_security")
                    )
                    == 0
                )
                assert (
                    connection.scalar(
                        text("SELECT count(*) FROM gmi.users WHERE user_id=:owner"),
                        {"owner": owner},
                    )
                    == 1
                )
                assert (
                    connection.scalar(
                        text(
                            "SELECT revoked_at FROM gmi.application_sessions "
                            "WHERE session_id=:session"
                        ),
                        {"session": UUID(target)},
                    )
                    is None
                )
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as old:
                before = await old.get(
                    "/api/v1/session",
                    headers={
                        **SAME,
                        "Cookie": "__Host-gmi_session=" + str(first_cookie),
                    },
                )
                assert before.json()["data"]["authenticated"] is True
                revoked = await client.request(
                    "DELETE",
                    "/api/v1/sessions/" + target,
                    headers=headers,
                    json={"intent_id": intent_id},
                )
                assert revoked.status_code == 200
                denied = await old.get(
                    "/api/v1/sessions",
                    headers={
                        **SAME,
                        "Cookie": "__Host-gmi_session=" + str(first_cookie),
                    },
                )
                assert denied.status_code == 401
            replay = await client.request(
                "DELETE",
                "/api/v1/sessions/" + target,
                headers=headers,
                json={"intent_id": intent_id},
            )
            assert replay.status_code == 403
            assert (await bootstrap())["session"]["session_id"] == (
                fresh["session"]["session_id"]
            )
            assert first_cookie != second_cookie
    passed(
        "signed_mock_oidc_same_owner_rebind_confirmation_no_notification_direct_revoke"
    )
