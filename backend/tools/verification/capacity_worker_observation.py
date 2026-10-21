"""Bounded offline timings of thread scheduling and synchronous work.

No arguments, return values, private request IDs or exception messages are kept.
This test-only wrapper delegates to the existing threadpool and changes no limits.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import partial
from threading import Lock
from time import monotonic
from unittest.mock import patch

from starlette.concurrency import run_in_threadpool

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_product_job_worker import BffProductJobWorker
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.services.product_job_claim import ProductJobClaim
from game_market_intel.sources.database_failure_diagnostics import (
    database_failure_label,
)
from tools.verification.capacity_admission_observation import request_sequence


@contextmanager
def observe_workers(
    sink: Callable[[list[dict[str, object]], int], None], *, limit: int = 4096
) -> Iterator[None]:
    if type(limit) is not int or not 1 <= limit <= 8192:
        raise ValueError("Worker timing limit is invalid.")
    original = run_in_threadpool
    if getattr(common, "run_in_threadpool") is not original:
        raise RuntimeError("Original thread executor is unavailable.")
    rows: list[dict[str, object]] = []
    dropped = 0
    lock = Lock()
    epoch = monotonic()

    async def timed[T](
        operation: Callable[..., T], *args: object, **kwargs: object
    ) -> T:
        submitted = monotonic()
        named: object = operation
        while isinstance(named, partial):
            named = named.func
        label = getattr(named, "__qualname__", type(named).__qualname__)
        if not isinstance(label, str):
            label = "callable"

        def invoke() -> T:
            nonlocal dropped
            started = monotonic()
            outcome = "returned"
            try:
                return operation(*args, **kwargs)
            except BaseException:
                outcome = "raised"
                raise
            finally:
                ended = monotonic()
                with lock:
                    if len(rows) < limit:
                        rows.append(
                            dict(
                                operation=label[:160],
                                request=request_sequence.get(),
                                submitted=submitted - epoch,
                                started=started - epoch,
                                ended=ended - epoch,
                                scheduling_seconds=started - submitted,
                                execution_seconds=ended - started,
                                outcome=outcome,
                            )
                        )
                    else:
                        dropped += 1

        return await run_in_threadpool(invoke)

    try:
        with patch.object(common, "run_in_threadpool", timed):
            yield
    finally:
        sink(rows, dropped)


@contextmanager
def observe_product_renewals(
    sink: Callable[..., None],
) -> Iterator[None]:
    """Observe synthetic renewal including auth checks; never retry or alter it.

    Use only inside the isolated queue fixture. Record its fictional task/fence
    and safe outcome, never session identifiers, credentials, inputs or messages.
    """
    original = BffProductJobWorker._renew

    def observed(
        worker: BffProductJobWorker, claim: ProductJobClaim
    ) -> ProductJobLease | None:
        started = monotonic()
        fields: dict[str, object] = dict(
            request_id=str(claim.lease.request_id),
            fence=claim.lease.fence,
        )
        sink("product_renewal_begin", **fields)
        try:
            result = original(worker, claim)
        except BaseException as error:
            sink(
                "product_renewal_end",
                outcome="raised",
                category=type(error).__name__,
                database_failure=database_failure_label(error) or "unclassified",
                elapsed=monotonic() - started,
                **fields,
            )
            raise
        sink(
            "product_renewal_end",
            outcome="renewed" if result is not None else "refused",
            expires_at=result.expires_at.isoformat() if result else None,
            elapsed=monotonic() - started,
            **fields,
        )
        return result

    with patch.object(BffProductJobWorker, "_renew", observed):
        yield
