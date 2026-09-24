"""A durable identity selection, explicitly distinct from fresh provider search."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from game_market_intel.research_reports.joint_contract import JointBinding, Stream, utc
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.sources.itad_projection import Closed, safe_url


class JointSteamCandidate(Closed):
    title: str = Field(min_length=1, max_length=180)
    binding: JointBinding
    source_url: str

    _url = field_validator("source_url")(safe_url)


class JointIdentityData(Closed):
    operation: Literal["joint_game_identity_manifest"] = "joint_game_identity_manifest"
    selection: SelectedIgdbResearchReportRequest
    requested_streams: tuple[Stream, ...] = Field(min_length=1, max_length=6)
    verified_at: datetime
    expires_at: datetime
    fresh_source_requests: Literal[0] = 0
    report_generated: Literal[False] = False
    steam_candidate: JointSteamCandidate | None = None

    _utc = field_validator("verified_at", "expires_at")(utc)
