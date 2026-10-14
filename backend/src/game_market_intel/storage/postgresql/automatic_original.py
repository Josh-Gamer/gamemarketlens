"""Persist a prepared original binding; caller owns transaction and commit."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_strategy_inputs import (
    AutomaticOriginalInput,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.model_risk_errors import risk_command

REGISTER = text(
    "SELECT gmi.register_automatic_original("
    ":owner,:attempt,:run,:binding,:subject,CAST(:bundle AS jsonb))"
)


def register_original(
    session: Session, prepared: AutomaticOriginalInput, run_id: UUID
) -> str:
    """SQL rechecks ownership, frozen plan, original, current policy and replay."""
    if type(run_id) is not UUID or not run_id.int:
        raise ResearchCostUnavailable()
    execution, target = prepared.execution, prepared.target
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
            subject=canonical(prepared.original.descriptor.scope.research_object),
            bundle=prepared.bundle.model_dump_json(),
        ),
    )
    if type(result) is not str or result != target.sha256:
        raise ResearchCostUnavailable()
    return result
