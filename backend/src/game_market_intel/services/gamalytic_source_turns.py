"""Commercial detail turns on the shared supplier scheduler.

This adds no runtime factory or database grant. The compatible SQL successor must
admit the Gamalytic parent and exact dispatch before production can use this lane.
Daily allowance, account/request binding and execution fencing remain separate.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid5

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
    GamalyticSourceWindowExpired,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.source_scheduling import SourceWork

# Dispatch/observation accounting and the existing ten-second HTTP lifecycle.
# Neither this service ceiling nor queue admission increases daily allowance.
GAMALYTIC_SERVICE_SECONDS = 30.0


class GamalyticSourceScheduling(Protocol):
    def turn(
        self, binding: GamalyticCollectionBinding
    ) -> AbstractAsyncContextManager[None]: ...
    def require_dispatch(self, binding: GamalyticCollectionBinding) -> None: ...


class GamalyticSourceTurns:
    """One supplier turn, never a batch lock or a new model execution permit.

    The exact operation survives reconstruction; SQL must reject a repeated
    dispatch. The local one-use flag is only an additional guard. Waiting leaves
    other suppliers available and shares the existing owner fairness policy.
    """

    def __init__(
        self,
        gate: SourceAcquisitionGate,
        binding: GamalyticCollectionBinding,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if not gate.scheduled:
            raise ResearchCostUnavailable()
        self._binding = GamalyticCollectionBinding.model_validate_json(
            binding.model_dump_json()
        )
        self._gate, self._clock = gate, clock
        self._work: SourceWork | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    def turn(
        self, binding: GamalyticCollectionBinding
    ) -> AbstractAsyncContextManager[None]:
        if binding != self._binding or self._work is not None:
            raise ResearchCostUnavailable()
        now = utc(self._clock())
        if now < binding.created_at:
            raise TimeoutError("The original Gamalytic execution window expired.")
        if now >= binding.deadline_at:
            raise GamalyticSourceWindowExpired(
                "The original Gamalytic execution window expired."
            )
        loop = asyncio.get_running_loop()
        self._loop = loop
        work = SourceWork(
            owner=binding.owner_user_id,
            request=uuid5(binding.operation_id, f"gamalytic-detail:{binding.sha256}"),
            provider="gamalytic",
            purpose="report",
            deadline=loop.time()
            + min(
                (binding.deadline_at - now).total_seconds(),
                SOURCE_WAIT_SECONDS + GAMALYTIC_SERVICE_SECONDS,
            ),
            service_seconds=GAMALYTIC_SERVICE_SECONDS,
            operation=binding.operation_id,
            step="gamalytic-detail",
        )
        work.validate()
        self._work = work
        return self._gate.provider(work)

    def require_dispatch(self, binding: GamalyticCollectionBinding) -> None:
        work = self._work
        if (
            binding != self._binding
            or work is None
            or self._loop is not asyncio.get_running_loop()
        ):
            raise ResearchCostUnavailable()
        now = utc(self._clock())
        if now < binding.created_at:
            raise TimeoutError("The original Gamalytic execution window expired.")
        if now >= binding.deadline_at or self._loop.time() >= work.deadline:
            raise GamalyticSourceWindowExpired(
                "The original Gamalytic execution window expired."
            )
        self._gate.require_dispatch(work.owner, "gamalytic", requests=(work.request,))
