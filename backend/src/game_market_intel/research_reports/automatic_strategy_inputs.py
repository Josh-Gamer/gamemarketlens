"""Prepare immutable automatic inputs outside database locks; no I/O."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import StrategyBundle
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    build_bundle,
)


@dataclass(frozen=True, slots=True, repr=False)
class AutomaticCollectionInput:
    execution: AutomaticResearchPlan
    target: AutomaticCollectionBinding
    original: JointReportExport
    original_bytes: bytes
    receipts: tuple[CollectionReceipt, ...]


def prepare_target(
    execution: AutomaticResearchPlan,
    target: AutomaticCollectionBinding,
    original_bytes: bytes,
) -> AutomaticCollectionInput:
    """Reconstruct immutable inputs before locking; this grants no authority.

    The comparison time reconstructs the original binding only. Registration
    still checks the stored original, current plan, session, budget and deadline.
    """
    original = JointReportExport.model_validate_json(original_bytes)
    context = ProductExecutionContext(
        execution.owner_user_id, execution.attempt_id, execution.request_sha256
    )
    expected = bind_target_collection(
        execution,
        context,
        execution.policy,
        report_id=target.original_report_id,
        original_sha256=target.original_sha256,
        original_bytes=original_bytes,
        now=max(execution.created_at, original.report.generated_at),
    )
    if target != expected or target.plan is None:
        raise ResearchCostUnavailable()
    return AutomaticCollectionInput(
        execution,
        target,
        original,
        original_bytes,
        tuple(CollectionReceipt(call=call) for call in target.plan.calls),
    )


@dataclass(frozen=True, slots=True, repr=False)
class AutomaticOriginalInput:
    execution: AutomaticResearchPlan
    target: AutomaticCollectionBinding
    request: StrategyRequest
    bundle: StrategyBundle
    original: JointReportExport


def prepare_original(
    execution: AutomaticResearchPlan,
    target: AutomaticCollectionBinding,
    request: StrategyRequest,
    original_bytes: bytes,
    *,
    now: datetime,
) -> AutomaticOriginalInput:
    """Require a real original and no eligible auxiliary calls, never fake a receipt.

    The owner captures guarded bytes and the frozen plan, then calls this pure
    function after releasing SQL locks. Registration rechecks current authority.
    Identity-only source projections do not produce substantive joint facts.
    """
    execution = AutomaticResearchPlan.model_validate_json(execution.model_dump_json())
    request = StrategyRequest.model_validate_json(request.model_dump_json())
    expected = bind_target_collection(
        execution,
        ProductExecutionContext(
            execution.owner_user_id, execution.attempt_id, execution.request_sha256
        ),
        execution.policy,
        report_id=target.original_report_id,
        original_sha256=target.original_sha256,
        original_bytes=original_bytes,
        now=now,
    )
    if (
        target != expected
        or target.plan is not None
        or len(request.selections) != 1
        or request.selections[0].report_id != target.original_report_id
        or request.selections[0].original_sha256 != target.original_sha256
        or request.history_days != execution.policy.history_days
        or not execution.created_at <= request.as_of <= now
    ):
        raise ValueError("Automatic original request differs from its frozen plan.")
    bundle = build_bundle(
        request,
        {target.original_report_id: original_bytes},
        execution.model_plan.source_grants,
        now=now,
    )
    if not any(row.model_allowed for row in bundle.evidence):
        raise ValueError("No permitted substantive evidence is available.")
    bundle = StrategyBundle.model_validate(
        {
            **bundle.model_dump(),
            "limitations": (*bundle.limitations, *target.limitations),
        }
    )
    return AutomaticOriginalInput(
        execution,
        target,
        request,
        bundle,
        JointReportExport.model_validate_json(original_bytes),
    )
