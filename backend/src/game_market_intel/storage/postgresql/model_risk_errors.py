"""Convert only the closed PostgreSQL risk rejection, never expose SQL details."""

from typing import Any

from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import TextClause

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable


def risk_command(
    session: Session, statement: TextClause, parameters: dict[str, Any]
) -> Any:
    try:
        return session.execute(statement, parameters).scalar_one()
    except DBAPIError as error:
        rejection = model_risk_rejection(error)
        if rejection is not None:
            raise rejection from None
        raise


def model_risk_rejection(error: Exception) -> ResearchCostUnavailable | None:
    if not isinstance(error, DBAPIError):
        return None
    original = error.orig
    diagnostic = getattr(original, "diag", None)
    if (
        getattr(original, "sqlstate", None) != "P0001"
        or getattr(diagnostic, "message_primary", None)
        != "Model risk admission unavailable."
    ):
        return None
    reason = getattr(diagnostic, "message_detail", None)
    if reason in {
        "owner_risk_pending",
        "risk_capacity",
        "busy",
        "disabled",
        "owner_risk_cooldown",
        "owner_risk_rate_limit",
        "risk_cooldown",
        "risk_budget",
    }:
        return ResearchCostUnavailable(reason)
    return None
