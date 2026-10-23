"""Versioned product policy without per-account or per-game configuration.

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


class UniformNewsPolicy(Closed):
    """Explicit C purposes and caps; neither API availability nor an account grant.

    A finite acceptance policy and a continuing formal policy share these bounds.
    Exact identities, calls and per-item permissions still need durable binding.
    """

    permission: CollectionPermission
    cost: ResearchCostPolicy
    source_charge: Literal["explicitly-included-no-incremental-charge"]
    feed_names: tuple[str, ...] = Field(min_length=1, max_length=20)
    maximum_subjects: int = Field(ge=1, le=6)
    maximum_items: int = Field(ge=1, le=20)
    lookback_days: int = Field(ge=1, le=365)

    @model_validator(mode="after")
    def exact_purposes(self) -> Self:
        self.cost.check_execution()
        if (
            self.cost.translation_output is not None
            or self.cost.synthetic != self.permission.synthetic
            or self.permission.model_metrics
            or not self.permission.model_text
            or self.maximum_items < self.maximum_subjects
            or len(set(self.feed_names)) != len(self.feed_names)
            or any(not feed.strip() or len(feed) > 160 for feed in self.feed_names)
        ):
            raise ValueError("News policy lacks explicit, bounded text purposes.")
        return self


class UniformResearchPolicy(Closed):
    """The current policy applies through the existing research admission rule.

    V1/V2 retain finite historical or acceptance windows. V3 formal operation
    lasts until explicit revision/disablement/revocation; each derived execution
    is still finite. V4 adds explicitly bounded news to either a finite window
    or continuing operation. V5 binds the longer A/B strategic operation budget,
    without enabling news. V6 selects semantic numeric wording and local unit
    isolation with V5 time, source and cost bounds. V7 combines V6 strategy
    with explicitly bounded news. No version activates registration or a
    disabled account.
    """

    version: Literal[
        "uniform-research-policy-v1",
        "uniform-research-policy-v2",
        "uniform-research-policy-v3",
        "uniform-research-policy-v4",
        "uniform-research-policy-v5",
        "uniform-research-policy-v6",
        "uniform-research-policy-v7",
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
    news: UniformNewsPolicy | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    _utc = field_validator("starts_at")(utc)

    @field_validator("expires_at")
    @classmethod
    def expiry_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @property
    def continuing(self) -> bool:
        return self.version == "uniform-research-policy-v3" or (
            self.version
            in {
                "uniform-research-policy-v4",
                "uniform-research-policy-v5",
                "uniform-research-policy-v6",
                "uniform-research-policy-v7",
            }
            and self.expires_at is None
        )

    @model_validator(mode="after")
    def consistent_authority(self) -> Self:
        permissions = tuple(
            p for p in (self.profile_permission, self.history_permission) if p
        )
        uses = (*permissions, *self.source_grants)
        if self.news is not None:
            uses += (self.news.permission,)
        if (
            (
                self.version
                in {"uniform-research-policy-v4", "uniform-research-policy-v7"}
            )
            != (self.news is not None)
            or (
                self.news is not None
                and (
                    self.news.maximum_subjects > max(1, self.maximum_profiles)
                    or self.news.cost.synthetic != self.strategy_cost.synthetic
                )
            )
            or self.continuing != (self.expires_at is None)
            or (self.continuing and self.audience != "all_admitted")
            or (self.expires_at is not None and self.starts_at >= self.expires_at)
            or (
                self.version
                in {"uniform-research-policy-v1", "uniform-research-policy-v2"}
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
        """Additional B/C calls; the root research inventory remains separate."""
        return (
            self.maximum_profiles * 4
            + self.maximum_histories
            + (self.news.maximum_subjects if self.news else 0)
        )

    @property
    def budget_version(
        self,
    ) -> Literal[
        "automatic-product-v1",
        "automatic-product-v2",
        "automatic-product-v3",
        "automatic-product-v4",
    ]:
        if self.version == "uniform-research-policy-v7":
            return "automatic-product-v4"
        if self.version in {"uniform-research-policy-v5", "uniform-research-policy-v6"}:
            return "automatic-product-v3"
        return "automatic-product-v2" if self.news else "automatic-product-v1"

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
                version=self.budget_version,
                policy_revision=self.revision,
                plan_sha256=self.sha256,
                profiles=self.maximum_profiles,
                histories=self.maximum_histories,
                news_subjects=self.news.maximum_subjects if self.news else None,
            )
            deadline = now + timedelta(seconds=budget.lease_seconds("report"))
        revised_timing = self.version in {
            "uniform-research-policy-v5",
            "uniform-research-policy-v6",
            "uniform-research-policy-v7",
        }
        plan = StrategyPlan(
            version="strategic-plan-v3"
            if self.version
            in {"uniform-research-policy-v6", "uniform-research-policy-v7"}
            else "strategic-plan-v2"
            if revised_timing
            else "strategic-plan-v1",
            deadline_seconds=270 if revised_timing else 120,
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
