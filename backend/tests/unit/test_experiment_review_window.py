"""The single-use acquisition window must survive setup, never a stale reader."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection
from test_experiment_prefix_decision import _case, _decision

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from tools import experiment_review_window as window
from tools.experiment_reference_claim import Observation
from tools.experiment_reference_operator import Evidence
from tools.experiment_transfer import Transfer

START = datetime(2026, 12, 20, 15, 45, tzinfo=UTC)


@pytest.mark.parametrize("seconds", [60, 90])
def test_independent_source_snapshot_before_signature(seconds: int) -> None:
    end = START + timedelta(seconds=seconds)
    lease = START + timedelta(seconds=180)
    near = end - window.SOURCE_REVIEW_MARGIN
    before = near - timedelta(microseconds=1)
    check = window.source_snapshot
    assert check(START, end, before, lease) == end
    for at in (near, end, end + timedelta(seconds=1)):
        with pytest.raises(TimeoutError):
            check(START, end, at, lease)
    later = near + timedelta(seconds=1)
    next_end = later + timedelta(seconds=seconds)
    previous = (START, end)
    assert check(later, next_end, later, lease, previous=previous) == next_end
    with pytest.raises(TimeoutError, match="continuous"):
        check(later, next_end, end, lease, previous=previous)
    with pytest.raises(TimeoutError, match="continuous"):
        check(START, end, START, lease, previous=previous)
    for stop in (later, later + window.SOURCE_REVIEW_MARGIN):
        with pytest.raises(TimeoutError, match="Insufficient"):
            check(later, next_end, later, stop, previous=previous)
    with pytest.raises(TimeoutError, match="Invalid"):
        check(START, START + timedelta(seconds=91), START, lease)


def test_transfer_must_be_independently_reviewed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = _case(monkeypatch)
    pin = _decision(case, uuid4())
    prior = case[2].prior
    link = Transfer(uuid4(), digest("six receipts"))
    grant = Evidence(pin, pin.key, case[2].suffix.target.trial, link)
    grant.fields()
    for wrong in (
        None,
        Transfer(uuid4(), link.history),
        Transfer(link.previous, digest("other history")),
    ):
        with pytest.raises(PermissionError, match="Unreviewed"):
            Observation(pin, prior.now, prior.until, transfer=wrong).check(
                grant, prior.now
            )
    Observation(pin, prior.now, prior.until, transfer=link).check(grant, prior.now)
    for invalid in (
        Transfer(pin.ticket, link.history),
        Transfer(pin.origin, link.history),
        Transfer(pin.request, link.history),
        Transfer(link.previous, "0" * 64),
    ):
        with pytest.raises(PermissionError):
            invalid.check(pin)


def test_only_reviewed_replacement_changes_registration_clock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = _case(monkeypatch)
    pin = _decision(case, uuid4())
    old = case[2].suffix.target
    assert old.acquisition_seconds == 120 and b"acquisition_seconds" not in old.pack()
    assert case[2].prior.registration.acquisition_seconds == 120
    intent = old.continuation
    assert intent is not None
    fresh = old.model_copy(
        update={"continuation": intent.model_copy(update={"acquisition_seconds": 180})}
    )
    assert fresh.seal != old.seal and fresh.acquisition_seconds == 180
    assert Registration.model_validate_json(fresh.pack()) == fresh
    with pytest.raises(ValueError):
        Registration.model_validate_json(
            fresh.pack().replace(
                b'"acquisition_seconds":180', b'"acquisition_seconds":181'
            )
        )
    bound = pin.model_copy(update={"seal": fresh.seal})
    with pytest.raises(PermissionError):
        Evidence(pin, pin.key, old.trial).check(fresh)
    with pytest.raises(PermissionError):
        Evidence(bound, bound.key, old.trial).check(fresh)
    link = Transfer(uuid4(), digest("independent closure"))
    Evidence(bound, bound.key, old.trial, link).check(fresh)
    assert Registration.model_validate_json(old.pack()) == old


def test_amended_runway_preserves_observer_and_lease_deadlines() -> None:
    assert window.runway(
        0.321, 22, 42, False, acquisition_seconds=180
    ) == pytest.approx((5.815, 37.705, 66.248, 6.815, 70.665))
    for rtt, setup, left in ((0.46, 21, 42), (0.321, 35, 42), (0.321, 22, 31)):
        with pytest.raises(TimeoutError):
            window.runway(rtt, setup, left, False, acquisition_seconds=180)
    end = START + timedelta(seconds=120)
    for age in (45, 104, 105, 121, 180):
        point = window.Pending(START, end, START - timedelta(seconds=age))
        with pytest.raises(TimeoutError):
            point.require(draft=False, deadline=end, lookup_lease=False)

        def check_transfer() -> None:
            point.require(
                draft=False, deadline=end, lookup_lease=False, acquisition_seconds=180
            )

        if age < 105:
            check_transfer()
        else:
            with pytest.raises(TimeoutError):
                check_transfer()


@pytest.mark.parametrize("draft", [False, True])
@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "revoked",
        "stale",
        "late",
        "lost",
        "setup",
        "expired",
        "denied",
        "replaced",
        "delay",
        "rollback",
        "silent",
    ],
)
def test_wait_starts_idle_after_qualification(
    monkeypatch: pytest.MonkeyPatch, draft: bool, fault: str
) -> None:
    # 20s setup + 9s before trigger + 17s to record a proposal + 2s observation.
    # Arrival at the old 48s cutoff previously failed despite a live lease.
    elapsed = 61 if fault == "setup" else 20
    signs: list[datetime] = []
    checks: list[int] = []
    db = Mock(spec=Connection)
    wire = db.connection.driver_connection
    db.invalidated = db.closed = wire.closed = wire.broken = wire.autocommit = False
    db.in_nested_transaction.return_value = False

    def transaction(active: bool) -> None:
        db.in_transaction.return_value = active
        wire.info.transaction_status = (
            TransactionStatus.INTRANS if active else TransactionStatus.IDLE
        )

    transaction(True)

    def rollback() -> None:
        if fault == "rollback":
            advance(24)
        transaction(False)

    db.rollback.side_effect = rollback

    def ready(end: datetime) -> None:
        assert checks == [elapsed]
        assert not db.in_transaction()
        assert wire.info.transaction_status is TransactionStatus.IDLE
        signs.append(end)
        if fault == "replaced":
            db.connection.driver_connection = Mock()

    def resume() -> None:
        assert not db.in_transaction()
        transaction(True)

    def check() -> None:
        if fault == "revoked" and elapsed > 25:
            raise PermissionError

    def verify() -> None:
        assert db.in_transaction()
        checks.append(elapsed)
        if fault == "denied":
            raise PermissionError

    def advance(delay: float) -> None:
        nonlocal elapsed
        elapsed += int(delay)

    def observe() -> window.Pending | None:
        assert signs and checks[-1] == elapsed
        if fault == "lost":
            db.invalidated = True
        if elapsed < 48 or fault == "silent":
            return None
        left = 60 if fault == "stale" else 89
        if draft and fault == "delay":
            left = 74
        if fault == "late":
            advance(20)
        result = window.Pending(
            START + timedelta(seconds=elapsed),
            START + timedelta(seconds=left),
            None if draft else START + timedelta(seconds=29),
        )
        if fault == "delay":
            advance(8 if not draft else 13)
        return result

    monkeypatch.setattr(window, "monotonic", lambda: elapsed)
    monkeypatch.setattr(window, "sleep", advance)

    def run() -> window.Pending:
        return window.wait_ready(
            db,
            draft=draft,
            deadline=START + timedelta(seconds=21 if fault == "expired" else 500),
            authorized_until=START + timedelta(seconds=100),
            current=check,
            resume=resume,
            eligible=verify,
            now=lambda: START + timedelta(seconds=elapsed),
            observe=observe,
            ready=ready,
        )

    if fault == "none":
        assert run().observed == START + timedelta(seconds=48)
        assert db.in_transaction() and len(signs) == 1
        assert signs[0] <= START + timedelta(seconds=68)
    else:
        with pytest.raises((PermissionError, TimeoutError)):
            run()
        assert not db.in_transaction()
        early = {"expired", "setup", "denied", "rollback"}
        assert len(signs) == int(fault not in early)


def test_new_lease_and_source_age_are_separate() -> None:
    deadline = START + timedelta(minutes=3)
    full = START + timedelta(seconds=120)
    assert window.lease_seconds(draft=False, lookup_lease=False) == 120
    assert window.lease_seconds(draft=True, lookup_lease=False) == 60
    for seconds in (60, 61, 120):
        draft = window.Pending(START, START + timedelta(seconds=seconds), None)
        if seconds == 60:
            draft.require(draft=True, deadline=deadline, lookup_lease=False)
        else:
            with pytest.raises(TimeoutError):
                draft.require(draft=True, deadline=deadline, lookup_lease=False)
    for seconds in (60, 61, 119, 120):
        live = START + timedelta(seconds=seconds)
        window.Pending(START, live, START).require(
            draft=False, deadline=deadline, lookup_lease=False
        )
    for late in (
        START,
        START + timedelta(seconds=35),
        full + timedelta(microseconds=1),
    ):
        with pytest.raises(TimeoutError):
            window.Pending(START, late, START).require(
                draft=False, deadline=deadline, lookup_lease=False
            )
    with pytest.raises(TimeoutError):
        window.Pending(START, full, START - timedelta(seconds=45)).require(
            draft=False, deadline=deadline, lookup_lease=False
        )
    with pytest.raises(TimeoutError):
        window.Pending(START, full, START).require(
            draft=False, deadline=START + timedelta(seconds=35), lookup_lease=False
        )


def test_runway_retains_source_and_handoff_reserves() -> None:
    poll, sign, lease, readback, source = window.runway(0.321, 22, 42, False)
    assert (poll, sign, lease, readback, source) == pytest.approx(
        (5.815, 37.705, 66.248, 6.815, 10.665)
    )
    assert window.runway(0.321, 22, 42, True)[2] == pytest.approx(6.248)
    # A longer worker lease cannot save an acquisition with a late seal.
    for rtt, setup, remaining, draft in (
        (0.39, 22, 42, False),
        (0.46, 21, 42, False),
        (0.321, 35, 42, False),
        (0.321, 22, 31, False),
        (0.321, 35, 41, True),
        (0.61, 19, 42, True),
        (float("nan"), 22, 42, False),
    ):
        with pytest.raises(TimeoutError):
            window.runway(rtt, setup, remaining, draft)


@pytest.mark.parametrize("age", [-1, 45, 119, 120, 121])
def test_insufficient_time_for_readback_never_extends_source_clock(age: int) -> None:
    finish = START + timedelta(seconds=60)
    point = window.Pending(START, finish, START - timedelta(seconds=age))
    with pytest.raises(TimeoutError):
        point.require(draft=False, deadline=finish, lookup_lease=False)
    with pytest.raises(TimeoutError):
        point.require(draft=True, deadline=finish, lookup_lease=False)


def _reader() -> Mock:
    db = Mock(spec=Connection)
    wire = db.connection.driver_connection
    db.invalidated = db.closed = wire.closed = wire.broken = wire.autocommit = False
    db.in_nested_transaction.return_value = False

    def active(value: bool) -> None:
        db.in_transaction.return_value = value
        wire.info.transaction_status = (
            TransactionStatus.INTRANS if value else TransactionStatus.IDLE
        )

    active(True)
    db.rollback.side_effect = lambda: active(False)
    return db


def test_clock_read_does_not_extend_the_announced_wait(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The database samples UTC near the end of a slow initial clock query.
    db = _reader()
    ticks = Mock(return_value=0.0)
    monkeypatch.setattr(window, "monotonic", ticks)

    def clock() -> datetime:
        ticks.return_value = 2.5
        return START + timedelta(seconds=2.5)

    class StopAfterSignal(Exception):
        pass

    announce = Mock(side_effect=StopAfterSignal)
    with pytest.raises(StopAfterSignal):
        window.wait_ready(
            db,
            draft=True,
            deadline=START + timedelta(hours=1),
            authorized_until=START + timedelta(seconds=100),
            current=lambda: None,
            resume=Mock(side_effect=AssertionError),
            eligible=lambda: None,
            now=clock,
            observe=Mock(side_effect=AssertionError),
            ready=announce,
        )
    announce.assert_called_once_with(START + timedelta(seconds=42))


def test_review_failure_survives_secondary_rollback_failure() -> None:
    db = _reader()
    db.rollback.side_effect = OSError("synthetic cleanup failure")
    announce = Mock(side_effect=AssertionError)
    with pytest.raises(PermissionError) as caught:
        window.wait_ready(
            db,
            draft=True,
            deadline=START + timedelta(hours=1),
            authorized_until=START + timedelta(seconds=100),
            current=lambda: None,
            resume=Mock(side_effect=AssertionError),
            eligible=Mock(side_effect=PermissionError("qualification failed")),
            now=lambda: START,
            observe=Mock(side_effect=AssertionError),
            ready=announce,
        )
    assert caught.value.__notes__ == ["Observer rollback unconfirmed."]
    db.rollback.assert_called_once_with()
    db.invalidate.assert_called_once_with()
    assert announce.call_count == 0


@pytest.mark.parametrize("before_signal", [True, False])
def test_failed_rollback_never_retries_or_reuses_reader(before_signal: bool) -> None:
    db = _reader()
    rollback = db.rollback.side_effect
    failure = ConnectionError("synthetic interruption")
    db.rollback.side_effect = failure if before_signal else rollback
    announce = Mock()

    def resume() -> None:
        db.in_transaction.return_value = True
        db.connection.driver_connection.info.transaction_status = (
            TransactionStatus.INTRANS
        )
        db.rollback.side_effect = failure

    with pytest.raises(ConnectionError) as caught:
        window.wait_ready(
            db,
            draft=True,
            deadline=START + timedelta(hours=1),
            authorized_until=START + timedelta(seconds=100),
            current=lambda: None,
            resume=resume,
            eligible=lambda: None,
            now=lambda: START,
            observe=lambda: None,
            ready=announce,
        )
    assert caught.value is failure
    assert caught.value.__notes__ == ["Observer rollback unconfirmed."]
    assert announce.call_count == int(not before_signal)
    assert db.rollback.call_count == (1 if before_signal else 2)
    db.invalidate.assert_called_once_with()


def test_draft_timing_intersects_two_live_snapshots(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tick = 100.0
    utc = START
    guard = Mock(name="current")
    scope = digest("ticket, lane, generation and head")
    readers: list[window.DraftTiming] = []
    cutoff: list[datetime] = []
    monkeypatch.setattr(window, "monotonic", lambda: tick)

    def launch(
        *reports: window.DraftTiming, work: float = 25.122620, gap: float = 3
    ) -> datetime:
        return window.draft_launch_before(
            reports,
            scope=scope,
            current=guard,
            now=lambda: utc,
            worker_seconds=work,
            handoff_seconds=gap,
        )

    class Observed(Exception):
        pass

    def observe(pid: int, lag: float) -> None:
        db = _reader()
        db.connection.driver_connection.info.backend_pid = pid

        def signal(sample: window.DraftTiming) -> None:
            nonlocal tick, utc
            assert not db.in_transaction()
            readers.append(sample)
            if pid == 101:
                with pytest.raises(PermissionError):
                    launch(sample)
                tick += 0.5
                utc += timedelta(seconds=0.5)
                observe(-101, 0.4)
                pytest.fail("second reader failed to stop the synthetic handoff")
            one, two = readers
            assert (one.backend, two.backend) == (101, -101)
            assert one.stop == 142 and two.stop == 142.5
            cutoff.append(launch(one, two))
            assert cutoff[0] == launch(two, one)
            for tag in (1, -1, -(1 << 31), (1 << 31) - 1):
                assert cutoff[0] == launch(one, replace(two, backend=tag))
            with pytest.raises(PermissionError):
                launch(replace(one, backend=two.backend), two)
            assert cutoff[0] == launch(one, two, work=0, gap=0)
            # A longer measured task and late handoff cannot use the same budget.
            for slow in ({"work": 31.0}, {"gap": 18.0}):
                with pytest.raises(TimeoutError):
                    launch(one, two, **slow)
            for changed in (
                replace(two, scope=digest("different head")),
                replace(two, backend=one.backend),
                replace(two, backend=0),
                replace(two, backend=True),
                replace(two, backend=-(1 << 31) - 1),
                replace(two, backend=1 << 31),
                replace(two, rtt=float("nan")),
                replace(two, stop=float("inf")),
            ):
                with pytest.raises(PermissionError):
                    launch(one, changed)
            guard.side_effect = [None, PermissionError]
            with pytest.raises(PermissionError):
                launch(one, two)
            guard.side_effect = None
            # Either clock can independently end eligibility.
            with pytest.raises(TimeoutError):
                launch(one, replace(two, until=START + timedelta(seconds=34)))
            # Exactly four seconds of launch margin is insufficient.
            utc = START + timedelta(seconds=1.6)
            with pytest.raises(TimeoutError):
                launch(one, two)
            tick = 118.0
            with pytest.raises(TimeoutError):
                launch(one, two)
            raise Observed

        window.wait_ready(
            db,
            draft=True,
            deadline=START + timedelta(hours=1),
            authorized_until=START + timedelta(seconds=100),
            current=lambda: None,
            resume=Mock(side_effect=AssertionError),
            eligible=lambda: None,
            now=lambda: utc,
            observe=Mock(side_effect=AssertionError),
            ready=window.DraftObserver(scope, 80, lambda: lag, signal),
        )

    with pytest.raises(Observed):
        observe(101, 0.321)
    assert cutoff == [START + timedelta(seconds=5.6)]
    assert all(item.finished.is_set() for item in readers)
    tick = 101
    with pytest.raises(PermissionError):
        launch(*readers)
