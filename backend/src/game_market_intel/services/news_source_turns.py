"""Exact Steam News turns on the existing source scheduler, without a new route."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID, uuid5

import httpx

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.news_collection_completion import (
    NewsTransportFailure,
)
from game_market_intel.research_reports.news_plan import (
    NewsExecutionPlan,
    PlannedNewsSource,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.source_scheduling import (
    SourceTurnExpired,
    SourceWaitRejected,
    SourceWork,
)
from game_market_intel.sources.steam_news import SteamNewsRequest, SteamNewsSnapshot
from game_market_intel.sources.steam_news_source import (
    NEWS_SECONDS,
    SteamNewsSource,
    SteamNewsSourceError,
    SteamNewsTransportError,
)


class NewsCollectionAccounting(Protocol):
    """The durable C owner must bind the plan/operation before these calls.

    Each mutation is a short, cancellation-drained transaction. Dispatch is
    compare-and-set once; an uncertain commit must stop this run. Observation
    records safe response metadata and explicit included-source settlement.
    transport_failed requires an acknowledged dispatch and the exact included
    price; require_known cannot infer zero risk from a missing response ID alone.
    The caller owns closure/release of unconsumed reservations on every exit.
    """

    def require_dispatch(
        self, plan: NewsExecutionPlan, operation: UUID, source: PlannedNewsSource
    ) -> None: ...
    async def dispatched(
        self, plan: NewsExecutionPlan, operation: UUID, source: PlannedNewsSource
    ) -> None: ...
    async def observed(
        self,
        plan: NewsExecutionPlan,
        operation: UUID,
        source: PlannedNewsSource,
        observation: CollectionObservation,
    ) -> None: ...
    async def transport_failed(
        self,
        plan: NewsExecutionPlan,
        operation: UUID,
        source: PlannedNewsSource,
        reason: NewsTransportFailure,
    ) -> None: ...
    async def require_known(self) -> None: ...


class NewsSourceTurns:
    """One turn per exact planned subject; no batch lock or re-entry retry.

    Queue waiting precedes the eight-second transport lifecycle. Later sources
    retain their service allowance, and the fixed collection cutoff preserves
    the model queue/roles/completion budget. A reconstructed object still needs
    the durable owner's single-dispatch fence; this local set is not that fence.
    No production C registration or persistence implementation is supplied here.
    """

    def __init__(
        self,
        gate: SourceAcquisitionGate,
        plan: NewsExecutionPlan,
        operation: UUID,
        accounting: NewsCollectionAccounting,
        *,
        check: Callable[[], None],
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if not gate.scheduled or type(operation) is not UUID or not operation.int:
            raise ResearchCostUnavailable()
        if plan.cost.synthetic and not isinstance(transport, httpx.MockTransport):
            raise ValueError("Synthetic news turns require an explicit mock transport.")
        self._plan = NewsExecutionPlan.model_validate_json(plan.model_dump_json())
        self._gate, self._operation, self._accounting = gate, operation, accounting
        self._check, self._transport, self._clock = check, transport, clock
        self._remaining = set(range(len(plan.sources)))
        self._acquiring = False
        self._stopped = False
        self._loop: asyncio.AbstractEventLoop | None = None
        self._deadline: float | None = None

    def _work(self, index: int) -> SourceWork:
        self._check()
        loop = asyncio.get_running_loop()
        if self._loop is not None and self._loop is not loop:
            raise ResearchCostUnavailable()
        self._loop = loop
        now = self._clock()
        cutoff = self._plan.created_at + timedelta(
            seconds=self._plan.collection_seconds
        )
        if now < self._plan.created_at:
            raise ResearchCostUnavailable()
        remaining = (cutoff - now).total_seconds()
        # Freeze the monotonic ceiling once. Moving the wall clock backwards
        # must never extend a queue or refresh the original product budget.
        deadline = loop.time() + remaining
        self._deadline = (
            min(self._deadline, deadline) if self._deadline is not None else deadline
        )
        later = (len(self._remaining) - 1) * NEWS_SECONDS
        work = SourceWork(
            owner=self._plan.owner_user_id,
            request=uuid5(self._operation, f"news:{self._plan.sha256}:{index}"),
            provider="steam",
            purpose="report",
            deadline=min(
                self._deadline - later, loop.time() + SOURCE_WAIT_SECONDS + NEWS_SECONDS
            ),
            service_seconds=NEWS_SECONDS,
            operation=self._operation,
            step=f"news-{index}",
        )
        work.validate()
        return work

    async def acquire(self, source: PlannedNewsSource) -> SteamNewsSnapshot:
        if self._stopped or self._acquiring or source not in self._plan.sources:
            raise ResearchCostUnavailable()
        index = self._plan.sources.index(source)
        if index not in self._remaining:
            raise ResearchCostUnavailable()
        try:
            work = self._work(index)
        except BaseException:
            self._stopped = True
            raise
        self._remaining.remove(index)
        self._acquiring = True
        dispatch_acknowledged = False
        response_started = False
        response_acknowledged = False

        def check(request: SteamNewsRequest) -> None:
            if request != source.request:
                raise ResearchCostUnavailable()
            self._check()
            self._gate.require_dispatch(work.owner, "steam", requests=(work.request,))
            self._accounting.require_dispatch(self._plan, self._operation, source)

        async def dispatched(request: SteamNewsRequest) -> None:
            nonlocal dispatch_acknowledged
            check(request)
            await self._accounting.dispatched(self._plan, self._operation, source)
            dispatch_acknowledged = True

        async def observed(value: CollectionObservation) -> None:
            nonlocal response_started, response_acknowledged
            # Recording an already returned response is not a new dispatch;
            # cancellation/expiry must not erase its accounting observation.
            response_started = True
            await self._accounting.observed(self._plan, self._operation, source, value)
            response_acknowledged = True

        try:
            try:
                async with self._gate.provider(work):
                    result = await SteamNewsSource(
                        source.request,
                        check=check,
                        before_dispatch=dispatched,
                        on_response=observed,
                        synthetic=self._plan.cost.synthetic,
                        transport=self._transport,
                        utc_clock=self._clock,
                    ).acquire()
            except SourceTurnExpired as failure:
                # The scheduler clock starts before transport setup and can win
                # their deadline race. Classify only its own expiry after unwind,
                # never a caller cancellation or an accounting callback timeout.
                if dispatch_acknowledged and not response_started:
                    raise SteamNewsTransportError("news_timeout") from failure
                if response_acknowledged:
                    raise SteamNewsSourceError("news_timeout") from failure
                raise
            await self._accounting.require_known()
            self._check()
            return result
        except SteamNewsTransportError as failure:
            try:
                await self._accounting.transport_failed(
                    self._plan, self._operation, source, failure.reason
                )
                await self._accounting.require_known()
                self._check()
            except BaseException:
                self._stopped = True
                raise
            raise
        except (SteamNewsSourceError, SourceWaitRejected) as failure:
            ordinary = (
                failure.code not in {"news_permission", "news_request_rejected"}
                if isinstance(failure, SteamNewsSourceError)
                else failure.outcome_reason is not None
            )
            try:
                await self._accounting.require_known()
            except BaseException:
                self._stopped = True
                raise
            if not ordinary:
                self._stopped = True
            raise
        except BaseException:
            self._stopped = True
            raise
        finally:
            self._acquiring = False
