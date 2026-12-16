"""Narrow, display-only profile evidence for a selected IGDB game."""

from typing import Literal

from pydantic import Field

from game_market_intel.research_reports.quality_pair.claim_graph import Frozen


class ProfileRequest(Frozen):
    action: Literal["review_profile"]
    igdb_id: int = Field(strict=True, gt=0, le=2_147_483_647)
    selected_title: str = Field(
        min_length=1, max_length=180, pattern=r"^[^\x00-\x1f\x7f]+$"
    )


class ProfileReview(Frozen):
    """An observation. No manifest, cross-source binding or research permission."""

    action: Literal["review_profile"] = "review_profile"
    igdb_id: int = Field(strict=True, gt=0, le=2_147_483_647)
    title: str = Field(min_length=1, max_length=180)
    game_type: str | None = Field(max_length=180)
    game_status: str | None = Field(max_length=180)
    windows_dates: tuple[int, ...] = Field(max_length=12)
    has_past_windows_full_release_row: bool
    has_parent_or_version: bool
    truncated: bool
    requests: Literal[4] = 4
