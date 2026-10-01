"""Public trial preparation data, without account identifiers or credentials."""

from datetime import datetime
from typing import Literal

from pydantic import field_validator

from game_market_intel.identity.game_match_models import GameIdentityMatchResolveData
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.sources.itad_projection import Closed


class TrialSearchData(Closed):
    operation: Literal["trial_game_search"] = "trial_game_search"
    matches: GameIdentityMatchResolveData
    ends_at: datetime | None
    canonical_sources: tuple[Literal["IGDB", "Wikidata", "Steam"], ...] = ("IGDB",)

    @field_validator("ends_at")
    @classmethod
    def optional_deadline(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None
