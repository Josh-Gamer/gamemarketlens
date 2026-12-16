"""SC133 scheduler protocol only. Scripted SQL replies, no database or live clock."""

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, Mock, patch

import pytest
from pydantic import ValidationError
from sqlalchemy.engine import Connection, Engine

from game_market_intel.storage.postgresql import disposition_schedule as schedule

_THREAD = "game_market_intel.storage.postgresql.private_visual_expiry.threading.Thread"
_ORIGIN = datetime(2026, 1, 1, tzinfo=UTC)
_DAY = timedelta(days=1)
_SECOND = timedelta(seconds=1)
_NOW = _ORIGIN + 90 * _DAY + _SECOND
_STATUS = "SELECT gmi.provider_disposition_status()::text"
_APPLY = "SELECT gmi.provider_disposition_due(%s,%s)"
_LIMITS = ["SET LOCAL statement_timeout = '2s'", "SET LOCAL lock_timeout = '250ms'"]
_READ = ("SET TRANSACTION READ ONLY", *_LIMITS, _STATUS)
_WRITE = (*_LIMITS, _STATUS, _APPLY)


def status(
    at: datetime = _NOW,
    *,
    entries: int = 1,
    mark: str = "a",
    due: bool = True,
    held: bool = False,
    node: datetime | None = _NOW - _SECOND,
) -> str:
    return json.dumps(
        {
            "at": at.isoformat(),
            "entries": entries,
            "watermark": mark * 64,
            "due": due,
            "held": held,
            "next_at": node.isoformat() if node else None,
        }
    )


def link(row: str, count: object = None, mark: object = "b" * 64) -> MagicMock:
    connection = MagicMock(spec=Connection)
    connection.__enter__.return_value = connection

    def execute(sql: str, *args: object) -> Mock:
        assert sql in {*_READ, _APPLY}
        if sql == _APPLY:
            prior = json.loads(row)
            assert args == ((prior["watermark"], datetime.fromisoformat(prior["at"])),)
        else:
            assert not args
        result = Mock()
        ack = {"written": count, "watermark": mark}
        result.scalar_one.return_value = row if sql == _STATUS else ack
        return result

    connection.exec_driver_sql.side_effect = execute
    return connection


def pool(*links: MagicMock) -> MagicMock:
    engine = MagicMock(spec=Engine)
    engine.connect.side_effect = links
    return engine


def check(c: MagicMock, expected: tuple[str, ...] = _READ) -> None:
    assert [c.args[0] for c in c.exec_driver_sql.call_args_list] == list(expected)
    assert c.begin.call_count == int(expected != _READ)
    c.__exit__.assert_called_once()


def scan(engine: Engine, now: datetime = _NOW) -> float:
    with patch.object(schedule, "datetime") as clock:
        clock.now.return_value = now
        return schedule.reconcile(engine)


@pytest.mark.parametrize(
    ("node", "held", "delay"),
    [
        (None, False, 21600),  # No active mandate.
        (_NOW + _DAY, False, 21600),
        (_NOW + 40 * _SECOND, False, 41),
        (_NOW, False, 1),  # No write during the safety margin.
        (_NOW - _SECOND, True, 900),
        (_NOW + 5 * _SECOND, True, 6),
        (None, True, 900),
    ],
)
def test_wait_without_write(node: datetime | None, held: bool, delay: int) -> None:
    first = link(status(entries=0, due=False, held=held, node=node))
    assert scan(pool(first)) == delay
    check(first)


@pytest.mark.parametrize("day,prior,count", [(60, 0, 1), (90, 1, 1), (95, 0, 4)])
def test_due_and_catch_up_use_new_read_connection(
    day: int, prior: int, count: int
) -> None:
    now = _ORIGIN + day * _DAY + _SECOND
    node = _ORIGIN + (60 if prior == 0 else 90) * _DAY
    later = _ORIGIN + 90 * _DAY if day == 60 else None
    row = status(now, entries=prior, node=node)
    first, writer = link(row), link(row, count)
    after = link(status(now, entries=prior + count, mark="b", due=False, node=later))

    def readback() -> MagicMock:
        first.__exit__.assert_called_once()
        writer.begin.return_value.__exit__.assert_called_once_with(None, None, None)
        writer.__exit__.assert_not_called()
        return after

    after.__enter__.side_effect = readback
    assert scan(pool(first, writer, after), now) == 21600
    check(first)
    check(writer, _WRITE)
    check(after)


@pytest.mark.parametrize(
    "changed",
    [
        status(mark="b", due=False, node=None),  # Revoked.
        status(mark="b"),  # Another observation changed while still due.
        status(due=False, held=True),
    ],
)
def test_revalidate_before_write(changed: str) -> None:
    before, ready = link(status()), link(changed)
    assert scan(pool(before, ready)) == 1
    check(before)
    check(ready, _WRITE[:-1])


@pytest.mark.parametrize(
    "changed",
    [status(entries=0), status(_NOW - _SECOND, node=_NOW - 2 * _SECOND)],
)
def test_clock_or_history_must_not_regress(changed: str) -> None:
    writer = link(changed)
    with pytest.raises(RuntimeError, match="clock or history changed"):
        scan(pool(link(status()), writer))
    check(writer, _WRITE[:-1])


@pytest.mark.parametrize(
    "row",
    [
        status(_NOW - 2 * _SECOND, due=False),
        status(_NOW + 2 * _SECOND),
        status(node=_NOW),
        status(node=None),
    ],
)
def test_untrusted_clock_or_deadline(row: str) -> None:
    first = link(row)
    with pytest.raises(RuntimeError, match="Unverified disposition clock"):
        scan(pool(first))
    check(first)


@pytest.mark.parametrize("row", [status(mark="z"), status(entries=5), "{}"])
def test_bad_status_cannot_trigger_a_write(row: str) -> None:
    first = link(row)
    with pytest.raises(ValidationError):
        scan(pool(first))
    check(first)


@pytest.mark.parametrize("proof", [None, 1, "x" * 64, "b" * 63, "a" * 64])
def test_bad_proof_rolls_back(proof: object) -> None:
    writer = link(status(), 1, proof)
    with pytest.raises(RuntimeError, match="Invalid disposition proof"):
        scan(pool(link(status()), writer))
    check(writer, _WRITE)
    assert writer.begin.return_value.__exit__.call_args.args[0] is RuntimeError


def test_initial_reconciliation_is_bounded() -> None:
    empty = status(due=False, entries=0, node=None)
    engine = pool(*(link(empty) for _ in range(7)))
    with patch(_THREAD), patch.object(schedule, "datetime") as clock:
        clock.now.return_value = _NOW
        worker = schedule.DispositionSchedule(engine)
        assert [worker._scan() for _ in range(7)] == [600] * 6 + [21600]
        worker.close()


@pytest.mark.parametrize("count", [True, -1, 4, "1"])
def test_invalid_write_count_rolls_back(count: object) -> None:
    writer = link(status(), count)
    with pytest.raises(RuntimeError, match="Invalid disposition count"):
        scan(pool(link(status()), writer))
    check(writer, _WRITE)
    assert writer.begin.return_value.__exit__.call_args.args[0] is RuntimeError


@pytest.mark.parametrize(
    "result",
    [
        status(entries=1, mark="b"),
        status(entries=2, due=False, node=None),
        status(entries=2, mark="c", due=False, node=None),
        status(entries=3, mark="b", due=False, node=None),
        status(_NOW - _SECOND, entries=2, mark="b", due=False, node=None),
    ],
)
def test_readback_does_not_confirm_a_mismatch(result: str) -> None:
    writer, after = link(status(), 1), link(result)
    with pytest.raises(RuntimeError, match="Disposition commit unconfirmed"):
        scan(pool(link(status()), writer, after))
    check(writer, _WRITE)
    check(after)


def test_lost_commit_restart_reads_first(caplog: pytest.LogCaptureFixture) -> None:
    before, writer = link(status()), link(status(), 1)
    writer.begin.return_value.__exit__.side_effect = ConnectionError("PRIVATE-MARK")
    durable = link(status(entries=2, mark="b", due=False, node=None))
    delays: list[float] = []

    def boot(engine: Engine) -> None:
        with patch(_THREAD) as thread, patch.object(schedule, "datetime") as clock:
            clock.now.return_value = _NOW
            worker = schedule.DispositionSchedule(engine)
            thread.return_value.start.assert_called_once_with()

            def wait(predicate: object, *, timeout: float) -> bool:
                delays.append(timeout)
                worker._closed = True
                return True

            with patch.object(worker._condition, "wait_for", side_effect=wait):
                worker._run()
            worker.close()

    initial, restarted = pool(before, writer), pool(durable)
    boot(initial)
    assert "internal review outcome unknown. Recheck in 60 seconds." in caplog.text
    assert "PRIVATE-MARK" not in caplog.text
    assert initial.connect.call_count == 2
    boot(restarted)
    restarted.connect.assert_called_once_with()
    assert delays == [60, 21600]
    check(before)
    check(writer, _WRITE)
    check(durable)
