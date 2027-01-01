"""Read the database-backed task queue from the independent observer.

An event is only a wake-up. It carries neither a task nor an observation.
The last business row, authenticated submission and saved Work determine
whether this is a new intent, a pending offer or a receipt to recheck.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.api.bff_standing_audit import Lane
from game_market_intel.api.bff_standing_monitor import Pending
from game_market_intel.api.bff_standing_wait import channel
from game_market_intel.api.bff_standing_watch import Work
from game_market_intel.storage.postgresql.standing_history import Unsettled

from . import standing_tasks
from .standing_checkpoint import _read as read_checkpoint
from .standing_checkpoint import restore
from .standing_control import (
    _READ_ERRORS,
    _RESERVES,
    Controller,
    Intent,
    Verified,
    _access_cause,
)
from .standing_inventory import Unobserved
from .standing_session import EventTask, ReceiverFailure, ReceiverStopped


@dataclass(frozen=True, slots=True)
class Idle:
    finished: bool


_STAGES = (
    "target",
    "reader_enter",
    "interval",
    "history",
    "task",
    "reader_exit",
    "intent",
    "checkpoint",
    "recheck",
)


def queue_failure(error: BaseException) -> tuple[str, str] | None:
    """Return only a closed pair of diagnostic labels for the local supervisor."""
    try:
        if type(error) is ReceiverStopped:
            first = error.first_failure
            if type(first) is not ReceiverFailure or first.stage != "receive":
                return None
            code = first.queue
        else:
            code = vars(error).get("_queue_failure")
        if (
            type(code) is tuple
            and len(code) == 2
            and all(type(label) is str for label in code)
            and code[0] in _STAGES
            and code[1] in ("read", "rejected", "unexpected")
        ):
            return code[0], code[1]
    except Exception:
        pass
    return None


_RECHECK = (
    "task_deadline",
    "lease_deadline",
    "authority",
    "clock",
    "binding",
    "reader",
    "history",
    "task",
    "intent",
    "eligibility",
    "read_failed",
    "received",
    "slot_changed",
    "task_missing",
    "cycle_complete",
    "ledger_changed",
    "intent_changed",
)


def _checked_cause(stage: str, value: object) -> tuple[str, str] | None:
    if (
        type(value) is tuple
        and len(value) == 2
        and all(type(label) is str for label in value)
    ):
        code, kind = value
        if code in _RESERVES and any(kind == cls.__name__ for cls in _READ_ERRORS):
            return code, kind
        if stage == "recheck" and kind == "Unobserved" and code in _RECHECK:
            return code, kind
    return None


def queue_cause(error: BaseException) -> tuple[str, str] | None:
    """Return the first verified guard and its own type beside the queue stage."""
    pair = queue_failure(error)
    if pair is None:
        return None
    if type(error) is ReceiverStopped:
        first = error.first_failure
        if type(first) is ReceiverFailure:
            return _checked_cause(pair[0], first.queue_cause)
    elif type(error) is Unobserved:
        return _checked_cause(pair[0], vars(error).get("_queue_cause"))
    return None


@dataclass(slots=True)
class _Read:
    stage: str = "target"
    first: tuple[str, str] | None = None
    cause: tuple[str, str] | None = None

    def mark(self, error: Exception) -> None:
        if self.first is None:
            if isinstance(error, (OSError, SQLAlchemyError)):
                reason = "read"
            elif self.stage in ("interval", "task") and isinstance(error, Unsettled):
                reason = error.read_reason
            elif isinstance(error, (Unobserved, Unsettled)):
                reason = "rejected"
            else:
                reason = "unexpected"
            self.first = self.stage, reason
            if self.stage == "recheck" and type(error) is Unobserved:
                self.cause = _checked_cause(self.stage, vars(error).get("_queue_cause"))
            if self.cause is None:
                self.cause = _access_cause(error)

    @contextmanager
    def body(self) -> Iterator[None]:
        try:
            yield
        except Exception as error:
            # The host observes the body error before transaction cleanup.
            self.mark(error)
            try:
                vars(error)["_queue_failure"] = self.first
            except Exception:
                pass
            raise
        finally:
            self.stage = "reader_exit"


def receive(control: Controller, previous: Verified | None) -> EventTask | Idle:
    """Read the task ledger without sampling Render or issuing business calls."""
    trace = _Read()
    try:
        return _read(control, previous, trace)
    except Exception as error:
        trace.mark(error)
    stopped = Unobserved()
    vars(stopped)["_queue_failure"] = trace.first
    if trace.cause is not None:
        vars(stopped)["_queue_cause"] = trace.cause
    raise stopped


def _read(
    control: Controller, previous: Verified | None, trace: _Read
) -> EventTask | Idle:
    watch = control.monitor.watch
    b, t = control._target()
    if b.intake is None:
        raise Unobserved()
    t.check(watch.now())
    trace.stage = "reader_enter"
    with watch.reader() as connection, trace.body():
        trace.stage = "interval"
        view = b.read(connection)
        trace.stage = "history"
        rows = tuple(r for r in view.history if r.cycle == b.cycle)
        n = len(rows)
        if n > b.window.turns or any(not r.closed for r in rows[:-1]):
            raise Unobserved()
        if previous is not None:
            checked = previous.intent.ordinal
            if (
                not 1 <= checked <= n <= checked + 1
                or not rows[checked - 1].closed
                or rows[checked - 1].observation != previous.work.observation
            ):
                raise Unobserved()
        else:
            checked = 0
        # A restart must reconstruct the last observation before taking
        # anything new, even if the product has already marked it closed.
        recover = n != checked
        if not recover:
            if (
                view.stopped
                or view.withdrawn
                or watch.now() >= view.deadline
                or previous is not None
                and previous.result.progress.ledger != view.commitment
            ):
                raise Unobserved()
            if n == b.window.turns:
                return Idle(True)
        number = n if recover else n + 1
        trace.stage = "task"
        item = standing_tasks.read(connection, b, number)
    if trace.first is not None:
        raise Unobserved()
    trace.stage = "task"
    if item is None:
        if recover:
            raise Unobserved()
        return Idle(False)
    trace.stage = "intent"
    prior = (
        view.model_copy(
            update={"history": view.history[:-1], "stopped": False, "withdrawn": False}
        )
        if recover
        else view
    )
    intent = Intent(
        item.parent, item.login, item.intent, item.lane, number, prior.commitment
    )
    intent.key(b)
    trace.stage = "checkpoint"
    key = Work.slot(b.window.permission, number, item.parent)
    root = watch.directory
    if not root.is_absolute() or root.resolve(strict=True) != root:
        raise Unobserved()
    if recover:
        observation = rows[-1]
        if (
            observation.lane != item.lane
            or not os.path.lexists(root / (key + ".offer"))
            or item.observation is not None
            and item.observation != observation.observation
        ):
            raise Unobserved()
        saved = restore(intent, control.monitor)
        if (
            saved.work is None
            or saved.work.observation != observation.observation
            or previous is not None
            and previous != saved.previous
        ):
            raise Unobserved()
        return saved
    # Reuse the same checks as the pre-GET handoff, including the grant
    # and allowance. No call is inferred from quota, even on an empty slot.
    trace.stage = "recheck"
    current = control.next_intent(ledger=intent.ledger)
    if current != intent:
        if current is None:
            reason = "task_missing"
        elif current.ledger != intent.ledger:
            reason = "ledger_changed"
        else:
            reason = "intent_changed"
        stopped = Unobserved()
        vars(stopped)["_queue_cause"] = (reason, "Unobserved")
        raise stopped
    trace.stage = "checkpoint"
    if any(
        os.path.lexists(root / (key + ext))
        for ext in (".offer", ".settled", ".verified")
    ):
        raise Unobserved()
    if os.path.lexists(root / (key + ".work")):
        saved = restore(intent, control.monitor)
        if saved.previous != previous:
            raise Unobserved()
        return saved
    return EventTask(intent, control.monitor, previous, work=None)


def wake_name(event: EventTask, state: Pending) -> None:
    _wake(event, state, "name")


def wake_profile(event: EventTask, state: Pending) -> None:
    _wake(event, state, "profile")


def wake_identity(event: EventTask, state: Pending) -> None:
    _wake(event, state, "identity")


def wake_prepared(event: EventTask, state: Pending) -> None:
    _wake(event, state, "prepared")


def _wake(event: EventTask, state: Pending, lane: Lane) -> None:
    """Wake a waiting login only after the watch read the committed offer."""
    try:
        work = event.work
        watch = event.monitor.watch
        intent = event.intent
        binding = watch.binding
        intent.key(binding)
        if (
            binding.intake is None
            or work is None
            or intent.lane != lane
            or work.parent != intent.parent
            or work.item.window != binding.window
            or work.item.ordinal != intent.ordinal
            or work.item.intent != intent.intent
            or work.item.lane != intent.lane
            or work.trigger.lane != intent.lane
            or work.trigger.intent != intent.intent
            or work.trigger.before != intent.ledger
            or state.phase != "offered"
            or state.progress.state != "offered"
            or state.progress.observation != work.observation
            or watch.now() >= work.item.evidence.manifest.order.deadline
        ):
            raise Unobserved()
        signal = channel(binding.window.permission, intent.parent)
        with watch.writer() as conn:
            conn.execute(text("SELECT pg_notify(:signal, '')"), {"signal": signal})
        return
    except Exception:
        pass
    raise Unobserved()


def record_close(event: EventTask, state: Verified) -> bool:
    """Publish the verified seal once. The closing callback is informational."""
    try:
        if event.work != state.work or event.intent != state.intent:
            raise Unobserved()
        watch = event.monitor.watch
        path = watch.directory / (state.work.key + ".verified")
        value = state.seal.encode("ascii")
        fresh = False
        try:
            with path.open("xb") as out:
                out.write(value)
                out.flush()
                os.fsync(out.fileno())
                fresh = True
        except FileExistsError:
            pass
        if read_checkpoint(path, 64) == value:
            return fresh
    except Exception:
        pass
    raise Unobserved()
