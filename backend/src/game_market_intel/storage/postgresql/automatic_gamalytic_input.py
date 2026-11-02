"""Bounded owned commercial snapshot read; caller closes SQL before parsing."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.model_risk_errors import risk_command

READ = text("SELECT gmi.read_automatic_gamalytic_input(:owner,:attempt,:execution)")
EXPIRED = text(
    "SELECT gmi.capture_expired_gamalytic_input(:owner,:attempt,:execution,:phase)"
)


def read_phase_document(
    session: Session,
    execution: AutomaticResearchPlan,
    *,
    expired_phase: Literal["commercial_target", "commercial_comparisons"] | None = None,
) -> tuple[dict[str, object], bytes, datetime]:
    """Capture fixed inputs and current policy without renewing any authority.

    This helper does not own or keep the transaction open. Decode the complete
    snapshot after closing it; dispatch must independently recapture authority.
    A missing row is a hard input failure, never a zero-call source omission.
    """
    if expired_phase not in {None, "commercial_target", "commercial_comparisons"}:
        raise ResearchCostUnavailable()
    session.execute(text("SET LOCAL statement_timeout='5s'"))
    session.execute(text("SET LOCAL lock_timeout='1s'"))
    params = dict(
        owner=execution.owner_user_id,
        attempt=execution.attempt_id,
        execution=execution.sha256,
    )
    if expired_phase is not None:
        params["phase"] = expired_phase
    value = risk_command(session, READ if expired_phase is None else EXPIRED, params)
    if (
        not isinstance(value, dict)
        or value.get("execution") != canonical(execution).hex()
        or value.get("execution_sha256") != execution.sha256
    ):
        raise ResearchCostUnavailable()
    policy = session.scalar(
        text("SELECT gmi.read_uniform_research_policy(:owner)"),
        {"owner": execution.owner_user_id},
    )
    captured_at = session.scalar(text("SELECT clock_timestamp()"))
    if (
        not isinstance(policy, (bytes, memoryview))
        or not 1 <= len(policy) <= 65536
        or bytes(policy) != canonical(execution.policy)
        or not isinstance(captured_at, datetime)
        or captured_at.utcoffset() is None
    ):
        raise ResearchCostUnavailable()
    return value, bytes(policy), captured_at
