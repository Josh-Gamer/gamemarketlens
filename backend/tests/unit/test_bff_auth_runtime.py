from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import FrozenInstanceError, replace
from typing import TYPE_CHECKING, Any, NoReturn, cast

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_auth_app import create_authentication_bff_app
from game_market_intel.api.bff_auth_http import AUTHENTICATION_OPERATIONS
from game_market_intel.api.bff_auth_runtime import (
    BffAuthenticationHttpConfig,
    BffAuthenticationRuntime,
)
from game_market_intel.api.bff_session_http import SESSION_OPERATIONS

if TYPE_CHECKING:
    from test_bff_auth_api import (
        COOKIE,
        ORIGIN,
        SAME_ORIGIN,
        AuthMemory,
        ProtocolTransport,
        bootstrap,
        client_for,
        config,
        login,
    )
    from test_bff_auth_api import key as key
else:
    from tests.integration.test_bff_auth_api import (
        COOKIE,
        ORIGIN,
        SAME_ORIGIN,
        AuthMemory,
        ProtocolTransport,
        bootstrap,
        client_for,
        config,
        login,
    )
    from tests.integration.test_bff_auth_api import key as key


def test_cancelled_provider_flow_holds_slot_and_shutdown_drains(
    key: rsa.RSAPrivateKey,
) -> None:
    from contextlib import ExitStack

    async def run() -> None:
        entered, release = asyncio.Event(), asyncio.Event()

        class PausedProvider(ProtocolTransport):
            async def handle(self, request: httpx.Request) -> httpx.Response:
                entered.set()
                await release.wait()
                return await super().handle(request)

        memory = AuthMemory()
        provider = PausedProvider(key, memory)
        app = memory.auth_app(provider)
        lifespan = app.router.lifespan_context(app)
        await lifespan.__aenter__()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=ORIGIN
        ) as client:
            pending = asyncio.create_task(
                client.post("/api/v1/auth/sign-up", headers=SAME_ORIGIN, json={})
            )
            close: asyncio.Task[object] | None = None
            try:
                await asyncio.wait_for(entered.wait(), 3)
                pending.cancel()
                runtime = memory.current_runtime
                assert runtime is not None
                with ExitStack() as stack:
                    for _ in range(3):
                        stack.enter_context(runtime.admission.admit("callback"))
                    rejected = await client.post(
                        "/api/v1/auth/sign-in", headers=SAME_ORIGIN, json={}
                    )
                    assert rejected.status_code == 429 and not memory.calls
                assert not pending.done() and provider.close_count == 0
                close = asyncio.create_task(lifespan.__aexit__(None, None, None))
                checkpoint = asyncio.Event()
                asyncio.get_running_loop().call_soon(checkpoint.set)
                await checkpoint.wait()
                unavailable = await client.get("/api/v1/session", headers=SAME_ORIGIN)
                assert unavailable.status_code == 503
                assert not close.done() and provider.close_count == 0
            finally:
                release.set()
                with pytest.raises(asyncio.CancelledError):
                    await pending
                if close is not None:
                    await close
                else:
                    await lifespan.__aexit__(None, None, None)
            assert len(memory.attempts) == 1 and memory.active == 0
            assert memory.lifecycle == [
                "resources.enter",
                "adapter.close",
                "engines.close",
            ]
            assert provider.close_count == 1

    asyncio.run(run())


def test_slow_db_keeps_loop_alive_and_cancel_waits_for_close(
    key: rsa.RSAPrivateKey,
) -> None:
    from threading import Event

    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        loop = asyncio.get_running_loop()
        entered = asyncio.Event()
        release = Event()

        def pause() -> None:
            loop.call_soon_threadsafe(entered.set)
            if not release.wait(5):
                raise AssertionError("DB barrier deadline exceeded.")

        memory.enter_hook = pause
        async with client_for(memory, provider) as client:
            pending = asyncio.create_task(
                client.post("/api/v1/auth/sign-up", headers=SAME_ORIGIN, json={})
            )
            try:
                await asyncio.wait_for(entered.wait(), 3)
                assert memory.active == 1
                pending.cancel()
                checkpoint = asyncio.Event()
                loop.call_soon(checkpoint.set)
                await checkpoint.wait()
                assert not pending.done() and not memory.attempts
                assert provider.close_count == 0
            finally:
                release.set()
            with pytest.raises(asyncio.CancelledError):
                await pending
            assert memory.active == 0 and len(memory.attempts) == 1

    asyncio.run(run())


def test_cancel_before_dispatch_does_no_work(key: rsa.RSAPrivateKey) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            pending = asyncio.create_task(
                client.post("/api/v1/auth/sign-up", headers=SAME_ORIGIN, json={})
            )
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await pending
            assert not provider.calls and not memory.calls and not memory.attempts

    asyncio.run(run())


def test_callback_send_failure_does_not_replay_handoff(key: rsa.RSAPrivateKey) -> None:
    from starlette.types import Message, Receive, Scope, Send

    if TYPE_CHECKING:
        from test_bff_auth_api import NAVIGATION
    else:
        from tests.integration.test_bff_auth_api import NAVIGATION

    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.auth_app(provider)
        publications = 0

        async def failing(scope: Scope, receive: Receive, send: Send) -> None:
            async def reject(message: Message) -> None:
                nonlocal publications
                if message["type"] == "http.response.start":
                    publications += 1
                    assert (
                        len([h for h in message["headers"] if h[0] == b"set-cookie"])
                        == 2
                    )
                    raise RuntimeError("Synthetic send failure.")
                await send(message)

            await app(scope, receive, reject)

        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                started = await client.post(
                    "/api/v1/auth/sign-up", headers=SAME_ORIGIN, json={}
                )
                query = provider.authorize(started)
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(failing),
                    base_url=ORIGIN,
                    cookies=client.cookies,
                ) as broken:
                    with pytest.raises(RuntimeError, match="Synthetic send failure"):
                        await broken.get(
                            "/api/v1/auth/callback?" + query.decode(),
                            headers=NAVIGATION,
                        )
                assert (
                    len(memory.rows) == 1
                    and publications == 1
                    and provider.token_count == 1
                )
                response = await client.get(
                    "/api/v1/auth/callback?" + query.decode(), headers=NAVIGATION
                )
                assert len(response.headers.get_list("set-cookie")) == 1
                assert len(memory.rows) == 1 and provider.token_count == 1

    asyncio.run(run())


def test_disabled_zero_surface_and_zero_factory() -> None:
    """Disabled selection never evaluates the supplied resource factory."""

    def forbidden() -> NoReturn:
        raise AssertionError("Disabled constructed resources.")

    app = create_authentication_bff_app(runtime_factory=forbidden)
    assert app.routes == []

    async def run() -> None:
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                for method, path in (*AUTHENTICATION_OPERATIONS, *SESSION_OPERATIONS):
                    response = await client.request(method, path)
                    assert (
                        response.status_code == 404
                        and "set-cookie" not in response.headers
                    )

    asyncio.run(run())


@pytest.mark.parametrize(
    "mode,origin",
    [
        (True, None),
        ("unknown", None),
        ("disabled", ORIGIN),
        ("auth0", "http://wrong.invalid"),
        ("auth0", ORIGIN + "/"),
        ("auth0", ORIGIN + "?next=x"),
    ],
)
def test_strict_config(mode: object, origin: object) -> None:
    with pytest.raises(
        ValueError, match="^BFF authentication configuration is invalid.$"
    ):
        BffAuthenticationHttpConfig(cast(Any, mode), cast(Any, origin))


def test_config_fixed_callback_profile_identity_and_immutability() -> None:
    selected = config()
    assert selected.provider_configuration is not None and selected.profile is not None
    for suffix in ("?next=x", "#fragment", "/extra"):
        with pytest.raises(ValueError):
            replace(
                selected,
                provider_configuration=replace(
                    selected.provider_configuration,
                    redirect_uri=selected.provider_configuration.redirect_uri + suffix,
                ),
            )
    with pytest.raises(ValueError):
        replace(
            selected,
            profile=replace(selected.profile, client_identity="different-client"),
        )
    with pytest.raises(FrozenInstanceError):
        selected.mode = "disabled"  # type: ignore[misc]
    assert repr(selected) == "BffAuthenticationHttpConfig()"


@pytest.mark.parametrize(
    "selected",
    [
        BffAuthenticationHttpConfig("auth0"),
        BffAuthenticationHttpConfig("auth0", ORIGIN),
        config(),
    ],
    ids=["missing-origin", "missing-profile", "missing-factory"],
)
def test_enabled_incomplete_startup_fails(
    selected: BffAuthenticationHttpConfig,
) -> None:
    app = create_authentication_bff_app(selected)

    async def run() -> None:
        with pytest.raises(
            RuntimeError, match="^BFF authentication resource lifecycle failed.$"
        ):
            async with app.router.lifespan_context(app):
                raise AssertionError("Incomplete startup succeeded.")

    asyncio.run(run())


def test_exact_nine_shared_services_no_startup_provider(key: rsa.RSAPrivateKey) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.auth_app(provider)
        async with app.router.lifespan_context(app):
            assert {
                (method.upper(), path)
                for path, methods in app.openapi()["paths"].items()
                for method in methods
            } == set(AUTHENTICATION_OPERATIONS + SESSION_OPERATIONS)
            runtime = memory.current_runtime
            assert runtime is not None and not provider.calls and memory.uow_count == 0
            assert (
                runtime.handoff._session_token_codec
                is runtime.session.current_session._token_codec
            )
            assert (
                runtime.handoff._auth_uow_factory
                is runtime.initiation._auth_uow_factory
                is runtime.callback._auth_uow_factory
                is runtime.session.current_session._auth_uow_factory
            )
            assert (
                runtime.initiation._transaction_hmac_keyring
                is runtime.callback._transaction_hmac_keyring
            )
            assert runtime.callback._provider_adapter is runtime.provider_adapter
            assert repr(runtime) == "BffAuthenticationRuntime()"
            with pytest.raises(ValueError):
                BffAuthenticationRuntime()
            with pytest.raises(FrozenInstanceError):
                runtime.session = runtime.session  # type: ignore[misc]
        assert provider.close_count == 1

    asyncio.run(run())


@pytest.mark.parametrize("fault", ["entry", "mismatch", "exit", "adapter_close"])
def test_owned_lifecycle_failures_are_not_hidden(
    key: rsa.RSAPrivateKey, fault: str
) -> None:
    class CloseFailure(ProtocolTransport):
        async def aclose(self) -> None:
            await super().aclose()
            raise RuntimeError("synthetic-private-close")

    async def run() -> None:
        memory = AuthMemory()
        provider = (
            CloseFailure(key, memory)
            if fault == "adapter_close"
            else ProtocolTransport(key, memory)
        )

        @asynccontextmanager
        async def resources() -> AsyncIterator[BffAuthenticationRuntime]:
            if fault == "entry":
                raise RuntimeError("synthetic-private-entry")
            runtime = await memory.auth_runtime(provider)
            if fault == "mismatch":
                object.__setattr__(runtime, "config", BffAuthenticationHttpConfig())
            try:
                yield runtime
            finally:
                memory.lifecycle.append("engines.close")
                if fault == "exit":
                    raise RuntimeError("synthetic-private-exit")

        app = create_authentication_bff_app(config(), runtime_factory=resources)
        with pytest.raises(RuntimeError) as error:
            async with app.router.lifespan_context(app):
                pass
        assert str(error.value) == "BFF authentication resource lifecycle failed."
        if fault != "entry":
            assert provider.close_count == 1 and memory.lifecycle[-1] == "engines.close"

    asyncio.run(run())


def test_provider_outage_and_auth_limit_do_not_block_existing_sessions(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            await login(client, provider)
            provider.outage = True
            memory.monotonic = 301.0
            for _ in range(10):
                failed = await client.post(
                    "/api/v1/auth/sign-in", headers=SAME_ORIGIN, json={}
                )
                assert failed.status_code == 503 and "set-cookie" not in failed.headers
            count = len(provider.calls)
            limited = await client.post(
                "/api/v1/auth/sign-up", headers=SAME_ORIGIN, json={}
            )
            assert limited.status_code == 429 and len(provider.calls) == count
            current = await bootstrap(client)
            assert current["authenticated"] and COOKIE in client.cookies
            logged_out = await client.post(
                "/api/v1/auth/logout",
                headers={**SAME_ORIGIN, "X-GMI-CSRF": current["csrf_token"]},
                json={},
            )
            assert logged_out.status_code == 200 and len(provider.calls) == count

    asyncio.run(run())
