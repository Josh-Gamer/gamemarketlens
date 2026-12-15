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
from sqlalchemy import event
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError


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
    BEFORE = "before_catalog"
    UPGRADE = "upgrade"
    AFTER = "after_catalog"
    COMMIT = "commit"
    RECONCILE = "reconcile"
    RESTORE = "restore"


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
    STATEMENT = "statement_timeout"
    LOCK = "lock_timeout"
    UNKNOWN = "unknown"


class Denied(Exception):
    """A local or server postcondition failed. No untrusted detail."""


def diagnose(error: BaseException, stage: Stage) -> tuple[Outcome, str]:
    # Never format the SQLAlchemy wrapper. It can contain SQL and parameters.
    if isinstance(error, DBAPIError) and isinstance(error.orig, psycopg.Error):
        error = error.orig
    state = getattr(error, "sqlstate", None)
    code = (
        state if isinstance(state, str) and re.fullmatch("[A-Z0-9]{5}", state) else "-"
    )
    opening = stage in (Stage.CONNECT, Stage.DNS)
    # Some libpq setup failures have no SQLSTATE. Inspect in memory only.
    detail = (
        str(error).casefold()
        if isinstance(error, psycopg.Error) and (opening or code == "-")
        else ""
    )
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
    elif isinstance(error, psycopg.Error) and (
        (
            code == "57014"
            and error.diag.message_primary
            == "canceling statement due to statement timeout"
        )
        or (
            code == "55P03"
            and error.diag.message_primary == "canceling statement due to lock timeout"
        )
    ):
        result = Outcome.STATEMENT if code == "57014" else Outcome.LOCK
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
    _transaction: tuple[float, float] | None = None
    _sql_start: float | None = None
    _samples: dict[Stage, list[int]] = field(default_factory=dict)
    _probes: int = 0
    _attached: bool = False

    def watch(self, connection: Connection) -> None:
        """Count DBAPI cursor calls on this fresh connection, not TCP packets."""
        if self._attached or connection.in_transaction():
            raise Denied
        self._attached = True
        event.listen(connection, "before_cursor_execute", self._start_call)
        event.listen(connection, "after_cursor_execute", self._end_call)

    def _start_call(self, *_: object) -> None:
        self._probes += 1
        self._sql_start = monotonic()

    def _end_call(self, *_: object) -> None:
        if self._sql_start is not None:
            ms = int((monotonic() - self._sql_start) * 1000)
            self._samples.setdefault(self.stage, []).append(ms)
            self._sql_start = None

    def _statistics(self) -> list[str]:
        if not self._attached:
            return []
        completed = sum(map(len, self._samples.values()))
        stats = [f"cursor_calls={self._probes} completed={completed}"]
        for stage, samples in self._samples.items():
            values = sorted(samples)
            count = len(values)
            p50 = values[(count - 1) // 2]
            p95 = values[(95 * count - 1) // 100]
            stats.append(f"{stage}_n_p50_p95_max_ms={count}/{p50}/{p95}/{values[-1]}")
        return stats

    def begin_transaction(self, seconds: float) -> None:
        """Call immediately before the driver starts the transaction."""
        if self._transaction is not None or not 0 < seconds < float("inf"):
            raise Denied
        self._transaction = (monotonic(), seconds)

    def require(self, outer: float, reserve: float) -> None:
        """Use the tighter deadline, without resetting either clock."""
        if self._transaction is None or not 0 < reserve < outer < float("inf"):
            raise Denied
        start, limit = self._transaction
        elapsed = monotonic() - start
        left = limit - elapsed
        self._times.append(
            f"{self.stage}_tx={int(elapsed * 1000)}ms "
            f"tx_left={int(left * 1000)}ms outer_left={int(outer * 1000)}ms"
        )
        if left <= reserve:
            raise TimeoutError

    def enter(self, stage: Stage) -> None:
        now = monotonic()
        self._times.append(f"{self.stage}={int((now - self._began) * 1000)}ms")
        self.stage, self._began = stage, now

    def finish(self, result: Outcome, code: str) -> str:
        if not re.fullmatch("[A-Z0-9]{5}", code):
            code = "-"
        cause = {
            "25P04": "transaction_timeout",
            "25P03": "idle_transaction_timeout",
            "55P03": "lock_timeout" if result is Outcome.LOCK else "lock_not_available",
            "57014": "statement_timeout"
            if result is Outcome.STATEMENT
            else "query_cancelled",
        }.get(code, result.value)
        self.enter(self.stage)
        sql = self.stage not in (Stage.PREFLIGHT, Stage.DNS, Stage.CONNECT)
        return (
            f"{self.role} wait={self.wait}s {result} SQLSTATE={code} "
            f"sql_started={sql} stage={self.stage} cause={cause} "
            + " ".join([*self._times, *self._statistics()])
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
