"""Compose post-C models from saved custody, never another source request.

Known source absence is evidence coverage, not a reason to stop A/B synthesis.
Missing or changed custody remains a hard stop. No C runtime catalog is enabled.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from game_market_intel.product_job_checkpoint import (
    ProductJobCheckpoint,
    ProductPhaseReference,
)
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.strategy_contract import Hash, StrategyBundle
from game_market_intel.research_reports.strategy_news_bundle import (
    NewsStrategyBundle,
    compose_news_strategy,
)
from game_market_intel.services.automatic_strategy_phase import read_strategy_phase
from game_market_intel.services.owned_strategy import StrategyUnitOfWork
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


def read_news_strategy(
    factory: Callable[[UUID], StrategyUnitOfWork],
    operation: ResearchCostOperation,
    execution: AutomaticResearchPlan,
    base: StrategyBundle | CompetitionBundle,
    quote: ProductJobQuote | None,
    *,
    collection_binding_sha256: Hash,
    clock: Callable[[], datetime],
    check: Callable[[], None],
) -> NewsStrategyBundle:
    """Read after model queuing and before fee reservation, with short UoWs.

    The checkpoint locates the saved outcome; the repository independently
    checks its owned journal. Parse full graphs only after releasing SQL locks.
    A second capture must still name the same phase, attempt and frozen plan.
    """
    check()
    worker = current_product_job_execution(operation.owner)
    checkpoint, attempt, deadline = read_strategy_phase(
        factory, operation, execution, quote, cancelled=lambda: False
    )
    context = operation.product
    reference = checkpoint.completed[-1].reference
    root = base.base if isinstance(base, CompetitionBundle) else base
    if (
        context is None
        or not isinstance(reference, ProductPhaseReference)
        or reference.operation_id is None
        or reference.kind not in {"news", "news_absence"}
        or len(root.scope.subjects) != 1
        or reference.report_id != root.scope.subjects[0].original_report_id
    ):
        raise ResearchCostUnavailable()
    check()
    with factory(operation.owner) as work:
        work.daily_products.lock_execution(required=True)
        frozen = work.strategy.read_automatic_plan_bytes(context)
        current, captured_at = work.strategy.capture_strategy_phase_clock(execution)
        original = work.automatic_reports.read_active_snapshot(reference.report_id)
        snapshot = (
            work.news_outcomes.read_events(
                context, reference.report_id, reference.operation_id
            )
            if execution.version == "automatic-research-plan-v7"
            else work.news_outcomes.read(
                context, reference.report_id, reference.operation_id
            )
        )
        commercial = (
            work.strategy.capture_commercial_sources(
                reference.report_id, context, execution.sha256
            )
            if execution.version
            in {"automatic-research-plan-v6", "automatic-research-plan-v7"}
            else None
        )
        work.rollback()
    check()
    if (
        current_product_job_execution(operation.owner) != worker
        or frozen is None
        or AutomaticResearchPlan.model_validate_json(frozen) != execution
        or ProductJobCheckpoint.model_validate_json(current) != checkpoint
        or snapshot.attempt != attempt
        or snapshot.seal.outcome_sha256 != reference.content_sha256
        or (
            execution.version
            in {"automatic-research-plan-v6", "automatic-research-plan-v7"}
        )
        != (commercial is not None)
        or not captured_at <= clock() < deadline
    ):
        raise ResearchCostUnavailable()
    value = compose_news_strategy(
        base,
        snapshot,
        original.validate().report_json_bytes,
        context,
        execution_sha256=execution.sha256,
        collection_binding_sha256=collection_binding_sha256,
        now=clock(),
        check=check,
    )
    kind = "news_absence" if value.news_view.kind == "no_evidence" else "news"
    if (
        kind != reference.kind
        or value.news.completed_at > checkpoint.completed[-1].completed_at
    ):
        raise ResearchCostUnavailable()
    if commercial is not None:
        value = commercial.compose(value, execution)
        value.model_input(now=clock(), check=check)
    check()
    return value
