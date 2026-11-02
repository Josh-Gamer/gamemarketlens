"""Owned short transactions for commercial calls; no runtime activation.

The supplied executor must drain its worker on cancellation. Provider I/O never
holds this unit of work. Unknown commits stop new work without guessing release.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any, Literal, Protocol
from uuid import UUID

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.product_job_execution import (
    ProductJobExecution,
    current_product_job_execution,
)
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
)
from game_market_intel.research_reports.gamalytic_collection_receipt import (
    GamalyticCollectionReceipt,
    GamalyticOrdinaryFailure,
    GamalyticQueueOmission,
    GamalyticTransportFailure,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.sources.gamalytic_detail import GamalyticDetailSnapshot
from game_market_intel.storage.postgresql.gamalytic_collection import (
    GamalyticAction,
    GamalyticReason,
    PostgresqlGamalyticCollectionRepository,
)


class GamalyticCollectionUnitOfWork(Protocol):
    @property
    def gamalytic_collection(self) -> PostgresqlGamalyticCollectionRepository: ...
    def __enter__(self) -> GamalyticCollectionUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


def _worker(context: ProductExecutionContext) -> ProductJobExecution:
    worker = current_product_job_execution(context.owner_user_id)
    if (
        worker is None
        or worker.product != context
        or worker.authorization != current_authorization()
    ):
        raise SessionAuthorizationRequired()
    return worker


class DurableGamalyticCollection:
    """A committed call journal bound to its original owner, session and worker.

    Local checks are not SQL permits. Dispatch/publication repeat current guards
    in their short transaction; late observations only finish the original call.
    """

    def __init__(
        self,
        factory: Callable[[UUID], GamalyticCollectionUnitOfWork],
        executor: ResearchReportSyncExecutor,
        initial: GamalyticCollectionRecord,
        *,
        check: Callable[[], None],
    ) -> None:
        self._journal = GamalyticCollectionRecord.model_validate_json(
            initial.model_dump_json()
        )
        self._worker = _worker(self.binding.context)
        self._factory, self._executor, self._check = factory, executor, check
        self._uncertain = False
        self._lock = asyncio.Lock()

    @property
    def journal(self) -> GamalyticCollectionRecord:
        return self._journal

    @property
    def binding(self) -> GamalyticCollectionBinding:
        return self._journal.binding

    @property
    def receipt(self) -> GamalyticCollectionReceipt:
        return self._journal.receipt

    def require_current(self) -> None:
        if self._uncertain:
            raise ResearchCostUncertain()
        if _worker(self.binding.context) != self._worker:
            raise SessionAuthorizationRequired()
        self._check()

    def _write(
        self,
        action: GamalyticAction,
        *,
        observation: CollectionObservation | None,
        snapshot: GamalyticDetailSnapshot | None,
        reason: GamalyticReason | None,
    ) -> None:
        if self._uncertain:
            raise ResearchCostUncertain()
        completing = action not in {"dispatch", "publish"}
        if not completing:
            self.require_current()
        committing = False
        try:
            with (
                authorization_scope(self._worker.authorization),
                completion_scope(completing),
                self._factory(self.binding.owner_user_id) as uow,
            ):
                result = uow.gamalytic_collection.command(
                    self._journal,
                    action,
                    observation=observation,
                    snapshot=snapshot,
                    reason=reason,
                )
                if not completing:
                    self.require_current()
                committing = True
                uow.commit()
            # Update inside the draining worker, even if its caller was cancelled.
            self._journal = result
        except Exception:
            if committing:
                self._uncertain = True
                raise ResearchCostUncertain() from None
            raise

    async def _mutate(
        self,
        action: GamalyticAction,
        *,
        observation: CollectionObservation | None = None,
        snapshot: GamalyticDetailSnapshot | None = None,
        reason: GamalyticReason | None = None,
    ) -> None:
        async with self._lock:
            await self._executor.run(
                lambda: self._write(
                    action, observation=observation, snapshot=snapshot, reason=reason
                )
            )

    async def dispatch(self) -> None:
        await self._mutate("dispatch")
        self.require_current()

    async def observe(self, observation: CollectionObservation) -> None:
        await self._mutate("observe", observation=observation)

    async def publish(self, snapshot: GamalyticDetailSnapshot) -> None:
        await self._mutate("publish", snapshot=snapshot)
        self.require_current()

    async def fail(self, reason: GamalyticOrdinaryFailure) -> None:
        await self._mutate("fail", reason=reason)

    async def transport_failed(self, reason: GamalyticTransportFailure) -> None:
        await self._mutate("transport_failed", reason=reason)

    async def release(self, reason: GamalyticQueueOmission) -> None:
        await self._mutate("release", reason=reason)


async def reserve_gamalytic_collection(
    factory: Callable[[UUID], GamalyticCollectionUnitOfWork],
    executor: ResearchReportSyncExecutor,
    phase: GamalyticPhaseBinding,
    operation: UUID,
    *,
    check: Callable[[], None],
) -> DurableGamalyticCollection:
    """Commit exact quota/journal before a turn; replay preserves its old state."""
    checked = GamalyticPhaseBinding.model_validate_json(phase.model_dump_json())
    calls = tuple(c for c in checked.calls if c.operation_id == operation)
    if len(calls) != 1:
        raise ResearchCostUnavailable()
    context = calls[0].context
    worker = _worker(context)
    check()

    def reserve() -> DurableGamalyticCollection:
        if _worker(context) != worker:
            raise SessionAuthorizationRequired()
        check()
        committing = False
        try:
            with (
                authorization_scope(worker.authorization),
                completion_scope(False),
                factory(context.owner_user_id) as uow,
            ):
                initial = uow.gamalytic_collection.reserve(checked, operation)
                if initial.binding != calls[0]:
                    raise ResearchCostUnavailable()
                result = DurableGamalyticCollection(
                    factory, executor, initial, check=check
                )
                result.require_current()
                committing = True
                uow.commit()
            return result
        except Exception:
            if committing:
                raise ResearchCostUncertain() from None
            raise

    return await executor.run(reserve)
