"""C source accounting on owned short transactions; no runtime activation."""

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
from game_market_intel.research_reports.automatic_news_plan import AutomaticNewsBinding
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.news_collection_completion import (
    NewsQueueOmission,
    NewsTransportFailure,
    OrdinaryNewsFailure,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_plan import (
    NewsExecutionPlan,
    PlannedNewsSource,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.sources.steam_news import SteamNewsSnapshot
from game_market_intel.storage.postgresql.news_collection import (
    PostgresqlNewsCollectionRepository,
)
from game_market_intel.storage.postgresql.news_projection import (
    PostgresqlNewsProjectionRepository,
)


class NewsCollectionUnitOfWork(Protocol):
    @property
    def news_collection(self) -> PostgresqlNewsCollectionRepository: ...
    @property
    def news_projections(self) -> PostgresqlNewsProjectionRepository: ...
    def __enter__(self) -> NewsCollectionUnitOfWork: ...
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


class DurableNewsCollection:
    """Provider I/O never holds SQL; cancellation drains the supplied executor.

    The journal is updated only after acknowledged commit, even if cancellation
    discards the worker result. Unknown acknowledgement stops all new work.
    Responses may still be accounted after cancellation or authority expiry;
    their original owner/session binding cannot authorize another dispatch.
    """

    def __init__(
        self,
        factory: Callable[[UUID], NewsCollectionUnitOfWork],
        executor: ResearchReportSyncExecutor,
        initial: NewsCollectionRun,
        *,
        check: Callable[[], None],
    ) -> None:
        self._journal = NewsCollectionRun.model_validate_json(initial.model_dump_json())
        self._context = ProductExecutionContext(
            initial.owner_user_id, initial.attempt_id, initial.request_sha256
        )
        self._worker = _worker(self._context)
        if initial.state != "collecting":
            raise ResearchCostUnavailable()
        self._factory, self._executor, self._check = factory, executor, check
        self._lock = asyncio.Lock()
        self._uncertain = False

    @property
    def journal(self) -> NewsCollectionRun:
        return self._journal

    def _active(self) -> None:
        if self._uncertain or self._journal.state != "collecting":
            raise ResearchCostUnavailable()
        if _worker(self._context) != self._worker:
            raise SessionAuthorizationRequired()
        self._check()

    def _source(
        self, plan: NewsExecutionPlan, operation: UUID, source: PlannedNewsSource
    ) -> int:
        if (
            plan != self._journal.binding.plan
            or operation != self._journal.run_id
            or source not in plan.sources
        ):
            raise ResearchCostUnavailable()
        return plan.sources.index(source)

    def require_dispatch(
        self, plan: NewsExecutionPlan, operation: UUID, source: PlannedNewsSource
    ) -> None:
        self._source(plan, operation, source)
        self._active()

    def _write(
        self,
        command: Callable[
            [NewsCollectionUnitOfWork, NewsCollectionRun], NewsCollectionRun
        ],
        *,
        completing: bool,
    ) -> NewsCollectionRun:
        if self._uncertain:
            raise ResearchCostUncertain()
        if not completing:
            self._active()
        committing = False
        try:
            with (
                authorization_scope(self._worker.authorization),
                completion_scope(completing),
                self._factory(self._context.owner_user_id) as uow,
            ):
                # Repository commands own canonical policy/fee/owner/job locks.
                # Do not pre-lock an owner or retain this transaction over HTTP.
                result = command(uow, self._journal)
                if not completing:
                    self._active()
                committing = True
                uow.commit()
            self._journal = result
            return result
        except Exception:
            if committing:
                self._uncertain = True
                raise ResearchCostUncertain() from None
            raise

    async def _mutate(
        self,
        command: Callable[
            [NewsCollectionUnitOfWork, NewsCollectionRun], NewsCollectionRun
        ],
        *,
        completing: bool = False,
    ) -> NewsCollectionRun:
        async with self._lock:
            return await self._executor.run(
                lambda: self._write(command, completing=completing)
            )

    async def dispatched(
        self, plan: NewsExecutionPlan, operation: UUID, source: PlannedNewsSource
    ) -> None:
        self.require_dispatch(plan, operation, source)
        index = self._source(plan, operation, source)
        await self._mutate(
            lambda uow, prior: uow.news_collection.command(
                prior, "dispatch", source_index=index
            )
        )
        self._active()

    async def observed(
        self,
        plan: NewsExecutionPlan,
        operation: UUID,
        source: PlannedNewsSource,
        observation: CollectionObservation,
    ) -> None:
        index = self._source(plan, operation, source)

        def command(
            uow: NewsCollectionUnitOfWork, prior: NewsCollectionRun
        ) -> NewsCollectionRun:
            returned = uow.news_collection.command(
                prior, "return", source_index=index, observation=observation
            )
            # Explicit included-source settlement, never missing-response = zero.
            return uow.news_collection.command(returned, "settle", source_index=index)

        await self._mutate(command, completing=True)

    async def transport_failed(
        self,
        plan: NewsExecutionPlan,
        operation: UUID,
        source: PlannedNewsSource,
        reason: NewsTransportFailure,
    ) -> None:
        index = self._source(plan, operation, source)
        if source.source_charge != "explicitly-included-no-incremental-charge":
            raise ResearchCostUnavailable()
        await self._mutate(
            lambda uow, prior: uow.news_collection.command(
                prior, "transport_failure", source_index=index, reason=reason
            ),
            completing=True,
        )

    async def require_known(self) -> None:
        def inspect() -> None:
            if self._uncertain:
                raise ResearchCostUncertain()
            with (
                authorization_scope(self._worker.authorization),
                self._factory(self._context.owner_user_id) as uow,
            ):
                prior = uow.news_collection.read(
                    self._journal.report_id, self._journal.run_id
                )
                if prior != self._journal or any(
                    row.state in {"dispatched", "returned"}
                    for row in prior.collection_receipts
                ):
                    raise ResearchCostUncertain()

        async with self._lock:
            await self._executor.run(inspect)

    async def publish(self, index: int, snapshot: SteamNewsSnapshot) -> None:
        await self._mutate(
            lambda uow, prior: uow.news_projections.publish(prior, index, snapshot)
        )

    async def omit(
        self, index: int, reason: OrdinaryNewsFailure | NewsQueueOmission
    ) -> None:
        action: Literal["queue_release", "ordinary_failure"] = (
            "queue_release"
            if reason in {"source_queue_busy", "source_wait_expired"}
            else "ordinary_failure"
        )
        await self._mutate(
            lambda uow, prior: uow.news_collection.command(
                prior, action, source_index=index, reason=reason
            )
        )

    async def finish(self) -> NewsCollectionRun:
        return await self._mutate(
            lambda uow, prior: uow.news_collection.command(prior, "close")
        )

    async def abort(self) -> NewsCollectionRun:
        # No replay or guessed release after a lost commit acknowledgement.
        # The durable recovery owner inspects that ambiguous transition.
        if self._uncertain:
            raise ResearchCostUncertain()
        if self._journal.state != "collecting":
            return self._journal
        return await self._mutate(
            lambda uow, prior: uow.news_collection.command(prior, "fail"),
            completing=True,
        )


async def register_news_collection(
    factory: Callable[[UUID], NewsCollectionUnitOfWork],
    executor: ResearchReportSyncExecutor,
    context: ProductExecutionContext,
    binding: AutomaticNewsBinding,
    run_id: UUID,
    *,
    check: Callable[[], None],
) -> DurableNewsCollection:
    """Commit exact C inventory before constructing any provider turn."""
    worker = _worker(context)
    check()

    def register() -> DurableNewsCollection:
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
                initial = uow.news_collection.register(context, run_id, binding)
                result = DurableNewsCollection(factory, executor, initial, check=check)
                check()
                committing = True
                uow.commit()
            return result
        except Exception:
            if committing:
                raise ResearchCostUncertain() from None
            raise

    return await executor.run(register)
