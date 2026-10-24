"""Exact history acquisition with one same-run dispatch and explicit settlement."""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from datetime import UTC, datetime

import httpx
from pydantic import SecretStr

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.competition_plan import (
    CompetitionPlan,
    PlannedHistory,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.sources.competition_transport import CollectionAccounting
from game_market_intel.sources.itad_history import (
    ItadHistorySource,
    ItadHistoryTransportError,
)
from game_market_intel.sources.itad_history_contract import (
    HistoryRequest,
    HistorySnapshot,
)


class CompetitiveHistorySource:
    def __init__(
        self,
        key: SecretStr | Callable[[], SecretStr],
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._key, self._transport = key, transport
        self._utc, self._clock = utc_clock, clock

    async def acquire(
        self,
        plan: CompetitionPlan,
        history: PlannedHistory,
        accounting: CollectionAccounting,
        *,
        check: Callable[[], None],
    ) -> HistorySnapshot:
        check()
        plan.require_current(plan.model_plan.owner_user_id, self._utc())
        if history not in plan.histories or (
            history.use.synthetic
            and not isinstance(self._transport, httpx.MockTransport)
        ):
            raise ResearchCostUnavailable()
        index = plan.histories.index(history)
        call = next(row for row in plan.calls if row.call_id == f"history-{index}")
        attempted = False
        returned = False
        started = self._clock()

        async def dispatch(request: HistoryRequest) -> None:
            nonlocal attempted, started
            check()
            if attempted or request != history.request:
                raise ResearchCostUnavailable()
            attempted = True
            try:
                await accounting.transition(call, "dispatched")
            except Exception:
                raise ResearchCostUncertain() from None
            check()
            accounting.require_dispatch(call)
            started = self._clock()

        async def response(status: int, received: int, complete: bool) -> None:
            nonlocal returned
            if not attempted or returned:
                raise ResearchCostUnavailable()
            returned = True
            observation = CollectionObservation(
                status_code=status,
                received_bytes=received,
                body_complete=complete,
                elapsed_ms=max(0, math.ceil((self._clock() - started) * 1000)),
            )
            try:
                await accounting.transition(call, "returned", observation)
                await accounting.transition(call, "settled")
            except Exception:
                raise ResearchCostUncertain() from None

        source = ItadHistorySource(
            self._key() if callable(self._key) else self._key,
            before_dispatch=dispatch,
            on_response=response,
            transport=self._transport,
            utc_clock=self._utc,
            clock=self._clock,
        )
        try:
            result = await source.acquire(history.request, history.use)
        except ItadHistoryTransportError as error:
            if not plan.supports_collection_lifecycle:
                raise
            if (
                not attempted
                or returned
                or plan.source_charge != "explicitly-included-no-incremental-charge"
            ):
                raise ResearchCostUncertain() from None
            # This is the already consumed, explicitly included source call.
            # No response, evidence, refund or retry authority is invented.
            try:
                await accounting.transition(
                    call,
                    "transport_timeout"
                    if error.category == "itad_timeout"
                    else "transport_failure",
                )
            except Exception:
                raise ResearchCostUncertain() from None
            raise
        if not returned:
            raise ResearchCostUncertain()
        check()
        history.use.authorize(history.request, self._utc())
        return result
