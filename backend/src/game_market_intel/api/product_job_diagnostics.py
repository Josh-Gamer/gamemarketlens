"""Content-free provider correlation owned by one claimed background task.

This observation scope grants no execution, session, fee or recovery authority.
The dispatcher still starts from an empty context and validates its own claim.
"""

from __future__ import annotations

import json
import re
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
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


_PRODUCT_SQL = frozenset(
    {
        "read_news_collection",
        "read_news_projection",
        "capture_event_publication",
        "capture_news_model_completion",
        "publish_reviewed_news",
        "publish_news_absence",
        "read_saved_news_outcome",
        "news_collection_command",
        "lock_daily_product_execution",
        "synchronize_closed_daily_product",
        "daily_product_operation",
        "source_turn_command",
        "request_site_check",
    }
)


@contextmanager
def observe_product_database(
    phase: Literal["execute", "close_unfinished"],
) -> Iterator[None]:
    try:
        yield
    except Exception as error:
        trace = current_product_job_trace()
        if trace is None:
            raise
        # Loading the disabled web app must not initialize database drivers.
        from psycopg import errors as pg_errors
        from sqlalchemy.exc import DBAPIError

        cause: BaseException | None = error
        for _ in range(8):
            if cause is None:
                break
            if isinstance(cause, DBAPIError):
                statement = cause.statement
                match = re.match(
                    r"SELECT\s+(?:\* FROM\s+)?gmi\.([a-z_]+)\(", statement or ""
                )
                operation = (
                    match[1] if match and match[1] in _PRODUCT_SQL else "unclassified"
                )
                state = getattr(cause.orig, "sqlstate", None)
                try:
                    if type(state) is str and re.fullmatch(r"[0-9A-Z]{5}", state):
                        pg_errors.lookup(state)
                    else:
                        state = None
                except KeyError:
                    state = None
                detail = {}
                if operation == "capture_event_publication" and state == "P0001":
                    from game_market_intel.sources.event_capture_diagnostics import (
                        event_capture_reason,
                    )

                    detail["reason"] = event_capture_reason(cause.orig)
                elif operation == "source_turn_command" and state == "P0001":
                    diagnostic = getattr(cause.orig, "diag", None)
                    if getattr(diagnostic, "message_primary", None) == (
                        "Product job execution lease unavailable."
                    ):
                        detail["reason"] = "execution_lease_unavailable"
                trace.emit(
                    "database_failure",
                    phase=phase,
                    operation=operation,
                    sqlstate=state,
                    **detail,
                )
                break
            cause = cause.__cause__ or (
                None if cause.__suppress_context__ else cause.__context__
            )
        raise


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
