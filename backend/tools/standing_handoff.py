"""Short-lived, read-once choice custody in the receiver's parent process.

The host supplies an authenticated service reader and current authority. Close
on withdrawal, verification completion or shutdown. No disk recovery exists.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from concurrent.futures import Future
from contextlib import contextmanager
from datetime import datetime
from threading import Lock, Timer
from typing import Never
from uuid import UUID

from game_market_intel.api.bff_standing_delivery import challenge_pin
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.standing_history import Unsettled

from .standing_choice import WitnessedChoice
from .standing_tasks import Task


def _request(
    binding: Installation, name: Task, profile: Task
) -> tuple[str, str, str | None]:
    if (
        type(name) is not Task
        or type(profile) is not Task
        or name.lane != "name"
        or profile.lane != "profile"
        or name.ordinal not in (1, 3)
        or profile.ordinal != name.ordinal + 1
        or name.login != profile.login
        or name.parent == profile.parent
        or name.received is None
        or name.observation is None
        or name.receipt is None
        or name.submitted < binding.window.starts
        or not name.received < profile.submitted < binding.window.ends
    ):
        raise Unsettled()
    for task in (name, profile):
        Task.model_validate_json(task.model_dump_json(warnings="error"))
        if (
            task.scope != binding.window.permission
            or (task.approval, task.supplement) != binding.intake
        ):
            raise Unsettled()
    challenge = challenge_pin(
        name.scope,
        name.ordinal,
        name.parent,
        name.observation,
        name.receipt,
        None,
        None,
    )
    original = profile.model_dump(
        mode="json", exclude={"received", "receipt", "observation"}
    )
    key = digest(["standing-choice-v1", name.model_dump(mode="json"), original])
    final = digest(profile.model_dump(mode="json")) if profile.received else None
    return challenge, key, final


class ChoiceHold:
    """Retain exactly one ordered prefix across authorized receiver restarts."""

    def __init__(
        self,
        binding: Installation,
        *,
        holder: UUID,
        until: datetime,
        stopped: Future[None],
        now: Callable[[], datetime],
        live: Callable[[UUID], bool],
        receive: Callable[[str, UUID], WitnessedChoice],
    ) -> None:
        binding.check()
        require_utc(until)
        if (
            type(holder) is not UUID
            or not holder.int
            or not binding.pair_cycle
            or binding.window.uses != ("name", "profile")
            or binding.window.turns != 4
            or binding.window.period_seconds != 600
            or not binding.client_delivery
            or binding.intake is None
            or until > min(binding.ends, binding.window.ends)
            or live(holder) is not True
        ):
            raise Unsettled()
        first = now()
        require_utc(first)
        if not binding.window.starts <= first < until:
            raise Unsettled()
        self._lock = Lock()
        self._holder: UUID | None = holder
        self._retired: set[UUID] = set()
        self._binding = binding
        self._now = now
        self._until = until
        self._last = first
        self._live = live
        self._receive = receive
        self._records: dict[int, tuple[str, str | None, WitnessedChoice]] = {}
        self._busy = False
        self._timer = Timer((until - first).total_seconds(), self.close)
        self._timer.daemon = True
        self._timer.start()
        stopped.add_done_callback(lambda _: self.close())

    def __reduce__(self) -> Never:
        raise TypeError("Transient custody.")

    def close(self) -> None:
        with self._lock:
            self._holder = None
            self._records.clear()
            self._timer.cancel()

    @property
    def closed(self) -> bool:
        with self._lock:
            return self._holder is None and not self._records

    @contextmanager
    def _exclusive(self, holder: UUID) -> Iterator[None]:
        with self._lock:
            if type(holder) is not UUID or holder != self._holder or self._busy:
                raise Unsettled()
            self._busy = True
        try:
            yield
        except BaseException:
            self.close()
            raise
        finally:
            with self._lock:
                self._busy = False

    def _check(self, holder: UUID) -> datetime:
        if self._live(holder) is not True:
            raise Unsettled()
        at = self._now()
        require_utc(at)
        with self._lock:
            if self._holder is None or not self._last <= at < self._until:
                raise Unsettled()
            self._last = at
        return at

    def transfer(
        self, old: UUID, new: UUID, *, retired: Callable[[UUID], bool]
    ) -> None:
        """The supervisor must independently confirm retirement before transfer."""
        with self._exclusive(old):
            if (
                type(new) is not UUID
                or not new.int
                or new == old
                or new in self._retired
                or retired(old) is not True
                or self._live(old) is not False
            ):
                raise Unsettled()
            self._check(new)
            with self._lock:
                if self._holder != old:
                    raise Unsettled()
                self._retired.add(old)
                self._holder = new

    def client(self, holder: UUID) -> Callable[[Task, Task], WitnessedChoice | None]:
        def read(name: Task, profile: Task) -> WitnessedChoice | None:
            try:
                with self._exclusive(holder):
                    return self._read(holder, name, profile)
            except Unsettled:
                return None

        return read

    def _read(self, holder: UUID, name: Task, profile: Task) -> WitnessedChoice:
        challenge, key, final = _request(self._binding, name, profile)
        at = self._check(holder)
        pos = profile.ordinal
        with self._lock:
            prior = self._records.get(2)
            if self._holder != holder or pos == 4 and (not prior or not prior[1]):
                raise Unsettled()
            saved = self._records.get(pos)
        if saved is None:
            if final or not profile.submitted <= at < profile.deadline:
                raise Unsettled()
            # No lock across the service call. Withdrawal wins over a late reply.
            event = self._receive(challenge, profile.parent)
        else:
            original, delivered, event = saved
            if original != key or delivered is not None and delivered != final:
                raise Unsettled()
        finished = self._check(holder)
        if (
            type(event) is not WitnessedChoice
            or event.challenge != challenge
            or event.parent != profile.parent
            or name.received is None
            or type(event.witnessed) is not datetime
            or not name.received <= event.witnessed < profile.submitted
            or final is None
            and finished >= profile.deadline
            or profile.received is not None
            and profile.received > finished
        ):
            raise Unsettled()
        event.check_shape()
        require_utc(event.witnessed)
        with self._lock:
            if self._holder != holder:
                raise Unsettled()
            self._records[pos] = (key, final, event)
            return event
