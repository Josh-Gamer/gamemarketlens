"""Synthetic driver observations stay separate from retry and admission evidence."""

from __future__ import annotations

import errno
import socket
import ssl
from types import SimpleNamespace

import psycopg
import pytest
from sqlalchemy.exc import OperationalError

from tools import database_connection_evidence as evidence
from tools.database_connection_evidence import connection_evidence
from tools.database_diagnostics import Outcome
from tools.experiment_refresh import failure

_PRIVATE = "synthetic-private-value"


@pytest.mark.parametrize(
    ("detail", "tag"),
    [
        ("server closed the connection unexpectedly", "closed"),
        ("unexpected EOF", "eof"),
        ("connection refused", "refused"),
        ("connection reset by peer", "reset"),
        ("connection aborted", "interrupted"),
        ("network is unreachable", "network"),
        ("SSL error: certificate verification failed", "tls"),
        ("could not translate host name", "dns"),
        ('invalid integer value for connection option "port"', "port"),
        ("password authentication failed", "auth"),
        ("connection timed out", "timeout"),
        ("compute is starting up", "wake"),
        ("opaque", "unknown"),
    ],
)
def test_decorated_driver_detail(detail: str, tag: str) -> None:
    error = psycopg.OperationalError(
        f"{_PRIVATE} port 5432 failed: {detail}\n{_PRIVATE}"
    )
    assert connection_evidence(error) == (
        f"first=operational,conn=missing,sqlstate=missing,hints={tag}"
    )


def test_bad_before_sql_does_not_establish_a_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = psycopg.OperationalError(_PRIVATE)
    monkeypatch.setattr(
        psycopg.OperationalError,
        "pgconn",
        SimpleNamespace(status=psycopg.pq.ConnStatus.BAD),
    )
    assert connection_evidence(error) == (
        "first=operational,conn=BAD,sqlstate=missing,hints=unknown"
    )


@pytest.mark.parametrize(
    ("error", "tag"),
    [
        (socket.gaierror(-2, _PRIVATE), "dns"),
        (TimeoutError(_PRIVATE), "timeout"),
        (ssl.SSLError(_PRIVATE), "tls"),
        (ConnectionAbortedError(_PRIVATE), "interrupted"),
        (ConnectionRefusedError(_PRIVATE), "refused"),
        (EOFError(_PRIVATE), "eof"),
        (psycopg.errors.ConnectionTimeout(_PRIVATE), "driver_timeout"),
    ],
)
def test_typed_evidence(error: Exception, tag: str) -> None:
    result = connection_evidence(error)
    assert result.startswith("first=" + tag)
    assert _PRIVATE not in result


@pytest.mark.parametrize(
    ("message", "result", "eligible"),
    [
        ("connection timed out", Outcome.TIMEOUT, True),
        ("unexpected eof\nconnection reset", Outcome.UNKNOWN, False),
        ("connection timed out\npermission denied", Outcome.PERMISSION, False),
    ],
)
def test_wrapper_and_cleanup_never_grant_recovery(
    message: str, result: Outcome, eligible: bool
) -> None:
    driver = psycopg.OperationalError(message)
    system = ConnectionResetError(errno.ECONNRESET, _PRIVATE)
    setattr(system, "winerror", 10054)
    driver.__cause__ = system
    wrapped = OperationalError(_PRIVATE, {"bind": _PRIVATE}, driver)
    wrapped.__cause__ = driver
    wrapped.__context__ = psycopg.errors.InvalidPassword(_PRIVATE)
    before = failure(wrapped, "connect")
    line = connection_evidence(wrapped)
    assert line.startswith("first=sqlalchemy orig=operational,")
    primary, context = line.split(" context=")
    assert primary.count("operational") == 1
    assert primary.endswith(f"cause=reset,errno={errno.ECONNRESET},winerror=10054")
    assert "sqlstate=28P01" in context and "28P01" not in primary
    hints = {
        Outcome.UNKNOWN: "multiple:eof+reset",
        Outcome.TIMEOUT: "timeout",
        Outcome.PERMISSION: "multiple:permission+timeout",
    }
    assert f"hints={hints[result]} " in primary
    assert _PRIVATE not in line and "\n" not in line
    assert before == failure(wrapped, "connect") == (result, "-", eligible)


def test_bounded_cycles_unknown_numbers_and_hostile_values() -> None:
    class PrivateError(psycopg.OperationalError):
        sqlstate = "XXXXX"

        def __str__(self) -> str:
            raise AssertionError(_PRIVATE)

    driver = PrivateError(_PRIVATE * 500 + "timeout")
    cause = OSError(7777777, _PRIVATE)
    setattr(cause, "winerror", 8888888)
    driver.__cause__ = cause
    cause.__context__ = driver
    assert connection_evidence(driver) == (
        "first=operational,conn=missing,sqlstate=unrecognized,hints=unknown:truncated "
        "cause=os,errno=unrecognized,winerror=unrecognized"
    )
    end: BaseException = driver
    for _ in range(15):
        end.__cause__ = RuntimeError(_PRIVATE)
        end = end.__cause__
    assert connection_evidence(driver).endswith("chain=truncated")


def test_failed_diagnostics_do_not_replace_first_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Unavailable(OSError):
        def __getattribute__(self, name: str) -> object:
            if name == "winerror":
                raise ValueError(_PRIVATE)
            return super().__getattribute__(name)

    error = psycopg.OperationalError("timeout expired")
    error.__context__ = Unavailable()
    before = failure(error, "connect")

    def broken(_: psycopg.Error) -> str:
        raise RuntimeError(_PRIVATE)

    monkeypatch.setattr(evidence, "_driver_hints", broken)
    assert connection_evidence(error) == (
        "first=diagnostic_failed context=os,errno=missing,winerror=unavailable"
    )
    assert failure(error, "connect") == before
