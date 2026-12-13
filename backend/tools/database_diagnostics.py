"""Local migration diagnostics. Only finite labels cross the reporting boundary."""

from __future__ import annotations

import asyncio
import re
import socket
import ssl
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import StrEnum
from time import monotonic

import psycopg


class Role(StrEnum):
    MIGRATION = "Migration"
    OPERATOR = "Operator"
    OWNER = "Owner"


class Stage(StrEnum):
    PREFLIGHT = "preflight"
    DNS = "dns"
    CONNECT = "connect"
    IDENTITY = "identity"
    READ = "read"
    ROLLBACK = "rollback"
    WRITE = "write"
    COMMIT = "commit"


class Outcome(StrEnum):
    OK = "verified"
    INCOMPLETE = "metadata_incomplete"
    ACK = "driver_ack"
    DENIED = "denied"
    TIMEOUT = "connection_timeout"
    WINDOW = "operation_window"
    CANCELLED = "cancelled"
    NETWORK = "network"
    DISCONNECT = "connection_lost"
    TLS = "tls"
    WAKE = "compute_wake"
    AUTH = "authentication"
    PERMISSION = "permission"
    SQL = "sql"
    UNKNOWN = "unknown"


class Denied(Exception):
    """A local or server postcondition failed. No untrusted detail."""


def diagnose(error: BaseException, stage: Stage) -> tuple[Outcome, str]:
    state = getattr(error, "sqlstate", None)
    code = (
        state if isinstance(state, str) and re.fullmatch("[A-Z0-9]{5}", state) else "-"
    )
    opening = stage in (Stage.CONNECT, Stage.DNS)
    # Some libpq setup failures have no SQLSTATE. Inspect in memory only.
    detail = str(error).casefold() if isinstance(error, psycopg.Error) else ""
    if isinstance(error, asyncio.CancelledError):
        result = Outcome.CANCELLED
    elif isinstance(error, Denied):
        result = Outcome.DENIED
    elif code.startswith("28") or (
        opening and "password authentication failed" in detail
    ):
        result = Outcome.AUTH
    elif code == "42501":
        result = Outcome.PERMISSION
    elif isinstance(error, ssl.SSLError) or (
        opening
        and any(
            s in detail
            for s in (
                "certificate verify failed",
                "certificate does not match",
                "tls handshake",
                "ssl handshake",
                "channel binding required",
                "does not support ssl",
            )
        )
    ):
        result = Outcome.TLS
    elif opening and any(
        s in detail
        for s in ("compute is starting up", "timeout waiting for compute to start")
    ):
        result = Outcome.WAKE
    elif isinstance(error, TimeoutError):
        result = Outcome.TIMEOUT if opening else Outcome.WINDOW
    elif opening and (
        isinstance(error, psycopg.errors.ConnectionTimeout)
        or "timeout expired" in detail
        or "connection timed out" in detail
    ):
        result = Outcome.TIMEOUT
    elif (
        isinstance(
            error, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)
        )
        or code.startswith("08")
        or any(
            s in detail
            for s in (
                "server closed the connection",
                "connection reset",
                "connection is closed",
                "ssl connection has been closed",
                "unexpected eof",
            )
        )
    ):
        result = Outcome.DISCONNECT
    elif isinstance(error, (socket.gaierror, ConnectionRefusedError)) or (
        opening
        and any(
            s in detail
            for s in (
                "network is unreachable",
                "connection refused",
                "no route to host",
                "could not translate host name",
            )
        )
    ):
        result = Outcome.NETWORK
    elif not opening and code != "-":
        result = Outcome.SQL
    else:
        result = Outcome.UNKNOWN
    return result, code


@dataclass
class Trace:
    role: Role
    wait: int
    stage: Stage = Stage.PREFLIGHT
    _began: float = field(default_factory=monotonic)
    _times: list[str] = field(default_factory=list)

    def enter(self, stage: Stage) -> None:
        now = monotonic()
        self._times.append(f"{self.stage}={int((now - self._began) * 1000)}ms")
        self.stage, self._began = stage, now

    def finish(self, result: Outcome, code: str) -> str:
        self.enter(self.stage)
        sql = self.stage not in (Stage.PREFLIGHT, Stage.DNS, Stage.CONNECT)
        return (
            f"{self.role} wait={self.wait}s {result} SQLSTATE={code} "
            f"sql_started={sql} " + " ".join(self._times)
        )


class WriteState(StrEnum):
    UNUSED = "unused"
    IN_DOUBT = "independent_read_required"
    ACKNOWLEDGED = "commit_acknowledged_readback_required"


class WriteFence:
    """Single-use boundary for a reviewed writer. Never reset it after a read.

    Mark uncertainty *before* handing control to a driver. Even cancellation,
    a broken socket or an exception while committing cannot reopen this fence.
    A fresh process requires external reconciliation with the durable ledger.
    """

    def __init__(self, role: Role) -> None:
        if role is not Role.MIGRATION and role is not Role.OPERATOR:
            raise Denied
        self._state = WriteState.UNUSED
        self._role = role

    @property
    def state(self) -> WriteState:
        return self._state

    async def once(
        self,
        role: Role,
        trace: Trace,
        send: Callable[[], Awaitable[None]],
        commit: Callable[[], Awaitable[None]],
    ) -> str:
        """Only for trusted runbooks after durable admission, never GUI input."""
        if (
            role is not self._role
            or trace.role is not role
            or self._state is not WriteState.UNUSED
        ):
            raise Denied
        self._state = WriteState.IN_DOUBT
        trace.enter(Stage.WRITE)
        try:
            await send()
            trace.enter(Stage.COMMIT)
            await commit()
        except (Exception, asyncio.CancelledError) as exc:
            return f"{self._state} " + trace.finish(*diagnose(exc, trace.stage))
        self._state = WriteState.ACKNOWLEDGED
        return f"{self._state} " + trace.finish(Outcome.ACK, "-")
