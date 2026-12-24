"""Synthetic migration failures. No connections or actual secret inputs."""

from __future__ import annotations

import asyncio

import psycopg
import pytest
from sqlalchemy.exc import DBAPIError

from tools import database_diagnostics as d

MARK = "sensitive_test_payload"


@pytest.mark.parametrize(
    ("exc", "code", "category", "cause"),
    [
        (
            psycopg.errors.TransactionTimeout(MARK),
            "25P04",
            "driver",
            "transaction_timeout",
        ),
        (
            psycopg.errors.IdleSessionTimeout(MARK),
            "57P05",
            "driver",
            "idle_session_timeout",
        ),
        (psycopg.errors.InsufficientPrivilege(MARK), "42501", "driver", "permission"),
        (psycopg.errors.QueryCanceled(MARK), "57014", "driver", "query_cancelled"),
        (
            psycopg.errors.LockNotAvailable(MARK),
            "55P03",
            "driver",
            "lock_not_available",
        ),
        (psycopg.OperationalError(MARK), "-", "driver", "unknown"),
        (AssertionError(MARK), "-", "assertion", "unknown"),
        (asyncio.CancelledError(MARK), "-", "cancelled", "cancelled"),
        (type(MARK, (Exception,), {})(MARK), "-", "other", "unknown"),
    ],
)
def test_bounded_report(
    exc: BaseException,
    code: str,
    category: str,
    cause: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    times = iter([10.0, 10.25])
    monkeypatch.setattr(d, "monotonic", lambda: next(times))
    with (
        d.collect_diagnostics() as events,
        pytest.raises(type(exc)) as raised,
        d.capture(d.Stage.BEFORE),
    ):
        raise exc
    assert raised.value is exc
    (failure,) = events
    assert failure.line > 0 and failure.elapsed_ms == 250 and not failure.expected
    assert failure.stage is d.Stage.BEFORE
    assert (failure.code, failure.category, failure.cause) == (code, category, cause)
    assert f"SQLSTATE={code}" in failure.safe()
    assert MARK not in failure.safe() + repr(events)


def test_negative_probe_is_observed_and_never_suppressed() -> None:
    allowed = frozenset({"42501"})
    for err, ok in [
        (psycopg.errors.InsufficientPrivilege(MARK), True),
        (psycopg.errors.TransactionTimeout(MARK), False),
        (psycopg.Error(MARK), False),
    ]:
        wrapped = DBAPIError(MARK, (MARK,), err)
        with (
            d.collect_diagnostics() as top,
            pytest.raises(DBAPIError),
            d.collect_diagnostics() as events,
            d.capture(d.Stage.PREFLIGHT, expected=allowed),
        ):
            raise wrapped
        (failure,) = events
        assert top == events and failure.expected is ok
        assert MARK not in failure.safe() + repr(top)
        assert failure.code == (err.sqlstate or "-")
    with (
        d.collect_diagnostics() as top,
        pytest.raises(d.Denied),
        d.capture(d.Stage.PREFLIGHT, expected=allowed),
    ):
        pass
    assert len(top) == 1 and not top[0].expected


def test_first_stage_survives_wrap_and_secondary_rollback_error() -> None:
    with (
        d.collect_diagnostics() as events,
        pytest.raises(ConnectionResetError),
        d.capture(d.Stage.PREFLIGHT),
    ):
        try:
            with d.capture(d.Stage.UPGRADE):
                raise RuntimeError(MARK) from DBAPIError(
                    MARK, (MARK,), psycopg.errors.TransactionTimeout(MARK)
                )
        finally:
            with d.capture(d.Stage.ROLLBACK):
                raise ConnectionResetError(MARK)
    assert [(e.stage, e.code) for e in events] == [
        (d.Stage.UPGRADE, "25P04"),
        (d.Stage.ROLLBACK, "-"),
    ]
    assert MARK not in repr(events)


def test_trace_uses_current_phase_without_losing_driver_state() -> None:
    trace = d.Trace(d.Role.MIGRATION, 15)
    with d.collect_diagnostics() as events:
        trace.enter(d.Stage.WRITE)
        trace.enter(d.Stage.AFTER)
        trace.failure(DBAPIError(MARK, (), psycopg.errors.TransactionTimeout(MARK)))
    (failure,) = events
    assert failure.stage is d.Stage.AFTER and failure.code == "25P04"
    assert MARK not in failure.safe()


def test_unrelated_context_and_cause_cycle_are_not_driver_evidence() -> None:
    try:
        raise psycopg.errors.TransactionTimeout(MARK)
    except psycopg.Error:
        with (
            d.collect_diagnostics() as events,
            pytest.raises(AssertionError),
            d.capture(d.Stage.READBACK),
        ):
            raise AssertionError(MARK)
    assert events[0].code == "-" and events[0].category == "assertion"
    exc = RuntimeError(MARK)
    exc.__cause__ = exc
    assert d.diagnose(exc, d.Stage.READ) == (d.Outcome.UNKNOWN, "-")
