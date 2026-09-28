"""One process-local Web entry; durable claims, never this cache, own the budget."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from game_market_intel.publication.assets import (
    MAX_IMAGE_BYTES,
    MAX_TOTAL_BYTES,
    AssetBundle,
)


@dataclass(frozen=True, slots=True)
class CachedVisual:
    claim: UUID
    bundle: AssetBundle


class WindowedVisualCache:
    """The enclosing delivery binds owner/report/hash/game/use and its cutoff."""

    def __init__(self, cutoff: datetime, clock: Callable[[], datetime]) -> None:
        self._cutoff, self._clock = cutoff, clock
        self._lock = threading.Lock()
        self._entry: CachedVisual | None = None
        self._timer: threading.Timer | None = None
        self._closed = False

    @contextmanager
    def prepare(self) -> Iterator[bool]:
        acquired = self._lock.acquire(blocking=False)
        try:
            yield acquired and not self._closed
        finally:
            if acquired:
                self._lock.release()

    def get(self) -> CachedVisual | None:
        # Caller holds the preparation lock; never return after the fixed cutoff.
        if self._closed or self._clock() >= self._cutoff:
            self._entry = None
        return self._entry

    def put(self, claim: UUID, bundle: AssetBundle) -> None:
        if (
            self._closed
            or self._clock() >= self._cutoff
            or not 1 <= len(bundle.images) <= 3
            or any(not 1 <= len(i.data) <= MAX_IMAGE_BYTES for i in bundle.images)
            or sum(len(i.data) for i in bundle.images) > MAX_TOTAL_BYTES
        ):
            return
        self._entry = CachedVisual(claim, bundle)
        self._timer = threading.Timer(
            max(0, (self._cutoff - self._clock()).total_seconds()), self.close
        )
        self._timer.daemon = True
        self._timer.start()

    def discard(self) -> None:
        self._entry = None
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self.discard()
