"""Fixed process-local auth budgets without request or identity retention."""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from threading import Lock
from typing import Literal

type AuthFlow = Literal["initiation", "callback"]


class AuthAdmissionRejected(Exception):
    def __init__(self, status: int) -> None:
        self.status = status
        super().__init__("Authentication admission unavailable.")


class BffAuthAdmission:
    __slots__ = ("_clock", "_buckets", "_active", "_last", "_failed", "_lock")

    def __init__(self, monotonic_clock: Callable[[], float]) -> None:
        if not callable(monotonic_clock):
            raise ValueError("Invalid authentication admission clock.")
        self._clock = monotonic_clock
        self._buckets: dict[AuthFlow, deque[float]] = {
            "initiation": deque(),
            "callback": deque(),
        }
        self._active = 0
        self._last: float | None = None
        self._failed = False
        self._lock = Lock()

    def __repr__(self) -> str:
        return "BffAuthAdmission()"

    @contextmanager
    def admit(self, flow: AuthFlow) -> Iterator[None]:
        with self._lock:
            if self._failed or type(flow) is not str or flow not in self._buckets:
                raise AuthAdmissionRejected(503)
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
                raise AuthAdmissionRejected(503) from None
            self._last = now
            bucket = self._buckets[flow]
            while bucket and bucket[0] <= now - 60:
                bucket.popleft()
            limit = 10 if flow == "initiation" else 60
            if self._active >= 4 or len(bucket) >= limit:
                raise AuthAdmissionRejected(429)
            bucket.append(now)
            self._active += 1
        try:
            yield
        finally:
            with self._lock:
                self._active -= 1
