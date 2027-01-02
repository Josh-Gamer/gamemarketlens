"""Signals from the original standing operation. Never an admission authority."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from threading import Lock
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.services.experiment_turn import Unconfirmed

if TYPE_CHECKING:
    from .bff_standing_exchange import Job
    from .bff_standing_handoff import ChoiceRelay
    from .bff_standing_wait import Handoff


class Progress:
    """One event loop owns the waiters. SQL completion may run in a thread."""

    def __init__(self, relay: ChoiceRelay, session: UUID, ordinal: int) -> None:
        self.relay = relay
        self.session = session
        self.ordinal = ordinal
        self.loop = asyncio.get_running_loop()
        self.committed = asyncio.Event()
        self._lock = Lock()
        self._parent: UUID | None = None
        self._deadline: datetime | None = None
        self._state = "preparing"
        self._handoff: Handoff | None = None
        self._job: Job | None = None

    def independent(self) -> bool:
        """A partial search carries no challenge and cannot advance the lane."""
        with self._lock:
            job = self._job
            if self.ordinal not in (1, 3) or self._state != "admitted" or job is None:
                return False
        return job.current() is True and job.source.active() is True

    def release(self) -> None:
        with self._lock:
            self._job = self._handoff = None

    def snapshot(self) -> tuple[str, datetime | None]:
        with self._lock:
            return self._state, self._deadline

    def observe(self, job: Job, handoff: Handoff, *, accepted: bool) -> None:
        from .bff_search_admission import Key

        item = job.request
        parent = item.operation if isinstance(item, Key) else item.parent
        with self._lock:
            if (
                job.source.choice_relay is not self.relay
                or job.session != self.session
                or handoff.task.job is not job
                or handoff.task.ordinal != self.ordinal
                or isinstance(item, Key) != (self.ordinal in (1, 3))
                or not parent.int
            ):
                raise Unconfirmed()
            if accepted:
                if (
                    self._state != "registered"
                    or self._handoff is not handoff
                    or self._job is not job
                    or self._parent != parent
                    or self._deadline != job.deadline
                ):
                    raise Unconfirmed()
                self._state = "admitted"
                return
            if self._state != "preparing":
                raise Unconfirmed()
            self._handoff, self._job = handoff, job
            self._parent, self._deadline = parent, job.deadline
            self._state = "registered"
            self.loop.call_soon_threadsafe(self.committed.set)


_current: ContextVar[Progress | None] = ContextVar("standing_progress", default=None)


@contextmanager
def observing(item: Progress) -> Iterator[None]:
    token = _current.set(item)
    try:
        yield
    finally:
        _current.reset(token)


def registered(job: Job, handoff: Handoff) -> None:
    item = _current.get()
    if item is not None:
        item.observe(job, handoff, accepted=False)


def admitted(handoff: Handoff) -> None:
    item = _current.get()
    if item is not None:
        item.observe(handoff.task.job, handoff, accepted=True)
