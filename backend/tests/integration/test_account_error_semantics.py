"""Actual callback owners, safe HTML, resource fallback and default-private graph."""

from __future__ import annotations

import asyncio
import base64
import hashlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Literal
from urllib.parse import parse_qsl, urlencode, urlsplit

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient

from game_market_intel.api.bff_auth_admission import AuthAdmissionRejected
from game_market_intel.api.bff_auth_http import (
    build_bff_authentication_router,
    callback_failure,
)
from game_market_intel.api.bff_auth_models import MAX_QUERY_BYTES
from game_market_intel.api.bff_auth_runtime import (
    BffAuthenticationRuntime,
)
from game_market_intel.api.protected_web_app import create_protected_web_app
from game_market_intel.api.web_cache import PRIVATE_CACHE_HEADERS

if TYPE_CHECKING:
    from test_bff_application_resources import ResourceProbe
    from test_bff_auth_api import (
        COOKIE,
        NAVIGATION,
        ORIGIN,
        SAME_ORIGIN,
        TX,
        AuthMemory,
        ProtocolTransport,
        client_for,
        login,
    )
    from test_bff_auth_api import key as key
    from test_protected_web_app import inputs
    from test_web_bundle import write_bundle
else:
    from tests.integration.test_bff_auth_api import (
        COOKIE,
        NAVIGATION,
        ORIGIN,
        SAME_ORIGIN,
        TX,
        AuthMemory,
        ProtocolTransport,
        client_for,
        login,
    )
    from tests.integration.test_bff_auth_api import key as key
    from tests.integration.test_protected_web_app import inputs
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_web_bundle import write_bundle


def safe_page(
    response: httpx.Response, status: int, *, password_evidence: bool | None = None
) -> None:
    assert status in (401, 503)
    assert response.status_code == status
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    assert "location" not in response.headers
    expected = callback_failure(
        401 if status == 401 else 503, password_evidence=password_evidence
    )
    assert response.content == expected.body
    assert all(response.headers[name] == "no-store" for name in PRIVATE_CACHE_HEADERS)
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'none'" in response.headers["content-security-policy"]
    link = b'href="/"' if password_evidence is None else b'href="/login"'
    assert link in response.content
    assert ("Accept-Language" in response.headers["vary"]) == (
        password_evidence is not None
    )
    assert b"<script" not in response.content
    assert b"GameMarketLens" in response.content
    assert response.content.count(b"<style>") == 1
    css = response.content.split(b"<style>")[1].split(b"</style>")[0]
    digest = base64.b64encode(hashlib.sha256(css).digest()).decode("ascii")
    csp = response.headers["content-security-policy"]
    assert f"style-src 'sha256-{digest}'" in csp
    assert "unsafe-inline" not in csp and "https:" not in csp
    assert b"src=" not in response.content and b"style=" not in response.content
    assert b"refresh" not in response.content
    assert len(response.headers.get_list("set-cookie")) == 1
    assert response.headers["set-cookie"].startswith(TX + "=")
    assert "Max-Age=0" in response.headers["set-cookie"]


@pytest.mark.parametrize(
    "failure",
    [
        RuntimeError("PRIVATE-RESOURCE"),
        AuthAdmissionRejected(503),
        AuthAdmissionRejected(429),
    ],
)
def test_callback_resource_failure_and_empty_query_need_no_database(
    failure: Exception,
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def run() -> None:
        calls = 0

        @asynccontextmanager
        async def borrow() -> AsyncIterator[BffAuthenticationRuntime]:
            nonlocal calls
            calls += 1
            raise failure
            yield  # pragma: no cover

        app = FastAPI()
        app.include_router(
            build_bff_authentication_router(
                expected_origin=ORIGIN,
                borrow_runtime=borrow,
            )
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url=ORIGIN,
        ) as client:
            empty = await client.get("/api/v1/auth/callback", headers=NAVIGATION)
            safe_page(empty, 401)
            assert calls == 0
            response = await client.get(
                "/api/v1/auth/callback?state=synthetic&code=synthetic",
                headers={**NAVIGATION, "Cookie": TX + "=synthetic; " + COOKIE + "=old"},
            )
            if isinstance(failure, AuthAdmissionRejected) and failure.status == 429:
                assert response.status_code == 429
                assert response.json()["errors"] == [{"code": "rate_limited"}]
                assert all(
                    response.headers[n] == "no-store" for n in PRIVATE_CACHE_HEADERS
                )
            else:
                safe_page(response, 503)
            assert calls == 1
            wrong_host = await client.get(
                "/api/v1/auth/callback",
                headers={**NAVIGATION, "Host": "wrong.invalid"},
            )
            assert wrong_host.status_code == 400
            assert "set-cookie" not in wrong_host.headers
            assert calls == 1
            oversized = await client.get(
                "/api/v1/auth/callback?" + "x" * (MAX_QUERY_BYTES + 1),
                headers=NAVIGATION,
            )
            assert oversized.status_code == 413 and calls == 1
            assert (await client.post("/api/v1/auth/callback")).status_code == 405
            assert calls == 1
        assert "PRIVATE-RESOURCE" not in caplog.text

    asyncio.run(run())


@pytest.mark.parametrize(
    "state", ["unknown", "disabled", "deletion_pending", "deleted"]
)
def test_account_denial_has_identical_page_and_preserves_existing_cookie(
    key: rsa.RSAPrivateKey,
    state: Literal["unknown", "disabled", "deletion_pending", "deleted"],
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            success = await login(client, provider)
            assert success.status_code == 303
            assert all(success.headers[n] == "no-store" for n in PRIVATE_CACHE_HEADERS)
            previous = client.cookies[COOKIE]
            binding_key = next(iter(memory.bindings))
            projection, email = memory.bindings[binding_key]
            if state == "unknown":
                del memory.bindings[binding_key]
            else:
                memory.bindings[binding_key] = (
                    replace(
                        projection,
                        user_status=state,
                        user_deleted_at=memory.now if state == "deleted" else None,
                    ),
                    email,
                )
            before = provider.token_count
            denial = await login(client, provider, "sign-in")
            safe_page(denial, 401)
            assert provider.token_count == before + 1
            assert len(memory.rows) == 1 and client.cookies[COOKIE] == previous
            assert projection.user_status == "active"  # original fixture not mutated
            assert str(projection.user_id) not in denial.text
            assert email not in denial.text and state not in denial.text

    asyncio.run(run())


@pytest.mark.parametrize(
    "error,status",
    [
        ("access_denied", 401),
        ("server_error", 503),
        ("temporarily_unavailable", 503),
        ("unknown-error", 401),
    ],
)
@pytest.mark.parametrize("payload", ["html", "crlf", "long"])
def test_bound_provider_error_is_finite_and_replay_never_reexchanges(
    key: rsa.RSAPrivateKey,
    error: str,
    status: int,
    payload: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            started = await client.post(
                "/api/v1/auth/sign-in", headers=SAME_ORIGIN, json={}
            )
            state = dict(
                parse_qsl(urlsplit(started.json()["data"]["authorization_url"]).query)
            )["state"]
            cookie = client.cookies[TX]
            attack = {
                "html": "<script>PRIVATE-INJECTION</script>https://evil.invalid",
                "crlf": "PRIVATE-INJECTION\r\nhttps://evil.invalid",
                "long": "PRIVATE-INJECTION" + "x" * 1025,
            }[payload]
            query = urlencode(
                {"state": state, "error": error, "error_description": attack}
            )
            headers = {**NAVIGATION, "Cookie": TX + "=" + cookie}
            result = await client.get("/api/v1/auth/callback?" + query, headers=headers)
            safe_page(result, status if payload == "html" else 401)
            replay = await client.get("/api/v1/auth/callback?" + query, headers=headers)
            safe_page(replay, 401)
            assert provider.token_count == 0 and not memory.rows
            assert all(
                (attempt["consumed_at"] is not None) == (payload == "html")
                for attempt in memory.attempts.values()
            )
            assert "PRIVATE-INJECTION" not in result.text + caplog.text

    asyncio.run(run())


def test_outer_protected_graph_callback_pages_and_cache_conflicts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())
    with TestClient(app, base_url="https://reports.example.invalid") as client:
        before = list(probe.events)
        empty = client.get("/api/v1/auth/callback", headers=NAVIGATION)
        assert empty.status_code == 401
        assert all(empty.headers[n] == "no-store" for n in PRIVATE_CACHE_HEADERS)
        assert probe.events == before
        again = client.get(
            "/api/v1/auth/callback",
            headers={
                **NAVIGATION,
                "If-None-Match": '"synthetic"',
                "Cloudflare-CDN-Cache-Control": "public",
                "X-Gmi-Admitted-Public-Asset": "true",
            },
        )
        assert again.status_code == 401 and again.content == empty.content
        assert all(again.headers[n] == "no-store" for n in PRIVATE_CACHE_HEADERS)
