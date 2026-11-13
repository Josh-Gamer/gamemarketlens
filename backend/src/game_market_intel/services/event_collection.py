"""Concurrent owned C sources; no model permit, success or publication here.

Both collectors persist their own outcomes before returning. Ordinary source
failures remain evidence gaps; authority/fee/lease failures cancel fresh work and
drain existing tasks. Original checkpoints and source clocks are never renewed.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from threading import Event
from uuid import UUID, uuid5

import httpx

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_news_phase import prepare_news_phase
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.event_model_input import (
    PreparedEventInput,
    prepare_event_model_input,
)
from game_market_intel.research_reports.event_subject_custody import with_event_subjects
from game_market_intel.research_reports.news_collection_run import (
    NewsCollectionRun,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.services.news_collection import collect_saved_news
from game_market_intel.services.news_collection_accounting import (
    NewsCollectionUnitOfWork,
    register_news_collection,
)
from game_market_intel.services.owned_official_web_phase import OwnedOfficialWebPhase
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate


async def collect_event_input(
    captured: AutomaticNewsInput,
    policy: UniformResearchPolicy,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    factory: Callable[[UUID], NewsCollectionUnitOfWork],
    executor: ResearchReportSyncExecutor,
    gate: SourceAcquisitionGate,
    web: OwnedOfficialWebPhase,
    *,
    cancelled: Callable[[], bool],
    check: Callable[[], None],
    transport: httpx.AsyncBaseTransport | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> PreparedEventInput:
    """Acquire independent sources without holding a model or SQL transaction.

    The caller captures the pre-collection input/checkpoint through owned storage.
    Each registration independently checks current authority and saved input.
    Returned custody can contain no substantive text or unknown source costs;
    neither condition is admission to models or proof of successful C completion.
    """
    execution = captured.execution
    context = ProductExecutionContext(
        execution.owner_user_id, execution.attempt_id, execution.request_sha256
    )
    worker = current_product_job_execution(context.owner_user_id)
    stopped = Event()

    def active() -> None:
        if (
            worker is None
            or worker.product != context
            or current_product_job_execution(context.owner_user_id) != worker
            or current_authorization() != worker.authorization
        ):
            raise SessionAuthorizationRequired()
        if stopped.is_set() or cancelled():
            raise ResearchCostUnavailable()
        check()

    active()
    if execution.version != "automatic-research-plan-v7" or not gate.scheduled:
        raise ResearchCostUnavailable()
    binding = prepare_news_phase(
        captured, context, policy, quote, checkpoint, now=clock()
    )

    async def steam() -> NewsCollectionRun:
        active()
        accounting = await register_news_collection(
            factory,
            executor,
            context,
            binding,
            uuid5(context.attempt_id, "news:" + execution.sha256),
            check=active,
        )
        return await collect_saved_news(
            accounting, gate, check=active, transport=transport, clock=clock
        )

    async def guarded[T](work: Callable[[], Awaitable[T]]) -> T:
        try:
            active()
            return await work()
        except BaseException:
            # Set this before the sibling can take another dispatch turn.
            stopped.set()
            raise

    steam_task = asyncio.create_task(guarded(steam))
    web_task = asyncio.create_task(
        guarded(
            lambda: web.execute(execution, quote, cancelled=cancelled, check=active)
        )
    )
    try:
        await asyncio.gather(steam_task, web_task)
    except BaseException as failure:
        stopped.set()
        for task in (steam_task, web_task):
            if not task.done() and not task.cancelling():
                task.cancel()
        pending = asyncio.gather(steam_task, web_task, return_exceptions=True)
        interrupted = isinstance(failure, asyncio.CancelledError)
        while True:
            try:
                outcomes = await asyncio.shield(pending)
                break
            except asyncio.CancelledError:
                interrupted = True
        unknown = next(
            (value for value in outcomes if isinstance(value, ResearchCostUncertain)),
            None,
        )
        if interrupted:
            raise asyncio.CancelledError() from (unknown or failure)
        if unknown is not None:
            raise unknown from failure
        raise

    active()
    journal, collected = steam_task.result(), web_task.result()

    def prepare() -> PreparedEventInput:
        active()
        with factory(context.owner_user_id) as uow:
            projections = uow.news_projections.capture_known(journal)
        assert worker is not None
        result = prepare_event_model_input(
            captured,
            context,
            policy,
            quote,
            checkpoint,
            worker,
            journal,
            projections,
            collected.search,
            collected.extraction,
            now=clock(),
        )
        result = with_event_subjects(result, captured)
        active()
        return result

    return await executor.run(prepare)
