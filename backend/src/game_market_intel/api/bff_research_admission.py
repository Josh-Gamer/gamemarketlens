"""Fixed process-local research admission, without identity or request retention."""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable
from threading import Lock
from types import TracebackType
from typing import Literal

type ResearchFlow = Literal["search", "generation", "control"]


class ResearchAdmissionRejected(Exception):
    def __init__(self, status: int) -> None:
        self.status = status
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
    )

    def __init__(
        self, monotonic_clock: Callable[[], float], *, scheduled: bool = False
    ) -> None:
        self._generation_slots = 15 if scheduled else 1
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

    def admit(self, flow: ResearchFlow) -> _AdmissionLease:
        return _AdmissionLease(self, flow)

    def _acquire(self, flow: ResearchFlow) -> None:
        with self._lock:
            if self._failed or type(flow) is not str or flow not in self._buckets:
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
            rate, concurrent = {
                "search": (30, 1),
                "generation": (10, self._generation_slots),
                "control": (60, 4),
            }[flow]
            if self._active[flow] >= concurrent or len(bucket) >= rate:
                raise ResearchAdmissionRejected(429)
            bucket.append(now)
            self._active[flow] += 1

    def _release(self, flow: ResearchFlow) -> None:
        with self._lock:
            self._active[flow] -= 1


class _AdmissionLease:
    """Release a slot without mutating original frozen service exceptions."""

    def __init__(self, owner: BffResearchAdmission, flow: ResearchFlow) -> None:
        self._owner, self._flow = owner, flow
        self._used = self._entered = False

    def __enter__(self) -> None:
        if self._used:
            raise ResearchAdmissionRejected(503)
        self._used = True
        self._owner._acquire(self._flow)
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
            self._owner._release(self._flow)
        return False
