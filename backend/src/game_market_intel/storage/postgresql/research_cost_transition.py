"""Narrow operator interface for the frozen R3-to-GPT-6 policy transition.

The caller supplies an already admitted operator connection and owns COMMIT.
On an uncertain COMMIT, inspect the same request ID read-only. Never create a
new ID to retry an unknown outcome.
"""

from __future__ import annotations

import re
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.controlled_research import (
    current_cost_policy,
    r3_cost_policy,
)

_APPLY = text(
    "SELECT gmi.transition_research_cost_policy("
    ":request_id,CAST(:old AS jsonb),CAST(:new AS jsonb))"
)
_INSPECT = text(
    "SELECT gmi.inspect_research_cost_transition("
    ":request_id,CAST(:old AS jsonb),CAST(:new AS jsonb))"
)


def _parameters(request_id: UUID) -> dict[str, Any]:
    if type(request_id) is not UUID or request_id.int == 0:
        raise ValueError("A nonzero UUID transition request ID is required.")
    return {
        "request_id": request_id,
        "old": r3_cost_policy().model_dump_json(),
        "new": current_cost_policy().model_dump_json(),
    }


def _receipt(value: object, request_id: UUID) -> dict[str, Any]:
    if type(value) is not dict or value.get("request_id") != str(request_id):
        raise ValueError("Research cost transition receipt is incompatible.")
    outcome = value.get("outcome")
    if outcome == "transitioned":
        if (
            value.get("enabled") is not False
            or value.get("held_units") != 0
            or value.get("active_count") != 0
            or type(value.get("spent_units")) is not int
            or type(value.get("limit_units")) is not int
            or type(value.get("max_active")) is not int
            or any(
                type(value.get(name)) is not str
                or re.fullmatch(r"[0-9a-f]{64}", value[name]) is None
                for name in ("old_sha256", "new_sha256", "actor_sha256")
            )
        ):
            raise ValueError("Research cost transition receipt is incompatible.")
    elif outcome not in {"not_committed", "unknown"} or set(value) != {
        "outcome",
        "request_id",
    }:
        raise ValueError("Research cost transition receipt is incompatible.")
    return value


def apply_transition(connection: Connection, request_id: UUID) -> dict[str, Any]:
    """Execute the single CAS transition inside a caller-controlled transaction."""
    value = connection.execute(_APPLY, _parameters(request_id)).scalar_one()
    receipt = _receipt(value, request_id)
    if receipt["outcome"] != "transitioned":
        raise ValueError("Research cost transition was not confirmed.")
    return receipt


def inspect_transition(connection: Connection, request_id: UUID) -> dict[str, Any]:
    """Read only the same request after a possible commit or connection loss."""
    value = connection.execute(_INSPECT, _parameters(request_id)).scalar_one()
    return _receipt(value, request_id)
