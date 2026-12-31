"""Synthetic metadata only. Neither fault recovery nor timing can open material."""

from __future__ import annotations

import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from math import inf, nextafter
from threading import Event
from time import monotonic
from unittest.mock import MagicMock, Mock

import psycopg
import pytest
from sqlalchemy.exc import OperationalError

from tools import experiment_common_review as common
from tools import experiment_monitor
from tools.experiment_custodian import LocalScope, ask, screen_key
from tools.experiment_observation import (
    Basis,
    Intervals,
    Paused,
    Probe,
    ReviewWatch,
    Startup,
    Stopped,
)
from tools.experiment_refresh import Meter, Read, Reading, Refresh, Sample, failure

BASE = Basis("1" * 64, "2" * 64, "3" * 64, "4" * 64, "5" * 64)


class Clock:
    tick = 0.0
    revoked = False

    def __call__(self) -> float:
        return self.tick

    def verify(self) -> None:
        if self.revoked:
            raise PermissionError("private")

    def watch(self) -> ReviewWatch:
        return ReviewWatch(
            BASE, start=0, deadline=900, clock=self, eligible=self.verify
        )


NS = 1_000_000_000


def test_float_sum_across_power_of_two_cannot_extend_the_window() -> None:
    clock = Clock()
    start = clock.tick = 15484.000000004
    end = start + 900
    assert end - start > 900
    watch = ReviewWatch(
        BASE, start=start, deadline=end, clock=clock, eligible=clock.verify
    )
    assert watch.remaining_ns() == 810 * NS
    with pytest.raises(ValueError):
        ReviewWatch(
            BASE,
            start=start,
            deadline=nextafter(end, inf),
            clock=clock,
            eligible=clock.verify,
        )
    clock.tick = start + 810
    with pytest.raises(Stopped):
        watch.remaining_ns()


def test_negative_formal_tick_is_not_a_monotonic_origin() -> None:
    with pytest.raises(ValueError):
        ReviewWatch.from_ns(
            BASE,
            start_ns=-1,
            deadline_ns=900 * NS - 1,
            clock_ns=lambda: 0,
            eligible=lambda: None,
        )


@pytest.mark.parametrize("start", [15_484_000_000_004, 2**55])
def test_integer_review_boundaries_and_shortening(start: int) -> None:
    tick = start

    def watch(span: int) -> ReviewWatch:
        return ReviewWatch.from_ns(
            BASE,
            start_ns=start,
            deadline_ns=start + span,
            clock_ns=lambda: tick,
            eligible=lambda: None,
        )

    for invalid in (90 * NS, 900 * NS + 1):
        with pytest.raises(ValueError):
            watch(invalid)
    assert watch(90 * NS + 1).remaining_ns() == 1
    w = watch(900 * NS)
    assert w.remaining_ns() == 810 * NS
    w.shorten_ns(start + 100 * NS)
    w.shorten_ns(start + 900 * NS)
    w.shorten(start / NS + 900)
    tick = start + 10 * NS - 1
    assert w.remaining_ns() == 1
    tick += 1
    with pytest.raises(Stopped):
        w.check()


def test_masked_time_is_not_permission_or_a_new_clock() -> None:
    clock = Clock()
    w = clock.watch()
    w.open(1, w.opening())
    w.disconnect(1)
    w.masked()
    clock.tick = 2
    w.shorten_ns(110 * NS)
    assert w.remaining_ns() == 18 * NS
    assert w.restart_needed()
    with pytest.raises(Paused):
        w.remaining_ns(require_active=True)
    assert w.publish(connected(w, 2), BASE)
    assert w.remaining_ns(require_active=True) == 18 * NS
    clock.tick = 17
    with pytest.raises(Paused):
        w.remaining_ns(require_active=True)
    assert w.remaining_ns() == 3 * NS
    clock.revoked = True
    with pytest.raises(Stopped):
        w.remaining_ns()


@pytest.mark.parametrize("use_ns", [False, True])
@pytest.mark.parametrize(
    "fault",
    ["ok", "prime_cut", "changed", "wire", "formal_late", "revoked", "tag", "pid"],
)
def test_prime_has_two_timings_and_a_separate_current_read(
    fault: str, use_ns: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Clock()

    def clock_ns() -> int:
        return int(clock.tick * NS)

    monkeypatch.setattr(experiment_monitor, "monotonic_ns", clock_ns)
    monkeypatch.setattr(experiment_monitor, "monotonic", clock)
    connection = MagicMock(closed=False, invalidated=False)
    wire = connection.connection.driver_connection
    wire.autocommit = wire.closed = wire.broken = False
    tag = -19 if use_ns else 19
    wire.info.backend_pid = 1 << 31 if fault == "tag" else tag
    connection.in_nested_transaction.return_value = False
    status = psycopg.pq.TransactionStatus

    def rollback() -> None:
        connection.in_transaction.return_value = False
        wire.info.transaction_status = status.IDLE

    rollback()
    connection.rollback.side_effect = rollback
    calls = 0

    def authorize(_: object) -> None:
        nonlocal calls
        calls += 1
        if fault == "prime_cut" and calls == 2:
            raise ConnectionResetError
        connection.in_transaction.return_value = True
        wire.info.transaction_status = status.INTRANS
        clock.tick += 15 if calls == 3 and fault == "formal_late" else 8
        if fault == "revoked" and calls == 3:
            clock.revoked = True
        if fault == "wire" and calls == 3:
            wire.info.backend_pid = 21

    connection.execute.return_value.one.return_value = (
        -19 if fault == "pid" else 19,
        datetime.now(UTC),
        False,
        "on",
        "repeatable read",
        timedelta(seconds=10),
        timedelta(seconds=70),
        "e" * 64,
    )
    reader = experiment_monitor.IndependentRead(
        connection,
        authorize,
        MagicMock(),
        {},
        lambda *_: (
            replace(BASE, task="f" * 64) if calls == 2 and fault == "changed" else BASE
        ),
        policy=Intervals(),
    )
    if fault in ("tag", "pid"):
        with pytest.raises(Stopped, match="Read-only witness changed"):
            (reader.prime_ns if use_ns else reader.prime)(clock.verify)
        assert calls == connection.rollback.call_count == 1
        return
    if fault != "ok":
        with pytest.raises((Stopped, ConnectionResetError, PermissionError)):
            (reader.prime_ns if use_ns else reader.prime)(clock.verify)
        assert calls <= 3
        return
    if use_ns:
        initial, tick, read = reader.prime_ns(clock.verify)
        assert tick == 16 * NS
        w = ReviewWatch.from_ns(
            BASE,
            start_ns=tick,
            deadline_ns=tick + 900 * NS,
            clock_ns=clock_ns,
            eligible=clock.verify,
            startup=initial,
        )
        assert w.lifetime() == 21
        assert w.remaining_ns(require_active=True) == (810 - 8) * NS
        start = tick / NS
    else:
        initial, start, read = reader.prime(clock.verify)
    assert read.basis == BASE and start == 16 and clock.tick == 24
    assert (read.backend, read.driver) == (19, tag)
    assert initial.select(BASE, start, Intervals()) == 21
    assert calls == connection.rollback.call_count == 3
    assert connection.execute.call_count == 6
    assert not connection.commit.called


def connected(watch: ReviewWatch, reader: int) -> Probe:
    watch.open(reader, watch.opening())
    return watch.begin(reader)


ORIGIN = 16_383_000_000_005


class ReviewClock:
    def __init__(self, start: int = ORIGIN):
        self.tick = start
        self.samples = 0

    def read(self) -> int:
        self.samples += 1
        return self.tick

    def watch(self, startup: Startup | None = None) -> ReviewWatch:
        return ReviewWatch.from_ns(
            BASE,
            start_ns=self.tick,
            deadline_ns=self.tick + 900 * NS,
            clock_ns=self.read,
            eligible=lambda: None,
            startup=startup,
        )


def test_external_cutoff_and_review_budget_share_one_tick() -> None:
    clock = ReviewClock()
    w = clock.watch()
    assert w.reserve_ns == 90 * NS
    for offset in (-1, 0, 1, 810 * NS, 811 * NS):
        before = clock.samples
        until = clock.tick + w.reserve_ns + offset
        remaining = w.remaining_ns(require_active=True, until_ns=until)
        assert remaining == min(offset, 810 * NS)
        assert clock.samples == before + 1
    assert w.remaining_ns() == 810 * NS
    with pytest.raises(Stopped):
        w.remaining_ns(until_ns=True)


@pytest.mark.parametrize("delta", [-1, 0, 1])
@pytest.mark.parametrize("lifetime", [15, 30])
def test_exact_expiry_at_binary_transition(delta: int, lifetime: int) -> None:
    clock = ReviewClock()
    startup = None
    if lifetime == 30:
        startup = Startup.from_ns(BASE, ORIGIN - 28 * NS, ORIGIN - 14 * NS, ORIGIN)
    w = clock.watch(startup)
    assert w.lifetime() == lifetime
    pending = connected(w, 0)
    clock.tick += lifetime * NS + delta
    assert w.publish(pending, BASE) is (delta < 0)
    if delta < 0:
        w.check()
        clock.tick += 1
    with pytest.raises(Paused):
        w.remaining_ns(require_active=True)
    assert w.statistics().expired == 1


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_mask_acknowledgement_and_recovery_cutoffs(delta: int) -> None:
    clock = ReviewClock()
    w = clock.watch()
    w.lost(w.opening())
    clock.tick += NS // 2 + delta
    if delta < 0:
        w.supervise()
    else:
        with pytest.raises(Stopped):
            w.supervise()

    clock = ReviewClock()
    w = clock.watch()
    w.lost(w.opening())
    clock.tick += NS // 2 - 2
    w.supervise()
    clock.tick += 2 + delta
    if delta < 0:
        w.masked()
        assert w.restart_needed()
    else:
        with pytest.raises(Stopped):
            w.masked()
        with pytest.raises(Stopped):
            w.opening()

    clock = ReviewClock()
    w = clock.watch()
    clock.tick += 15 * NS
    w.masked()
    assert w.restart_needed()
    clock.tick += 39 * NS
    probe = connected(w, 1)
    clock.tick += NS + delta
    if delta < 0:
        assert w.publish(probe, BASE)
        w.check()
    else:
        with pytest.raises(Stopped):
            w.publish(probe, BASE)


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_late_recovery_probe_and_startup_are_not_fresh(delta: int) -> None:
    clock = ReviewClock()
    w = clock.watch()
    w.lost(w.opening())
    w.masked()
    pending = connected(w, 1)
    clock.tick += 15 * NS + delta
    assert w.publish(pending, BASE) is (delta < 0)
    assert w.restart_needed() is (delta >= 0)
    warm = Startup.from_ns(BASE, ORIGIN - NS, ORIGIN, clock.tick)
    if delta < 0:
        assert warm.select_ns(BASE, clock.tick, Intervals()) == 15
    else:
        with pytest.raises(Stopped):
            warm.select_ns(BASE, clock.tick, Intervals())


def test_out_of_order_probes_with_identical_float_seconds() -> None:
    clock = ReviewClock(2**55)
    w = clock.watch()
    earlier = connected(w, 0)
    clock.tick += 1
    later = connected(w, 1)
    assert earlier.started == later.started
    assert w.publish(later, BASE)
    assert not w.publish(earlier, BASE)
    assert w.statistics().stale == 1


@pytest.mark.parametrize("rtt", [0.05, 0.359, 0.54, 0.56, 0.962])
def test_rotation_does_not_refresh_at_return(rtt: float) -> None:
    clock = Clock()
    w = clock.watch()
    for n in range(65):
        probe = connected(w, n)
        clock.tick += rtt * 7
        assert w.publish(probe, BASE)
        w.retire(n)
        clock.tick += w.policy.refresh
    w.check()
    assert w.statistics().longest_gap_ms == round((14 * rtt + 0.25) * 1000)
    assert w.statistics().pauses == 0
    if rtt >= 0.56:
        assert w.statistics().longest_gap_ms > 8000


@pytest.mark.parametrize("lag,ttl", [(0.1, 15), (5.5, 16), (8, 21), (14, 30)])
def test_startup_is_not_the_formal_read_or_a_deadline(lag: float, ttl: int) -> None:
    clock = Clock()
    warm = Startup(BASE, 0, lag, lag * 2)
    start = warm.finished
    clock.tick = start + lag
    w = ReviewWatch(
        BASE,
        start=start,
        deadline=900,
        clock=clock,
        eligible=clock.verify,
        startup=warm,
    )
    assert w.lifetime() == ttl and w.note()[0] == round(start * 1000)
    w.check()
    for i in range(70):
        prior = w.lifetime()
        clock.tick += 0.2
        point = connected(w, i)
        clock.tick += 0.2
        assert w.publish(point, BASE)
        assert 0 <= prior - w.lifetime() <= 3
        if i < 4:
            assert w.lifetime() == ttl
    assert w.lifetime() == 15
    clock.tick = 810
    with pytest.raises(Stopped):
        w.check()


@pytest.mark.parametrize(
    "sample",
    [
        Startup(BASE, 0, 15, 21),
        Startup(BASE, 0, 6, 21),
        Startup(BASE, 7, 6, 12),
        Startup(BASE, 0, 6, float("nan")),
        Startup(BASE, 0, 6, 23),
        Startup(BASE, 0, 1, 7),
        Startup(replace(BASE, ledger="a" * 64), 0, 6, 12),
    ],
)
def test_stale_or_changed_preflight_cannot_open(sample: Startup) -> None:
    clock = Clock()
    clock.tick = 22
    with pytest.raises(Stopped):
        ReviewWatch(
            BASE,
            start=22,
            deadline=900,
            clock=clock,
            eligible=clock.verify,
            startup=sample,
        )


def test_initial_formal_response_must_arrive_before_the_default_deadline() -> None:
    clock = Clock()
    clock.tick = 31
    with pytest.raises(Stopped):
        ReviewWatch(
            BASE,
            start=16,
            deadline=900,
            clock=clock,
            eligible=clock.verify,
            startup=Startup(BASE, 0, 8, 16),
        )


def test_adapt_only_from_valid_successive_samples_then_return_to_normal() -> None:
    clock = Clock()
    w = clock.watch()
    clock.tick = 0.01
    for n, lag in enumerate((6, 6, 6, 8, 9, 10, 11, 12, 13)):
        sample = connected(w, n)
        clock.tick += lag
        assert w.publish(sample, BASE)
        if n < 2:
            assert w.lifetime() == 15
        w.retire(n)
        clock.tick += 0.25
    assert w.lifetime() == 30
    for n in range(20, 24):
        slow = connected(w, n)
        clock.tick += 6
        assert w.publish(slow, BASE)
        w.retire(n)
        assert w.lifetime() == 30
        clock.tick += 0.25
    for n in range(30, 55):
        sample = connected(w, n)
        clock.tick += 2
        assert w.publish(sample, BASE)
        w.retire(n)
        if n == 34:
            assert w.lifetime() == 27
    assert w.lifetime() == 15
    late = connected(w, 15)
    clock.tick += 17
    assert not w.publish(late, BASE)
    with pytest.raises(Paused):
        w.check()
    assert w.lifetime() == 15


def test_changeover_and_disconnect_never_buy_time() -> None:
    clock = Clock()
    w = clock.watch()
    clock.tick = 0.5
    for n in range(3):
        request = connected(w, n)
        clock.tick += 6
        assert w.publish(request, BASE)
    assert w.lifetime() > 15
    w.disconnect(2)
    assert w.lifetime() == 15
    with pytest.raises(Paused):
        w.check()
    w.masked()
    next_read = connected(w, 4)
    clock.tick += 16
    assert not w.publish(next_read, BASE)
    with pytest.raises(Paused):
        w.check()
    assert w.lifetime() == 15


def test_recovery_stabilizes_before_stepping_down_and_rechecks_jitter() -> None:
    clock = Clock()
    clock.tick = 24
    w = ReviewWatch(
        BASE,
        start=16,
        deadline=900,
        eligible=clock.verify,
        clock=clock,
        startup=Startup(BASE, 0, 8, 16),
    )
    assert w.lifetime() == 21
    w.open(0, w.opening())
    w.disconnect(0)
    assert w.lifetime() == 15 and w.statistics().disconnected == 1
    w.masked()
    fresh = connected(w, 1)
    clock.tick += 1
    assert w.publish(fresh, BASE)
    assert w.lifetime() == 21 and w.statistics().resumes == 1
    for _ in range(29):
        fast = w.begin(1)
        clock.tick += 1
        assert w.publish(fast, BASE) and w.lifetime() == 21
    # A long scheduling gap prevents an abrupt return to the baseline.
    clock.tick += 12
    jitter = w.begin(1)
    clock.tick += 1
    assert w.publish(jitter, BASE) and w.lifetime() == 20
    for _ in range(5):
        fast = w.begin(1)
        clock.tick += 1
        assert w.publish(fast, BASE)
    assert w.lifetime() == 17
    for _ in range(3):
        slow = w.begin(1)
        clock.tick += 8
        assert w.publish(slow, BASE)
    assert w.lifetime() == 21
    assert w.statistics().pauses == 1 and w.statistics().expired == 0
    clock.tick += 13
    with pytest.raises(Paused):
        w.check()
    assert w.statistics().expired == 1 and w.lifetime() == 15


def test_late_reply_and_early_dial_cannot_resume() -> None:
    clock = Clock()
    w = clock.watch()
    late = connected(w, 0)
    stale = w.opening()
    clock.tick = 15
    assert not w.publish(late, BASE)
    with pytest.raises(Paused):
        w.check()
    with pytest.raises(Paused):
        w.opening()
    assert not w.restart_needed()
    w.masked()
    w.open(1, stale)
    for reader in (0, 1):
        with pytest.raises(Paused):
            w.begin(reader)
    first, second = connected(w, 2), connected(w, 3)
    assert first.reconcile and second.reconcile
    with ThreadPoolExecutor(max_workers=2) as pool:
        ok = list(pool.map(lambda x: w.publish(x, BASE), [first, second]))
    assert sorted(ok) == [False, True]
    assert w.statistics().resumes == 1
    assert w.statistics().stale == 2
    w.check()
    with pytest.raises(Stopped):
        w.publish(first, BASE)
    with pytest.raises(Stopped):
        w.check()


@pytest.mark.parametrize("field", ["task", "lease", "material", "rights", "ledger"])
def test_recovery_cannot_change_generation_head_or_denominator(field: str) -> None:
    clock = Clock()
    w = clock.watch()
    connected(w, 0)
    w.disconnect(0)
    w.masked()
    other = replace(BASE, **{field: "6" * 64})
    with pytest.raises(Stopped):
        w.publish(connected(w, 1), other)
    with pytest.raises(Stopped):
        w.opening()


@pytest.mark.parametrize("cause", ["expired", "revoked", "delay", "mask", "rollback"])
def test_recovery_cannot_extend_authority(cause: str) -> None:
    clock = Clock()
    w = clock.watch()
    clock.tick = 17
    w.supervise()
    if cause == "mask":
        clock.tick += 0.5
        with pytest.raises(Stopped):
            w.supervise()
        return
    w.masked()
    probe = connected(w, 0)
    if cause == "expired":
        w.shorten(108)
        clock.tick = 18
    elif cause == "delay":
        clock.tick = 55
    elif cause == "rollback":
        clock.tick -= 1
    else:
        clock.revoked = True
    with pytest.raises(Stopped) as denied:
        w.publish(probe, BASE)
    assert "private" not in str(denied.value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("refresh", 0),
        ("freshness", 16),
        ("transaction", 71),
        ("recover", 41),
        ("handoff", 15),
        ("rotate", 40),
        ("reserve", 89),
        ("connect", True),
    ],
)
def test_invalid_bound(field: str, value: float) -> None:
    with pytest.raises(ValueError):
        replace(Intervals(), **{field: value})


def test_classify_only_proved_transient_read_errors() -> None:
    for error, allowed in (
        (psycopg.errors.ConnectionFailure(), True),
        (psycopg.errors.InvalidPassword(), False),
        (psycopg.errors.InsufficientPrivilege(), False),
        (psycopg.errors.QueryCanceled(), False),
        (psycopg.errors.TransactionTimeout(), False),
        (psycopg.errors.ProtocolViolation(), False),
        (TimeoutError(), False),
    ):
        exc = OperationalError("private", {}, error)
        kind = failure(exc, "query")
        assert kind[-1] is allowed and "private" not in repr(kind)
    assert failure(TimeoutError(), "connect")[-1]
    assert not failure(ConnectionResetError(), "publish")[-1]


@pytest.mark.parametrize("revoked", [False, True])
def test_cut_masks_before_slow_connection_cleanup(revoked: bool) -> None:
    clock = Clock()
    w = clock.watch()
    healthy = connected(w, 1)
    closing: list[bool] = []

    @contextmanager
    def wire(n: int, meter: Meter) -> Iterator[Read]:
        def query(probe: Probe, run: Meter) -> Reading:
            run.enter("query")
            if revoked:
                raise PermissionError("private")
            raise ConnectionResetError("private")

        try:
            yield query
        finally:
            clock.tick += 1
            if revoked:
                with pytest.raises(Stopped):
                    w.publish(healthy, BASE)
            else:
                assert not w.publish(healthy, BASE)
            with pytest.raises(Stopped if revoked else Paused):
                w.check()
            closing.append(True)

    runner = Refresh(w, wire, Mock(), clock=clock)
    runner.serve(0, 0, recovery=False)
    assert closing == [True] and runner.failed.is_set() == revoked


def test_new_wire_and_reconciliation_only_after_hide() -> None:
    clock = Clock()
    w = clock.watch()
    rows: list[Sample] = []
    reads: list[int] = []

    @contextmanager
    def factory(n: int, meter: Meter) -> Iterator[Read]:
        clock.tick += 0.25
        meter.enter("authorize")

        def query(probe: Probe, run: Meter) -> Reading:
            reads.append(n)
            run.enter("query")
            if n == 0:
                raise ConnectionResetError("private")
            assert probe.reconcile
            clock.tick += 1.0
            run.enter("rollback")
            runner.halt.set()
            return Reading(BASE, 201, -100, True, True)

        yield query

    runner = Refresh(w, factory, rows.append, clock=clock)
    runner.serve(0, 0, recovery=False)
    with pytest.raises(Paused):
        w.check()
    runner.serve(1, 0, recovery=False)
    assert reads == [0] and not runner.failed.is_set()
    w.masked()
    runner.serve(2, clock.tick, recovery=True)
    w.check()
    assert rows[-1].outcome == "valid" and reads == [0, 2]
    assert "private" not in repr(rows) and ("query", 1000) in rows[-1].timings
    assert w.statistics().resumes == 1


@pytest.mark.parametrize(
    "value",
    [
        Reading(BASE, 0, -9, True, True),
        Reading(BASE, -7, -9, True, True),
        Reading(BASE, 7, 0, True, True),
        Reading(BASE, 7, True, True, True),
        Reading(BASE, 7, 1 << 31, True, True),
        Reading(BASE, 7, -(1 << 31) - 1, True, True),
        Reading(BASE, 7, 9, False, True),
        Reading(BASE, 7, 9, True, False),
    ],
)
def test_connection_must_be_independent_and_closed(value: Reading) -> None:
    w = Clock().watch()

    @contextmanager
    def invalid(n: int, meter: Meter) -> Iterator[Read]:
        yield lambda *_: value

    runner = Refresh(w, invalid, Mock())
    runner.serve(0, 0, recovery=False)
    assert runner.failed.is_set()
    with pytest.raises(Stopped):
        w.check()


def test_real_scheduler_recovers_twice_without_replaying_work() -> None:
    started = monotonic()
    w = ReviewWatch(BASE, start=started, deadline=started + 300, eligible=lambda: None)
    resumed = Event()
    seen: list[int] = []
    audit: list[Sample] = []

    @contextmanager
    def wire(n: int, meter: Meter) -> Iterator[Read]:
        seen.append(n)
        if not n:
            raise TimeoutError("private")

        def query(probe: Probe, _: Meter) -> Reading:
            if n == 1:
                raise ConnectionAbortedError()
            assert probe.reconcile or resumed.is_set()
            return Reading(BASE, 78, -8, True, True)

        yield query

    def report(sample: Sample) -> None:
        audit.append(sample)
        if sample.outcome == "valid":
            resumed.set()

    with Refresh(w, wire, report).running():
        while not resumed.wait(0.01):
            assert monotonic() - started < 5
            w.supervise()
            w.masked()
    assert seen == [0, 1, 2] and audit[-1].attempts == 2
    assert w.statistics().pauses == w.statistics().resumes == 1
    assert "private" not in repr(audit)


def test_visible_question_hides_and_requires_new_confirmation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tk = MagicMock()
    window = tk.Tk.return_value
    window.winfo_screenheight.return_value = 900
    window.winfo_screenwidth.return_value = 1200
    window.winfo_ismapped.return_value = False
    tk.Canvas.return_value.yview.return_value = (0, 1)
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    clock = Clock()
    w = clock.watch()
    q = common.Question(
        BASE.task,
        {
            "draft": "Fact",
            "classification": "observation",
            "unit_id": "a" * 64,
            "support": ["f"],
        },
        (),
        ({"statement": "Evidence"},),
        Mock(),
        datetime.now(UTC) + timedelta(seconds=30),
        None,
    )
    screen = screen_key(q)
    grant = LocalScope(BASE.rights, q.key, screen, lambda: (BASE.rights, screen))
    project = Mock(side_effect=lambda v: v)

    def run() -> None:
        confirm = tk.ttk.Button.call_args.kwargs["command"]
        beat = window.after.call_args.args[1]
        clock.tick = 16
        confirm()
        assert window.withdraw.call_count == 2
        assert w.restart_needed()
        confirm()
        assert not window.quit.called
        assert w.publish(connected(w, 1), BASE)
        confirm()
        assert not window.quit.called
        beat()
        assert window.deiconify.call_count == 2
        confirm()
        window.quit.assert_called_once()

    window.mainloop.side_effect = run
    assert ask(q, project, scope=grant, watch=w) is not None
    assert project.call_count == 2 and w.statistics().resumes == 1
