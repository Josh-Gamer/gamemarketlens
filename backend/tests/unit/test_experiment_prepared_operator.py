"""Reproduce the old prewarm clock and guard the actual signing handoff."""

from collections.abc import Iterator
from contextlib import contextmanager
from unittest.mock import Mock

import psycopg
import pytest
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection

from tools import database_diagnostics as database
from tools import experiment_prepared_operator as handoff
from tools.experiment_claim_diagnostics import ClaimDiagnostics


class Wire:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.now = 0.0
        monkeypatch.setattr(database, "monotonic", lambda: self.now)
        monkeypatch.setattr(handoff, "monotonic", lambda: self.now)
        self.c = Mock(spec=Connection, closed=False, invalidated=False)
        self.raw = Mock(spec=psycopg.Connection)
        self.c.connection.driver_connection = self.raw
        self.raw.closed = self.raw.broken = self.raw.autocommit = False
        self.c.in_nested_transaction.return_value = False
        self.c.rollback.side_effect = self.idle
        self.issued = self.closed = self.resumed = 0
        self.cutoff = 100.0
        self.allowed = True
        self.diag = ClaimDiagnostics()
        self.trace = database.Trace(database.Role.OPERATOR, 30)

    def idle(self) -> None:
        self.raw.info.transaction_status = TransactionStatus.IDLE
        self.c.in_transaction.return_value = False

    def active(self) -> None:
        self.raw.info.transaction_status = TransactionStatus.INTRANS
        self.c.in_transaction.return_value = True

    @contextmanager
    def session(self, warm: database.Trace) -> Iterator[Connection]:
        self.issued += 1
        self.now = 6.0
        warm.begin_transaction(70)
        self.warm = warm
        self.active()
        try:
            yield self.c
        finally:
            self.closed += 1

    def remaining(self) -> float:
        if not self.allowed:
            raise PermissionError("Revoked.")
        return self.cutoff - self.now

    def authenticate(self, c: Connection) -> None:
        assert c is self.c and not self.c.in_transaction()
        self.resumed += 1
        self.now += 2
        self.active()

    def prepare(self) -> handoff.PreparedOperator:
        return handoff.PreparedOperator(
            self.session, self.remaining, self.authenticate, self.trace, self.diag
        )


@pytest.mark.parametrize("at", [10.0, 63.826, 81.999])
def test_wait_is_not_an_open_transaction(
    monkeypatch: pytest.MonkeyPatch, at: float
) -> None:
    case = Wire(monkeypatch)
    writer = case.prepare()
    case.c.rollback.assert_called_once()
    assert not case.c.in_transaction()
    case.now = at
    if at == 63.826:
        # A possible trigger given the timings. The original exception is unknown.
        with pytest.raises(TimeoutError):
            case.warm.require(case.remaining(), 13)
    with writer.transaction() as c:
        case.trace.require(case.remaining(), 13)
        assert c is case.c
        writer.close()
        assert (case.issued, case.closed) == (1, 0)
        with pytest.raises(PermissionError), writer.transaction():
            pytest.fail("Double admission.")
    writer.close()
    assert case.issued == case.resumed == case.closed == 1
    assert "first_error=-" in case.diag.safe()


@pytest.mark.parametrize(
    "fault", ["boundary", "cutoff", "revoked", "new_wire", "transaction", "closed"]
)
def test_fault_never_reopens_a_parked_channel(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    case = Wire(monkeypatch)
    writer = case.prepare()
    case.now = 42.0
    match fault:
        case "boundary":
            case.now = 82.0
        case "cutoff":
            case.cutoff = 55.0
        case "revoked":
            case.allowed = False
        case "new_wire":
            case.c.connection.driver_connection = Mock()
        case "transaction":
            case.active()
        case "closed":
            writer.close()
    with pytest.raises((TimeoutError, PermissionError)), writer.transaction():
        pytest.fail("Unexpected handoff.")
    with pytest.raises(PermissionError), writer.transaction():
        pytest.fail("Replayed handoff.")
    assert case.closed == case.issued == 1 and not case.resumed
    case.c.commit.assert_not_called()
    if fault != "closed":
        assert "first_error=operator_" in case.diag.safe()
