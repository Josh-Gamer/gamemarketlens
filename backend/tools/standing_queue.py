"""Read the database-backed task queue from the independent observer.

An event is only a wake-up. It carries neither a task nor an observation.
The last business row, authenticated submission and saved Work determine
whether this is a new intent, a pending offer or a receipt to recheck.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from sqlalchemy import text

from game_market_intel.api.bff_standing_audit import Lane
from game_market_intel.api.bff_standing_monitor import Pending
from game_market_intel.api.bff_standing_wait import channel
from game_market_intel.api.bff_standing_watch import Work

from . import standing_tasks
from .standing_checkpoint import _read as read_checkpoint
from .standing_checkpoint import restore
from .standing_control import Controller, Intent, Verified
from .standing_inventory import Unobserved
from .standing_session import EventTask


@dataclass(frozen=True, slots=True)
class Idle:
    finished: bool


def receive(control: Controller, previous: Verified | None) -> EventTask | Idle:
    """Read the task ledger without sampling Render or issuing business calls."""
    try:
        return _read(control, previous)
    except Exception:
        pass
    raise Unobserved()


def _read(control: Controller, previous: Verified | None) -> EventTask | Idle:
    watch = control.monitor.watch
    b, t = control._target()
    if b.intake is None:
        raise Unobserved()
    t.check(watch.now())
    with watch.reader() as connection:
        view = b.read(connection)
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
        item = standing_tasks.read(connection, b, number)
    if item is None:
        if recover:
            raise Unobserved()
        return Idle(False)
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
    if control.next_intent() != intent or any(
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
