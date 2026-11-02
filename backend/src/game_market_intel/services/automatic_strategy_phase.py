"""Read the fixed strategy phase after C without borrowing or renewing time."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import UUID

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_strategy import StrategyUnitOfWork
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


def strategy_phase_deadline(
    execution: AutomaticResearchPlan,
    context: ProductExecutionContext,
    attempt: ProductAttempt,
    checkpoint: ProductJobCheckpoint,
    quote: ProductJobQuote,
    *,
    now: datetime,
) -> datetime:
    """Validate frozen receipts; SQL still owns dispatch/session/fee permission."""
    execution = AutomaticResearchPlan.model_validate_json(execution.model_dump_json())
    attempt = ProductAttempt.model_validate_json(attempt.model_dump_json())
    checkpoint = ProductJobCheckpoint.model_validate_json(checkpoint.model_dump_json())
    execution.require_bound(context, execution.policy, now)
    quote = ProductJobQuote.model_validate_json(quote.model_dump_json())
    checkpoint.require_bound(context, quote, execution, attempt)
    phase = checkpoint.current
    if (
        execution.version
        not in {
            "automatic-research-plan-v5",
            "automatic-research-plan-v6",
            "automatic-research-plan-v7",
        }
        or attempt.closed_at is not None
        or attempt.result is not None
        or phase is None
        or phase.phase != "strategy"
        or not checkpoint.completed
        or checkpoint.completed[-1].phase != "news"
        or not phase.started_at <= now < phase.deadline_at
        or any(
            stage.state != "planned"
            for stage in attempt.stages
            if stage.stage in {"strategic_synthesis", "strategic_review"}
        )
        or now + timedelta(seconds=execution.model_plan.deadline_seconds + 30)
        > phase.deadline_at
    ):
        raise ResearchCostUnavailable()
    return phase.deadline_at


def read_strategy_phase(
    factory: Callable[[UUID], StrategyUnitOfWork],
    operation: ResearchCostOperation,
    execution: AutomaticResearchPlan,
    quote: ProductJobQuote | None,
    *,
    cancelled: Callable[[], bool],
) -> tuple[ProductJobCheckpoint, ProductAttempt, datetime]:
    """Short authenticated capture, then parse after releasing SQL locks.

    Call before model queuing and again before reservation. Neither read enters
    a phase nor changes its clock, bindings, counters or fee state.
    """
    context = operation.product
    worker = current_product_job_execution(operation.owner)
    if (
        cancelled()
        or quote is None
        or worker is None
        or worker.product != context
        or worker.authorization != operation.authorization
        or context is None
        or context.owner_user_id != operation.owner
        or execution.owner_user_id != operation.owner
        or operation.policy != execution.model_plan.cost
    ):
        raise ResearchCostUnavailable()
    with factory(operation.owner) as work:
        work.daily_products.lock_execution(required=True)
        frozen = work.strategy.read_automatic_plan_bytes(context)
        attempt = work.daily_products.read(context.attempt_id)
        raw, captured_at = work.strategy.capture_strategy_phase_clock(execution)
        work.rollback()
    if (
        cancelled()
        or current_product_job_execution(operation.owner) != worker
        or frozen is None
        or AutomaticResearchPlan.model_validate_json(frozen) != execution
        or attempt is None
    ):
        raise ResearchCostUnavailable()
    checkpoint = ProductJobCheckpoint.model_validate_json(raw)
    deadline = strategy_phase_deadline(
        execution,
        context,
        attempt,
        checkpoint,
        quote,
        now=captured_at,
    )
    return checkpoint, attempt, deadline


def read_strategy_phase_deadline(
    factory: Callable[[UUID], StrategyUnitOfWork],
    operation: ResearchCostOperation,
    execution: AutomaticResearchPlan,
    quote: ProductJobQuote | None,
    *,
    cancelled: Callable[[], bool],
) -> datetime:
    return read_strategy_phase(
        factory, operation, execution, quote, cancelled=cancelled
    )[2]
