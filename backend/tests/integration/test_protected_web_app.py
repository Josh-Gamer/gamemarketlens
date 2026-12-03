"""The production Web factory preserves BFF routes, scope and resource ownership."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from collections.abc import Iterator, Mapping
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock
from urllib.parse import unquote

import httpx
import pytest
from fastapi.testclient import TestClient
from starlette.routing import Route
from starlette.types import Message

from game_market_intel.api.bff_application_config import (
    BffApplicationConfigurationError,
)
from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.api.protected_web_app import create_protected_web_app
from game_market_intel.api.web_bundle import WEB_BUNDLE_ROOT, WebBundleError

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
    from test_bff_application_resources import ResourceProbe
    from test_web_bundle import CSS, LAZY, LAZY_CSS, PRIMARY, write_bundle
else:
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_web_bundle import CSS, LAZY, LAZY_CSS, PRIMARY, write_bundle

ORIGIN = "https://reports.example.invalid"


def inputs(root: Path) -> dict[str, str]:
    return {**synthetic_configuration(), WEB_BUNDLE_ROOT: str(root)}


def test_public_shell_resources_and_exact_bff_operations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())
    api = create_protected_app(synthetic_configuration())
    assert app.openapi()["paths"] == api.openapi()["paths"]
    paths = app.openapi()["paths"]
    assert set(paths["/api/v1/quality-study"]) == {"post"}
    assert set(paths["/api/v1/quality-study/valley-quotes"]) == {"post"}
    assert sum(len(methods) for methods in paths.values()) == 49
    assert set(paths["/api/v1/reports/{report_id}/market-comparison"]) == {"post"}
    assert set(paths["/api/v1/reports/{report_id}/news/review"]) == {"post"}
    assert set(paths["/api/v1/reports/{report_id}/commercial"]) == {"get"}
    assert set(paths["/api/v1/reports/{report_id}/news"]) == {"get"}
    assert set(paths["/api/v1/reports/{report_id}/artwork"]) == {"get", "post"}
    assert set(paths["/api/v1/research-products"]) == {"get"}
    assert set(paths["/api/v1/research-products/{request_id}"]) == {"get"}
    assert set(paths["/api/v1/research-products/{request_id}/cancel"]) == {"post"}
    assert set(paths["/api/v1/research-products/{request_id}/reauthorize"]) == {"post"}
    assert set(app.openapi()["paths"]["/api/v1/reports/{report_id}/strategy"]) == {
        "get",
        "post",
    }
    assert set(app.openapi()["paths"]["/api/v1/reports/{report_id}/translation"]) == {
        "get",
        "post",
    }
    assert set(app.openapi()["paths"]["/api/v1/reports/{report_id}/pdf"]) == {"post"}
    assert set(app.openapi()["paths"]["/api/v1/reports/{report_id}/presentation"]) == {
        "post"
    }
    static = [route for route in app.routes if type(route) is Route]
    assert {(route.path, frozenset(route.methods or ())) for route in static} == {
        (path, frozenset({"GET", "HEAD"}))
        for path in (
            "/",
            "/research",
            "/library",
            "/account",
            "/login",
            "/methodology",
            "/administration",
            "/reports/{report_id}",
            "/gmi-mark.svg",
            "/gmi-login-mark.svg",
            "/favicon.ico",
            "/apple-touch-icon.png",
            "/icon-192.png",
            "/icon-512.png",
            "/icon-maskable-512.png",
            "/opengraph.png",
            "/site.webmanifest",
            "/assets/{asset_name:path}",
        )
    }
    assert not probe.events
    with TestClient(app, base_url=ORIGIN) as client:
        for path, mime in [
            ("/", "text/html"),
            ("/gmi-mark.svg", "image/svg+xml"),
            ("/" + PRIMARY, "text/javascript"),
            ("/" + LAZY, "text/javascript"),
            ("/" + CSS, "text/css"),
            ("/" + LAZY_CSS, "text/css"),
        ]:
            expected = (
                tmp_path / ("index.html" if path == "/" else path[1:])
            ).read_bytes()
            for method in ("GET", "HEAD"):
                response = client.request(method, path)
                assert response.status_code == 200
                assert response.headers["content-type"].split(";")[0] == mime
                assert response.headers["content-length"] == str(len(expected))
                assert response.headers["cache-control"] == (
                    "public, max-age=31536000, immutable"
                    if path.startswith("/assets/")
                    else "no-store"
                )
                assert response.headers["x-content-type-options"] == "nosniff"
                assert "set-cookie" not in response.headers
                assert response.content == (expected if method == "GET" else b"")
        shell = client.get("/").content
        assert (
            client.get("/", headers={"Cookie": "unrelated=synthetic"}).content == shell
        )
        for marker in (
            b"SYNTHETIC-G18G-CANARY",
            b"report_app",
            b"session_id",
            b"owner_user_id",
        ):
            assert marker not in shell
        (tmp_path / "index.html").write_bytes(b"REPLACED")
        (tmp_path / PRIMARY).unlink()
        assert client.get("/").content == shell
        assert client.get("/" + PRIMARY).status_code == 200
        assert client.get("/api/v1/session").status_code != 200
        assert (
            client.get("/api/v1/reports")
            .headers["content-type"]
            .startswith("application/json")
        )
    assert probe.events[-3:] == ["close:db2", "close:db1", "close:db0"]
    for owner in (
        "db0",
        "db1",
        "db2",
        "oidc",
        "igdb",
        "identity",
        "profile",
        "steam",
        "reviews",
        "model",
    ):
        assert probe.events.count("acquire:" + owner) == 1
        assert probe.events.count("close:" + owner) == 1
    with pytest.raises(WebBundleError):
        with TestClient(app, base_url=ORIGIN, raise_server_exceptions=False):
            raise AssertionError("Changed bytes must fail startup before this body.")


def test_cached_assets_are_public_but_session_and_failures_are_not_cacheable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())
    with TestClient(app, base_url=ORIGIN) as client:
        public = client.get("/" + PRIMARY)
        with_cookie = client.get(
            "/" + PRIMARY, headers={"Cookie": "session=untrusted-synthetic-value"}
        )
        assert public.status_code == with_cookie.status_code == 200
        assert public.content == with_cookie.content
        assert "set-cookie" not in with_cookie.headers
        assert public.headers["cache-control"] == with_cookie.headers["cache-control"]
        for path, headers in [
            ("/assets/missing-abcdefgh.js", {}),
            ("/" + PRIMARY, {"Host": "gmi-portfolio:10000"}),
            ("/api/v1/session", {}),
            ("/api/v1/reports", {}),
            ("/api/v1/reports/missing.csv", {}),
        ]:
            response = client.get(path, headers=headers)
            assert response.status_code >= 400
            assert response.headers["cache-control"] == "no-store"
        assert client.get("/").headers["cache-control"] == "no-store"
        assert client.get("/gmi-mark.svg").headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "path",
    [
        # Non-manifest paths must keep the original protected response contract.
        "/index.html",
        "/unknown",
        "/assets/",
        "/assets/missing-abcdefgh.js",
        "/api/health",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/.env",
        "/src/main.tsx",
        "/gmi-web-bundle.json",
        "/.vite/manifest.json",
        "/assets/index-abcdefgh.js.map",
        "/keys",
        "/data/reports",
        "/authorize",
        "/__g18f/control",
        "/api/v1/reports/publish",
        "/api/v1/reports/import",
        "/api/v1/reports/seed",
        "/api/v1/reports/upload",
    ],
)
def test_no_fallback_or_synthetic_surface(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())
    original = create_protected_app(
        synthetic_configuration(), factories=probe.factories()
    )
    with (
        TestClient(app, base_url=ORIGIN) as client,
        TestClient(original, base_url=ORIGIN) as baseline,
    ):
        response = client.get(path)
        previous = baseline.get(path)
        # Existing report-ID validation owns these GETs and returns closed 400.
        expected = 400 if path.startswith("/api/v1/reports/") else 404
        assert response.status_code == previous.status_code == expected
        assert response.content == previous.content
        assert response.headers["content-type"].startswith("application/json")
        assert b"<html" not in response.content
        assert client.post("/", json={}).status_code == 405
        assert client.post("/api/v1/session", json={}).status_code == 405


@pytest.mark.parametrize(
    "raw",
    [
        b"/%61ssets/index-abcdefgh.js",
        b"/assets/%2e%2e/index.html",
        b"/assets/%2Findex-abcdefgh.js",
        b"/assets/%5cindex-abcdefgh.js",
        b"/assets/index-abcdefgh.js%00",
        b"/assets/C:%5csecret",
        b"/assets/index-abcdefgh.js:secret",
        b"//",
        b"/%2f",
        b"/assets/%252e%252e/secret",
    ],
)
def test_raw_asgi_paths_reach_boundary_without_client_normalization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, raw: bytes
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())

    async def run() -> None:
        messages: list[Message] = []

        async def receive() -> Message:
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message: Message) -> None:
            messages.append(message)

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "https",
            "path": unquote(raw.decode("ascii")),
            "raw_path": raw,
            "query_string": b"",
            "root_path": "",
            "headers": [(b"host", b"reports.example.invalid")],
            "client": ("127.0.0.1", 1),
            "server": ("reports.example.invalid", 443),
        }
        async with app.router.lifespan_context(app):
            await app(scope, receive, send)
        assert scope["raw_path"] == raw
        assert messages[0]["type"] == "http.response.start"
        assert messages[0]["status"] == 404
        assert b"<html" not in b"".join(m.get("body", b"") for m in messages)

    asyncio.run(run())


def test_disabled_reads_only_mode_and_never_bundle_or_resources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Disabled(Mapping[str, str]):
        def __getitem__(self, key: str) -> str:
            assert key == "GMI_BFF_MODE"
            return "disabled"

        def __iter__(self) -> Iterator[str]:
            raise AssertionError("No namespace enumeration.")

        def __len__(self) -> int:
            raise AssertionError("No namespace enumeration.")

    loader = Mock(side_effect=AssertionError("No bundle read."))
    monkeypatch.setattr(
        "game_market_intel.api.protected_web_app.load_protected_bundle", loader
    )
    engine = Mock(side_effect=AssertionError("No engine creation."))
    sources: tuple[Mapping[str, str], ...] = ({}, Disabled())
    for source in sources:
        app = create_protected_web_app(
            source, factories=BffApplicationFactories(engine=engine)
        )
        assert app.routes == []
        with TestClient(app) as client:
            assert client.get("/").status_code == 404
    loader.assert_not_called()
    engine.assert_not_called()


def test_explicit_mapping_and_lifespan_use_one_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_bundle(tmp_path)
    values = inputs(tmp_path)
    for key in values:
        monkeypatch.setenv(key, "ambient-poison")
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(values, factories=probe.factories())
    values.clear()
    with TestClient(app, base_url=ORIGIN) as client:
        assert client.get("/").status_code == 200
        assert client.get("/", headers={"host": "other.invalid"}).status_code == 404
        assert (
            client.get(
                "http://reports.example.invalid/",
                headers={"X-Forwarded-Proto": "https"},
            ).status_code
            == 404
        )
    with pytest.raises(BffApplicationConfigurationError):
        create_protected_web_app({"GMI_BFF_MODE": "auth0"})
    with pytest.raises(WebBundleError):
        create_protected_web_app(synthetic_configuration())


@pytest.mark.parametrize("profile", ["local", "unknown", "protected"])
def test_bad_bundle_fails_before_any_database_acquisition(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, profile: str
) -> None:
    write_bundle(tmp_path, profile=profile)
    if profile == "protected":
        (tmp_path / PRIMARY).unlink()
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())
    with pytest.raises(WebBundleError):
        with TestClient(app):
            raise AssertionError("Invalid bundle reached lifespan.")
    assert not probe.events


@pytest.mark.parametrize(
    "failure",
    [
        "db0",
        "admit0",
        "db1",
        "admit1",
        "db2",
        "admit2",
        "oidc",
        "igdb",
        "identity",
        "profile",
        "steam",
        "reviews",
        "model",
    ],
)
def test_partial_startup_releases_exactly_acquired_resources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch, failure)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())
    with pytest.raises(RuntimeError, match="resource lifecycle failed"):
        with TestClient(app):
            raise AssertionError("Startup should fail.")
    acquired = [
        event[8:]
        for event in probe.events
        if event.startswith("acquire:")
        and not event.startswith("acquire:admit")
        and event != "acquire:" + failure
    ]
    closed = [event[6:] for event in probe.events if event.startswith("close:")]
    assert sorted(closed) == sorted(acquired)
    assert len(closed) == len(set(closed))


def test_two_apps_never_share_static_bytes_and_close_failures_propagate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    write_bundle(a, label="Alpha")
    write_bundle(b, label="Beta")
    probe_a, probe_b = ResourceProbe(monkeypatch), ResourceProbe(monkeypatch)
    app_a = create_protected_web_app(inputs(a), factories=probe_a.factories())
    app_b = create_protected_web_app(inputs(b), factories=probe_b.factories())
    with (
        TestClient(app_a, base_url=ORIGIN) as ca,
        TestClient(app_b, base_url=ORIGIN) as cb,
    ):
        assert b"Alpha" in ca.get("/").content
        assert b"Beta" in cb.get("/").content
    assert len(probe_a.engines) == len(probe_b.engines) == 3
    probe = ResourceProbe(monkeypatch, fail_close=True)
    with pytest.raises(RuntimeError, match="resource lifecycle failed"):
        with TestClient(
            create_protected_web_app(inputs(a), factories=probe.factories()),
            base_url=ORIGIN,
        ) as client:
            assert client.get("/").status_code == 200
    assert probe.events[-3:] == ["close:db2", "close:db1", "close:db0"]


@pytest.mark.parametrize("cancel_shutdown", [False, True])
def test_original_bff_inflight_drain_and_cancellation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cancel_shutdown: bool
) -> None:
    write_bundle(tmp_path)

    async def run() -> None:
        probe = ResourceProbe(monkeypatch)
        entered, release = asyncio.Event(), asyncio.Event()

        class PausedProvider(httpx.AsyncBaseTransport):
            async def handle_async_request(
                self, request: httpx.Request
            ) -> httpx.Response:
                entered.set()
                await release.wait()
                return httpx.Response(503)

            async def aclose(self) -> None:
                probe.events.append("close:oidc")

        app = create_protected_web_app(
            inputs(tmp_path),
            factories=replace(probe.factories(), oidc_transport=PausedProvider),
        )
        lifespan = app.router.lifespan_context(app)
        await lifespan.__aenter__()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=ORIGIN
        ) as client:
            pending = asyncio.create_task(
                client.post(
                    "/api/v1/auth/sign-up",
                    headers={"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"},
                    json={},
                )
            )
            try:
                await asyncio.wait_for(entered.wait(), 5)
                shutdown = asyncio.create_task(lifespan.__aexit__(None, None, None))
                await asyncio.sleep(0)
                if cancel_shutdown:
                    shutdown.cancel()
                await asyncio.sleep(0)
                assert not shutdown.done()
                assert not any(event.startswith("close:") for event in probe.events)
                release.set()
                assert (await pending).status_code == 503
                if cancel_shutdown:
                    with pytest.raises(asyncio.CancelledError):
                        await shutdown
                else:
                    await shutdown
                assert (await client.get("/")).status_code == 404
            finally:
                release.set()
                if not pending.done():
                    pending.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await pending
        assert probe.events[-3:] == ["close:db2", "close:db1", "close:db0"]
        assert probe.events.count("close:oidc") == 1

    asyncio.run(run())


def test_import_and_disabled_factory_have_no_bundle_configuration_or_resource_io() -> (
    None
):
    environment = {
        name: os.environ[name]
        for name in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH")
        if name in os.environ
    }
    script = """
import pathlib, secrets, sqlalchemy, httpx, openai
from pydantic_settings.sources.providers.dotenv import DotEnvSettingsSource
def forbidden(*args, **kwargs):
    raise AssertionError("Unexpected import resource/configuration IO.")
secrets.token_bytes = forbidden
sqlalchemy.create_engine = forbidden
httpx.Client = forbidden
httpx.AsyncClient = forbidden
openai.OpenAI = forbidden
DotEnvSettingsSource._read_env_file = forbidden
pathlib.Path.open = forbidden
pathlib.Path.read_bytes = forbidden
from game_market_intel.api.protected_web_app import create_protected_web_app
assert create_protected_web_app({}).routes == []
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        env=environment,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
