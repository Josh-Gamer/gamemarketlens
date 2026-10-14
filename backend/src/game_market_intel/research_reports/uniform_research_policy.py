"""Versioned A/B product policy without per-account or per-game configuration.

This internal policy is not authentication or provider dispatch authority.
Activation and every derived execution still need transactional admission,
current source permissions, daily accounting, session and receipt checks.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.standing_source_permission import (
    StandingSourcePermission,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileUse
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from game_market_intel.sources.itad_projection import Closed


class CollectionPermission(Closed):
    """A source-purpose envelope, not an exact-call or account permit."""

    authorization_reference: str = Field(min_length=1, max_length=160)
    expires_at: datetime | None
    retention_until: datetime | None
    collection: Literal[True] = True
    storage: Literal[True] = True
    model_text: bool
    model_metrics: bool
    display: bool
    export: bool
    synthetic: bool

    @field_validator("expires_at", "retention_until")
    @classmethod
    def retention_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @model_validator(mode="after")
    def retention_covers_use(self) -> Self:
        if (
            self.retention_until is not None
            and self.expires_at is not None
            and self.retention_until <= self.expires_at
        ):
            raise ValueError("Collection retention must outlast execution authority.")
        return self

    def for_execution(self, deadline: datetime) -> Self:
        utc(deadline)
        return self.model_validate(
            {
                **self.model_dump(),
                "expires_at": min(self.expires_at, deadline)
                if self.expires_at is not None
                else deadline,
            }
        )

    def profile(self, igdb_id: int) -> CompetitiveProfileUse:
        if self.expires_at is None:
            raise ValueError("Collection needs a finite execution binding.")
        return CompetitiveProfileUse(
            version="strategic-igdb-profile-use-v2"
            if self.retention_until is None
            else "strategic-igdb-profile-use-v1",
            igdb_id=igdb_id,
            **self.model_dump(exclude={"model_metrics"}),
        )

    def history(self, request: HistoryRequest) -> HistoryUse:
        if self.expires_at is None:
            raise ValueError("Collection needs a finite execution binding.")
        return HistoryUse(
            version="strategic-itad-history-use-v2"
            if self.retention_until is None
            else "strategic-itad-history-use-v1",
            request_sha256=request.sha256,
            **self.model_dump(exclude={"model_text"}),
        )


class UniformResearchPolicy(Closed):
    """One current policy applies through the existing research admission rule.

    V1/V2 retain finite historical or acceptance windows. V3 formal operation
    lasts until explicit revision/disablement/revocation; each derived execution
    is still finite. No version activates registration or a disabled account.
    """

    version: Literal[
        "uniform-research-policy-v1",
        "uniform-research-policy-v2",
        "uniform-research-policy-v3",
    ] = "uniform-research-policy-v1"
    revision: int = Field(ge=1, le=2_147_483_647)
    authorization_reference: str = Field(min_length=1, max_length=160)
    audience: Literal["acceptance", "all_admitted"]
    acceptance_owners: tuple[UUID, ...] = Field(default=(), max_length=8)
    starts_at: datetime
    expires_at: datetime | None
    strategy_cost: ResearchCostPolicy
    source_grants: tuple[StrategySourceGrant | StandingSourcePermission, ...] = Field(
        min_length=1, max_length=6
    )
    profile_permission: CollectionPermission | None = None
    history_permission: CollectionPermission | None = None
    source_charge: Literal["explicitly-included-no-incremental-charge"] | None = None
    maximum_comparisons: int = Field(default=3, ge=0, le=5)
    history_days: int = Field(default=365, ge=1, le=730)
    baseline_lookback_days: int = Field(default=30, ge=0, le=30)
    _utc = field_validator("starts_at")(utc)

    @field_validator("expires_at")
    @classmethod
    def expiry_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @property
    def continuing(self) -> bool:
        return self.version == "uniform-research-policy-v3"

    @model_validator(mode="after")
    def consistent_authority(self) -> Self:
        permissions = tuple(
            p for p in (self.profile_permission, self.history_permission) if p
        )
        uses = (*permissions, *self.source_grants)
        if (
            self.continuing != (self.expires_at is None)
            or (self.continuing and self.audience != "all_admitted")
            or (self.expires_at is not None and self.starts_at >= self.expires_at)
            or (
                not self.continuing
                and (self.version == "uniform-research-policy-v2")
                != any(p.retention_until is None for p in permissions)
            )
            or any(
                self.continuing != isinstance(grant, StandingSourcePermission)
                for grant in self.source_grants
            )
            or bool(self.acceptance_owners) != (self.audience == "acceptance")
            or len(set(self.acceptance_owners)) != len(self.acceptance_owners)
            or any(not owner.int for owner in self.acceptance_owners)
            or bool(permissions) != (self.source_charge is not None)
            or (self.profile_permission is None and self.maximum_comparisons)
            or any(
                p.synthetic != self.strategy_cost.synthetic
                or (not self.continuing and p.expires_at is None)
                or (
                    p.expires_at is not None
                    and (
                        p.expires_at <= self.starts_at
                        or (
                            self.expires_at is not None
                            and p.expires_at > self.expires_at
                        )
                    )
                )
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
            or now < self.starts_at
            or (self.expires_at is not None and now >= self.expires_at)
            or (self.audience == "acceptance" and owner not in self.acceptance_owners)
        ):
            raise ValueError("Current uniform research authority is unavailable.")
        deadline = self.expires_at
        if deadline is None:
            budget = AutomaticProductBudget(
                policy_revision=self.revision,
                plan_sha256=self.sha256,
                profiles=self.maximum_profiles,
                histories=self.maximum_histories,
            )
            deadline = now + timedelta(seconds=budget.lease_seconds("report"))
        plan = StrategyPlan(
            owner_user_id=owner,
            authorization_reference=self.authorization_reference,
            expires_at=deadline,
            cost=self.strategy_cost,
            source_grants=tuple(
                grant.for_execution(deadline)
                if isinstance(grant, StandingSourcePermission)
                else grant
                for grant in self.source_grants
            ),
        )
        plan.require_current(owner, now)
        return plan
