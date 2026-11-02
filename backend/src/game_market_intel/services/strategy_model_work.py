"""Shared strategic role execution and drained worker/client ownership."""

from __future__ import annotations

import asyncio
import hashlib
import threading
from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import ProviderResponseMetadata
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_contract import StrategyBundle
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_provider import StrategyCostClient
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
from game_market_intel.research_reports.strategy_versions import SavedResearch
from game_market_intel.services.owned_strategy import (
    StrategyExecutionFailed,
    StrategyModelExecution,
    StrategyUnitOfWork,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


def execute_roles(
    factory: Callable[[UUID], StrategyUnitOfWork],
    clock: Callable[[], datetime],
    report_id: str,
    operation: ResearchCostOperation,
    binding: str,
    plan: StrategyPlan,
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle,
    client: OpenAIClient,
    *,
    check: Callable[[], None],
    deadline: float,
    on_response: Callable[[ProviderResponseMetadata], None] | None,
) -> tuple[SavedResearch, StrategyReceipt]:
    """Run exactly two reserved roles; preserve uncertain commits and usage."""
    model_execution = StrategyModelExecution(
        factory,
        report_id,
        binding,
        plan,
        operation,
        before_transport=check,
    )
    bounded: StrategyCostClient | None = None
    try:
        check()
        bounded = StrategyCostClient(
            client,
            model_execution,
            operation,
            plan,
            check=check,
            on_response=on_response,
            execution_deadline=deadline,
        )
        saved = generate_strategy(
            bundle,
            client=bounded,
            model=plan.cost.model,
            run_id=operation.operation_id,
            clock=clock,
            check=check,
            semantic=plan.semantic,
            plan=plan,
        )
        check()
        payload = saved.model_dump_json().encode("utf-8")
        if saved.artifact.bundle != bundle or len(payload) > plan.saved_artifact_bytes:
            raise ResearchCostUnavailable()
        completed = model_execution.command("complete", payload=payload)
        if (
            completed.state != "completed"
            or completed.artifact_sha256 != hashlib.sha256(payload).hexdigest()
        ):
            raise ResearchCostUncertain()
    except ResearchCostUncertain:
        raise
    except Exception:
        # The provider facade retains typed ambiguity across its parse boundary.
        if bounded is not None and isinstance(bounded.failure, ResearchCostUncertain):
            raise bounded.failure from None
        try:
            failed = model_execution.command("fail")
        except Exception:
            raise ResearchCostUncertain() from None
        raise StrategyExecutionFailed(failed) from None
    return saved, completed


async def model_worker[T](
    executor: ResearchReportSyncExecutor,
    execute: Callable[[OpenAIClient, Callable[[], bool]], T],
    *,
    client: OpenAIClient | None,
    client_factory: Callable[[], OpenAIClient] | None,
    cancelled: Callable[[], bool],
) -> T:
    """Create/use/close on one worker; cancellation drains durable operations."""
    if (client is None) == (client_factory is None):
        raise ResearchCostUnavailable()
    stop = threading.Event()

    def work() -> T:
        def stopped() -> bool:
            return stop.is_set() or cancelled()

        if stopped():
            raise ResearchCostUnavailable()
        if client is not None:
            selected = client
        elif client_factory is not None:
            selected = client_factory()
        else:
            raise ResearchCostUnavailable()
        close = getattr(selected, "close", None)
        if client_factory is not None and not callable(close):
            raise ResearchCostUnavailable()
        try:
            result = execute(selected, stopped)
        except BaseException:
            # Cleanup cannot replace an unknown fee/commit outcome.
            if client_factory is not None and callable(close):
                try:
                    close()
                except Exception:
                    pass
            raise
        if client_factory is not None and callable(close):
            close()
        return result

    task = asyncio.create_task(executor.run(work))
    while True:
        try:
            result = await asyncio.shield(task)
            break
        except asyncio.CancelledError:
            if task.cancelled():
                raise
            stop.set()
        except ResearchCostUncertain:
            raise
        except Exception:
            if stop.is_set():
                raise asyncio.CancelledError() from None
            raise
    if stop.is_set():
        raise asyncio.CancelledError()
    return result
