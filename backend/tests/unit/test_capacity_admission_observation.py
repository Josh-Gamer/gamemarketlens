"""Timings preserve ASGI/DB outcomes and omit private inputs and outputs."""

import asyncio
import json
from typing import Any
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import DBAPIError
from starlette.types import Message, Receive, Scope, Send

from game_market_intel.api import bff_http_common as common
from game_market_intel.authentication import current_session
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from tools.verification.capacity_admission_observation import (
    observe_admission,
    request_sequence,
)
from tools.verification.capacity_worker_observation import observe_workers


def test_request_worker_sql_and_password_keep_context_without_private_values() -> None:
    output: list[tuple[list[dict[str, object]], int]] = []
    workers: list[dict[str, object]] = []
    forwarded: list[Message] = []
    gateway = object.__new__(PasswordRevalidationGateway)

    async def password(self: object, sql: str, values: tuple[object, ...]) -> object:
        assert values == ("PRIVATE-PASSWORD",)
        return "PRIVATE-RESULT"

    def work() -> int | None:
        assert (
            asyncio.run(
                gateway._command("SELECT gmi.safe_probe(%s)", ("PRIVATE-PASSWORD",))
            )
            == "PRIVATE-RESULT"
        )
        engine = create_engine("sqlite://")
        try:
            with engine.begin() as connection:
                assert (
                    connection.scalar(text("SELECT :value"), {"value": "PRIVATE-SQL"})
                    == "PRIVATE-SQL"
                )
                with pytest.raises(DBAPIError):
                    connection.execute(text("SELECT absent_column"))
            with engine.connect() as connection:
                assert connection.scalar(text("SELECT 1")) == 1
        finally:
            engine.dispose()
        return request_sequence.get()

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        message = await receive()
        assert message["body"] == b"PRIVATE-BODY"
        assert await common.await_worker(work) in (1, 2)
        await send({"type": "http.response.start", "status": 202, "headers": []})
        await send({"type": "http.response.body", "body": b"PRIVATE-RESPONSE"})

    async def receive() -> Message:
        return {"type": "http.request", "body": b"PRIVATE-BODY", "more_body": False}

    async def send(message: Message) -> None:
        forwarded.append(message)

    async def run() -> None:
        with (
            patch.object(PasswordRevalidationGateway, "_command", password),
            observe_admission(
                lambda rows, dropped: output.append((rows, dropped)), "/submit"
            ) as wrap,
            observe_workers(lambda rows, _dropped: workers.extend(rows)),
        ):
            wrapped = wrap(app)
            await asyncio.gather(
                *(
                    wrapped(
                        {
                            "type": "http",
                            "method": "POST",
                            "path": "/submit",
                            "headers": [(b"cookie", b"PRIVATE-COOKIE")],
                        },
                        receive,
                        send,
                    )
                    for _ in range(2)
                )
            )
            assert request_sequence.get() is None

    asyncio.run(run())
    rows, dropped = output[0]
    assert dropped == 0 and {row["request"] for row in rows} == {1, 2}
    assert {row["request"] for row in workers} == {1, 2}
    assert sum(row["kind"] == "ended" for row in rows) == 2
    assert sum(row["kind"] == "sql" and row["outcome"] == "raised" for row in rows) == 2
    assert sum(row["kind"] == "password_command" for row in rows) == 2
    acquisitions = [row for row in rows if row["kind"] == "connection_acquire"]
    assert len(acquisitions) == 4
    for request in (1, 2):
        assert [
            row["new_connection"] for row in acquisitions if row["request"] == request
        ] == [True, False]
    assert all(row["outcome"] == "returned" for row in acquisitions)
    assert all(float(str(row["seconds"])) >= 0 for row in acquisitions)
    assert len(forwarded) == 4
    assert all(
        message.get("body") == b"PRIVATE-RESPONSE"
        for message in forwarded
        if message["type"] == "http.response.body"
    )
    assert "PRIVATE" not in json.dumps(rows + workers)


def test_connection_failure_is_unchanged_and_patch_is_removed() -> None:
    output: list[tuple[list[dict[str, object]], int]] = []
    failure = TimeoutError("PRIVATE-CONNECTION")
    original = Engine.connect
    engine = create_engine("sqlite://")
    calls = 0

    def fail(self: Engine) -> Connection:
        nonlocal calls
        calls += 1
        raise failure

    token = request_sequence.set(9)
    try:
        with patch.object(Engine, "connect", fail):
            with observe_admission(
                lambda rows, dropped: output.append((rows, dropped)), "/submit"
            ):
                with pytest.raises(TimeoutError) as caught:
                    engine.connect()
                assert caught.value is failure
            assert Engine.connect is fail
    finally:
        request_sequence.reset(token)
        engine.dispose()
    assert Engine.connect is original and calls == 1
    rows, dropped = output[0]
    assert dropped == 0 and len(rows) == 1
    assert rows[0]["kind"] == "connection_acquire"
    assert rows[0]["request"] == 9
    assert rows[0]["outcome"] == "raised"
    assert rows[0]["new_connection"] is False
    assert "PRIVATE" not in json.dumps(rows)


def test_cancel_error_and_overflow_are_preserved() -> None:
    output: list[tuple[list[dict[str, object]], int]] = []
    failure = asyncio.CancelledError("PRIVATE-ERROR")

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        assert (await receive())["type"] == "http.disconnect"
        raise failure

    async def receive() -> Message:
        return {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        pytest.fail("Unexpected response.")

    async def run() -> None:
        with observe_admission(
            lambda rows, dropped: output.append((rows, dropped)), "/submit", limit=1
        ) as wrap:
            with pytest.raises(asyncio.CancelledError) as caught:
                await wrap(app)(
                    {"type": "http", "method": "POST", "path": "/submit"}, receive, send
                )
            assert caught.value is failure and request_sequence.get() is None

    asyncio.run(run())
    rows, dropped = output[0]
    assert len(rows) == 1 and dropped == 2
    assert "PRIVATE" not in json.dumps(rows)


@pytest.mark.parametrize("raises", [False, True])
def test_authentication_diagnostic_preserves_values_and_errors(raises: bool) -> None:
    output: list[tuple[list[dict[str, object]], int]] = []
    result, failure = object(), ValueError("PRIVATE-PROJECTION")
    clock: Any = "PRIVATE-CLOCK"
    original = current_session._validate_projection

    def validate(*args: object) -> object:
        assert args == ("PRIVATE-INPUT", "PRIVATE-CLOCK")
        if raises:
            raise failure
        return result

    token = request_sequence.set(17)
    try:
        with patch.object(current_session, "_validate_projection", validate):
            with observe_admission(
                lambda rows, dropped: output.append((rows, dropped)), "/submit"
            ):
                if raises:
                    with pytest.raises(ValueError) as caught:
                        current_session._validate_projection("PRIVATE-INPUT", clock)
                    assert caught.value is failure
                else:
                    assert (
                        current_session._validate_projection("PRIVATE-INPUT", clock)
                        is result
                    )
            assert current_session._validate_projection is validate
    finally:
        request_sequence.reset(token)
    assert current_session._validate_projection is original
    rows, dropped = output[0]
    assert dropped == 0 and len(rows) == 1
    assert rows[0]["kind"] == "authentication"
    assert rows[0]["operation"] == "validate_projection"
    assert rows[0]["request"] == 17
    assert rows[0]["outcome"] == ("raised" if raises else "returned")
    if raises:
        assert rows[0]["error_type"] == "ValueError"
        sites = rows[0]["sites"]
        assert isinstance(sites, list)
        assert any(str(site).startswith("validate:") for site in sites)
    assert "PRIVATE" not in json.dumps(rows)


@pytest.mark.parametrize("limit", [0, -1, 32769, True])
def test_invalid_bound_does_not_install_gateway_patch(limit: Any) -> None:
    original = PasswordRevalidationGateway._command
    with pytest.raises(ValueError, match="limit"):
        with observe_admission(lambda *_args: None, "/submit", limit=limit):
            pytest.fail("Invalid observer must not start.")
    assert PasswordRevalidationGateway._command is original
