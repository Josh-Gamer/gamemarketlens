"""Offline capacity regressions using the actual client and gateway."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from time import monotonic
from typing import Any, Literal
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import psycopg
import pytest
from pydantic import SecretStr

from game_market_intel.authentication import password_revalidation as module
from game_market_intel.authentication.password_revalidation import (
    ManagementConfiguration,
    ManagementPasswordClient,
    PasswordRevalidationUnavailable,
)
from game_market_intel.authentication.password_revalidation_capacity import permit_delay
from game_market_intel.authentication.password_revalidation_scope import (
    execution_budget,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)

CONFIG = ManagementConfiguration(
    "https://synthetic.us.auth0.com/",
    "SyntheticDatabase",
    "synthetic-capacity",
    SecretStr("synthetic-capacity-secret"),
)
URL = SecretStr("postgresql+psycopg://checker:synthetic@127.0.0.1/task?sslmode=disable")


def profile(subject: str) -> dict[str, Any]:
    return {
        "user_id": subject,
        "last_password_reset": "2020-01-01T00:00:00Z",
        "identities": [
            {
                "connection": CONFIG.connection,
                "provider": "auth0",
                "user_id": subject.removeprefix("auth0|"),
                "isSocial": False,
            }
        ],
    }


def token(ttl: int = 86400) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "access_token": "synthetic-access-token",
            "expires_in": ttl,
            "scope": "read:users",
            "token_type": "Bearer",
        },
    )


async def permit(_kind: Literal["token", "user"]) -> None:
    pass


def test_100_concurrent_clients_share_one_token_in_a_process() -> None:
    calls: list[str] = []

    async def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        if request.method == "POST":
            await asyncio.sleep(0.01)
            return token()
        return httpx.Response(200, json=profile(request.url.path.split("/")[-1]))

    async def run() -> None:
        client = ManagementPasswordClient(
            CONFIG, transport=httpx.MockTransport(respond)
        )
        results = await asyncio.gather(
            *(
                client.observe(
                    "auth0|user-" + str(n), deadline=monotonic() + 10, permit=permit
                )
                for n in range(100)
            )
        )
        assert len(results) == 100
        assert client.token_lifetime_seconds == 86400
        client.close()
        assert client.token_lifetime_seconds is None

    asyncio.run(run())
    assert calls.count("POST") == 1
    assert calls.count("GET") == 100


def test_token_coordination_crosses_event_loops_and_threads() -> None:
    calls: list[str] = []

    async def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        if request.method == "POST":
            await asyncio.sleep(0.02)
            return token()
        return httpx.Response(200, json=profile("auth0|thread-user"))

    client = ManagementPasswordClient(CONFIG, transport=httpx.MockTransport(respond))

    def check(_: int) -> None:
        asyncio.run(
            client.observe(
                "auth0|thread-user", deadline=monotonic() + 10, permit=permit
            )
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(check, range(8)))
    assert calls.count("POST") == 1
    assert calls.count("GET") == 8


def test_actual_expiry_and_restart_cost_new_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = [1000.0]
    calls: list[str] = []
    monkeypatch.setattr(module, "monotonic", lambda: now[0])

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        return (
            token(3600)
            if request.method == "POST"
            else httpx.Response(200, json=profile("auth0|expiry-user"))
        )

    async def check(client: ManagementPasswordClient) -> None:
        await client.observe("auth0|expiry-user", deadline=now[0] + 10, permit=permit)

    client = ManagementPasswordClient(CONFIG, transport=httpx.MockTransport(respond))
    asyncio.run(check(client))
    now[0] += 3598
    asyncio.run(check(client))
    assert calls.count("POST") == 1
    now[0] += 1
    asyncio.run(check(client))
    assert calls.count("POST") == 2
    client.close()
    fresh = ManagementPasswordClient(CONFIG, transport=httpx.MockTransport(respond))
    asyncio.run(check(fresh))
    assert calls.count("POST") == 3
    assert fresh.token_lifetime_seconds == 3600


def test_25_cold_starts_spend_24_tokens_then_fail_without_get(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = [1000.0]
    spent = [0]
    calls: list[str] = []
    monkeypatch.setattr(module, "monotonic", lambda: now[0])

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        return (
            token()
            if request.method == "POST"
            else httpx.Response(200, json=profile("auth0|cold-user"))
        )

    async def shared_permit(kind: Literal["token", "user"]) -> None:
        if kind == "token":
            if spent[0] == 24:
                raise PasswordRevalidationUnavailable()
            spent[0] += 1

    async def run() -> None:
        for wake in range(25):
            # Simulate a lost process cache after a 15-minute idle interval.
            now[0] += 901
            client = ManagementPasswordClient(
                CONFIG, transport=httpx.MockTransport(respond)
            )
            if wake == 24:
                with pytest.raises(PasswordRevalidationUnavailable):
                    await client.observe(
                        "auth0|cold-user",
                        deadline=now[0] + 10,
                        permit=shared_permit,
                    )
            else:
                await client.observe(
                    "auth0|cold-user", deadline=now[0] + 10, permit=shared_permit
                )
            client.close()

    asyncio.run(run())
    assert spent == [24]
    assert calls == ["POST", "GET"] * 24


def test_token_failure_releases_singleflight_and_close_prevents_repopulation() -> None:
    cancelled = []

    async def respond(_request: httpx.Request) -> httpx.Response:
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.append(True)
        raise AssertionError("unreachable")

    async def run() -> None:
        client = ManagementPasswordClient(
            CONFIG, transport=httpx.MockTransport(respond)
        )
        with pytest.raises(PasswordRevalidationUnavailable):
            await client.observe(
                "auth0|cancel-user", deadline=monotonic() + 0.03, permit=permit
            )
        assert not client._token_lock.locked()
        client.close()
        with pytest.raises(PasswordRevalidationUnavailable):
            await client.observe(
                "auth0|cancel-user", deadline=monotonic() + 1, permit=permit
            )
        assert client._token is None

    asyncio.run(run())
    assert cancelled == [True]


@pytest.mark.parametrize(
    "result",
    [
        False,
        None,
        {"outcome": "unavailable"},
        {"outcome": "wait", "seconds": 0},
        {"outcome": "wait", "seconds": 10},
        {"outcome": "wait", "seconds": float("nan")},
        {"outcome": "wait", "seconds": True},
        {"outcome": "allowed", "kind": "user", "used": 1, "limit": 3001, "alerts": []},
        {
            "outcome": "allowed",
            "kind": "user",
            "used": 1,
            "limit": 3000,
            "alerts": [70],
        },
        {"outcome": "allowed", "kind": "token", "used": 1, "limit": 24, "alerts": []},
    ],
)
def test_invalid_or_exhausted_permits_never_authorize_io(result: object) -> None:
    with pytest.raises(PasswordRevalidationUnavailable):
        permit_delay(result, "user")


def test_budget_warning_is_sanitized_and_threshold_specific(
    caplog: pytest.LogCaptureFixture,
) -> None:
    result = {
        "outcome": "allowed",
        "kind": "user",
        "used": 2700,
        "limit": 3000,
        "alerts": [90],
    }
    assert permit_delay(result, "user") is None
    assert caplog.messages == [
        "password_revalidation_budget kind=user threshold=90 used=2700 limit=3000"
    ]
    assert permit_delay({"outcome": "wait", "seconds": 0.25}, "user") == 0.25
    assert permit_delay(True, "token") is None


@pytest.mark.parametrize("outcome", ["fresh", "lost_response", "missing_row"])
def test_single_command_finishes_without_client_commit_or_retry(
    monkeypatch: pytest.MonkeyPatch, outcome: str
) -> None:
    connection = MagicMock(spec=psycopg.AsyncConnection)
    connection.closed = True
    connection.close = AsyncMock()
    connection.commit = AsyncMock()
    cursor = MagicMock()
    cursor.fetchone = AsyncMock(
        return_value=None if outcome == "missing_row" else ({"outcome": "fresh"},)
    )
    if outcome == "lost_response":
        cursor.fetchone.side_effect = psycopg.OperationalError("synthetic lost result")
    connection.execute = AsyncMock(return_value=cursor)
    connect = AsyncMock(return_value=connection)
    monkeypatch.setattr(psycopg.AsyncConnection, "connect", connect)

    def no_io(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("No provider work may follow an uncertain DB result")

    client = ManagementPasswordClient(CONFIG, transport=httpx.MockTransport(no_io))
    gateway = PasswordRevalidationGateway(URL, CONFIG, client)
    try:
        if outcome == "fresh":
            asyncio.run(gateway.ensure_async(uuid4()))
        else:
            with pytest.raises(PasswordRevalidationUnavailable):
                asyncio.run(gateway.ensure_async(uuid4()))
    finally:
        gateway.close()
    connect.assert_awaited_once()
    assert connect.call_args.kwargs["autocommit"] is True
    assert connect.call_args.kwargs["options"] == (
        "-c statement_timeout=2000 -c lock_timeout=1000"
    )
    connection.execute.assert_awaited_once()
    connection.commit.assert_not_awaited()
    connection.close.assert_awaited_once()


class ScriptedGateway(PasswordRevalidationGateway):
    def __init__(
        self, responses: list[object], client: ManagementPasswordClient
    ) -> None:
        super().__init__(URL, CONFIG, client)
        self.responses = responses
        self.commands: list[str] = []

    async def _command(self, sql: str, values: tuple[object, ...]) -> object:
        self.commands.append(sql)
        assert self.responses, "unexpected database command"
        return self.responses.pop(0)


def claim() -> dict[str, object]:
    now = datetime.now(UTC)
    return dict(
        outcome="claimed",
        subject="auth0|gateway-user",
        issuer=CONFIG.issuer,
        started_at=now.isoformat(),
        deadline=(now + timedelta(seconds=10)).isoformat(),
        valid_until=(now + timedelta(seconds=600)).isoformat(),
    )


def test_gateway_only_repeats_explicit_no_charge_rate_wait() -> None:
    calls: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        return (
            token()
            if request.method == "POST"
            else httpx.Response(200, json=profile("auth0|gateway-user"))
        )

    client = ManagementPasswordClient(CONFIG, transport=httpx.MockTransport(respond))
    gateway = ScriptedGateway(
        [claim(), True, {"outcome": "wait", "seconds": 0.01}, True, True, True], client
    )
    asyncio.run(gateway.ensure_async(uuid4()))
    assert calls == ["POST", "GET"]
    assert len(gateway.commands) == 6
    assert not gateway.responses


def test_pending_duplicate_reuses_result_without_http() -> None:
    def no_io(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("duplicate performed upstream I/O")

    client = ManagementPasswordClient(CONFIG, transport=httpx.MockTransport(no_io))
    pending = dict(
        outcome="pending",
        request_id=str(uuid4()),
        deadline=(datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
    )
    gateway = ScriptedGateway([pending, {"outcome": "fresh"}], client)
    asyncio.run(gateway.ensure_async(uuid4()))
    assert len(gateway.commands) == 2


def test_pending_duplicate_has_finite_wait_and_never_takes_over() -> None:
    def no_io(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("duplicate performed upstream I/O")

    client = ManagementPasswordClient(CONFIG, transport=httpx.MockTransport(no_io))
    pending = dict(
        outcome="pending",
        request_id=str(uuid4()),
        deadline=(datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
    )
    gateway = ScriptedGateway([pending], client)
    with execution_budget(0.15), pytest.raises(PasswordRevalidationUnavailable):
        asyncio.run(gateway.ensure_async(uuid4()))
    assert len(gateway.commands) == 1

    gateway = ScriptedGateway([pending, claim()], client)
    with pytest.raises(PasswordRevalidationUnavailable):
        asyncio.run(gateway.ensure_async(uuid4()))
    assert len(gateway.commands) == 2
