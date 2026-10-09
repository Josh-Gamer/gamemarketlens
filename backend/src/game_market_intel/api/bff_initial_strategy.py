"""The configured strategic stages belong to the original generation request."""

from __future__ import annotations

from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
)
from game_market_intel.services.owned_product_request import ProductStart


def execute_initial_strategy(
    runtime: BffReportHistoryRuntime, product: ProductStart, report_id: str
) -> None:
    plan = product.strategy_plan
    strategy = runtime.strategy
    if product.replayed or plan is None or strategy is None:
        raise ResearchCostUnavailable()
    owner = product.attempt.owner_user_id
    detail = runtime.reports.read(owner, report_id)
    original = JointReportExport.model_validate_json(detail.report_json_bytes)
    now = runtime.pdf_clock()
    plan.require_current(owner, now)
    # Permissions come from the exact current explicit strategy plan. Existing
    # report custody alone never grants new-purpose model use.
    request = StrategyRequest(
        purpose="Evidence-grounded market and product strategy for the selected game.",
        platform=original.descriptor.scope.price_platform,
        region=original.descriptor.scope.country,
        as_of=now,
        selections=(
            StrategySelection(
                report_id=report_id,
                original_sha256=detail.json_sha256,
                role="target",
                selection_reason="The game selected for this research request.",
            ),
        ),
    )
    view = strategy.execute(
        owner,
        report_id,
        request,
        prior=None,
        cancelled=lambda: False,
        expected_plan_sha256=plan.sha256,
    )
    if (
        view.saved is None
        or view.saved_receipt is None
        or view.saved_receipt.state != "completed"
        or view.saved_receipt.plan != plan
    ):
        raise ResearchCostUnavailable()
