"""Bounded, owner-authenticated C input capture; caller closes the transaction."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.model_risk_errors import risk_command

READ = text("SELECT gmi.read_automatic_news_input(:owner,:attempt,:execution)")


def read_document(
    session: Session, execution: AutomaticResearchPlan
) -> dict[str, object]:
    """No commit, publication or reacquisition; parse after closing the read."""
    session.execute(text("SET LOCAL statement_timeout='5s'"))
    session.execute(text("SET LOCAL lock_timeout='1s'"))
    value = risk_command(
        session,
        READ,
        dict(
            owner=execution.owner_user_id,
            attempt=execution.attempt_id,
            execution=execution.sha256,
        ),
    )
    if (
        not isinstance(value, dict)
        or value.get("execution") != canonical(execution).hex()
    ):
        raise ResearchCostUnavailable()
    return value
