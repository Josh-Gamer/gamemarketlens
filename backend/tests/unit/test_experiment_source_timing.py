"""Reproduce 4119 at the proposal boundary, without any supplier or write."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection

from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
    route,
)
from tools import experiment_review_window as window
from tools.experiment_source_timing import (
    SourceInvitation,
    SourceObserver,
    SourceTiming,
)

if TYPE_CHECKING:
    from test_experiment_fresh_run import setup
else:
    from tests.unit.test_experiment_fresh_run import setup

# Synthetic epoch. Keep only the measured relative delays.
CLICK = datetime(2025, 1, 1, 12, tzinfo=UTC)
FIRST = CLICK + timedelta(seconds=14.563719)
PROPOSED = CLICK + timedelta(seconds=40.860660)
LEASE = CLICK + timedelta(seconds=150.832169)
DEADLINE = CLICK + timedelta(hours=2)
OLD_STOP = CLICK + timedelta(seconds=37.527219)
START = OLD_STOP - timedelta(seconds=65)
SETUP = 23.538
PIN = "9" * 64
SCOPE = "c" * 64


def _reader(pid: int) -> Mock:
    db = Mock(spec=Connection)
    wire = db.connection.driver_connection
    db.closed = db.invalidated = wire.closed = wire.broken = wire.autocommit = False
    wire.info.backend_pid = pid
    db.in_nested_transaction.return_value = False

    def active(state: bool) -> None:
        db.in_transaction.return_value = state
        wire.info.transaction_status = (
            TransactionStatus.INTRANS if state else TransactionStatus.IDLE
        )

    active(True)
    db.rollback.side_effect = lambda: active(False)
    db.begin.side_effect = lambda: active(True)
    return db


def test_4119_separate_budgets() -> None:
    observer = SourceObserver(0, 0.306, SCOPE, lambda _: None)
    begin = START + timedelta(seconds=SETUP)

    def forecast(reader: SourceObserver, setup: float, hard: datetime) -> SourceTiming:
        return reader.schedule(
            tick=setup,
            now=START + timedelta(seconds=setup),
            deadline=hard,
            authorized_until=START + timedelta(seconds=100),
        )

    plan = forecast(observer, SETUP, DEADLINE)
    assert begin < CLICK < plan.trigger_before
    assert begin + timedelta(seconds=4) < plan.trigger_before
    assert OLD_STOP < PROPOSED < plan.poll_until
    assert PROPOSED + timedelta(seconds=plan.poll_seconds) < plan.poll_until
    assert plan.poll_until <= START + timedelta(seconds=82)
    assert plan.trigger_before < plan.poll_until - timedelta(seconds=46)
    # A short authorization, high setup, high RTT or a measured larger
    # workload must stop before the invitation, even with a long source TTL.
    for modified, age, hard in (
        (observer, 30, DEADLINE),
        (observer, SETUP, CLICK + timedelta(seconds=140)),
        (replace(observer, rtt=0.6), SETUP, DEADLINE),
        (replace(observer, dispatch=23), SETUP, DEADLINE),
        (replace(observer, collection=40), SETUP, DEADLINE),
        (replace(observer, collection=float("nan")), SETUP, DEADLINE),
    ):
        with pytest.raises(TimeoutError):
            forecast(modified, age, hard)
    faster = replace(observer, dispatch=1, collection=1)
    assert forecast(faster, SETUP, DEADLINE) == plan
    # Faster setup buys more lead time, never a later connection deadline.
    quick = forecast(observer, 10, DEADLINE)
    assert quick.trigger_before == plan.trigger_before
    assert quick.refresh_seconds < plan.refresh_seconds
    for refreshed in (True, False):
        reserve = plan.review_seconds + (0 if refreshed else plan.refresh_seconds)
        review_end = PROPOSED + timedelta(seconds=reserve)
        seal = review_end + timedelta(seconds=plan.readback_seconds + plan.seal_seconds)
        for lease, hard in ((review_end, DEADLINE), (LEASE, seal)):
            with pytest.raises(TimeoutError):
                plan.require(
                    PROPOSED,
                    first=FIRST,
                    lease=lease,
                    deadline=hard,
                    refreshed=refreshed,
                )


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "late",
        "same",
        "disconnect",
        "binding",
        "lease",
        "first",
        "missing",
        "revoked",
        "too_slow",
        "late_refresh",
        "legacy",
        "unclaimed",
        "wrong_scope",
        "wrong_refresh",
        "late_initial",
        "late_signal",
        "late_check",
        "late_reply",
        "rollback",
        "normal",
        "compare",
    ],
)
def test_independent_source_handoff(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    elapsed = SETUP if fault != "normal" else 12.0
    db = _reader(101)
    fresh = _reader(101 if fault == "same" else 102)
    plans: list[SourceTiming] = []
    invites: list[SourceInvitation] = []
    fresh_clock: list[float] = []
    events: list[str] = []
    first = FIRST if fault != "compare" else FIRST + timedelta(seconds=1)
    pin = PIN if fault != "compare" else "a" * 64

    def now() -> datetime:
        return START + timedelta(seconds=elapsed)

    def advance(seconds: float) -> None:
        nonlocal elapsed
        elapsed += seconds

    monkeypatch.setattr(window, "monotonic", lambda: elapsed)
    monkeypatch.setattr(window, "sleep", advance)

    def signal(invitation: SourceInvitation) -> None:
        assert not db.in_transaction() and now() < invitation.timing.trigger_before
        assert not invites
        invites.append(invitation)
        if fault == "unclaimed":
            return
        if fault == "late_signal":
            advance(8)
        plan = invitation.claim(SCOPE)
        assert plan.poll_until <= START + timedelta(seconds=82)
        assert plan.trigger_before <= plan.poll_until - timedelta(seconds=52.136)
        with pytest.raises(PermissionError):
            invitation.claim(SCOPE)
        plans.append(plan)

    def clock(reader: Connection) -> datetime:
        if reader is db:
            if fault == "late_initial":
                advance(0.306)
            return now()
        fresh_clock.append(elapsed)
        stamp = now()
        if len(fresh_clock) == 2 and fault == "late_reply":
            advance(50)
        return stamp

    def current() -> None:
        if fault == "late_check" and len(fresh_clock) == 2:
            advance(50)
        if fault == "revoked" and "handoff" in events:
            raise PermissionError("Revoked")

    def check(reader: Connection) -> None:
        assert reader.in_transaction()
        events.append("eligible" if reader is db else "rechecked")

    def probe(reader: Connection) -> window.SourcePoint | None:
        if reader is db:
            advance(4.9)
            if now() < PROPOSED:
                return None
            if fault == "late":
                advance(20)
            if fault == "rollback":
                db.rollback.side_effect = TimeoutError
        else:
            assert events[-1] == "rechecked"
            events.append("proposal_read")
            if fault == "missing":
                return None
            if fault == "disconnect":
                fresh.invalidated = True
        changed = reader is fresh
        wrong = fault == "wrong_scope" or (fault == "wrong_refresh" and changed)
        return window.SourcePoint(
            "f" * 64 if wrong else SCOPE,
            "b" * 64 if changed and fault == "binding" else pin,
            window.Pending(
                now(),
                LEASE + timedelta(seconds=int(changed and fault == "lease")),
                first + timedelta(seconds=int(changed and fault == "first")),
            ),
        )

    @contextmanager
    def renewed() -> Iterator[tuple[Connection, datetime]]:
        assert not db.in_transaction()
        events.append("handoff")
        db.closed = True
        start = now()
        advance(82 if fault == "too_slow" else 22)
        yield fresh, start + timedelta(seconds=60 if fault == "late_refresh" else 100)

    until = START + timedelta(seconds=100)
    if fault == "legacy":
        with pytest.raises(TimeoutError, match="No eligible|Late observation"):
            window.wait_ready(
                db,
                draft=False,
                deadline=DEADLINE,
                authorized_until=until,
                current=current,
                resume=db.begin,
                eligible=lambda: check(db),
                now=now,
                observe=lambda: None if (seen := probe(db)) is None else seen.point,
                ready=lambda stop: events.append("old") if stop == OLD_STOP else None,
                acquisition_seconds=180,
            )
        assert events.count("old") == 1 and "handoff" not in events
        return

    def run() -> None:
        with window.source_review(
            db,
            observer=SourceObserver(0, 0.306, SCOPE, signal),
            deadline=DEADLINE,
            authorized_until=until,
            current=current,
            resume=db.begin,
            eligible=check,
            clock=clock,
            observe=probe,
            fresh=renewed,
        ) as verified:
            assert verified is fresh
            events.append("verified")

    if fault in ("none", "normal", "compare", "late_initial"):
        run()
        assert events[-4:] == ["handoff", "rechecked", "proposal_read", "verified"]
    else:
        with pytest.raises((TimeoutError, PermissionError)):
            run()
        assert "verified" not in events
    assert len(invites) == 1 and events.count("handoff") <= 1
    assert invites[0].finished.is_set()
    with pytest.raises(PermissionError):
        invites[0].claim(SCOPE)
    if fault in ("late_refresh", "too_slow", "revoked", "wrong_scope"):
        assert "proposal_read" not in events
    if fault == "rollback":
        db.invalidate.assert_called_once()
        return
    assert not db.in_transaction()


def test_two_real_worker_phases_use_separate_dispatch_clocks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, slots, wires = setup(monkeypatch)
    bridge = run.worker.bridge
    ticket = run.worker.ticket
    link = bridge.registration.continuation
    assert link is not None and ticket.lane == 2
    path = link.paths[1]
    assert path == route(completed=False, mapped=False, references=1)
    start = ticket.opens + timedelta(seconds=1)
    rows = []
    for index, slot in enumerate(path):
        sent = start + timedelta(seconds=index + (240 if slot >= HISTORY else 0))
        rows.append(
            {
                "slot": slot,
                "permit": str(uuid4()),
                "scope": PIN,
                "issued": sent.isoformat(),
                "observed": sent.isoformat(),
                "received": 12,
                "complete": True,
                "status": 200,
                "cost_nano": 0,
            }
        )
    root = bridge.decode_trace(ticket, False, rows)
    strategy = bridge.decode_trace(ticket, True, rows)
    entire = bridge.decode_trace(ticket, None, rows)
    assert len(root.receipts) == 8 and len(strategy.receipts) == 6
    assert entire.receipts == (*root.receipts, *strategy.receipts)
    at = start + timedelta(seconds=267)
    lease = at + timedelta(seconds=105)
    observer = SourceObserver(0, 0.306, SCOPE, lambda _: None)
    plan = observer.schedule(
        tick=SETUP,
        now=at,
        deadline=at + timedelta(seconds=500),
        authorized_until=at + timedelta(seconds=75),
    )

    def require(first: datetime) -> None:
        plan.require(
            at, first=first, lease=lease, deadline=ticket.deadline, refreshed=False
        )

    require(strategy.receipts[0].issued)
    with pytest.raises(TimeoutError):
        require(root.receipts[0].issued)
    with pytest.raises(ValueError):
        bridge.decode_trace(ticket, True, [*rows[:8], rows[9], rows[8]])
    assert slots == [] and wires == []
    assert isinstance(run.client, Mock)
    run.client.assert_not_called()
