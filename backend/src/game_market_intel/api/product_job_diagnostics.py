"""Content-free provider correlation owned by one claimed background task.

This observation scope grants no execution, session, fee or recovery authority.
The dispatcher still starts from an empty context and validates its own claim.
"""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID


def _stderr(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


@dataclass(frozen=True, slots=True, repr=False)
class ProductJobTrace:
    request_id: UUID
    worker_id: UUID
    fence: int
    started: float

    def emit(self, event: str, **values: object) -> None:
        try:
            _stderr(
                json.dumps(
                    {
                        "receipt": "gml-product-provider-v1",
                        "event": event,
                        "product_request_id": str(self.request_id),
                        "worker_id": str(self.worker_id),
                        "fence": self.fence,
                        "utc": datetime.now(UTC).isoformat(),
                        "job_elapsed_ms": max(
                            0, round((time.monotonic() - self.started) * 1000)
                        ),
                        **values,
                    },
                    separators=(",", ":"),
                )
            )
        except Exception:
            # Logging failure cannot change dispatch, settlement or recovery.
            pass


_current: ContextVar[ProductJobTrace | None] = ContextVar(
    "gmi_product_job_trace", default=None
)


def current_product_job_trace() -> ProductJobTrace | None:
    return _current.get()


@contextmanager
def product_job_diagnostics(
    request_id: UUID, worker_id: UUID, fence: int
) -> Iterator[None]:
    """Retain opaque references only, never the claim, owner, session or input."""
    token = _current.set(
        ProductJobTrace(request_id, worker_id, fence, time.monotonic())
    )
    try:
        yield
    finally:
        _current.reset(token)
