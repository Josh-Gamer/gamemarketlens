"""Closed, non-report choices for a verified private Steam access failure."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from game_market_intel.research_reports.joint_selection import JointSelection
from game_market_intel.sources.itad_projection import Closed

type SteamAccessDecision = Literal["continue_without_store"]


class JointSteamAccessRequired(Closed):
    """No report, model dispatch, held execution or reusable permission."""

    operation: Literal["research_report_joint_game_evidence_run"] = (
        "research_report_joint_game_evidence_run"
    )
    status: Literal["steam_access_required"] = "steam_access_required"
    selection: JointSelection
    steam_app_id: int = Field(ge=1, le=4_294_967_295)
    reason: Literal["age_gate"] = "age_gate"
    provider_call_count: Literal[0] = 0
    report_generated: Literal[False] = False
