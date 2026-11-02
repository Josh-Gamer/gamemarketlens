"""The configured strategic stages belong to the original generation request."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.request_diagnostics import diagnostic_provider_response
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
)
from game_market_intel.services.owned_product_request import ProductStart


def _initial_request(
    runtime: BffReportHistoryRuntime, product: ProductStart, report_id: str
) -> StrategyRequest:
    plan = product.strategy_plan
    strategy = runtime.strategy
    if product.replayed or plan is None or strategy is None:
        raise ResearchCostUnavailable()
    owner = product.attempt.owner_user_id
    detail = runtime.reports.read(owner, report_id)
    original = JointReportExport.model_validate_json(detail.report_json_bytes)
    now = runtime.pdf_clock()
    plan.require_current(owner, now)
    execution = product.automatic_plan
    as_of = (
        max(execution.created_at, original.report.generated_at)
        if execution is not None
        and execution.version
        in {
            "automatic-research-plan-v5",
            "automatic-research-plan-v6",
            "automatic-research-plan-v7",
        }
        else now
    )
    # Permissions come from the exact current explicit strategy plan. Existing
    # report custody alone never grants new-purpose model use.
    return StrategyRequest(
        purpose="Evidence-grounded market and product strategy for the selected game.",
        platform=original.descriptor.scope.price_platform,
        region=original.descriptor.scope.country,
        as_of=as_of,
        selections=(
            StrategySelection(
                report_id=report_id,
                original_sha256=detail.json_sha256,
                role="target",
                selection_reason="The game selected for this research request.",
            ),
        ),
    )


def initial_competition_request(
    runtime: BffReportHistoryRuntime, product: ProductStart, report_id: str
) -> CompetitionRequest:
    """Rebuild the frozen saved-report request without collecting sources."""
    request = _initial_request(runtime, product, report_id)
    payload = {**request.model_dump(), "version": "strategic-competition-request-v1"}
    if product.automatic_plan is not None:
        policy = product.automatic_plan.policy
        payload.update(
            maximum_comparisons=policy.maximum_comparisons,
            history_days=policy.history_days,
        )
    return CompetitionRequest.model_validate(payload)


async def execute_initial_product_strategy(
    runtime: BffReportHistoryRuntime,
    product: ProductStart,
    report_id: str,
    *,
    cancelled: Callable[[], bool] = lambda: False,
) -> None:
    if cancelled():
        raise ResearchCostUnavailable()
    if product.competition_authority is None and product.automatic_plan is None:
        await await_worker(
            partial(
                execute_initial_strategy,
                runtime,
                product,
                report_id,
                cancelled=cancelled,
            )
        )
        return
    strategy = runtime.strategy
    if strategy is None or strategy.competition is None:
        raise ResearchCostUnavailable()
    competitive = await await_worker(
        partial(initial_competition_request, runtime, product, report_id)
    )
    result = await strategy.competition.execute(
        product,
        report_id,
        competitive,
        client_factory=strategy.client_factory,
        cancelled=cancelled,
        on_response=diagnostic_provider_response,
    )
    if (
        result.model_receipt.state != "completed"
        or result.model_receipt.plan != product.strategy_plan
    ):
        raise ResearchCostUnavailable()


def execute_initial_strategy(
    runtime: BffReportHistoryRuntime,
    product: ProductStart,
    report_id: str,
    *,
    cancelled: Callable[[], bool] = lambda: False,
) -> None:
    if cancelled():
        raise ResearchCostUnavailable()
    if product.competition_authority is not None or product.automatic_plan is not None:
        raise ResearchCostUnavailable()
    request = _initial_request(runtime, product, report_id)
    strategy, plan = runtime.strategy, product.strategy_plan
    if strategy is None or plan is None:
        raise ResearchCostUnavailable()
    view = strategy.execute(
        product.attempt.owner_user_id,
        report_id,
        request,
        prior=None,
        cancelled=cancelled,
        expected_plan_sha256=plan.sha256,
    )
    if (
        view.saved is None
        or view.saved_receipt is None
        or view.saved_receipt.state != "completed"
        or view.saved_receipt.plan != plan
    ):
        raise ResearchCostUnavailable()
