"""One official-web call on the shared supplier scheduler, inactive in runtime.

Search and extract share the same Tavily lane. A turn is neither a credit/money
reservation nor a model permit. The SQL successor must admit this exact parent;
this local adapter does not install it or supply an unscheduled fallback.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid5

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.source_scheduling import SourceWork
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.sources.official_web_source import OfficialWebExecutionExpired

# Existing HTTP caps are 10/12 seconds. Dispatch and response acknowledgements
# share this bounded turn; projection persistence happens after releasing it.
WEB_SERVICE_SECONDS = 30.0


class OfficialWebScheduling(Protocol):
    def turn(
        self, binding: OfficialWebCollectionBinding
    ) -> AbstractAsyncContextManager[None]: ...
    def require_dispatch(self, binding: OfficialWebCollectionBinding) -> None: ...


class OfficialWebSourceTurns:
    def __init__(
        self,
        gate: SourceAcquisitionGate,
        binding: OfficialWebCollectionBinding,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if not gate.scheduled:
            raise ResearchCostUnavailable()
        self._binding = OfficialWebCollectionBinding.model_validate_json(
            binding.model_dump_json()
        )
        self._gate, self._clock = gate, clock
        self._work: SourceWork | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    def _remaining(self) -> float:
        now = utc(self._clock())
        if now < self._binding.created_at:
            raise ResearchCostUnavailable()
        remaining = (self._binding.deadline_at - now).total_seconds()
        if remaining <= 0:
            raise OfficialWebExecutionExpired("The original web window expired.")
        return remaining

    def turn(
        self, binding: OfficialWebCollectionBinding
    ) -> AbstractAsyncContextManager[None]:
        if binding != self._binding or self._work is not None:
            raise ResearchCostUnavailable()
        remaining = self._remaining()
        loop = asyncio.get_running_loop()
        step = (
            "official-web-search"
            if isinstance(binding.request, OfficialWebSearch)
            else "official-web-extract"
        )
        work = SourceWork(
            owner=binding.owner_user_id,
            request=uuid5(binding.operation_id, f"{step}:{binding.sha256}"),
            provider="tavily",
            purpose="report",
            deadline=loop.time()
            + min(remaining, SOURCE_WAIT_SECONDS + WEB_SERVICE_SECONDS),
            service_seconds=WEB_SERVICE_SECONDS,
            operation=binding.operation_id,
            step=step,
        )
        work.validate()
        self._loop, self._work = loop, work
        return self._gate.provider(work)

    def require_dispatch(self, binding: OfficialWebCollectionBinding) -> None:
        work = self._work
        if (
            binding != self._binding
            or work is None
            or self._loop is not asyncio.get_running_loop()
        ):
            raise ResearchCostUnavailable()
        self._remaining()
        if self._loop.time() >= work.deadline:
            raise OfficialWebExecutionExpired("The original web turn expired.")
        self._gate.require_dispatch(work.owner, "tavily", requests=(work.request,))
