"""SC154. Park a verified Operator wire without parking an open transaction."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, ExitStack, contextmanager
from math import isfinite
from threading import Lock
from time import monotonic

import psycopg
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection
from sqlalchemy.exc import DBAPIError

from tools.database_diagnostics import Outcome, Role, Stage, Trace, diagnose
from tools.experiment_claim_diagnostics import ClaimDiagnostics
from tools.experiment_observation import READER_START_LIMIT


class PreparedOperator:
    """One handoff. No automatic reopening of the original permit.

    The host checks the scoped grant and revocation on each remaining() call.
    Opening and resuming both authenticate the role. Only Claim may commit.
    """

    def __init__(
        self,
        session: Callable[[Trace], AbstractContextManager[Connection]],
        remaining: Callable[[], float],
        authenticate: Callable[[Connection], None],
        trace: Trace,
        diagnostics: ClaimDiagnostics,
    ) -> None:
        self._start = monotonic()
        self._remaining = remaining
        self._authenticate = authenticate
        self._trace = trace
        self._diag = diagnostics
        self._once = Lock()
        with diagnostics.step("operator_prewarm"), ExitStack() as opened:
            if trace.role is not Role.OPERATOR or trace.wait != 30:
                raise PermissionError("Expected the original Operator permit.")
            # The channel starts its own transaction clock for initial identity.
            warm = Trace(trace.role, trace.wait)
            try:
                c = opened.enter_context(session(warm))
            except Exception as error:
                # A local cutoff after dialing is not a connection timeout.
                if warm.stage in (Stage.DNS, Stage.CONNECT):
                    phase = f"operator_{warm.stage}"
                    diagnostics.record(phase, warm.stage_started, error=error)
                raise
            if c.closed or c.invalidated or not c.in_transaction():
                raise PermissionError("Unconfirmed prewarm transaction.")
            self._connection = c
            self._wire = c.connection.driver_connection
            self._check(active=True)
            c.rollback()
            self._check(active=False)
            self._parked_at = monotonic()
            self._until = min(self._deadline(), self._start + 100)
            self._opened = opened.pop_all()

    def _deadline(self) -> float:
        left = self._remaining()
        if type(left) not in (float, int) or not isfinite(left) or not 13 < left <= 100:
            raise TimeoutError("Insufficient original Operator time.")
        return monotonic() + left

    def _check(self, *, active: bool) -> None:
        c, wire = self._connection, self._wire
        if not isinstance(wire, psycopg.Connection):
            raise PermissionError("Expected the verified PostgreSQL connection.")
        status = TransactionStatus.INTRANS if active else TransactionStatus.IDLE
        if (
            c.closed
            or c.invalidated
            or c.in_nested_transaction()
            or c.in_transaction() is not active
            or wire.closed
            or wire.broken
            or wire.autocommit is not False
            or wire.info.transaction_status is not status
            or c.connection.driver_connection is not wire
        ):
            raise PermissionError("Operator connection or transaction changed.")

    def _budget(self) -> float:
        self._until = min(self._deadline(), self._until)
        left = self._until - monotonic()
        if left <= 13:
            raise TimeoutError("Insufficient handoff time.")
        return left

    def _probe(self) -> bool:
        """Only a broken transport on this fixed, transaction-local command."""
        try:
            with self._diag.step("operator_probe"):
                self._connection.exec_driver_sql("SET LOCAL row_security = on")
        except DBAPIError as error:
            if (
                error.connection_invalidated
                and isinstance(error.orig, psycopg.OperationalError)
                and isinstance(self._wire, psycopg.Connection)
                and self._wire.closed
                and self._wire.broken
            ):
                outcome, code = diagnose(error, Stage.IDENTITY)
                if isinstance(error.orig, psycopg.errors.IdleSessionTimeout):
                    if code == "57P05":
                        return False
                elif outcome is Outcome.DISCONNECT and (
                    code in ("08003", "08006")
                    or (
                        error.orig.sqlstate is None
                        and str(error.orig).strip().casefold()
                        in {
                            "connection reset by peer",
                            "server closed the connection unexpectedly",
                            "ssl connection has been closed unexpectedly",
                            "unexpected eof",
                        }
                    )
                ):
                    return False
            raise
        return True

    def _startable(self) -> None:
        if monotonic() - self._start >= READER_START_LIMIT:
            raise TimeoutError("Late Operator transaction start.")

    @contextmanager
    def transaction(
        self,
        *,
        reconcile: Callable[[], bool] | None = None,
        replace: Callable[[float], PreparedOperator] | None = None,
    ) -> Iterator[Connection]:
        """Opt in only with a bound Owner check and a separate transport grant.

        The host proves the original proposal, rights, lease, fees, absence of
        any attempt or in-flight write and remaining time. Neither the review
        nor any caller code after yield runs again. The factory must check the
        supplied monotonic cutoff before each connection step and cap its wait.
        """
        if not self._once.acquire(blocking=False):
            raise PermissionError("Already consumed Operator handoff.")
        with ExitStack() as stack:
            stack.enter_context(self._opened)
            c = self._connection
            self._diag.record("operator_idle", self._parked_at)
            with self._diag.step("operator_reuse"):
                if (reconcile is None) != (replace is None):
                    raise PermissionError("Incomplete replacement policy.")
                self._check(active=False)
                left = self._budget()
                self._check(active=False)
            with self._diag.step("operator_handoff", remaining=left):
                self._startable()
                self._trace.enter(Stage.IDENTITY)
                started = monotonic()
                self._trace.begin_transaction(70)
                if reconcile is not None and replace is not None and not self._probe():
                    self._opened.close()
                    with self._diag.step("operator_reconcile"):
                        if not c.closed or c.in_transaction():
                            raise PermissionError("Old Operator not released.")
                        self._startable()
                        self._trace.require(self._until - monotonic(), 13)
                        if reconcile() is not True:
                            raise PermissionError("Unverified replacement.")
                    with self._diag.step("operator_reconnect"):
                        self._startable()
                        now = monotonic()
                        limit = min(
                            now + self._trace.wait,
                            self._start + READER_START_LIMIT,
                            self._until - 13,
                            started + 70 - 13,
                        )
                        # libpq rounds a one-second connect_timeout up to two.
                        if limit - now <= 2:
                            raise TimeoutError("Insufficient time to connect.")
                        self._trace.require(self._until - now, 13)
                        fresh = replace(limit)
                        stack.callback(fresh.close)
                        if monotonic() >= limit:
                            raise TimeoutError("Late replacement.")
                        if (
                            fresh._wire is self._wire
                            or fresh._connection is c
                            or fresh._diag is not self._diag
                            or fresh._trace is self._trace
                        ):
                            raise PermissionError("Invalid replacement channel.")
                        # Keep the first transaction clock for the claim itself.
                        fresh._start = min(fresh._start, self._start)
                        fresh._until = min(fresh._until, self._until, started + 70)
                        self._startable()
                        c = stack.enter_context(fresh.transaction())
                        self._trace.require(fresh._budget(), 13)
                else:
                    if reconcile is not None:
                        # The probe began this transaction. Permissions and
                        # remaining time may have changed during its round trip.
                        self._trace.require(self._budget(), 13)
                        self._check(active=True)
                    self._authenticate(c)
                    self._check(active=True)
                    self._trace.require(self._budget(), 13)
            yield c

    def close(self) -> None:
        """Release an unused prewarm, never close a concurrent signing transaction."""
        if self._once.acquire(blocking=False):
            self._opened.close()
