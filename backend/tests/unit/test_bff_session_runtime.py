from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime
from typing import NoReturn
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from game_market_intel.api.bff_session_app import create_session_bff_app
from game_market_intel.api.bff_session_http import SESSION_OPERATIONS
from game_market_intel.api.bff_session_runtime import (
    BffSessionHttpConfig,
    BffSessionRuntime,
    build_bff_session_runtime,
)
from game_market_intel.authentication import (
    ApplicationSessionTokenCodec,
    CsrfHmacKeyring,
    SessionHmacKeyring,
)

ORIGIN = "https://app.example.test"
NOW = datetime(2026, 9, 10, 12, tzinfo=UTC)


def empty_runtime(ledger: list[str], origin: str = ORIGIN) -> BffSessionRuntime:
    def forbidden(*args: object) -> NoReturn:
        ledger.append("uow")
        raise AssertionError("Unexpected persistence access.")

    def clock() -> datetime:
        ledger.append("clock")
        return NOW

    def uuid() -> UUID:
        ledger.append("uuid")
        return UUID(int=42)

    return build_bff_session_runtime(
        token_codec=ApplicationSessionTokenCodec(
            SessionHmacKeyring(active_key_id="s", active_key_bytes=b"s" * 32)
        ),
        csrf_keyring=CsrfHmacKeyring(active_key_id="c", active_key_bytes=b"c" * 32),
        pre_auth_uow_factory=forbidden,
        auth_uow_factory=forbidden,
        authenticated_uow_factory=forbidden,
        clock=clock,
        uuid_factory=uuid,
        expected_origin=origin,
    )


def test_runtime_is_lazy_coherent_and_immutable() -> None:
    ledger: list[str] = []
    runtime = empty_runtime(ledger)
    assert ledger == []
    assert runtime.bootstrap._current_session_service is runtime.current_session
    assert runtime.inventory._current_session_service is runtime.current_session
    assert runtime.mutation_guard._current_session_service is runtime.current_session
    assert runtime.rotation._mutation_guard is runtime.mutation_guard
    assert runtime.revocation._mutation_guard is runtime.mutation_guard
    assert runtime.rotation._token_codec is runtime.current_session._token_codec
    assert (
        runtime.rotation._auth_uow_factory is runtime.current_session._auth_uow_factory
    )
    assert (
        runtime.revocation._auth_uow_factory
        is runtime.current_session._auth_uow_factory
    )
    assert runtime.bootstrap._codec._keyring is runtime.mutation_guard._codec._keyring
    assert repr(runtime) == "BffSessionRuntime()"
    with pytest.raises(FrozenInstanceError):
        runtime.expected_origin = "https://evil.example.test"  # type: ignore[misc]
    with pytest.raises(TypeError):
        BffSessionRuntime(bootstrap=runtime.bootstrap)  # type: ignore[call-arg]


@pytest.mark.parametrize(
    "mode,origin",
    [
        ("bad", None),
        (True, None),
        ("disabled", ORIGIN),
        ("auth0", "http://app.example.test"),
        ("auth0", ORIGIN + "/"),
        ("auth0", "https://APP.example.test"),
        ("auth0", "https://user:secret@app.example.test"),
    ],
)
def test_config_rejects_noncanonical_input(mode: object, origin: object) -> None:
    with pytest.raises(ValueError, match="BFF session configuration is invalid"):
        BffSessionHttpConfig(mode, origin)  # type: ignore[arg-type]


def test_disabled_has_zero_routes_and_never_calls_factory() -> None:
    def forbidden() -> NoReturn:
        raise AssertionError("Disabled resource factory ran.")

    app = create_session_bff_app(runtime_factory=forbidden)
    assert app.routes == []
    with TestClient(app, base_url=ORIGIN) as client:
        for method, path in SESSION_OPERATIONS:
            response = client.request(method, path)
            assert response.status_code == 404
            assert "set-cookie" not in response.headers
            assert response.headers["cache-control"] == "no-store"
        for path in (
            "/docs",
            "/redoc",
            "/openapi.json",
            "/api/health",
            "/api/research-reports/history",
        ):
            assert client.get(path).status_code == 404


@pytest.mark.parametrize("origin", [None, ORIGIN])
def test_enabled_without_required_dependencies_fails_startup(
    origin: str | None,
) -> None:
    app = create_session_bff_app(BffSessionHttpConfig("auth0", origin))
    with pytest.raises(RuntimeError, match="startup configuration is incomplete"):
        with TestClient(app):
            pass


@pytest.mark.parametrize("fault", ["none", "mismatch", "entry", "exit"])
def test_resource_owner_entry_exit_and_failure(fault: str) -> None:
    ledger: list[str] = []

    @asynccontextmanager
    async def resources() -> AsyncIterator[BffSessionRuntime]:
        ledger.append("enter")
        try:
            if fault == "entry":
                raise RuntimeError("private resource detail")
            yield empty_runtime(
                [], "https://different.example.test" if fault == "mismatch" else ORIGIN
            )
        finally:
            ledger.append("exit")
            if fault == "exit":
                raise RuntimeError("private resource detail")

    app = create_session_bff_app(
        BffSessionHttpConfig("auth0", ORIGIN), runtime_factory=resources
    )
    if fault == "none":
        with TestClient(app, base_url=ORIGIN) as client:
            operations = {
                (method.upper(), path)
                for path, methods in app.openapi()["paths"].items()
                for method in methods
            }
            assert operations == set(SESSION_OPERATIONS)
            response = client.get(
                "/api/v1/session",
                headers={"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"},
            )
            assert response.status_code == 200
            assert ledger == ["enter"]
    else:
        with pytest.raises(
            RuntimeError, match="BFF session resource lifecycle failed"
        ) as error:
            with TestClient(app):
                pass
        assert "private" not in str(error.value)
    assert ledger == ["enter", "exit"]


def test_requests_without_started_resources_are_unavailable() -> None:
    app = create_session_bff_app(BffSessionHttpConfig("auth0", ORIGIN))
    client = TestClient(app, base_url=ORIGIN)
    try:
        assert client.get("/api/v1/session").status_code == 503
    finally:
        client.close()
