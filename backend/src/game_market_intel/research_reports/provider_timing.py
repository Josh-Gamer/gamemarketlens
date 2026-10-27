"""Local SDK intervals, separate from execution receipts and fee settlement.

A completed transport is an application observation, never proof of supplier
GPU time or remote termination after a timeout. No authority or body is retained.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(slots=True)
class ProviderTiming:
    invoked_at: str | None = None
    transport_started_at: str | None = None
    transport_finished_at: str | None = None
    transport_elapsed_ms: int | None = None
    transport_total_ms: int = 0
    response_received_at: str | None = None
    response_received_elapsed_ms: int | None = None
    _invoked_clock: float | None = None

    @contextmanager
    def transport(self) -> Iterator[None]:
        """Measure one create/GET and JSON decoding, excluding later DB receipts."""
        started = time.monotonic()
        self.transport_started_at = datetime.now(UTC).isoformat()
        if self._invoked_clock is None:
            self._invoked_clock = started
            self.invoked_at = self.transport_started_at
        returned = False
        try:
            yield
            returned = True
        finally:
            finished = time.monotonic()
            self.transport_finished_at = datetime.now(UTC).isoformat()
            self.transport_elapsed_ms = max(0, round((finished - started) * 1000))
            self.transport_total_ms += self.transport_elapsed_ms
            if returned:
                self.response_received_at = self.transport_finished_at
                self.response_received_elapsed_ms = max(
                    0, round((finished - self._invoked_clock) * 1000)
                )
