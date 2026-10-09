"""Bounded process admission with transient owner queue and no request retention."""

from __future__ import annotations

import asyncio
import math
from collections import deque
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from threading import Lock
from types import TracebackType
from typing import Literal
from uuid import UUID

type ResearchFlow = Literal["search", "generation", "control"]


type AdmissionReason = Literal[
    "research_rate_limited",
    "service_unavailable",
    "identity_queue_full",
    "identity_queue_duplicate",
    "identity_queue_expired",
    "research_entry_account_busy",
    "research_entry_account_rate_limited",
]


class ResearchAdmissionRejected(Exception):
    def __init__(self, status: int, reason: AdmissionReason | None = None) -> None:
        self.status = status
        self.reason: AdmissionReason = reason or (
            "research_rate_limited" if status == 429 else "service_unavailable"
        )
        super().__init__("Research admission unavailable.")


class BffResearchAdmission:
    __slots__ = (
        "_clock",
        "_buckets",
        "_active",
        "_last",
        "_failed",
        "_lock",
        "_generation_slots",
        "_generation_owners",
        "_generation_recent",
        "_search_waiters",
        "_search_owners",
        "_source_scheduled",
    )

    def __init__(
        self,
        monotonic_clock: Callable[[], float],
        *,
        scheduled: bool = False,
        source_scheduled: bool = False,
    ) -> None:
        if type(source_scheduled) is not bool:
            raise ValueError("Invalid source scheduling mode.")
        self._source_scheduled = source_scheduled
        self._generation_slots = 15 if scheduled else 1
        self._generation_owners: set[UUID] = set()
        self._generation_recent: deque[tuple[float, UUID]] = deque()
        self._search_waiters: deque[asyncio.Future[None]] = deque()
        self._search_owners: set[UUID] = set()
        if type(scheduled) is not bool or not callable(monotonic_clock):
            raise ValueError("Invalid research admission clock.")
        self._clock = monotonic_clock
        self._buckets: dict[ResearchFlow, deque[float]] = {
            "search": deque(),
            "generation": deque(),
            "control": deque(),
        }
        self._active: dict[ResearchFlow, int] = {
            "search": 0,
            "generation": 0,
            "control": 0,
        }
        self._last: float | None = None
        self._failed = False
        self._lock = Lock()

    def __repr__(self) -> str:
        return "BffResearchAdmission()"

    def admit(
        self, flow: ResearchFlow, *, owner: UUID | None = None
    ) -> _AdmissionLease:
        """Immediate entry; generation requires an authenticated internal owner."""
        return _AdmissionLease(self, flow, owner)

    @asynccontextmanager
    async def admit_request(
        self, flow: ResearchFlow, owner: UUID
    ) -> AsyncIterator[None]:
        if flow == "search" and self._source_scheduled:
            # SC23 already schedules each provider. Bound whole requests without
            # holding a second serial queue across unrelated provider waits.
            if owner in self._search_owners:
                raise ResearchAdmissionRejected(409, "identity_queue_duplicate")
            if len(self._search_owners) >= 7:
                raise ResearchAdmissionRejected(429, "identity_queue_full")
            self._search_owners.add(owner)
            try:
                with self.admit(flow):
                    yield
            finally:
                self._search_owners.remove(owner)
            return
        if self._generation_slots == 1 or flow != "search":
            with self.admit(flow, owner=owner):
                yield
            return
        # This runtime is bound to one event loop. Keep provider discovery serial;
        # wait without a thread or database connection and retain no request body.
        if owner in self._search_owners:
            raise ResearchAdmissionRejected(409, "identity_queue_duplicate")
        if len(self._search_waiters) >= 7:
            raise ResearchAdmissionRejected(429, "identity_queue_full")
        turn: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._search_owners.add(owner)
        self._search_waiters.append(turn)
        if len(self._search_waiters) == 1:
            turn.set_result(None)
        try:
            try:
                await asyncio.wait_for(asyncio.shield(turn), timeout=10.0)
            except TimeoutError:
                raise ResearchAdmissionRejected(429, "identity_queue_expired") from None
            with self.admit(flow):
                yield
        finally:
            first = self._search_waiters[0] is turn
            self._search_waiters.remove(turn)
            self._search_owners.remove(owner)
            if not turn.done():
                turn.cancel()
            if first and self._search_waiters:
                following = self._search_waiters[0]
                if not following.done():
                    following.set_result(None)

    def _acquire(self, flow: ResearchFlow, owner: UUID | None) -> None:
        with self._lock:
            if (
                self._failed
                or type(flow) is not str
                or flow not in self._buckets
                or (flow == "generation" and type(owner) is not UUID)
            ):
                raise ResearchAdmissionRejected(503)
            try:
                now = self._clock()
                if (
                    type(now) not in (float, int)
                    or not math.isfinite(now)
                    or now < 0
                    or (self._last is not None and now < self._last)
                ):
                    raise ValueError
            except Exception:
                self._failed = True
                raise ResearchAdmissionRejected(503) from None
            self._last = now
            bucket = self._buckets[flow]
            while bucket and bucket[0] <= now - 60:
                bucket.popleft()
            if flow == "generation":
                # One short atomic decision, with no I/O or await under this lock.
                # Retain only accepted starts in the same global 60-second window;
                # at most ten owner/timestamp pairs, plus fifteen active owners.
                while (
                    self._generation_recent
                    and self._generation_recent[0][0] <= now - 60
                ):
                    self._generation_recent.popleft()
                if owner in self._generation_owners:
                    raise ResearchAdmissionRejected(409, "research_entry_account_busy")
                if sum(item[1] == owner for item in self._generation_recent) >= 3:
                    raise ResearchAdmissionRejected(
                        429, "research_entry_account_rate_limited"
                    )
            rate, concurrent = {
                "search": (30, 7 if self._source_scheduled else 1),
                "generation": (10, self._generation_slots),
                "control": (60, 4),
            }[flow]
            if self._active[flow] >= concurrent or len(bucket) >= rate:
                raise ResearchAdmissionRejected(429)
            bucket.append(now)
            self._active[flow] += 1
            if flow == "generation":
                assert owner is not None
                self._generation_recent.append((now, owner))
                self._generation_owners.add(owner)

    def _release(self, flow: ResearchFlow, owner: UUID | None) -> None:
        with self._lock:
            self._active[flow] -= 1
            if flow == "generation":
                assert owner is not None
                self._generation_owners.remove(owner)


class _AdmissionLease:
    """Release a slot without mutating original frozen service exceptions."""

    def __init__(
        self, admission: BffResearchAdmission, flow: ResearchFlow, owner: UUID | None
    ) -> None:
        self._admission, self._flow, self._owner = admission, flow, owner
        self._used = self._entered = False

    def __enter__(self) -> None:
        if self._used:
            raise ResearchAdmissionRejected(503)
        self._used = True
        self._admission._acquire(self._flow, self._owner)
        self._entered = True

    def __exit__(
        self,
        kind: type[BaseException] | None,
        value: BaseException | None,
        trace: TracebackType | None,
    ) -> Literal[False]:
        del kind, value, trace
        if self._entered:
            self._entered = False
            self._admission._release(self._flow, self._owner)
        return False
