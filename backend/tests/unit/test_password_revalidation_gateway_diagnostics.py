"""Synthetic first faults across the real password revalidation boundary."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, PropertyMock
from uuid import uuid4

import psycopg
import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation import (
    AbsentPasswordObservation,
    PasswordRevalidationUnavailable,
)
from game_market_intel.authentication.password_revalidation_scope import (
    execution_budget,
)
from game_market_intel.storage.postgresql import password_revalidation_diagnostics
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)

if TYPE_CHECKING:
    from test_password_revalidation_capacity import CONFIG, URL, claim
else:
    from tests.unit.test_password_revalidation_capacity import CONFIG, URL, claim

_PRIVATE = "never-expose-this-input"


def database(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    connection = MagicMock(spec=psycopg.AsyncConnection)
    connection.closed = True
    connection.close = AsyncMock()
    cursor = MagicMock()
    cursor.fetchone = AsyncMock(return_value=({"outcome": "fresh"},))
    connection.execute = AsyncMock(return_value=cursor)
    monkeypatch.setattr(
        psycopg.AsyncConnection, "connect", AsyncMock(return_value=connection)
    )
    return connection


def record(caplog: pytest.LogCaptureFixture) -> dict[str, str]:
    (item,) = caplog.records
    assert item.exc_info is None
    message = item.getMessage()
    assert message.startswith("password_revalidation_gateway_failed ")
    for forbidden in (_PRIVATE, "SELECT", "postgresql", "auth0|", "synthetic"):
        assert forbidden not in message
    fields = dict(pair.split("=") for pair in message.split()[1:])
    assert int(fields["elapsed_ms"]) >= int(fields["stage_ms"]) >= 0
    assert 0 <= int(fields["remaining_ms"]) <= 10000
    return fields


class _Conflict(psycopg.DatabaseError):
    sqlstate = "GM412"


@pytest.mark.parametrize(
    # A contradiction does not enter the refresh path.
    ("stage", "failure", "reason", "state"),
    [
        ("connect", psycopg.errors.ConnectionTimeout, "connection_timeout", "-"),
        ("connect", psycopg.OperationalError, "connection_failed", "-"),
        ("execute", psycopg.errors.LockNotAvailable, "lock_unavailable", "55P03"),
        ("execute", psycopg.errors.QueryCanceled, "query_cancelled", "57014"),
        ("execute", _Conflict, "observation_conflict", "GM412"),
        ("execute", psycopg.errors.InsufficientPrivilege, "permission_denied", "42501"),
        ("fetch", psycopg.errors.ConnectionFailure, "connection_failed", "08006"),
        ("fetch", psycopg.OperationalError, "unknown", "-"),
        ("cleanup", RuntimeError, "unknown", "-"),
    ],
)
def test_first_fault(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    stage: str,
    failure: type[Exception],
    reason: str,
    state: str,
) -> None:
    conn = database(monkeypatch)
    error = failure(_PRIVATE)
    if stage == "connect":
        monkeypatch.setattr(
            psycopg.AsyncConnection, "connect", AsyncMock(side_effect=error)
        )
    elif stage == "execute":
        conn.execute.side_effect = error
    elif stage == "fetch":
        conn.execute.return_value.fetchone.side_effect = error
    conn.close.side_effect = error if stage == "cleanup" else RuntimeError(_PRIVATE)
    gateway = PasswordRevalidationGateway(URL, CONFIG, MagicMock(), shared_probe=True)
    with pytest.raises(PasswordRevalidationUnavailable):
        asyncio.run(gateway.ensure_async(uuid4()))
    fields = record(caplog)
    assert fields["operation"] == "probe"
    assert fields["stage"] == stage
    assert fields["reason"] == reason
    assert fields["sqlstate"] == state
    assert conn.execute.await_count == int(stage != "connect")


@pytest.mark.parametrize(
    ("failure", "kind", "state"),
    [
        (psycopg.errors.LockNotAvailable, "lock", "55P03"),
        (psycopg.errors.QueryCanceled, "statement", "57014"),
    ],
)
def test_wrapped_timeout_has_positive_driver_evidence(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    failure: type[psycopg.Error],
    kind: str,
    state: str,
) -> None:
    conn = database(monkeypatch)
    inner = failure(_PRIVATE)
    diag = MagicMock(message_primary=f"canceling statement due to {kind} timeout")
    monkeypatch.setattr(type(inner), "diag", PropertyMock(return_value=diag))
    middle = RuntimeError(_PRIVATE)
    middle.__cause__ = inner
    wrapper = RuntimeError(_PRIVATE)
    monkeypatch.setattr(wrapper, "orig", middle, raising=False)
    conn.execute.side_effect = wrapper
    gateway = PasswordRevalidationGateway(URL, CONFIG, MagicMock())
    with pytest.raises(PasswordRevalidationUnavailable):
        asyncio.run(gateway.ensure_async(uuid4()))
    fields = record(caplog)
    assert fields["operation"] == "claim"
    assert fields["reason"] == f"{kind}_timeout"
    assert fields["sqlstate"] == state
    assert fields["driver"] == failure.__name__


def test_unknown_driver_subclass_is_never_exposed(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    conn = database(monkeypatch)
    custom = type(_PRIVATE, (psycopg.OperationalError,), {})
    conn.execute.side_effect = custom(_PRIVATE)
    gateway = PasswordRevalidationGateway(URL, CONFIG, MagicMock())
    with pytest.raises(PasswordRevalidationUnavailable):
        asyncio.run(gateway.ensure_async(uuid4()))
    fields = record(caplog)
    assert fields["driver"] == "other"
    assert fields["reason"] == "unknown"


def test_spent_budget_refuses_before_connect(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    connect = AsyncMock()
    monkeypatch.setattr(psycopg.AsyncConnection, "connect", connect)
    gateway = PasswordRevalidationGateway(URL, CONFIG, MagicMock())
    with execution_budget(0), pytest.raises(PasswordRevalidationUnavailable):
        asyncio.run(gateway.ensure_async(uuid4()))
    fields = record(caplog)
    assert fields["reason"] == "insufficient_budget"
    assert fields["remaining_ms"] == "0"
    connect.assert_not_awaited()


@pytest.mark.parametrize("broken_log", [None, RuntimeError, asyncio.CancelledError])
def test_account_rejection_survives_cleanup_and_diagnostic_faults(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    broken_log: type[BaseException] | None,
) -> None:
    conn = database(monkeypatch)
    error = psycopg.Error(_PRIVATE)
    monkeypatch.setattr(error, "sqlstate", "GM401")
    conn.execute.side_effect = error
    conn.close.side_effect = RuntimeError(_PRIVATE)
    if broken_log:
        monkeypatch.setattr(
            password_revalidation_diagnostics._LOG,
            "warning",
            MagicMock(side_effect=broken_log(_PRIVATE)),
        )
    gateway = PasswordRevalidationGateway(URL, CONFIG, MagicMock())
    with pytest.raises(SessionAuthorizationRequired):
        asyncio.run(gateway.ensure_async(uuid4()))
    conn.close.assert_awaited_once()
    if not broken_log:
        fields = record(caplog)
        assert fields["reason"] == "account_denied"
        assert fields["sqlstate"] == "GM401"
        assert fields["driver"] == "Error"


@pytest.mark.parametrize("failure", ["reader", "writer", "close"])
def test_session_refusal_precedes_selector_or_close_failure(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, failure: str
) -> None:
    conn = database(monkeypatch)
    conn.closed = False
    conn.pgconn = MagicMock(socket=12)
    conn.execute.return_value.fetchone.return_value = ({"outcome": "invalid_session"},)
    reader, writer = MagicMock(), MagicMock()
    fault = {"reader": reader, "writer": writer, "close": conn.close}[failure]
    fault.side_effect = RuntimeError(_PRIVATE)
    gateway = PasswordRevalidationGateway(URL, CONFIG, MagicMock(), shared_probe=True)

    async def run() -> None:
        loop = asyncio.get_running_loop()
        with monkeypatch.context() as local:
            local.setattr(loop, "remove_reader", reader)
            local.setattr(loop, "remove_writer", writer)
            with pytest.raises(SessionAuthorizationRequired):
                await gateway.ensure_async(uuid4())

    asyncio.run(run())
    reader.assert_called_once_with(12)
    writer.assert_called_once_with(12)
    conn.close.assert_awaited_once()
    fields = record(caplog)
    assert fields["reason"] == "invalid_session" and fields["stage"] == "result"


@pytest.mark.parametrize("during", ["cancel_safe", "wait"])
@pytest.mark.parametrize("outer_timeout", [False, True])
def test_repeated_cancellation_still_releases_socket_and_preserves_first_fault(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    during: str,
    outer_timeout: bool,
) -> None:
    conn = database(monkeypatch)
    conn.closed = False
    conn.pgconn = MagicMock(socket=12)
    reader, writer = MagicMock(), MagicMock()
    gateway = PasswordRevalidationGateway(URL, CONFIG, MagicMock())

    async def run() -> None:
        loop = asyncio.get_running_loop()
        entered = asyncio.Event()
        stopped = asyncio.Event()

        async def blocked(*args: object) -> None:
            entered.set()
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()

        async def cancel_again(timeout: float) -> None:
            assert timeout == 0.05
            loop.call_soon(task.cancel)
            if during == "cancel_safe":
                await asyncio.Event().wait()

        conn.execute.side_effect = blocked
        conn.cancel_safe = AsyncMock(side_effect=cancel_again)
        with monkeypatch.context() as local:
            local.setattr(loop, "remove_reader", reader)
            local.setattr(loop, "remove_writer", writer)
            async with asyncio.timeout(2):
                with execution_budget(0.3 if outer_timeout else 10):
                    task = asyncio.create_task(gateway.ensure_async(uuid4()))
                await entered.wait()
                if not outer_timeout:
                    task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
                assert stopped.is_set() and task.cancelled()

    asyncio.run(run())
    reader.assert_called_once_with(12)
    writer.assert_called_once_with(12)
    conn.cancel_safe.assert_awaited_once()
    conn.close.assert_awaited_once()
    fields = record(caplog)
    assert fields["reason"] == ("outer_timeout" if outer_timeout else "cancelled")
    assert fields["stage"] == "execute"


def test_session_rejection_and_next_success_are_isolated(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    conn = database(monkeypatch)
    conn.execute.return_value.fetchone.side_effect = [
        ({"outcome": "invalid_session"},),
        ({"outcome": "fresh"},),
    ]
    gateway = PasswordRevalidationGateway(URL, CONFIG, MagicMock())
    with pytest.raises(SessionAuthorizationRequired):
        asyncio.run(gateway.ensure_async(uuid4()))
    asyncio.run(gateway.ensure_async(uuid4()))
    assert record(caplog)["reason"] == "invalid_session"


@pytest.mark.parametrize("expired", [False, True])
def test_negative_confirmation_alone_does_not_prove_expiry(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, expired: bool
) -> None:
    now = datetime.now(UTC)
    identifying = claim() | {"absence_enabled": True}
    if expired:
        identifying["valid_until"] = (now - timedelta(seconds=1)).isoformat()
    conn = database(monkeypatch)
    conn.execute.return_value.fetchone.side_effect = [(identifying,), (True,), (False,)]
    client = MagicMock()
    client.observe = AsyncMock(return_value=AbsentPasswordObservation(now, b"x" * 32))
    gateway = PasswordRevalidationGateway(URL, CONFIG, client)
    with pytest.raises(PasswordRevalidationUnavailable):
        asyncio.run(gateway.ensure_async(uuid4()))
    fields = record(caplog)
    assert fields["operation"] == "confirm"
    assert fields["reason"] == "unknown"
    assert fields["evidence"] == ("expired" if expired else "unconfirmed")
    assert conn.execute.await_count == 3
    client.observe.assert_awaited_once()


def test_outer_budget_is_distinct_from_statement_timeout(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def slow(*args: object) -> None:
        await asyncio.sleep(1)

    conn = database(monkeypatch)
    conn.execute.side_effect = slow
    conn.cancel_safe = AsyncMock()
    gateway = PasswordRevalidationGateway(URL, CONFIG, MagicMock())

    async def run() -> None:
        with execution_budget(0.25):
            await gateway.ensure_async(uuid4())

    with pytest.raises(PasswordRevalidationUnavailable):
        asyncio.run(run())
    fields = record(caplog)
    assert fields["reason"] == "outer_timeout"
    assert fields["stage"] == "execute"
    assert int(fields["remaining_ms"]) < 150
    conn.execute.assert_awaited_once()
