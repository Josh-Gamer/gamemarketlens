"""Private custody link for a single, already admitted four-task receiver.

One inherited duplex pipe per worker. Both peers reconstruct the current
task from their own read-only cuts. No addresses, listener, login, persisted
selection, pickle or transfer of the private key. A broken channel is terminal.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from threading import Lock
from typing import Never, Protocol
from uuid import UUID

from game_market_intel.api import bff_choice_wire as wire
from game_market_intel.api.bff_standing_audit import AuditReceipt
from game_market_intel.api.bff_standing_handoff import SelectionEvent
from game_market_intel.storage.postgresql.standing_history import (
    MAX_CYCLE,
    Interval,
    Unsettled,
)

from . import standing_tasks
from .standing_choice import WitnessedChoice
from .standing_choice_parent import ChoiceParent
from .standing_control import Intent
from .standing_handoff import _request
from .standing_inventory import _pin
from .standing_schedule import Cycle
from .standing_tasks import Eligibility, ProfileChoices, Task

type Audit = Callable[[Task], AuditReceipt | None]


class Channel(Protocol):
    def send_bytes(self, buf: bytes, /) -> None: ...
    def recv_bytes(self, maxlength: int, /) -> bytes: ...
    def poll(self, timeout: float, /) -> bool: ...
    def close(self) -> None: ...


def _frame(
    holder: UUID,
    number: int,
    slot: int,
    tip: str,
    item: str,
    challenge: str,
    parent: UUID,
    receipt: str | None,
) -> bytes:
    if (
        type(holder) is not UUID
        or not holder.int
        or type(number) is not int
        or number <= 0
        or type(slot) is not int
        or not 1 <= slot <= 4
        or not _pin(tip)
        or not _pin(item)
        or challenge
        and not _pin(challenge)
        or type(parent) is not UUID
        or not parent.int
        or receipt is not None
        and not _pin(receipt)
    ):
        raise Unsettled()
    return json.dumps(
        [
            "receiver-v1",
            holder.hex,
            number,
            slot,
            tip,
            challenge,
            str(parent),
            item,
            receipt,
        ],
        separators=(",", ":"),
    ).encode("ascii")


class Custody:
    """Run only in the parent. The independently trusted host supplies liveness."""

    def __init__(
        self,
        parent: ChoiceParent,
        cycle: Cycle,
        holder: UUID,
        pipe: Channel,
        *,
        audit: Audit,
        eligibility: Eligibility,
        previous: UUID | None = None,
        retired: Callable[[UUID], bool] | None = None,
    ) -> None:
        self._pipe = pipe
        self._cycle = parent.bind(
            cycle,
            holder=holder,
            audit=audit,
            eligibility=eligibility,
            previous=previous,
            retired=retired,
        )
        self._holder = holder
        self._number = 0
        self._scope: tuple[str, int] | None = None
        self._parent = parent
        self._lock = Lock()
        self._failed = False

    def __reduce__(self) -> Never:
        raise TypeError("Local receiver only.")

    def _current(self) -> bool:
        return not self._failed and self._parent._permitted(self._holder)

    def once(self) -> None:
        """A single owner calls this on readability, never from the heartbeat."""
        pipe = self._pipe
        if not self._lock.acquire(blocking=False):
            raise Unsettled()
        try:
            if self._current() and pipe.poll(0):
                data = pipe.recv_bytes(1024)
                reply = self._answer(data)
                if self._current():
                    pipe.send_bytes(reply)
                    self._number += 1
                    return
            raise Unsettled()
        except Exception:
            self._failed = True
            self._scope = None
            self._parent._reject(self._holder)
            try:
                pipe.close()
            except OSError:
                pass
        finally:
            self._lock.release()
        raise Unsettled()

    def _answer(self, data: bytes) -> bytes:
        _, _, number, slot, _, challenge, _, _, _ = json.loads(data)
        cycle = self._cycle
        checks = cycle.allowed
        b = cycle.watch.binding
        if (
            type(checks) is not ProfileChoices
            or type(slot) is not int
            or not 1 <= slot <= 4
            or number != self._number + 1
            or challenge
            and slot not in (2, 4)
        ):
            raise Unsettled()
        with cycle.watch.reader() as c:
            view = b.read(c)
            task = standing_tasks.read(c, b, slot)
            name = standing_tasks.read(c, b, slot - 1) if challenge else None
        if task is None:
            raise Unsettled()
        if name is None:
            self._scope = None
            rows = cycle._rows(view)
            if len(rows) not in (slot - 1, slot):
                raise Unsettled()
            prior = view
            if len(rows) == slot:
                prior = view.model_copy(update={"history": view.history[:-1]})
            intent = Intent(
                task.parent, task.login, task.intent, task.lane, slot, prior.commitment
            )
            expected = _frame(
                self._holder,
                number,
                slot,
                view.commitment,
                intent.key(b),
                "",
                task.parent,
                None,
            )
            if data == expected and checks.permitted(intent, view) is True:
                self._scope = (view.commitment, slot)
                return expected
            raise Unsettled()
        pin, key, final = _request(b, name, task)
        expected = _frame(
            self._holder, number, slot, view.commitment, key, pin, task.parent, final
        )
        if (
            data != expected
            or self._scope is None
            or self._scope[0] != view.commitment
            or slot > self._scope[1]
        ):
            raise Unsettled()
        self._parent._check(cycle, self._holder, view)
        grant = checks.eligibility(slot)
        if grant is None or (
            b.cycle in range(4, MAX_CYCLE + 1)
            and not isinstance(grant, standing_tasks.Proposal)
        ):
            raise Unsettled()
        chosen = checks.client(name, task)
        if type(chosen) is not WitnessedChoice:
            raise Unsettled()
        chosen.check_shape()
        if isinstance(grant, standing_tasks.Proposal):
            grant.verify(b, name, task, checks.audit(name), chosen)
        elif chosen.qualification is not None:
            raise Unsettled()
        return wire.encode_reply(
            SelectionEvent(
                chosen.challenge,
                chosen.parent,
                chosen.pairs,
                chosen.game,
                chosen.candidate,
                chosen.witnessed,
                chosen.qualification,
            ),
            expected,
        )


class Worker:
    """Call in the worker after the parent has confirmed this exact holder."""

    def __init__(
        self,
        pipe: Channel,
        holder: UUID,
        cycle: Cycle,
        *,
        remaining: Callable[[], float],
    ) -> None:
        self._pipe = pipe
        self._holder = holder
        self._cycle = cycle
        self._remaining = remaining
        self._number = 0
        self._scope: tuple[str, int] | None = None
        self._lock = Lock()
        self._failed = False

    def __reduce__(self) -> Never:
        raise TypeError("Local receiver only.")

    def bind(self, audit: Audit, eligibility: Eligibility) -> Cycle:
        guarded = replace(self._cycle, allowed=self._permit)
        return guarded.bind_profiles(
            audit=audit, client=self._choice, eligibility=eligibility
        )

    def _exchange(self, request: bytes) -> bytes:
        if not self._failed and self._remaining() > 0:
            self._pipe.send_bytes(request)
            left = min(self._remaining(), 8.0)
            if left > 0 and self._pipe.poll(left):
                result = self._pipe.recv_bytes(2048)
                if self._remaining() > 0:
                    self._number += 1
                    return result
        raise Unsettled()

    def _stop(self) -> Never:
        self._failed = True
        self._scope = None
        try:
            self._pipe.close()
        except OSError:
            pass
        raise Unsettled()

    def _permit(self, task: Intent, view: Interval) -> bool:
        with self._lock:
            try:
                self._scope = None
                if self._cycle.allowed(task, view) is not True:
                    return False
                request = _frame(
                    self._holder,
                    self._number + 1,
                    task.ordinal,
                    view.commitment,
                    task.key(self._cycle.watch.binding),
                    "",
                    task.parent,
                    None,
                )
                if self._exchange(request) == request:
                    self._scope = (view.commitment, task.ordinal)
                    return True
            except Exception:
                pass
            self._stop()

    def _choice(self, name: Task, task: Task) -> WitnessedChoice:
        with self._lock:
            try:
                if self._scope is not None and task.ordinal <= self._scope[1]:
                    pin, key, final = _request(self._cycle.watch.binding, name, task)
                    request = _frame(
                        self._holder,
                        self._number + 1,
                        task.ordinal,
                        self._scope[0],
                        key,
                        pin,
                        task.parent,
                        final,
                    )
                    event = wire.decode_reply(self._exchange(request), request)
                    choice = WitnessedChoice(
                        event.challenge,
                        event.parent,
                        event.pairs,
                        event.game,
                        event.candidate,
                        event.witnessed,
                        event.qualification,
                    )
                    choice.check_shape()
                    return choice
            except Exception:
                pass
            self._stop()
