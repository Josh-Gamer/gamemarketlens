"""Pause and resume the same collected C phase without reacquiring sources."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import (
    ProductJobExecution,
    current_product_job_execution,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.event_accounting_wait import (
    prepare_event_accounting_wait,
)
from game_market_intel.research_reports.event_model_input import PreparedEventInput
from game_market_intel.research_reports.event_subject_custody import with_event_subjects
from game_market_intel.research_reports.official_web_accounting_wait import (
    WEB_ACCOUNTING_WAIT_SECONDS,
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.recovered_event_input import (
    prepare_retained_event_input,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.services.news_collection_accounting import (
    NewsCollectionUnitOfWork,
)
from game_market_intel.services.product_accounting_pause import ProductAccountingPause
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.postgresql.official_web_wait_repository import (
    PostgresqlOfficialWebWaitRepository,
)


class EventWaitUnitOfWork(NewsCollectionUnitOfWork, Protocol):
    @property
    def official_web_wait(self) -> PostgresqlOfficialWebWaitRepository: ...
    def __enter__(self) -> EventWaitUnitOfWork: ...


@dataclass(frozen=True, slots=True, repr=False)
class ResumedEventInput:
    prepared: PreparedEventInput
    waiting: OfficialWebAccountingWait


class OwnedEventAccountingWait:
    def __init__(
        self,
        factory: Callable[[UUID], EventWaitUnitOfWork],
        executor: ResearchReportSyncExecutor,
        *,
        clock: Callable[[], datetime],
    ) -> None:
        self._factory, self._executor, self._clock = factory, executor, clock

    def _worker(
        self, before: AutomaticNewsInput, check: Callable[[], None]
    ) -> ProductJobExecution:
        execution = before.execution
        context = ProductExecutionContext(
            execution.owner_user_id, execution.attempt_id, execution.request_sha256
        )
        worker = current_product_job_execution(context.owner_user_id)
        if (
            worker is None
            or worker.product != context
            or current_authorization() != worker.authorization
        ):
            raise SessionAuthorizationRequired()
        if worker.authorization.admission_deadline <= self._clock():
            raise SessionAuthorizationRequired()
        check()
        if (
            execution.budget.official_web_accounting_seconds
            != WEB_ACCOUNTING_WAIT_SECONDS
        ):
            raise ResearchCostUnavailable()
        return worker

    async def resume(
        self,
        before: AutomaticNewsInput,
        policy: UniformResearchPolicy,
        quote: ProductJobQuote,
        checkpoint: ProductJobCheckpoint,
        *,
        check: Callable[[], None],
    ) -> ResumedEventInput | None:
        def capture() -> ResumedEventInput | None:
            worker = self._worker(before, check)
            with self._factory(worker.product.owner_user_id) as work:
                retained = work.official_web_wait.read(worker.product)
                if retained is None:
                    return None
                original = before.attempt.original
                if original is None:
                    raise ResearchCostUnavailable()
                journal = work.news_collection.read(
                    original.report_id, retained.waiting.news_run_id
                )
                projections = work.news_projections.capture_known(journal)
            # Full content/identity validation after the read transaction closes.
            if self._worker(before, check) != worker:
                raise SessionAuthorizationRequired()
            prepared = prepare_retained_event_input(
                before,
                worker.product,
                policy,
                quote,
                checkpoint,
                worker,
                journal,
                projections,
                retained.web[0],
                retained.web[1] if len(retained.web) == 2 else None,
                now=self._clock(),
                accounting_wait=retained.waiting,
            )
            prepared = with_event_subjects(prepared, before)
            return ResumedEventInput(prepared, retained.waiting)

        return await self._executor.run(capture)

    async def pause(
        self,
        before: AutomaticNewsInput,
        quote: ProductJobQuote,
        checkpoint: ProductJobCheckpoint,
        prepared: PreparedEventInput,
        *,
        check: Callable[[], None],
    ) -> ProductAccountingPause | None:
        def write() -> ProductAccountingPause | None:
            worker = self._worker(before, check)
            waiting = prepare_event_accounting_wait(
                before, quote, checkpoint, prepared, now=self._clock()
            )
            if waiting is None:
                return None
            committing = False
            try:
                with self._factory(worker.product.owner_user_id) as work:
                    actual = work.official_web_wait.open(waiting)
                    if actual != waiting:
                        raise ResearchCostUnavailable()
                    # SQL already fenced the worker inside this transaction.
                    # Only an acknowledged commit can return a pause receipt.
                    committing = True
                    work.commit()
            except BaseException as error:
                if committing:
                    raise ResearchCostUncertain() from error
                raise
            return ProductAccountingPause(
                before.execution, checkpoint, waiting, (worker.worker_id, worker.fence)
            )

        return await self._executor.run(write)
