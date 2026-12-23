"""Rehearse the observed setup and a proposal beyond the first reader's life."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest
from sqlalchemy import Connection

from game_market_intel.storage.postgresql.source_lease_catalog import CONTRACT
from tools import experiment_review_window as window
from tools.experiment_source_probe import SourceProbe
from tools.experiment_source_timing import (
    SourceInvitation,
    SourceObserver,
    SourceTiming,
)

if TYPE_CHECKING:
    from test_experiment_source_timing import PIN, SCOPE, START, _reader
else:
    from tests.unit.test_experiment_source_timing import PIN, SCOPE, START, _reader


@pytest.mark.parametrize(
    "fault",
    [
        "early",
        "slow",
        "absent",
        "same",
        "expired",
        "late",
        "revoked",
        "repeat",
        "short_lease",
        "short_parent",
        "overrun",
    ],
)
def test_sc150_relay(monkeypatch: pytest.MonkeyPatch, fault: str) -> None:
    first = _reader(301)
    second = _reader(301 if fault == "same" else 302)
    final = _reader(302 if fault == "repeat" else 303)
    elapsed = 24.826
    trigger: list[float] = []
    uses: list[int] = []
    calls: list[int] = []
    origin = 30.0
    proposed = origin + (32 if fault == "early" else 67)

    def after(seconds: float) -> datetime:
        return START + timedelta(seconds=seconds)

    def advance(delta: float) -> None:
        nonlocal elapsed
        elapsed += delta

    monkeypatch.setattr(window, "monotonic", lambda: elapsed)
    monkeypatch.setattr(window, "sleep", advance)

    def signal(invite: SourceInvitation) -> None:
        assert not trigger
        plan = invite.claim(SCOPE)
        trigger.append(elapsed)
        assert after(origin) < plan.trigger_before
        assert plan.poll_until >= after(origin + 68 + plan.poll_seconds)
        assert plan.poll_until <= after(elapsed + 82)

    def relay() -> window.PollReader:
        assert not first.in_transaction()
        uses.append(1)
        assert trigger[0] + 24.826 < elapsed < 82
        if fault == "late":
            advance(50)
        first.closed = True
        return window.PollReader(
            second,
            trigger[0],
            after(trigger[0] + (60 if fault == "expired" else 99)),
            second.begin,
        )

    def check(reader: Connection) -> None:
        assert reader.in_transaction()
        if reader is second and fault == "revoked":
            raise PermissionError("Stopped.")

    def observe(reader: Connection) -> window.SourcePoint | None:
        check(reader)
        if reader is first:
            assert elapsed < 82
        if reader is not final:
            advance(4.0)
            if elapsed < proposed:
                return None
        wire = reader.connection.driver_connection
        assert wire is not None
        calls.append(wire.info.backend_pid)
        # A renewed lease just before slot 47, never from the original trigger.
        lease = proposed + (60 if fault == "short_lease" else 80)
        return window.SourcePoint(
            SCOPE, PIN, window.Pending(after(elapsed), after(lease), after(origin + 15))
        )

    @contextmanager
    def fresh() -> Iterator[tuple[Connection, datetime]]:
        assert not first.in_transaction()
        if uses:
            assert not second.in_transaction()
        begin = elapsed
        advance(24.826)
        yield final, after(begin + 99)

    def run() -> None:
        observer = SourceObserver(
            0,
            0.319,
            SCOPE,
            signal,
            lookup_retry=True,
            collection=62 if fault == "overrun" else 52,
        )
        with window.source_review(
            first,
            observer=observer,
            deadline=after(159 if fault == "short_parent" else 3600),
            authorized_until=after(99.5),
            current=lambda: None,
            resume=first.begin,
            eligible=check,
            clock=lambda _: after(elapsed),
            observe=observe,
            fresh=fresh,
            relay=relay if fault != "absent" else None,
        ) as receipt:
            assert receipt is final and len(calls) == 2

    if fault in ("early", "slow"):
        run()
        assert calls == [301 if fault == "early" else 302, 303]
        assert len(uses) == int(fault == "slow")
    else:
        with pytest.raises((PermissionError, TimeoutError)):
            run()
    assert len(trigger) == int(fault not in ("absent", "short_parent", "overrun"))
    assert len(uses) <= len(trigger)


@pytest.mark.parametrize("setup", [22.0, 24.826])
def test_strategy_schedule_and_scope(setup: float) -> None:
    observer = SourceObserver(
        0,
        0.319,
        SCOPE,
        lambda _: None,
        collection=33,
        lookup_retry=True,
        lookup_lease=True,
        strategy=True,
    )
    now = START + timedelta(seconds=setup)

    def schedule(
        item: SourceObserver, *, age: float = setup, left: float = 600
    ) -> SourceTiming:
        return item.schedule(
            tick=age,
            now=now,
            deadline=now + timedelta(seconds=left),
            authorized_until=START + timedelta(seconds=100),
        )

    plan = schedule(observer)
    assert plan == schedule(replace(observer, collection=75))
    inherited = replace(observer, reviews_only=True)
    fewer = schedule(inherited)
    assert fewer == schedule(replace(inherited, collection=49))
    assert (fewer.trigger_before - now).total_seconds() == pytest.approx(31.864)
    assert fewer.poll_until == plan.poll_until
    assert schedule(replace(inherited, collection=75)) == plan
    with pytest.raises(TimeoutError):
        schedule(replace(inherited, strategy=False))
    assert plan.relay_delay == 21 and plan.fresh_delay == 57
    assert plan.poll_until == now + timedelta(seconds=103)
    # 16s trigger, 12s history, 14s store, 44s reviews, 5s proposal, one poll.
    assert (plan.poll_until - plan.trigger_before).total_seconds() == pytest.approx(
        16 + 12 + 14 + 44 + 5 + 6.136
    )
    assert plan.trigger_before > now + timedelta(seconds=4)
    assert plan.handoff_seconds == pytest.approx(6.815)
    assert plan.refresh_seconds == setup + 2
    tail = plan.review_seconds + plan.readback_seconds + plan.seal_seconds
    # First dispatch may be immediate. No 16s dispatch credit against source age.
    assert max(57 + setup + 2, 75 + 6.136) + plan.handoff_seconds + tail < 180
    for changed in (
        replace(observer, lookup_retry=False),
        replace(observer, lookup_lease=False),
        replace(observer, dispatch=19),
        replace(observer, collection=78),
        # At 360ms the 22s setup still fits acquisition time, but the
        # warmed reader would be 102.2s old at the last signing check.
        replace(observer, rtt=0.36),
        replace(observer, rtt=0.49),
    ):
        with pytest.raises(TimeoutError):
            schedule(changed)
    with pytest.raises(TimeoutError):
        schedule(observer, age=27)
    with pytest.raises(TimeoutError):
        schedule(observer, left=180)

    lease = now + timedelta(seconds=180)
    # Cold preparation still costs its full duration for an early proposal.
    with pytest.raises(TimeoutError):
        plan.require(
            now,
            first=now,
            lease=now + timedelta(seconds=65),
            deadline=lease,
            refreshed=False,
        )
    # A late proposal gets no credit for restarting the first source clock.
    with pytest.raises(TimeoutError):
        plan.require(
            now + timedelta(seconds=98),
            first=now,
            lease=lease,
            deadline=lease,
            refreshed=False,
        )


def test_only_new_collection_may_use_longer_lease() -> None:
    deadline = START + timedelta(seconds=300)
    point = window.Pending(START, START + timedelta(seconds=180), START)
    point.require(
        draft=False, deadline=deadline, lookup_lease=True, acquisition_seconds=180
    )
    for old, duration, excess in ((True, 180, 0), (False, 120, 0), (False, 180, 1)):
        with pytest.raises(TimeoutError):
            replace(point, lease=point.lease + timedelta(microseconds=excess)).require(
                draft=False,
                deadline=deadline,
                lookup_lease=not old,
                acquisition_seconds=duration,
            )
    with pytest.raises(PermissionError):
        replace(point, first=None).require(
            draft=True, deadline=deadline, lookup_lease=True, acquisition_seconds=180
        )
    assert window.lease_seconds(draft=True, lookup_lease=False) == 60
    assert window.lease_seconds(draft=False, lookup_lease=False) == 120
    assert window.lease_seconds(draft=False, lookup_lease=True) == 180


def test_4411_legacy_limit_refuses_every_longer_valid_source_lease() -> None:
    from inspect import signature

    deadline = START + timedelta(seconds=300)
    point = window.Pending(START, deadline, START)
    with pytest.raises(TypeError, match="lookup_lease"):
        signature(window.lease_seconds).bind(draft=False)
    with pytest.raises(TypeError, match="lookup_lease"):
        signature(point.require).bind(draft=False, deadline=deadline)
    for remaining in range(121, 181):
        current = replace(point, lease=START + timedelta(seconds=remaining))
        with pytest.raises(TimeoutError):
            current.require(
                draft=False,
                deadline=deadline,
                lookup_lease=False,
                acquisition_seconds=180,
            )
        current.require(
            draft=False, deadline=deadline, lookup_lease=True, acquisition_seconds=180
        )
        with pytest.raises(TimeoutError, match="acquisition"):
            replace(current, first=START - timedelta(seconds=105)).require(
                draft=False,
                deadline=deadline,
                lookup_lease=True,
                acquisition_seconds=180,
            )


@pytest.mark.parametrize(
    ("setup", "fault"),
    [
        (22.0, "full"),
        (24.826, "full"),
        (24.826, "early"),
        (24.826, "immediate"),
        (24.826, "root"),
        (24.826, "phase"),
        (24.826, "late_relay"),
        (24.826, "old_lease"),
        (24.826, "expired"),
        (24.826, "same_pid"),
        (24.826, "wrong_refresh"),
        (24.826, "missing_clock"),
        (24.826, "stale_clock"),
        (24.826, "slow_refresh"),
        (24.826, "short_reader"),
        (24.826, "revoked"),
    ],
)
def test_sc151_handoff(
    monkeypatch: pytest.MonkeyPatch, setup: float, fault: str
) -> None:
    first, second = _reader(401), _reader(402)
    final = _reader(402 if fault == "same_pid" else 403)
    strategy = fault != "root"
    elapsed = setup
    scheduled: list[SourceTiming] = []
    active: list[int] = []
    sent = setup + (0 if fault in ("early", "immediate") else 21)
    age = 26 if fault == "early" else (75 if strategy else 52)
    proposed = sent + age

    def after(seconds: float) -> datetime:
        return START + timedelta(seconds=seconds)

    def advance(delta: float) -> None:
        nonlocal elapsed
        elapsed += delta

    monkeypatch.setattr(window, "monotonic", lambda: elapsed)
    monkeypatch.setattr(window, "sleep", advance)

    def signal(invite: SourceInvitation) -> None:
        assert invite.signalled_at == elapsed == setup and not scheduled
        plan = invite.claim(SCOPE)
        assert plan.trigger_before > after(setup + 5)
        assert plan.poll_until > after(proposed + plan.poll_seconds)
        scheduled.append(plan)

    def relay() -> window.PollReader:
        assert not first.in_transaction() and elapsed < 82
        begin = setup + scheduled[0].relay_delay
        advance(max(0, begin + setup - elapsed))
        if fault == "late_relay":
            advance(12)
        active.append(402)
        return window.PollReader(second, begin, after(begin + 100), second.begin)

    def eligible(reader: Connection) -> None:
        assert reader.in_transaction()
        if reader is final:
            if fault == "revoked":
                raise PermissionError("Revoked")
            advance(2)
        elif reader is second:
            advance(0.319)

    def probe(reader: Connection) -> window.SourcePoint | None:
        if reader is final:
            advance(4.815)
        else:
            advance(4.4)
            if elapsed < proposed:
                return None
        wire = reader.connection.driver_connection
        assert wire is not None
        active.append(wire.info.backend_pid)
        # Never extend a shorter actual lease to its policy ceiling.
        lease = proposed + (35 if fault == "expired" else 130)
        wrong = (reader is final and fault == "wrong_refresh") or fault == "phase"
        return window.SourcePoint(
            SCOPE,
            PIN,
            window.Pending(after(elapsed), after(lease), after(sent)),
            lookup_lease=fault != "old_lease",
            strategy=strategy and not wrong,
        )

    @contextmanager
    def fresh() -> Iterator[window.FreshReader]:
        assert not first.in_transaction()
        plan = scheduled[0]
        if plan.fresh_delay is None:
            assert not strategy
            advance(setup)
            yield final, after(elapsed - setup + 100)
            return
        begin = min(elapsed, setup + plan.fresh_delay)
        advance(max(0, begin + setup - elapsed))
        if fault == "slow_refresh":
            advance(45)
        until = after(begin + (60 if fault == "short_reader" else 100))
        if fault == "missing_clock":
            yield final, until
        else:
            yield final, until, 0 if fault == "stale_clock" else begin

    def run() -> None:
        observer = SourceObserver(
            0,
            0.319,
            SCOPE,
            signal,
            lookup_retry=True,
            lookup_lease=True,
            strategy=strategy,
        )
        with window.source_review(
            first,
            observer=observer,
            deadline=after(800),
            authorized_until=after(100),
            current=lambda: None,
            resume=first.begin,
            eligible=eligible,
            clock=lambda _: after(elapsed),
            observe=probe,
            fresh=fresh,
            relay=relay,
            lease_check=Mock(spec=SourceProbe, catalog=CONTRACT, observe=probe),
        ) as verified:
            assert verified is final
            plan = scheduled[0]
            advance(plan.review_seconds)
            assert elapsed < proposed + 130
            advance(plan.readback_seconds + plan.seal_seconds)
            assert elapsed < sent + 180

    if fault in ("early", "full", "immediate", "root"):
        run()
        assert active == ([401, 403] if fault == "early" else [402, 402, 403])
    else:
        with pytest.raises((PermissionError, TimeoutError)):
            run()
    assert len(scheduled) == 1
