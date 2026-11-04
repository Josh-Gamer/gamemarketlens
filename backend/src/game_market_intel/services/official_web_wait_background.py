"""Application-owned delayed receipt lookup; no product or model execution slot.

SQL owns due times, finite ordinals and authority. A failed or ambiguous lookup
never gets retried locally; the next step must obtain another committed claim.
Composition must stop this worker before closing its executor or database pools.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextvars import Context
from datetime import UTC, datetime
from functools import partial
from typing import Protocol
from uuid import UUID, uuid4

from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.official_web_wait_claim import (
    WebAccountingClaim,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)

_LOG = logging.getLogger(__name__)
_POLL_SECONDS = 30.0
_FAILURE_SECONDS = (30.0, 60.0, 300.0)


class AccountingWaitStore(Protocol):
    def claim(self, worker: UUID) -> WebAccountingClaim | None: ...
    def reconcile(self) -> int: ...
    def next_lookup_at(self) -> datetime | None: ...


type Lookup = Callable[[WebAccountingClaim], Awaitable[OfficialWebAccountingWait]]


class OfficialWebWaitBackground:
    def __init__(
        self,
        store: AccountingWaitStore,
        executor: ResearchReportSyncExecutor,
        lookup: Lookup,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._store, self._executor, self._lookup = store, executor, lookup
        self._clock = clock
        self._loop = asyncio.get_running_loop()
        self._wake = asyncio.Event()
        self._stopping = False
        self._runner: asyncio.Task[None] | None = None

    def __repr__(self) -> str:
        return "OfficialWebWaitBackground()"

    def _bound(self) -> None:
        if asyncio.get_running_loop() is not self._loop:
            raise RuntimeError("Web accounting worker loop is unavailable.")

    def start(self) -> None:
        self._bound()
        if self._runner is not None or self._stopping:
            raise RuntimeError("Web accounting worker was already started or closed.")
        # No inherited request, owner, password or execution context.
        self._runner = asyncio.create_task(self._run(), context=Context())

    def changed(self) -> None:
        self._bound()
        if not self._stopping:
            self._wake.set()

    async def step(self) -> float:
        self._bound()
        if self._stopping:
            return _POLL_SECONDS
        await self._executor.run(self._store.reconcile)
        if self._stopping:
            return _POLL_SECONDS
        claim = await self._executor.run(partial(self._store.claim, uuid4()))
        if self._stopping:
            # An acknowledged unused claim expires in SQL; do not reset it.
            return _POLL_SECONDS
        if claim is not None:
            claim.require_live(claim.lookup.worker_id, now=self._clock())
            await self._lookup(claim)
            await self._executor.run(self._store.reconcile)
        due = await self._executor.run(self._store.next_lookup_at)
        if due is None:
            return _POLL_SECONDS
        return min(_POLL_SECONDS, max(1.0, (due - self._clock()).total_seconds()))

    async def _run(self) -> None:
        failures = 0
        while not self._stopping:
            self._wake.clear()
            try:
                delay = await self.step()
                failures = 0
            except asyncio.CancelledError:
                raise
            except Exception:
                # No exception body, query parameters, credentials or source text.
                _LOG.warning("Web accounting lookup outcome requires stored recovery.")
                delay = _FAILURE_SECONDS[min(failures, len(_FAILURE_SECONDS) - 1)]
                failures += 1
            if not self._stopping:
                try:
                    await asyncio.wait_for(self._wake.wait(), timeout=delay)
                except TimeoutError:
                    pass

    async def aclose(self) -> None:
        self._bound()
        self._stopping = True
        self._wake.set()
        runner = self._runner
        if runner is None:
            return
        if not runner.done() and not runner.cancelling():
            # The lookup owner drains received-receipt completion on cancellation.
            # Repeated close cannot inject another cancellation into that drain.
            runner.cancel()
        while not runner.done():
            try:
                await asyncio.shield(runner)
            except asyncio.CancelledError:
                if runner.done():
                    break
        if not runner.cancelled():
            runner.result()
