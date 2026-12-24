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

from tools.database_diagnostics import Role, Stage, Trace
from tools.experiment_claim_diagnostics import ClaimDiagnostics
from tools.experiment_observation import READER_START_LIMIT


class PreparedOperator:
    """One original permit, two transactions on the same physical connection.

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
            c = opened.enter_context(session(Trace(trace.role, trace.wait)))
            if c.closed or c.invalidated or not c.in_transaction():
                raise PermissionError("Unconfirmed prewarm transaction.")
            self._connection = c
            self._wire = c.connection.driver_connection
            self._check(active=True)
            c.rollback()
            self._check(active=False)
            self._until = self._deadline()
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
        deadline = min(self._deadline(), self._until, self._start + 100)
        left = deadline - monotonic()
        if left <= 13:
            raise TimeoutError("Insufficient handoff time.")
        return left

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        if not self._once.acquire(blocking=False):
            raise PermissionError("Already consumed Operator handoff.")
        with self._opened:
            c = self._connection
            with self._diag.step("operator_reuse"):
                self._check(active=False)
                left = self._budget()
                self._check(active=False)
            with self._diag.step("operator_handoff", remaining=left):
                if monotonic() - self._start >= READER_START_LIMIT:
                    raise TimeoutError("Late Operator transaction start.")
                self._trace.enter(Stage.IDENTITY)
                self._trace.begin_transaction(70)
                self._authenticate(c)
                self._check(active=True)
                self._trace.require(self._budget(), 13)
            yield c

    def close(self) -> None:
        """Release an unused prewarm, never close a concurrent signing transaction."""
        if self._once.acquire(blocking=False):
            self._opened.close()
