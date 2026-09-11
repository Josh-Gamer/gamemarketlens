"""Fixed process-local research admission, without identity or request retention."""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from threading import Lock
from typing import Literal

type ResearchFlow = Literal["search", "generation"]


class ResearchAdmissionRejected(Exception):
    def __init__(self, status: int) -> None:
        self.status = status
        super().__init__("Research admission unavailable.")


class BffResearchAdmission:
    __slots__ = ("_clock", "_buckets", "_active", "_last", "_failed", "_lock")

    def __init__(self, monotonic_clock: Callable[[], float]) -> None:
        if not callable(monotonic_clock):
            raise ValueError("Invalid research admission clock.")
        self._clock = monotonic_clock
        self._buckets: dict[ResearchFlow, deque[float]] = {
            "search": deque(),
            "generation": deque(),
        }
        self._active: dict[ResearchFlow, int] = {"search": 0, "generation": 0}
        self._last: float | None = None
        self._failed = False
        self._lock = Lock()

    def __repr__(self) -> str:
        return "BffResearchAdmission()"

    @contextmanager
    def admit(self, flow: ResearchFlow) -> Iterator[None]:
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
            if self._active[flow] or len(bucket) >= (30 if flow == "search" else 10):
                raise ResearchAdmissionRejected(429)
            bucket.append(now)
            self._active[flow] += 1
        try:
            yield
        finally:
            with self._lock:
                self._active[flow] -= 1
