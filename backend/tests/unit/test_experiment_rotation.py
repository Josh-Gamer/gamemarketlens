"""SC143. A reader's age never determines the outcome of a human decision."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from psycopg.pq import TransactionStatus

from tools.experiment_monitor import IndependentRead
from tools.experiment_observation import Paused, Stopped
from tools.experiment_refresh import Meter, Read, Refresh, Sample

if TYPE_CHECKING:
    from test_experiment_observation import BASE, Clock, connected
else:
    from tests.unit.test_experiment_observation import BASE, Clock, connected


@pytest.mark.parametrize(
    "fault",
    [
        "cross",
        "during_wait",
        "no_other",
        "revoked",
        "active",
        "unknown",
        "broken",
        "changed",
        "unclassified",
        "interrupted",
        "rollback",
        "begun",
    ],
)
def test_rotation_at_last_idle_check(
    fault: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Clock()
    watch = clock.watch()
    log: list[Sample] = []
    c = MagicMock(closed=False, invalidated=False)
    wire = c.connection.driver_connection
    wire.autocommit = wire.closed = wire.broken = False
    wire.info.backend_pid = 12
    c.in_nested_transaction.return_value = False
    c.execute.return_value.one.return_value = (
        11,
        datetime.now(UTC),
        False,
        "on",
        "repeatable read",
        timedelta(seconds=10),
        timedelta(seconds=70),
        "a" * 64,
    )

    def idle() -> None:
        c.in_transaction.return_value = False
        wire.info.transaction_status = TransactionStatus.IDLE

    def rollback() -> None:
        if fault == "rollback":
            raise RuntimeError("private")
        idle()

    idle()
    c.rollback.side_effect = rollback
    calls = 0

    def start(_: object) -> None:
        nonlocal calls
        calls += 1
        c.in_transaction.return_value = True
        wire.info.transaction_status = TransactionStatus.INTRANS
        if fault == "begun":
            raise AssertionError("private")
        clock.tick += 3.8493

    def current() -> None:
        if clock.tick >= 81.98:
            if fault == "cross":
                assert round(clock.tick, 3) == 81.986
            clock.tick += 0.063
            if fault == "revoked":
                clock.revoked = True
            if fault == "broken":
                wire.broken = True
            if fault == "active":
                c.in_transaction.return_value = True
            if fault == "unknown":
                wire.info.transaction_status = TransactionStatus.UNKNOWN
            if fault == "changed":
                c.connection.driver_connection = MagicMock()
            if fault == "unclassified":
                raise RuntimeError("private")
        clock.verify()

    @contextmanager
    def open_wire(n: int, meter: Meter) -> Iterator[Read]:
        yield IndependentRead(
            c, start, MagicMock(), {}, lambda *_: BASE, policy=watch.policy
        ).rotating(current)

    def wait(seconds: float) -> bool:
        if fault == "interrupted":
            raise InterruptedError("private")
        clock.tick += seconds
        if clock.tick >= 81.98:
            if fault != "no_other":
                assert watch.publish(connected(watch, 10), BASE)
            if fault == "during_wait":
                clock.tick = 82
        return False

    refresh = Refresh(watch, open_wire, log.append, clock=clock)
    monkeypatch.setattr(refresh.halt, "wait", wait)
    refresh.serve(9, 0, recovery=False)
    last = log[-1]
    assert calls == (1 if fault in ("interrupted", "rollback", "begun") else 20)
    assert not c.commit.called and "private" not in repr(log)
    if fault in ("cross", "during_wait", "no_other"):
        assert last.outcome == "idle_rotation" and last.transaction_state == "idle"
        assert last.rotation_remaining_ms == (-63 if fault == "during_wait" else -49)
        assert last.other_witnesses == int(fault != "no_other")
        assert c.rollback.call_count == calls
        if fault != "no_other":
            watch.check()
            assert watch.statistics().pauses == 0
            return
    elif fault == "interrupted":
        assert last.fault == "wait_interrupted"
        assert last.transaction_state == "rolled_back"
    elif fault == "broken":
        assert last.fault == "transient_read"
    else:
        assert refresh.failed.is_set() and last.protection == "stopped"
        if fault == "rollback":
            assert last.transaction_state == "rollback_unconfirmed"
        if fault == "begun":
            assert last.transaction_state == "start_unconfirmed"
        with pytest.raises(Stopped):
            watch.check()
        return
    assert not refresh.failed.is_set()
    with pytest.raises(Paused):
        watch.check()
    watch.masked()
    fresh = connected(watch, 11)
    assert fresh.reconcile and watch.publish(fresh, BASE)
    watch.check()
    assert watch.statistics().resumes == 1
    assert c.rollback.call_count == calls


def test_total_loss_and_late_replies_cannot_restore_a_changed_scope() -> None:
    clock = Clock()
    watch = clock.watch()
    first, second = connected(watch, 1), connected(watch, 2)
    watch.disconnect(first.reader)
    watch.disconnect(second.reader)
    assert watch.statistics().pauses == 1
    watch.masked()
    with pytest.raises(Stopped):
        watch.publish(second, BASE)
    with pytest.raises(Stopped):
        connected(watch, 3)
