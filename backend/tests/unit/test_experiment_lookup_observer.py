"""Rehearse the observed setup and a proposal beyond the first reader's life."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import Connection

from tools import experiment_review_window as window
from tools.experiment_source_timing import SourceInvitation, SourceObserver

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
    assert len(uses) <= 1
