"""Formal factory surface and lifespan admission, with explicit resource seams."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from game_market_intel.api.bff_application_config import (
    BffApplicationConfigurationError,
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.bff_auth_app import create_authentication_bff_app
from game_market_intel.api.bff_auth_http import AUTHENTICATION_OPERATIONS
from game_market_intel.api.bff_direct_research_http import DIRECT_RESEARCH_OPERATIONS
from game_market_intel.api.bff_report_app import create_report_bff_app
from game_market_intel.api.bff_report_continuation_http import CONTINUATION_OPERATIONS
from game_market_intel.api.bff_report_history_http import REPORT_HISTORY_OPERATIONS
from game_market_intel.api.bff_session_app import create_session_bff_app
from game_market_intel.api.bff_session_http import SESSION_OPERATIONS
from game_market_intel.api.bff_session_runtime import BffSessionHttpConfig
from game_market_intel.api.protected_app import create_protected_app

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
    from test_bff_application_resources import ResourceProbe
else:
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_bff_application_resources import ResourceProbe


def operations(app: FastAPI) -> set[tuple[str, str]]:
    return {
        (method.upper(), path)
        for path, methods in app.openapi()["paths"].items()
        for method in methods
    }


def test_exact_existing_operations_and_disabled_factory() -> None:
    @asynccontextmanager
    async def unused(*args: Any) -> AsyncIterator[Any]:
        raise AssertionError("Route inventory must not acquire resources.")
        yield

    config = load_bff_application_configuration(synthetic_configuration())
    assert config is not None
    expected = set(
        AUTHENTICATION_OPERATIONS
        + SESSION_OPERATIONS
        + REPORT_HISTORY_OPERATIONS
        + DIRECT_RESEARCH_OPERATIONS
        + CONTINUATION_OPERATIONS
        + (
            ("GET", "/api/v1/research-products/{request_id}"),
            ("GET", "/api/v1/research-products"),
            ("POST", "/api/v1/research-products/{request_id}/cancel"),
            ("POST", "/api/v1/research-products/{request_id}/reauthorize"),
            ("POST", "/api/v1/game-identities/trial/presentation"),
        )
    )
    assert len(expected) == 49
    assert ("POST", "/api/v1/quality-study/valley-quotes") in expected
    assert ("POST", "/api/v1/quality-study") in expected
    assert ("POST", "/api/v1/reports/{report_id}/market-comparison") in expected
    assert ("POST", "/api/v1/reports/{report_id}/news/review") in expected
    assert ("GET", "/api/v1/reports/{report_id}/commercial") in expected
    assert ("GET", "/api/v1/reports/{report_id}/news") in expected
    assert ("GET", "/api/v1/reports/{report_id}/artwork") in expected
    assert ("POST", "/api/v1/reports/{report_id}/artwork") in expected
    assert ("GET", "/api/v1/reports/{report_id}/strategy") in expected
    assert ("POST", "/api/v1/reports/{report_id}/strategy") in expected
    assert ("GET", "/api/v1/reports/{report_id}/translation") in expected
    assert ("POST", "/api/v1/reports/{report_id}/translation") in expected
    assert ("POST", "/api/v1/reports/{report_id}/presentation") in expected
    assert ("POST", "/api/v1/reports/{report_id}/pdf") in expected
    assert ("GET", "/api/v1/auth/capabilities") in expected
    assert ("POST", "/api/v1/sessions/revocation-intent") in expected
    assert operations(create_protected_app(synthetic_configuration())) == expected
    session_config = BffSessionHttpConfig("auth0", config.http.expected_origin)
    assert len(operations(create_session_bff_app(session_config))) == 7
    assert len(operations(create_authentication_bff_app(config.http))) == 11
    assert len(operations(create_report_bff_app(config.http))) == 29
    assert (
        len(
            operations(
                create_report_bff_app(config.http, research_runtime_factory=unused)
            )
        )
        == 43
    )
    assert (
        len(
            operations(
                create_report_bff_app(
                    config.http,
                    research_runtime_factory=unused,
                    continuation_runtime_factory=unused,
                )
            )
        )
        == 49
    )
    for factory in (
        create_session_bff_app,
        create_authentication_bff_app,
        create_report_bff_app,
    ):
        assert len(factory().routes) == 0


def test_disabled_and_invalid_configuration_never_create_engine() -> None:
    engine = Mock(side_effect=AssertionError("No engine acquisition allowed."))
    factories = BffApplicationFactories(engine=engine)
    with TestClient(create_protected_app({}, factories=factories)) as client:
        for path in (
            "/",
            "/docs",
            "/openapi.json",
            "/api/health",
            "/api/v1/session",
            "/api/v1/reports",
        ):
            assert client.get(path).status_code == 404
    with pytest.raises(BffApplicationConfigurationError):
        create_protected_app({"GMI_BFF_MODE": "auth0"}, factories=factories)
    engine.assert_not_called()


def test_import_has_no_configuration_or_resource_io() -> None:
    # Only OS necessities enter this child; no copy of the parent's provider values.
    environment = {
        name: os.environ[name]
        for name in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH")
        if name in os.environ
    }
    script = """
import secrets
import sqlalchemy
import httpx
import openai
from pydantic_settings.sources.providers.dotenv import DotEnvSettingsSource
def forbidden(*args, **kwargs):
    raise AssertionError("Unexpected import resource/configuration IO.")
secrets.token_bytes = forbidden
sqlalchemy.create_engine = forbidden
httpx.Client = forbidden
httpx.AsyncClient = forbidden
openai.OpenAI = forbidden
DotEnvSettingsSource._read_env_file = forbidden
from game_market_intel.api.protected_app import create_protected_app
assert create_protected_app({}).routes == []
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


@pytest.mark.parametrize("cancel_shutdown", [False, True])
def test_formal_app_drains_inflight_request_before_closing_resources(
    cancel_shutdown: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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

        factories = replace(probe.factories(), oidc_transport=PausedProvider)
        app = create_protected_app(synthetic_configuration(), factories=factories)
        lifespan = app.router.lifespan_context(app)
        await lifespan.__aenter__()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="https://reports.example.invalid",
        ) as client:
            pending = asyncio.create_task(
                client.post(
                    "/api/v1/auth/sign-up",
                    headers={
                        "Origin": "https://reports.example.invalid",
                        "Sec-Fetch-Site": "same-origin",
                    },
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
                response = await pending
                assert response.status_code == 503
                if cancel_shutdown:
                    with pytest.raises(asyncio.CancelledError):
                        await shutdown
                else:
                    await shutdown
            finally:
                release.set()
                if not pending.done():
                    pending.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await pending
        assert probe.events[-3:] == ["close:db2", "close:db1", "close:db0"]
        assert probe.events.count("close:oidc") == 1
        assert len(probe.engines) == 3

    asyncio.run(run())


@pytest.mark.parametrize("mode", ["disabled", "auth0"])
def test_installed_uvicorn_factory_recipe_in_controlled_child(mode: str) -> None:
    environment = {
        name: os.environ[name]
        for name in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH")
        if name in os.environ
    }
    environment["GMI_BFF_MODE"] = mode
    script = """
import asyncio, importlib, os, socket
from unittest.mock import patch
import httpx, uvicorn
from click.testing import CliRunner
from game_market_intel.api.bff_application_config import (
    BffApplicationConfigurationError,
)

target = "game_market_intel.api.protected_app:create_protected_app"
cli = importlib.import_module("uvicorn.main")
arguments = [
    target, "--factory", "--host", "127.0.0.1", "--port", "0",
    "--workers", "1", "--lifespan", "on", "--no-access-log",
    "--no-proxy-headers", "--log-level", "info",
]
with patch.object(cli, "run") as run:
    result = CliRunner().invoke(cli.main, arguments, catch_exceptions=False)
    assert result.exit_code == 0
    args, options = run.call_args
    assert args == (target,)
    assert options["factory"] and options["workers"] == 1
    assert options["lifespan"] == "on" and not options["reload"]
    assert not options["access_log"] and not options["proxy_headers"]
    assert options["log_level"] == "info" and options["env_file"] is None

config = uvicorn.Config(
    target, factory=True, host="127.0.0.1", port=0, workers=1,
    lifespan="on", reload=False, access_log=False, proxy_headers=False,
    log_level="info",
)
if os.environ["GMI_BFF_MODE"] == "auth0":
    try:
        config.load()
    except BffApplicationConfigurationError as error:
        assert str(error) == "BFF configuration invalid: GMI_BFF_EXPECTED_ORIGIN."
    else:
        raise AssertionError("Incomplete enabled configuration was accepted")
else:
    async def serve():
        owned = socket.socket()
        owned.bind(("127.0.0.1", 0))
        server = uvicorn.Server(config)
        task = asyncio.create_task(server.serve(sockets=[owned]))
        try:
            async with asyncio.timeout(15):
                while not server.started:
                    assert not task.done()
                    await asyncio.sleep(0.01)
            url = "http://127.0.0.1:" + str(owned.getsockname()[1])
            async with httpx.AsyncClient(base_url=url, trust_env=False) as client:
                for path in ("/", "/docs", "/openapi.json", "/api/v1/session"):
                    response = await client.get(path)
                    assert response.status_code == 404
            assert server.lifespan.startup_event.is_set()
            assert not server.lifespan.startup_failed
        finally:
            server.should_exit = True
            await asyncio.wait_for(task, 15)
            owned.close()
        assert server.lifespan.shutdown_event.is_set()
        assert not server.lifespan.shutdown_failed
    asyncio.run(serve())
print("CONTROLLED_UVICORN_FACTORY_OK")
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        env=environment,
        capture_output=True,
        text=True,
        timeout=45,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "CONTROLLED_UVICORN_FACTORY_OK"
    assert '"GET ' not in result.stderr
