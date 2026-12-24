"""Reproduce the old prewarm clock and guard the actual signing handoff."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from unittest.mock import Mock

import psycopg
import pytest
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection
from sqlalchemy.exc import DBAPIError

from tools import database_diagnostics as database
from tools import experiment_claim_diagnostics as diagnostics
from tools import experiment_prepared_operator as handoff
from tools.experiment_claim_diagnostics import ClaimDiagnostics


class Clock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    shared = Clock()
    for module in (database, diagnostics, handoff):
        monkeypatch.setattr(module, "monotonic", shared)
    return shared


class Wire:
    def __init__(self, clock: Clock) -> None:
        self.clock = clock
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
        self.clock.now += 6.0
        warm.begin_transaction(70)
        self.warm = warm
        self.active()
        try:
            yield self.c
        finally:
            self.closed += 1
            self.c.closed = True
            self.c.in_transaction.return_value = False

    def remaining(self) -> float:
        assert not self.closed
        if not self.allowed:
            raise PermissionError("Revoked.")
        return self.cutoff - self.clock.now

    def authenticate(self, c: Connection) -> None:
        assert c is self.c
        # A successful SET LOCAL probe has already started this transaction.
        assert self.c.in_transaction() is self.c.exec_driver_sql.called
        self.resumed += 1
        self.clock.now += 2
        self.active()

    def prepare(self) -> handoff.PreparedOperator:
        return handoff.PreparedOperator(
            self.session, self.remaining, self.authenticate, self.trace, self.diag
        )


@pytest.mark.parametrize("at", [10.0, 63.826, 81.999])
def test_wait_is_not_an_open_transaction(clock: Clock, at: float) -> None:
    case = Wire(clock)
    writer = case.prepare()
    case.c.rollback.assert_called_once()
    assert not case.c.in_transaction()
    clock.now = at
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
def test_fault_never_reopens_a_parked_channel(clock: Clock, fault: str) -> None:
    case = Wire(clock)
    writer = case.prepare()
    clock.now = 42.0
    match fault:
        case "boundary":
            clock.now = 82.0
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
        assert "first_error=operator_" in case.diag.safe().split()[0]


PRIVATE = "synthetic_private_detail"


@pytest.mark.parametrize("phase", [database.Stage.DNS, database.Stage.CONNECT])
def test_dial_deadline_uses_current_phase(clock: Clock, phase: database.Stage) -> None:
    case = Wire(clock)

    def fail(warm: database.Trace) -> None:
        clock.now += 4
        warm.enter(phase)
        clock.now += 3
        raise TimeoutError(PRIVATE)

    with pytest.raises(TimeoutError):
        handoff.PreparedOperator(
            Mock(side_effect=fail),
            case.remaining,
            case.authenticate,
            case.trace,
            case.diag,
        )
    safe = case.diag.safe()
    assert safe.startswith(f"first_error=operator_{phase} ")
    assert "cause=connection_timeout" in safe and "elapsed_ms=3000" in safe
    assert PRIVATE not in safe


def test_local_margin_after_successful_dial_is_not_network_loss(clock: Clock) -> None:
    case = Wire(clock)
    case.cutoff = 19.0
    with pytest.raises(TimeoutError):
        case.prepare()
    assert case.issued == case.closed == 1
    safe = case.diag.safe()
    assert safe.startswith("first_error=operator_prewarm ")
    assert "cause=operation_window" in safe and "connection_timeout" not in safe


def disconnect(driver: Exception, *, invalidated: bool = True) -> DBAPIError:
    return DBAPIError(PRIVATE, (PRIVATE,), driver, connection_invalidated=invalidated)


class Recovery:
    """Both channels and the independent check consume the same elapsed time."""

    def __init__(self, clock: Clock, cutoff: float = 100.0) -> None:
        self.old, self.fresh = Wire(clock), Wire(clock)
        self.old.cutoff = cutoff
        self.fresh.diag = self.old.diag
        self.writer = self.old.prepare()
        clock.now = 10.0
        self.failure = disconnect(psycopg.errors.ConnectionFailure(PRIVATE))
        self.closed = self.broken = True
        self.old.c.exec_driver_sql.side_effect = self.probe
        self.reconcile = Mock(side_effect=self.check)
        self.replace = Mock(side_effect=self.open_fresh)
        self.dial_delay = 0.0

    def open_fresh(self, until: float) -> handoff.PreparedOperator:
        assert self.old.clock.now + 2 < until
        self.old.clock.now += self.dial_delay
        return self.fresh.prepare()

    def probe(self, sql: str) -> None:
        assert sql == "SET LOCAL row_security = on"
        assert not self.old.raw.closed and not self.old.raw.broken
        assert not self.old.c.invalidated and not self.old.c.in_transaction()
        self.old.clock.now += 1
        self.old.c.invalidated = self.failure.connection_invalidated
        self.old.raw.closed = self.closed
        self.old.raw.broken = self.broken
        raise self.failure

    def check(self) -> bool:
        assert self.old.closed == 1 and self.old.c.closed
        assert not self.old.c.in_transaction() and not self.fresh.issued
        self.old.clock.now += 2
        return True

    def reject_replay(self) -> None:
        with (
            pytest.raises(PermissionError),
            self.writer.transaction(reconcile=self.reconcile, replace=self.replace),
        ):
            pytest.fail("Replayed signing handoff.")


@pytest.mark.parametrize(
    ("driver", "code"),
    [
        (psycopg.errors.ConnectionFailure(PRIVATE), "08006"),
        (psycopg.errors.ConnectionDoesNotExist(PRIVATE), "08003"),
        (psycopg.errors.IdleSessionTimeout(PRIVATE), "57P05"),
        (psycopg.OperationalError("server closed the connection unexpectedly"), "-"),
    ],
)
def test_only_the_probe_can_replace_a_lost_wire_once(
    clock: Clock, driver: psycopg.OperationalError, code: str
) -> None:
    case = Recovery(clock)
    case.failure = disconnect(driver)
    old, fresh = case.old, case.fresh
    with (
        ThreadPoolExecutor(max_workers=1) as pool,
        case.writer.transaction(reconcile=case.reconcile, replace=case.replace) as c,
    ):
        assert c is fresh.c and c.in_transaction() and clock.now == 21.0
        pool.submit(case.reject_replay).result(timeout=2)
        case.writer.close()
        assert not fresh.closed
        old.trace.require(fresh.remaining(), 13)
    case.reject_replay()
    case.reconcile.assert_called_once_with()
    # Reconciliation ends at 13. The 30-second dial limit expires at 43.
    case.replace.assert_called_once_with(43.0)
    old.c.exec_driver_sql.assert_called_once()
    assert old.issued == old.closed == 1 and not old.resumed
    assert fresh.issued == fresh.closed == fresh.resumed == 1
    old.c.commit.assert_not_called()
    fresh.c.commit.assert_not_called()
    safe = old.diag.safe()
    assert "first_error=operator_probe write_attempted=no commit=no" in safe
    cause = "idle_session_timeout" if code == "57P05" else "connection_lost"
    assert f"type=driver SQLSTATE={code} cause={cause} " in safe
    assert "stage=operator_reconcile ok elapsed_ms=2000" in safe
    assert "stage=operator_reconnect ok elapsed_ms=8000" in safe
    assert PRIVATE not in safe and "SET LOCAL" not in safe


@pytest.mark.parametrize("fault", ["revoked", "margin", "transaction", "lost_wire"])
def test_successful_probe_still_checks_time_and_permissions(
    clock: Clock, fault: str
) -> None:
    wire = Wire(clock)
    writer = wire.prepare()
    reconcile, replace = Mock(), Mock()

    def delay(_: str) -> None:
        wire.active()
        if fault == "revoked":
            wire.allowed = False
        elif fault == "margin":
            wire.cutoff = clock.now + 13
        elif fault == "transaction":
            clock.now += 57
        else:
            wire.raw.broken = True

    wire.c.exec_driver_sql.side_effect = delay
    with (
        pytest.raises(
            TimeoutError if fault in ("margin", "transaction") else PermissionError
        ),
        writer.transaction(reconcile=reconcile, replace=replace),
    ):
        pytest.fail("Invalid session after probe.")
    assert "stage=operator_probe ok" in wire.diag.safe()
    assert wire.closed == 1 and wire.resumed == 0
    reconcile.assert_not_called()
    replace.assert_not_called()


@pytest.mark.parametrize("stage", ["authenticate", "after_yield"])
def test_live_probe_never_retries_authentication_or_submission(
    clock: Clock, monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    wire = Wire(clock)
    failure = disconnect(psycopg.errors.ConnectionFailure(PRIVATE))
    if stage == "authenticate":
        monkeypatch.setattr(wire, "authenticate", Mock(side_effect=failure))
    writer = wire.prepare()
    wire.c.exec_driver_sql.side_effect = lambda _: wire.active()
    reconcile, replace = Mock(), Mock()
    calls = Mock(side_effect=failure)
    with (
        pytest.raises(DBAPIError) as captured,
        writer.transaction(reconcile=reconcile, replace=replace) as c,
    ):
        assert c is wire.c and c.in_transaction()
        calls()
    assert captured.value is failure
    assert calls.call_count == int(stage == "after_yield")
    assert wire.closed == wire.issued == 1
    assert "stage=operator_probe ok" in wire.diag.safe()
    assert PRIVATE not in wire.diag.safe()
    reconcile.assert_not_called()
    replace.assert_not_called()


@pytest.mark.parametrize(
    "fault",
    [
        "unknown",
        "mixed",
        "uncertain",
        "permission",
        "not_invalidated",
        "not_closed",
        "intact",
    ],
)
def test_ambiguous_probe_is_never_a_replacement_grant(clock: Clock, fault: str) -> None:
    case = Recovery(clock)
    match fault:
        case "unknown":
            case.failure = disconnect(psycopg.OperationalError(PRIVATE))
        case "mixed":
            detail = f"connection reset by peer\npermission denied {PRIVATE}"
            case.failure = disconnect(psycopg.OperationalError(detail))
        case "uncertain":
            case.failure = disconnect(
                psycopg.errors.TransactionResolutionUnknown(PRIVATE)
            )
        case "permission":
            case.failure = disconnect(psycopg.errors.InsufficientPrivilege(PRIVATE))
        case "not_invalidated":
            case.failure = disconnect(
                psycopg.errors.ConnectionFailure(PRIVATE), invalidated=False
            )
        case "not_closed":
            case.closed = False
        case "intact":
            case.broken = False
    with (
        pytest.raises(DBAPIError) as captured,
        case.writer.transaction(reconcile=case.reconcile, replace=case.replace),
    ):
        pytest.fail("Unconfirmed transport failure.")
    assert captured.value is case.failure
    case.reject_replay()
    case.reconcile.assert_not_called()
    case.replace.assert_not_called()
    assert case.old.closed == 1 and not case.old.resumed
    assert PRIVATE not in case.old.diag.safe()


@pytest.mark.parametrize(
    ("fault", "error", "checks", "opens"),
    [
        ("revoked", PermissionError, 0, 0),
        ("missing_check", PermissionError, 0, 0),
        ("missing_replacement", PermissionError, 0, 0),
        ("late_probe", TimeoutError, 0, 0),
        ("denied", PermissionError, 1, 0),
        ("unknown", PermissionError, 1, 0),
        ("truthy", PermissionError, 1, 0),
        ("late_check", TimeoutError, 1, 0),
        ("late_dial", TimeoutError, 1, 1),
        ("old_cutoff", TimeoutError, 1, 1),
        ("transaction_cutoff", TimeoutError, 1, 1),
        ("new_revoked", PermissionError, 1, 1),
        ("reused_trace", PermissionError, 1, 1),
        ("foreign_diagnostics", PermissionError, 1, 1),
        ("second_loss", DBAPIError, 1, 1),
    ],
)
def test_replacement_cannot_reset_time_or_bypass_authority(
    clock: Clock,
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
    error: type[Exception],
    checks: int,
    opens: int,
) -> None:
    # Handoff starts at 10. Probe, reconciliation, dial and identity take 11s.
    case = Recovery(clock, cutoff=34 if fault == "old_cutoff" else 100)
    old, fresh = case.old, case.fresh
    match fault:
        case "revoked":
            old.allowed = False
        case "late_probe" | "late_check" | "late_dial":
            clock.now = {"late_probe": 81, "late_check": 79, "late_dial": 73}[fault]
        case "denied" | "unknown" | "truthy":
            answer = {"denied": False, "unknown": None, "truthy": 1}[fault]
            case.reconcile.side_effect = [answer]
        case "transaction_cutoff":
            # 1 + 48 + 6 + 2 leaves exactly 13s on the original 70s clock.
            def slow_check() -> bool:
                clock.now += 48
                return True

            case.reconcile.side_effect = slow_check
        case "new_revoked":
            fresh.allowed = False
        case "reused_trace":
            fresh.trace = old.trace
        case "foreign_diagnostics":
            fresh.diag = ClaimDiagnostics()
        case "second_loss":
            lost = disconnect(psycopg.errors.ConnectionDoesNotExist(PRIVATE))
            monkeypatch.setattr(fresh, "authenticate", Mock(side_effect=lost))
    with (
        pytest.raises(error),
        case.writer.transaction(
            reconcile=None if fault == "missing_check" else case.reconcile,
            replace=None if fault == "missing_replacement" else case.replace,
        ),
    ):
        pytest.fail("Unexpected admission.")
    case.reject_replay()
    assert case.reconcile.call_count == checks
    assert case.replace.call_count == fresh.issued == fresh.closed == opens
    assert old.closed == 1 and not old.resumed
    old.c.commit.assert_not_called()
    fresh.c.commit.assert_not_called()
    safe = old.diag.safe()
    assert PRIVATE not in safe and "write_attempted=no commit=no" in safe
    if old.c.exec_driver_sql.called:
        assert "first_error=operator_probe" in safe
    if fault == "second_loss":
        assert "stage=operator_probe type=driver SQLSTATE=08006" in safe
        assert "stage=operator_reconnect type=driver SQLSTATE=08003" in safe
    if fault in {"late_dial", "old_cutoff", "transaction_cutoff"}:
        limit = {"late_dial": 82, "old_cutoff": 21, "transaction_cutoff": 67}[fault]
        case.replace.assert_called_once_with(limit)
        assert clock.now == limit
        assert fresh.resumed == int(fault != "late_dial")
        assert RECONNECT_TIMEOUT in safe


RECONNECT_TIMEOUT = (
    "stage=operator_reconnect type=deadline SQLSTATE=- cause=operation_window"
)


def test_replacement_cannot_reset_original_transaction(
    clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    case = Recovery(clock)
    remaining = case.fresh.remaining
    calls = 0

    def revalidate() -> float:
        nonlocal calls
        calls += 1
        if calls == 2:
            # The original transaction began at 10. Its 13s reserve now binds.
            clock.now = 67.0
        return remaining()

    monkeypatch.setattr(case.fresh, "remaining", revalidate)
    with (
        pytest.raises(TimeoutError),
        case.writer.transaction(reconcile=case.reconcile, replace=case.replace),
    ):
        pytest.fail("Original transaction expired.")
    assert calls == 2 and case.fresh.closed == 1 and case.fresh.resumed == 0


@pytest.mark.parametrize("cutoff", [27.0, 28.0])
def test_shortened_permit_prevents_replacement_dial(
    clock: Clock, cutoff: float
) -> None:
    case = Recovery(clock)
    # The original cutoff was 100. After reconciliation and the 13s reserve
    # just one or two seconds remain on the tighter handoff permit.
    case.old.cutoff = cutoff
    with (
        pytest.raises(TimeoutError),
        case.writer.transaction(reconcile=case.reconcile, replace=case.replace),
    ):
        pytest.fail("Insufficient time for a replacement.")
    case.reconcile.assert_called_once_with()
    case.replace.assert_not_called()
    assert clock.now == 13 and not case.fresh.issued
    assert RECONNECT_TIMEOUT in case.old.diag.safe()


@pytest.mark.parametrize("fault", ["dial_limit", "revalidation"])
def test_recheck_the_original_clock_before_authentication(
    clock: Clock, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    case = Recovery(clock)
    observed: list[float] = []
    if fault == "dial_limit":
        # The factory returns exactly 30s after entry, before the 82s boundary.
        case.dial_delay = 24.0
        limit = 43.0
    else:
        # The new wire returns at 81. Its next authority check crosses 82.
        clock.now = 72.0
        limit = 82.0
        remaining = case.fresh.remaining

        def check() -> float:
            observed.append(clock.now)
            if len(observed) == 2:
                clock.now += 1
            return remaining()

        monkeypatch.setattr(case.fresh, "remaining", check)
    with (
        pytest.raises(TimeoutError),
        case.writer.transaction(reconcile=case.reconcile, replace=case.replace),
    ):
        pytest.fail("Expired replacement handoff.")
    case.reject_replay()
    case.replace.assert_called_once_with(limit)
    assert clock.now == limit
    if fault == "revalidation":
        assert observed == [81, 81]
    assert case.fresh.closed == case.fresh.issued == 1
    assert not case.fresh.resumed
    safe = case.old.diag.safe()
    assert "first_error=operator_probe" in safe
    assert RECONNECT_TIMEOUT in safe
