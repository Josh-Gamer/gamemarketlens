"""Owned target reservation adapter; the caller owns transaction and commit.

This is not a collector factory or a reusable dispatch permit. Unknown database
or commit outcomes must be inspected through owned recovery, never retried here.
"""

from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_gamalytic_target import (
    AutomaticGamalyticTarget,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.model_risk_errors import risk_command

RESERVE = text(
    "SELECT gmi.reserve_automatic_gamalytic_target(:owner,:attempt,:content)"
)
_RECORD_KEYS = {"version", "binding", "revision", "receipt", "allowance", "snapshot"}


def reserve_target(
    session: Session, phase: GamalyticPhaseBinding
) -> GamalyticCollectionRecord | None:
    """Recheck saved authority and reserve at most the exact owned target call.

    A null acknowledgement is valid only for a derived identity omission. A
    denied allowance is a recorded source omission; replay preserves any existing
    receipt, including dispatched/unknown, without implying another dispatch.
    """
    try:
        checked = GamalyticPhaseBinding.model_validate_json(canonical(phase))
        if not isinstance(checked.preview, AutomaticGamalyticTarget):
            raise ValueError("Wrong commercial phase.")
    except ValueError:
        raise ResearchCostUnavailable() from None
    session.execute(text("SET LOCAL statement_timeout='5s'"))
    session.execute(text("SET LOCAL lock_timeout='1s'"))
    raw = risk_command(
        session,
        RESERVE,
        {
            "owner": checked.owner_user_id,
            "attempt": checked.attempt_id,
            "content": canonical(checked),
        },
    )
    call = checked.preview.collection
    if call is None:
        if raw is not None:
            raise ResearchCostUnavailable()
        return None
    try:
        if not isinstance(raw, dict) or set(raw) != _RECORD_KEYS:
            raise ValueError("Missing collection acknowledgement.")
        content = json.dumps(raw, ensure_ascii=False, allow_nan=False)
        if len(content.encode("utf-8")) > 65536:
            raise ValueError("Collection acknowledgement exceeds its bound.")
        result = GamalyticCollectionRecord.model_validate_json(content)
        if result.binding != call:
            raise ValueError("Collection acknowledgement belongs to another call.")
    except (TypeError, ValueError):
        raise ResearchCostUnavailable() from None
    return result
