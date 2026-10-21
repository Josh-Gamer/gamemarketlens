"""Automatic target repository boundary; the caller owns admission and commit."""

from __future__ import annotations

import json
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_strategy_inputs import (
    AutomaticCollectionInput,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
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
    prepared: AutomaticCollectionInput,
    run_id: UUID,
) -> AutomaticCollectionRun:
    """SQL rechecks exact stored inputs and current authority before dispatch.

    Pure binding reconstruction has completed before the caller locks execution.
    A lost commit acknowledgement still requires inspection, never a retry.
    """
    if type(run_id) is not UUID or not run_id.int:
        raise ResearchCostUnavailable()
    execution, target = prepared.execution, prepared.target
    if target.plan is None:
        raise ResearchCostUnavailable()
    original, rows = prepared.original, prepared.receipts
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
