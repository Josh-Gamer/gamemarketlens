from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from threading import Event
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from game_market_intel.api.bff_auth_app import create_authentication_bff_app
from game_market_intel.api.bff_report_app import create_report_bff_app
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_session_app import create_session_bff_app

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport, config
    from test_bff_report_history_api import (
        BASE,
        COOKIE,
        ORIGIN,
        REPORT,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        signed_in,
    )
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport, config
    from tests.integration.test_bff_report_history_api import (
        BASE,
        COOKIE,
        ORIGIN,
        REPORT,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key


def test_disabled_factory_is_never_evaluated_and_surfaces_are_separate() -> None:
    calls = 0

    @asynccontextmanager
    async def forbidden() -> AsyncIterator[BffReportHistoryRuntime]:
        nonlocal calls
        calls += 1
        raise AssertionError("Disabled factory evaluated.")
        yield  # pragma: no cover

    app = create_report_bff_app(runtime_factory=forbidden)
    assert (
        len(app.routes)
        == len(create_authentication_bff_app().routes)
        == len(create_session_bff_app().routes)
        == 0
    )
    with TestClient(app) as client:
        for path in (BASE, "/api/v1/session", "/api/health", "/docs"):
            assert client.get(path).status_code == 404
    assert calls == 0
    enabled = create_report_bff_app(config())
    from game_market_intel.api.bff_auth_http import AUTHENTICATION_OPERATIONS
    from game_market_intel.api.bff_report_history_http import REPORT_HISTORY_OPERATIONS
    from game_market_intel.api.bff_session_http import SESSION_OPERATIONS

    operations = {
        (method.upper(), path)
        for path, methods in enabled.openapi()["paths"].items()
        for method in methods
    }
    assert operations == set(
        AUTHENTICATION_OPERATIONS + SESSION_OPERATIONS + REPORT_HISTORY_OPERATIONS
    )
    assert len(operations) == 29
    assert ("POST", "/api/v1/quality-study/valley-quotes") in operations
    assert ("POST", "/api/v1/quality-study") in operations
    assert ("POST", BASE + "/{report_id}/market-comparison") in operations
    assert ("POST", BASE + "/{report_id}/news/review") in operations
    assert ("GET", BASE + "/{report_id}/news") in operations
    assert ("GET", BASE + "/{report_id}/artwork") in operations
    assert ("POST", BASE + "/{report_id}/artwork") in operations
    assert ("GET", "/api/v1/reports/{report_id}/strategy") in operations
    assert ("POST", "/api/v1/reports/{report_id}/strategy") in operations
    assert ("GET", BASE + "/{report_id}/translation") in operations
    assert ("POST", BASE + "/{report_id}/translation") in operations
    assert ("POST", BASE + "/{report_id}/presentation") in operations
    assert ("POST", BASE + "/{report_id}/pdf") in operations
    assert (
        sum(
            len(methods)
            for methods in create_authentication_bff_app(config())
            .openapi()["paths"]
            .values()
        )
        == 11
    )
    with pytest.raises(RuntimeError, match="resource lifecycle failed"):
        with TestClient(enabled):
            pass
    with pytest.raises(ValueError):
        BffReportHistoryRuntime()


@pytest.mark.parametrize(
    "changes",
    [
        {"authenticated_uow_factory": None},
        {"clock": None},
        {"clock": lambda: None},
        {"web_presentation": object()},
    ],
)
def test_invalid_dependency_fails_before_database_or_provider(
    key: rsa.RSAPrivateKey, changes: dict[str, Any]
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        with pytest.raises(ValueError):
            await memory.build(provider, **changes)
        assert not memory.calls and not provider.calls

    asyncio.run(run())


def test_runtime_rejects_wrong_loop_and_closes_once(key: rsa.RSAPrivateKey) -> None:
    memory = ReportMemory()
    provider = ProtocolTransport(key, memory)

    async def run() -> BffReportHistoryRuntime:
        runtime = await memory.build(provider)
        runtime.require_available()
        assert repr(runtime) == "BffReportHistoryRuntime()"
        assert (
            runtime.authentication.session.inventory._authenticated_uow_factory
            == runtime.reports._uow_factory
        )
        await runtime.aclose()
        await runtime.aclose()
        with pytest.raises(RuntimeError):
            runtime.require_available()
        return runtime

    runtime = asyncio.run(run())
    assert provider.close_count == 1

    async def foreign() -> None:
        with pytest.raises(RuntimeError):
            runtime.require_available()

    asyncio.run(foreign())


def test_cancel_before_dispatch_has_zero_auth_and_report_work(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            pending = asyncio.create_task(client.get(BASE, headers=SAME_ORIGIN))
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await pending
            assert not memory.calls and not memory.report_calls and not provider.calls

    asyncio.run(run())


def test_shutdown_and_cancellation_drain_worker_before_adapter_and_engines(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.app_for(provider)
        lifespan = app.router.lifespan_context(app)
        await lifespan.__aenter__()
        release = Event()
        entered = asyncio.Event()
        loop = asyncio.get_running_loop()

        def pause() -> None:
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(10)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=ORIGIN
        ) as client:
            owner, _ = await signed_in(client, provider)
            memory.add(owner)
            memory.report_hook = pause
            pending = asyncio.create_task(client.get(BASE, headers=SAME_ORIGIN))
            close = None
            try:
                await asyncio.wait_for(entered.wait(), 3)
                pending.cancel()
                tick = asyncio.Event()
                loop.call_soon(tick.set)
                await tick.wait()
                assert not pending.done() and memory.active == 1
                close = asyncio.create_task(lifespan.__aexit__(None, None, None))
                await asyncio.sleep(0)
                assert (await client.get(BASE, headers=SAME_ORIGIN)).status_code == 503
                assert not close.done() and provider.close_count == 0
            finally:
                release.set()
                with pytest.raises(asyncio.CancelledError):
                    await pending
                if close is not None:
                    await close
                else:
                    await lifespan.__aexit__(None, None, None)
            assert memory.active == 0 and provider.close_count == 1
            assert memory.lifecycle == [
                "resources.enter",
                "adapter.close",
                "engines.close",
            ]

    asyncio.run(run())


def test_authorized_inflight_read_can_finish_but_revoked_new_request_is_rejected(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, _ = await signed_in(client, provider)
            memory.add(owner)
            cookie = str(client.cookies[COOKIE])
            release = Event()
            entered = asyncio.Event()
            loop = asyncio.get_running_loop()

            def pause() -> None:
                loop.call_soon_threadsafe(entered.set)
                assert release.wait(10)

            memory.report_hook = pause
            pending = asyncio.create_task(
                client.get(BASE + "/" + REPORT, headers=SAME_ORIGIN)
            )
            try:
                await asyncio.wait_for(entered.wait(), 3)
                for row in memory.rows.values():
                    if row.projection.user_id == owner:
                        row.projection = replace(row.projection, revoked_at=memory.now)
                rejected = await client.get(
                    BASE, headers={**SAME_ORIGIN, "Cookie": COOKIE + "=" + cookie}
                )
                assert rejected.status_code == 401 and len(memory.report_calls) == 1
            finally:
                release.set()
            assert (await pending).status_code == 200

    asyncio.run(run())
