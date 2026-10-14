"""Automatic target repository boundary; the caller owns admission and commit."""

from __future__ import annotations

import json
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.model_risk_errors import risk_command

REGISTER = text(
    "SELECT gmi.register_automatic_collection("
    ":owner,:attempt,:run,:binding,CAST(:receipts AS jsonb),:subject,:history)"
)


def canonical(value: BaseModel) -> bytes:
    return json.dumps(
        value.model_dump(mode="json"),
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")


def register_target(
    session: Session,
    execution: AutomaticResearchPlan,
    target: AutomaticCollectionBinding,
    original_bytes: bytes,
    run_id: UUID,
) -> AutomaticCollectionRun:
    """Reconstruct exact immutable inputs; SQL owns current identity and time.

    The comparison time only reconstructs the original deterministic binding.
    It is never used for current admission or to extend a persisted deadline.
    Lost commit acknowledgement must be inspected before any source dispatch.
    """
    if type(run_id) is not UUID or not run_id.int:
        raise ResearchCostUnavailable()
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
    rows = tuple(CollectionReceipt(call=call) for call in target.plan.calls)
    session.execute(text("SET LOCAL statement_timeout='5s'"))
    session.execute(text("SET LOCAL lock_timeout='1s'"))
    result = risk_command(
        session,
        REGISTER,
        dict(
            owner=execution.owner_user_id,
            attempt=execution.attempt_id,
            run=run_id,
            binding=canonical(target),
            receipts=json.dumps([row.model_dump(mode="json") for row in rows]),
            subject=canonical(original.descriptor.scope.research_object),
            history=(
                canonical(target.plan.histories[0].request)
                if target.plan.histories
                else None
            ),
        ),
    )
    receipt = AutomaticCollectionRun.model_validate_json(json.dumps(result))
    if (
        receipt.owner_user_id != execution.owner_user_id
        or receipt.report_id != target.original_report_id
        or receipt.run_id != run_id
        or receipt.plan != target.plan
        or receipt.binding_sha256 != target.sha256
        or receipt.automatic_budget != execution.budget
        or receipt.created_at < execution.created_at
        or receipt.deadline_at > execution.deadline_at
    ):
        raise ResearchCostUnavailable()
    return receipt
