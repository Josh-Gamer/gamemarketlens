"""Versioned A/B product policy without per-account or per-game configuration.

This internal policy is not authentication or provider dispatch authority.
Activation and every derived execution still need transactional admission,
current source permissions, daily accounting, session and receipt checks.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileUse
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from game_market_intel.sources.itad_projection import Closed


class CollectionPermission(Closed):
    """A source-purpose envelope, not an exact-call or account permit."""

    authorization_reference: str = Field(min_length=1, max_length=160)
    expires_at: datetime
    retention_until: datetime
    collection: Literal[True] = True
    storage: Literal[True] = True
    model_text: bool
    model_metrics: bool
    display: bool
    export: bool
    synthetic: bool
    _utc = field_validator("expires_at", "retention_until")(utc)

    @model_validator(mode="after")
    def retention_covers_use(self) -> Self:
        if self.retention_until <= self.expires_at:
            raise ValueError("Collection retention must outlast execution authority.")
        return self

    def profile(self, igdb_id: int) -> CompetitiveProfileUse:
        return CompetitiveProfileUse(
            igdb_id=igdb_id,
            **self.model_dump(exclude={"model_metrics"}),
        )

    def history(self, request: HistoryRequest) -> HistoryUse:
        return HistoryUse(
            request_sha256=request.sha256,
            **self.model_dump(exclude={"model_text"}),
        )


class UniformResearchPolicy(Closed):
    """One finite policy applies through the existing research admission rule.

    The acceptance audience is a temporary restriction of that same rule.
    Formal operation contains no account list, administrator exception or game
    allowlist. It cannot activate public registration or a disabled account.
    """

    version: Literal["uniform-research-policy-v1"] = "uniform-research-policy-v1"
    revision: int = Field(ge=1, le=2_147_483_647)
    authorization_reference: str = Field(min_length=1, max_length=160)
    audience: Literal["acceptance", "all_admitted"]
    acceptance_owners: tuple[UUID, ...] = Field(default=(), max_length=8)
    starts_at: datetime
    expires_at: datetime
    strategy_cost: ResearchCostPolicy
    source_grants: tuple[StrategySourceGrant, ...] = Field(min_length=1, max_length=6)
    profile_permission: CollectionPermission | None = None
    history_permission: CollectionPermission | None = None
    source_charge: Literal["explicitly-included-no-incremental-charge"] | None = None
    maximum_comparisons: int = Field(default=3, ge=0, le=5)
    history_days: int = Field(default=365, ge=1, le=730)
    baseline_lookback_days: int = Field(default=30, ge=0, le=30)
    _utc = field_validator("starts_at", "expires_at")(utc)

    @model_validator(mode="after")
    def consistent_authority(self) -> Self:
        permissions = tuple(
            p for p in (self.profile_permission, self.history_permission) if p
        )
        uses: tuple[CollectionPermission | StrategySourceGrant, ...] = (
            *permissions,
            *self.source_grants,
        )
        if (
            self.starts_at >= self.expires_at
            or bool(self.acceptance_owners) != (self.audience == "acceptance")
            or len(set(self.acceptance_owners)) != len(self.acceptance_owners)
            or any(not owner.int for owner in self.acceptance_owners)
            or bool(permissions) != (self.source_charge is not None)
            or (self.profile_permission is None and self.maximum_comparisons)
            or any(
                p.synthetic != self.strategy_cost.synthetic
                or p.expires_at > self.expires_at
                or p.expires_at <= self.starts_at
                for p in uses
            )
            or len({(g.stream, g.original_use_version) for g in self.source_grants})
            != len(self.source_grants)
        ):
            raise ValueError("Uniform research policy has inconsistent authority.")
        return self

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))

    @property
    def maximum_profiles(self) -> int:
        return 1 + self.maximum_comparisons if self.profile_permission else 0

    @property
    def maximum_histories(self) -> int:
        # The normal new-game path has one independently bound original.
        return int(self.history_permission is not None)

    @property
    def maximum_source_calls(self) -> int:
        return self.maximum_profiles * 4 + self.maximum_histories

    def model_plan(self, owner: UUID, now: datetime) -> StrategyPlan:
        """Derive exact owner use after the caller authenticates/admit checks."""
        utc(now)
        if (
            not owner.int
            or not self.starts_at <= now < self.expires_at
            or (self.audience == "acceptance" and owner not in self.acceptance_owners)
        ):
            raise ValueError("Current uniform research authority is unavailable.")
        plan = StrategyPlan(
            owner_user_id=owner,
            authorization_reference=self.authorization_reference,
            expires_at=self.expires_at,
            cost=self.strategy_cost,
            source_grants=self.source_grants,
        )
        plan.require_current(owner, now)
        return plan
