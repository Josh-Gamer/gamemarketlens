"""Narrow, display-only profile evidence for a selected IGDB game."""

from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.identity.platform_release import RELEASE_LIMIT, ReleaseAssessment
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.sources.igdb_game_profile import PROJECTED_LIST_CAP


class NameSelection(Frozen):
    """Original display binding for a single in-memory profile handoff."""

    challenge: str = Field(pattern=r"^0[0-9a-f]{63}$", repr=False)
    candidate: str = Field(pattern=r"^idc-[0-9a-f]{12}$", repr=False)
    qualification: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$", repr=False
    )


class ProfileRequest(Frozen):
    action: Literal["review_profile"]
    selection: NameSelection | None = Field(default=None, exclude=True, repr=False)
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
    windows_dates: tuple[int, ...] = Field(max_length=RELEASE_LIMIT)
    has_past_windows_full_release_row: bool
    has_parent_or_version: bool
    truncated: bool
    release_assessment: ReleaseAssessment | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    requests: Literal[4] = 4

    @model_validator(mode="after")
    def consistent_review(self) -> Self:
        result = self.release_assessment
        dates = len(self.windows_dates)
        if result is None:
            if dates > PROJECTED_LIST_CAP:
                raise ValueError("Legacy review exceeds its release row limit.")
        elif (
            dates > result.retained
            or self.has_past_windows_full_release_row != (result.windows_full > 0)
            or self.truncated != (result.coverage == "limited")
            or result.windows_full > dates + result.checked - result.retained
            or (
                result.verdict == "supported"
                and (
                    self.has_parent_or_version
                    or self.game_type != result.kind
                    or self.game_status != result.overall
                )
            )
        ):
            raise ValueError("Inconsistent release review.")
        return self
