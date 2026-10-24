"""Collect C's finite source inventory, retaining independent valid evidence."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime

import httpx

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.services.news_collection_accounting import DurableNewsCollection
from game_market_intel.services.news_source_turns import NewsSourceTurns
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.source_scheduling import SourceWaitRejected
from game_market_intel.sources.steam_news_source import (
    SteamNewsSourceError,
    SteamNewsTransportError,
)


async def collect_saved_news(
    accounting: DurableNewsCollection,
    gate: SourceAcquisitionGate,
    *,
    check: Callable[[], None],
    transport: httpx.AsyncBaseTransport | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> NewsCollectionRun:
    """Persist each result before the next turn, without a model or root rewrite.

    A known ordinary failure/queue omission belongs to its source. Unknown
    dispatches, permission loss and broken fences remain hard stops; closure
    retains prior projections and unresolved observations, never guesses zero.
    """
    try:
        check()
        await accounting.require_known()
        plan = accounting.journal.binding.plan
        if plan is not None:
            turns = NewsSourceTurns(
                gate,
                plan,
                accounting.journal.run_id,
                accounting,
                check=check,
                transport=transport,
                clock=clock,
            )
            for index, source in enumerate(plan.sources):
                check()
                prior = accounting.journal.collection_receipts[index]
                if prior.outcome is not None:
                    continue  # Preserved classified work is never recollected.
                if prior.state != "reserved":
                    # A returned response with lost projection is not permission
                    # to repeat the request or declare that it had no evidence.
                    raise ResearchCostUnavailable()
                try:
                    snapshot = await turns.acquire(source)
                except SourceWaitRejected as failure:
                    reason = failure.outcome_reason
                    if reason is None:
                        raise
                    await accounting.omit(index, reason)
                except SteamNewsTransportError:
                    # The turn has committed its no-response outcome against the
                    # exact included price. It consumed the request, not evidence.
                    pass
                except SteamNewsSourceError as failure:
                    code = failure.code
                    if code == "news_permission" or code == "news_request_rejected":
                        raise
                    await accounting.omit(index, code)
                else:
                    await accounting.publish(index, snapshot)
        return await accounting.finish()
    except (Exception, asyncio.CancelledError) as failure:
        # Drain one closure even under repeated cancellation, after the source
        # lease/transport have unwound. Never retry dispatch or ambiguous commit.
        closing = asyncio.create_task(accounting.abort())
        cancelled = isinstance(failure, asyncio.CancelledError)
        while True:
            try:
                await asyncio.shield(closing)
                break
            except asyncio.CancelledError:
                cancelled = True
                if closing.cancelled():
                    raise
            except Exception as close_error:
                if cancelled:
                    raise asyncio.CancelledError(
                        "News collection closure requires recovery."
                    ) from close_error
                raise ResearchCostUncertain() from close_error
        if cancelled:
            raise asyncio.CancelledError() from failure
        raise
