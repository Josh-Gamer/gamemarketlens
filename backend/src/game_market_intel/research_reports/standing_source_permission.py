"""Continuing source-purpose permission; each execution still receives a lease."""

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from game_market_intel.research_reports.joint_contract import Stream, utc
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.sources.itad_projection import Closed


class StandingSourcePermission(Closed):
    """Explicit successor, never inferred from a finite historical grant.

    A finite expiry is reserved for an externally evidenced limit identified
    by authorization_reference. None means current-until-revoked, not a bypass
    of the current policy, account, source-purpose or execution checks.
    """

    version: Literal["strategic-source-permission-v2"]
    stream: Stream
    original_use_version: str = Field(min_length=1, max_length=160)
    authorization_reference: str = Field(min_length=1, max_length=160)
    model_text: bool
    model_metrics: bool
    display: bool
    export: bool
    storage: bool
    synthetic: bool
    expires_at: datetime | None

    @field_validator("expires_at")
    @classmethod
    def expiry_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    def for_execution(self, deadline: datetime) -> StrategySourceGrant:
        utc(deadline)
        return StrategySourceGrant(
            **self.model_dump(exclude={"version", "expires_at"}),
            expires_at=min(self.expires_at, deadline)
            if self.expires_at is not None
            else deadline,
        )
