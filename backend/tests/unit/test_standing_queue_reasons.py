"""Only finite diagnostic labels leave the local queue and receiver."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest

from tools.database_diagnostics import Denied
from tools.standing_inventory import Unobserved
from tools.standing_queue import queue_cause, queue_failure, receive
from tools.standing_session import Intake, ReceiverStopped, Session

if TYPE_CHECKING:
    from test_standing_control import Rig
    from test_standing_inventory import KEY
    from test_standing_queue import setup
    from test_standing_session import scheduler
else:
    from tests.unit.test_standing_control import Rig
    from tests.unit.test_standing_inventory import KEY
    from tests.unit.test_standing_queue import setup
    from tests.unit.test_standing_session import scheduler


@pytest.mark.parametrize(
    ("kind", "code", "field"),
    [
        (Denied, "access_ticket_reserve", "code"),
        (TimeoutError, "access_tx_reserve", "gml_rule"),
        (Unobserved, "access_ticket_reserve", "both"),
    ],
)
def test_recheck_keeps_guard_type_through_session_and_cleanup(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    kind: type[Exception],
    code: str,
    field: str,
) -> None:
    rig = Rig(monkeypatch, tmp_path)
    _, _, task = setup(rig)
    reader = rig.monitor.watch.reader
    assert isinstance(reader, MagicMock)
    first = kind("private guard")
    for name in ("code", "gml_rule") if field == "both" else (field,):
        vars(first)[name] = code
    wrapper = RuntimeError("private wrapper")
    wrapper.__cause__ = first
    # The first read succeeds. Opening the independent recheck fails.
    reader.side_effect = [reader.return_value, wrapper]
    jobs = replace(scheduler(rig), receive=Intake(rig.monitor, lambda stop: False))
    process = Session(jobs, lambda: rig.clock, lambda: True)
    process.load(KEY)
    monkeypatch.setattr(
        "tools.standing_session.Reader.close",
        MagicMock(side_effect=RuntimeError("private cleanup")),
    )
    process.run()
    assert process.stopped and process.failed and process.cleanup_failed
    stopped = ReceiverStopped(process)
    record = stopped.first_failure
    assert record is not None and record.stage == "receive"
    assert record.reasons == ("Unobserved",)
    assert queue_failure(stopped) == record.queue == ("recheck", "rejected")
    assert queue_cause(stopped) == record.queue_cause == (code, kind.__name__)
    assert not stopped.args and "private" not in repr(record)
    assert stopped.__cause__ is None and stopped.__context__ is None
    task.assert_called_once()
    assert not rig.reads and not rig.shared.loop.issued


@pytest.mark.parametrize(
    "case", ["clock", "expired", "task_deadline", "lease_deadline", "authority"]
)
def test_recheck_identifies_the_first_failed_wait_condition(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, case: str
) -> None:
    rig = Rig(monkeypatch, tmp_path)
    data, _, task = setup(rig)
    watch = rig.monitor.watch
    if case == "clock":
        # Clock moves backwards during the actual permission check.
        earlier = rig.clock - timedelta(microseconds=1)
        now = MagicMock(side_effect=[rig.clock] * 3 + [earlier])
        rig.monitor = replace(rig.monitor, watch=replace(watch, now=now))
    elif case == "lease_deadline":
        monkeypatch.setattr(
            type(watch.binding.window),
            "lease_end",
            lambda self, at: at + timedelta(seconds=24),
        )
    elif case in ("expired", "task_deadline"):
        seconds = 0 if case == "expired" else 24
        data["deadline"] = (rig.clock + timedelta(seconds=seconds)).isoformat()
    control = rig.open()
    if case == "authority":
        control = replace(control, authorized=lambda *_: False)
    with pytest.raises(Unobserved) as caught:
        receive(control, None)
    error = caught.value
    expected = "task_deadline" if case == "expired" else case
    assert queue_failure(error) == ("recheck", "rejected")
    assert queue_cause(error) == (expected, "Unobserved")
    assert not error.args and error.__cause__ is None and error.__context__ is None
    assert task.call_count == 2 and not rig.reads and not rig.shared.loop.issued


@pytest.mark.parametrize(
    "reason", ["task_missing", "received", "read_failed", "intent_changed", "task"]
)
def test_recheck_distinguishes_a_changed_task_from_read_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, reason: str
) -> None:
    rig = Rig(monkeypatch, tmp_path)
    data, _, task = setup(rig)
    current: object = None
    if reason == "received":
        current = dict(
            data, received=rig.clock.isoformat(), receipt="c" * 64, observation="d" * 64
        )
    elif reason == "read_failed":
        current = OSError("private")
    elif reason == "intent_changed":
        current = dict(data, intent="e" * 64)
    elif reason == "task":
        current = dict(data, ordinal=2)
    task.side_effect = [data, current]
    control = replace(rig.open(), authorized=lambda *_: True)
    with pytest.raises(Unobserved) as caught:
        receive(control, None)
    error = caught.value
    assert queue_failure(error) == ("recheck", "rejected")
    assert queue_cause(error) == (reason, "Unobserved")
    assert not error.args and error.__cause__ is None and error.__context__ is None
    assert task.call_count == 2 and not rig.reads and not rig.shared.loop.issued


@pytest.mark.parametrize(
    ("count", "cause"), [(1, "ledger_changed"), (8, "cycle_complete")]
)
def test_recheck_distinguishes_ledger_progress_from_missing_task(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, count: int, cause: str
) -> None:
    if TYPE_CHECKING:
        from test_standing_intake import debit
    else:
        from tests.unit.test_standing_intake import debit

    rig = Rig(monkeypatch, tmp_path)
    data, _, task = setup(rig)
    loop = rig.shared.loop

    def advance(ordinal: int) -> dict[str, object]:
        assert ordinal == 1
        rows = tuple(
            debit(2, n, True, "name" if n <= 5 else "profile").model_copy(
                update={"expires": rig.clock}
            )
            for n in range(1, count + 1)
        )
        loop.view = loop.view.model_copy(update={"history": rows})
        return data

    task.side_effect = advance
    with pytest.raises(Unobserved) as caught:
        receive(rig.open(), None)
    assert queue_failure(caught.value) == ("recheck", "rejected")
    assert queue_cause(caught.value) == (cause, "Unobserved")
    task.assert_called_once()
    assert not rig.reads and not loop.issued


@pytest.mark.parametrize("case", ["wrong_type", "conflict", "unknown", "object"])
def test_untrusted_reason_cannot_escape_the_recheck(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, case: str
) -> None:
    rig = Rig(monkeypatch, tmp_path)
    setup(rig)
    reader = rig.monitor.watch.reader
    assert isinstance(reader, MagicMock)
    fault = RuntimeError("private") if case == "wrong_type" else Denied("private")
    vars(fault)["code"] = "access_ticket_reserve"
    if case == "conflict":
        vars(fault)["gml_rule"] = "access_tx_reserve"
    elif case == "unknown":
        vars(fault)["code"] = "private"
    elif case == "object":
        vars(fault)["code"] = MagicMock()
    reader.side_effect = [reader.return_value, fault]
    with pytest.raises(Unobserved) as caught:
        receive(rig.open(), None)
    error = caught.value
    assert queue_cause(error) is None
    assert vars(error) == {"_queue_failure": ("recheck", "rejected")}
    assert not error.args and error.__cause__ is None and error.__context__ is None
    assert reader.call_count == 2 and not rig.reads and not rig.shared.loop.issued
