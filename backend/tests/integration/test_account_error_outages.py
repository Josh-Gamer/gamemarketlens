"""Real protocol faults and conflicting headers reach the private HTML boundary."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Request
from fastapi.testclient import TestClient
from starlette.responses import Response

from game_market_intel.api.bff_auth_http import callback_failure
from game_market_intel.api.bff_http_resources import BffHttpResources
from game_market_intel.api.protected_web_app import create_protected_web_app
from game_market_intel.api.web_cache import PRIVATE_CACHE_HEADERS
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation import (
    PasswordEvidenceUnavailable,
    PasswordRevalidationUnavailable,
)
from game_market_intel.storage.auth import (
    ExistingBindingSignInSessionRequest,
    ExistingBindingSignInSessionResult,
)

if TYPE_CHECKING:
    from test_account_error_semantics import safe_page
    from test_bff_application_resources import ResourceProbe
    from test_bff_auth_api import (
        NAVIGATION,
        ORIGIN,
        SAME_ORIGIN,
        TX,
        AuthMemory,
        AuthUow,
        ProtocolTransport,
        client_for,
        login,
    )
    from test_bff_auth_api import key as key
    from test_protected_web_app import inputs
    from test_web_bundle import write_bundle
else:
    from tests.integration.test_account_error_semantics import safe_page
    from tests.integration.test_bff_auth_api import (
        NAVIGATION,
        ORIGIN,
        SAME_ORIGIN,
        TX,
        AuthMemory,
        AuthUow,
        ProtocolTransport,
        client_for,
        login,
    )
    from tests.integration.test_bff_auth_api import key as key
    from tests.integration.test_protected_web_app import inputs
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_web_bundle import write_bundle


@pytest.mark.parametrize(
    "path",
    [
        "/.well-known/openid-configuration",
        "/jwks",
        "/oauth/token",
    ],
)
def test_actual_protocol_dependency_outage_reaches_503_html(
    key: rsa.RSAPrivateKey,
    path: str,
) -> None:
    class Provider(ProtocolTransport):
        failed_path = ""

        async def handle(self, request: httpx.Request) -> httpx.Response:
            if request.url.path == self.failed_path:
                self.calls.append((request.method, request.url.path, 0))
                return httpx.Response(503)
            return await super().handle(request)

    async def run() -> None:
        memory = AuthMemory()
        provider = Provider(key, memory)
        async with client_for(memory, provider) as client:
            started = await client.post(
                "/api/v1/auth/sign-in", headers=SAME_ORIGIN, json={}
            )
            query = provider.authorize(started).decode("ascii")
            transaction = client.cookies[TX]
            # Advance the synthetic cache clock, not wall time or attempt expiry.
            memory.monotonic += 601
            provider.failed_path = path
            before = len(provider.calls)
            headers = {**NAVIGATION, "Cookie": TX + "=" + transaction}
            result = await client.get("/api/v1/auth/callback?" + query, headers=headers)
            safe_page(result, 503)
            assert sum(p == path for _, p, _ in provider.calls[before:]) == 1
            calls = len(provider.calls)
            replay = await client.get("/api/v1/auth/callback?" + query, headers=headers)
            safe_page(replay, 401)
            assert len(provider.calls) == calls and not memory.rows

    asyncio.run(run())


@pytest.mark.parametrize(
    "error,status,password_evidence",
    [
        (SessionAuthorizationRequired(), 401, None),
        (PasswordRevalidationUnavailable(), 503, False),
        (PasswordEvidenceUnavailable(), 503, True),
        (RuntimeError("PRIVATE-INTERNAL-CONTRACT"), 503, None),
    ],
)
def test_handoff_preserves_typed_revalidation_and_internal_failure(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
    status: int,
    password_evidence: bool | None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def fail(
        self: AuthUow,
        request: ExistingBindingSignInSessionRequest,
    ) -> ExistingBindingSignInSessionResult:
        del self, request
        raise error

    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            assert (await login(client, provider)).status_code == 303
            previous = dict(memory.rows)
            monkeypatch.setattr(
                AuthUow, "sign_in_existing_binding_and_issue_application_session", fail
            )
            before = provider.token_count
            result = await login(client, provider, "sign-in")
            safe_page(result, status, password_evidence=password_evidence)
            assert provider.token_count == before + 1 and memory.rows == previous
            assert "PRIVATE-INTERNAL-CONTRACT" not in result.text + caplog.text

    asyncio.run(run())


@pytest.mark.parametrize("status", [401, 403, 409, 429, 503, 303])
def test_complete_graph_strips_duplicate_conflicting_cache_headers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    status: int,
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())

    async def response(request: Request) -> Response:
        del request
        result = (
            callback_failure(401 if status == 401 else 503)
            if status in (401, 503)
            else Response("Fixed synthetic private output", status_code=status)
        )
        for name in PRIVATE_CACHE_HEADERS:
            result.raw_headers.extend(
                [
                    (name.encode(), b"public, max-age=31536000, immutable"),
                    (name.lower().encode(), b"public"),
                ]
            )
        return result

    app.add_route("/synthetic.js", response)
    with TestClient(app, base_url=ORIGIN) as client:
        for _ in range(2):
            result = client.get(
                "/synthetic.js",
                follow_redirects=False,
                headers={
                    "If-None-Match": '"synthetic"',
                    "X-Gmi-Admitted-Public-Asset": "true",
                },
            )
            assert result.status_code == status
            assert all(
                result.headers.get_list(name) == ["no-store"]
                for name in PRIVATE_CACHE_HEADERS
            )


def test_complete_graph_borrow_failure_keeps_callback_html_private(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())
    with TestClient(app, base_url="https://reports.example.invalid") as client:

        def unavailable(self: object) -> None:
            del self
            raise RuntimeError("PRIVATE-RESOURCE")

        monkeypatch.setattr(BffHttpResources, "borrow", unavailable)
        before = list(probe.events)
        result = client.get(
            "/api/v1/auth/callback?state=synthetic&code=synthetic",
            headers={**NAVIGATION, "Cookie": TX + "=synthetic"},
        )
        assert result.status_code == 503
        assert result.content == callback_failure(503).body
        assert all(result.headers[name] == "no-store" for name in PRIVATE_CACHE_HEADERS)
        assert probe.events == before
