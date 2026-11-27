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

from game_market_intel.daily_product_source import ProductSourceReservation
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_site_verification import (
    ReviewedGamePage,
    VerifiedOfficialSite,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    WebAccountingPolicy,
)
from game_market_intel.research_reports.official_web_quote import WebSupplierQuote
from game_market_intel.research_reports.root_wait_budget import RootWaitProfile
from game_market_intel.research_reports.standing_source_permission import (
    StandingSourcePermission,
)
from game_market_intel.research_reports.strategy_capacity import (
    C_COST_VERSION,
    C_REVIEW_BYTES,
    C_SYNTHESIS_BYTES,
    C_SYNTHETIC_COST_VERSION,
    LEGACY_REVIEW_BYTES,
    LEGACY_SYNTHESIS_BYTES,
)
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    fingerprint,
)
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_wait_budget import (
    STRATEGY_OPERATION_SECONDS,
    StrategyWaitProfile,
)
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileUse
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_site_metadata import official_host
from game_market_intel.sources.official_web_request import web_host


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


class UniformGamalyticPolicy(Closed):
    """Explicit detail purposes, separate from IGDB discovery and supplier quota.

    Each qualified Steam identity can contribute one detail response. The target
    precedes root research; qualified comparison identities follow B. Missing or
    duplicate identities consume no dispatch. This policy is not a quota receipt.
    """

    permission: CollectionPermission
    supplier_allowance_sha256: Hash
    source_charge: Literal["explicitly-included-no-incremental-charge"]
    maximum_comparison_details: int = Field(ge=0, le=5)
    detail_contract: Literal["gamalytic-detail-v1", "gamalytic-detail-v2"] = (
        "gamalytic-detail-v1"
    )

    @model_validator(mode="after")
    def exact_purposes(self) -> Self:
        permission = self.permission
        if not (
            permission.model_text
            and permission.model_metrics
            and permission.display
            and permission.export
        ):
            raise ValueError("Commercial detail needs its explicit product purposes.")
        return self

    @property
    def maximum_details(self) -> int:
        return 1 + self.maximum_comparison_details


class LicensedSite(Closed):
    host: str
    permission: CollectionPermission

    _host = field_validator("host")(web_host)

    def covers_page_use(self, page: CollectionPermission) -> bool:
        rights = self.permission
        return (
            rights.synthetic == page.synthetic
            and rights.model_text
            and rights.display
            and rights.export
            and (not page.model_metrics or rights.model_metrics)
            and (
                rights.retention_until is None
                or (
                    page.retention_until is not None
                    and page.retention_until <= rights.retention_until
                )
            )
        )


class OfficialSiteRefresh(Closed):
    """A reviewed game page and the site's separate permission for its uses."""

    subject: ReviewedGamePage
    site_grant: LicensedSite

    @model_validator(mode="after")
    def same_site(self) -> Self:
        if (
            official_host(self.subject.final_url) != self.site_grant.host
            or self.subject.synthetic != self.site_grant.permission.synthetic
            or (self.subject.identity_stream == "wikidata")
            != self.subject.provider_source_id.startswith("Q")
        ):
            raise ValueError("Site refresh requires a matching game, host and license.")
        return self


class UniformOfficialWebPolicy(Closed):
    """Target-only discovery/extraction with independent, optional page rights.

    Exact hosts come from the saved original. The approved content envelope is
    narrowed to selected search URLs at execution; supplier access alone grants
    no page rights. Quotes reserve money and credits, never settle either ledger.
    """

    provider_permission: CollectionPermission
    page_permission: CollectionPermission | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    search_quote: WebSupplierQuote
    extract_quote: WebSupplierQuote
    host_sources: (
        Literal["selected-game-official-sites-v2", "verified-official-sites-v3"] | None
    ) = Field(default=None, exclude_if=lambda value: value is None)
    origin_refresh: tuple[OfficialSiteRefresh, ...] = Field(
        default=(), max_length=32, exclude_if=lambda value: not value
    )
    origin_verifications: tuple[VerifiedOfficialSite, ...] = Field(
        default=(), max_length=32, exclude_if=lambda value: not value
    )
    accounting_wait: WebAccountingPolicy | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    event_model_funding: Literal["full-source-reservation-v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def same_supplier_account(self) -> Self:
        search, extract = self.search_quote, self.extract_quote
        if self.origin_refresh:
            page = self.page_permission
            if (
                self.host_sources != "verified-official-sites-v3"
                or page is None
                or not (page.model_text and page.display and page.export)
                or any(
                    not target.site_grant.covers_page_use(page)
                    for target in self.origin_refresh
                )
                or len(
                    {
                        (
                            r.subject.identity_stream,
                            r.subject.provider_source_id,
                            r.subject.final_url,
                        )
                        for r in self.origin_refresh
                    }
                )
                != len(self.origin_refresh)
            ):
                raise ValueError(
                    "Site refresh requires distinct reviewed targets "
                    "and current page rights."
                )
        if self.origin_verifications:
            page = self.page_permission
            if (
                self.host_sources != "verified-official-sites-v3"
                or page is None
                or not (page.model_text and page.display and page.export)
                or any(
                    proof.synthetic != page.synthetic
                    or proof.authorization_reference != page.authorization_reference
                    or proof.page_permission_sha256
                    != fingerprint(page.model_dump(mode="json"))
                    for proof in self.origin_verifications
                )
                or len(
                    {
                        (
                            proof.identity_stream,
                            proof.provider_source_id,
                            proof.final_url,
                        )
                        for proof in self.origin_verifications
                    }
                )
                != len(self.origin_verifications)
            ):
                raise ValueError(
                    "Origin checks require distinct targets and matching page rights."
                )
        if self.event_model_funding is not None and (
            self.accounting_wait is None
            or any(
                quote.budget_accounting != "matched-log-full-reservation-v1"
                or not 0 < quote.reserve_usd_nano <= 8_000_000
                for quote in (search, extract)
            )
        ):
            raise ValueError(
                "Event model funding requires bounded, reconcilable web quotes."
            )
        if (
            search.account_sha256 != extract.account_sha256
            or search.allowance_sha256 != extract.allowance_sha256
            or any(
                quote.synthetic != self.provider_permission.synthetic
                for quote in (search, extract)
            )
        ):
            raise ValueError("Web quotes differ from the permitted supplier account.")
        if (
            self.page_permission is not None
            and self.page_permission.synthetic != self.provider_permission.synthetic
        ):
            raise ValueError("Web page and supplier permission environments differ.")
        return self

    @property
    def reservations(self) -> tuple[ProductSourceReservation, ...]:
        return (
            ProductSourceReservation(
                source="official_web_search",
                quote_sha256=fingerprint(self.search_quote.model_dump(mode="json")),
                reserved_units=self.search_quote.reserve_usd_nano,
            ),
            ProductSourceReservation(
                source="official_web_extract",
                quote_sha256=fingerprint(self.extract_quote.model_dump(mode="json")),
                reserved_units=self.extract_quote.reserve_usd_nano,
            ),
        )


class UniformResearchPolicy(Closed):
    """The current policy applies through the existing research admission rule.

    V1/V2 retain finite historical or acceptance windows. V3 formal operation
    lasts until explicit revision/disablement/revocation; each derived execution
    is still finite. V4 adds explicitly bounded news to either a finite window
    or continuing operation. V5 binds the longer A/B strategic operation budget,
    without enabling news. V6 selects semantic numeric wording and local unit
    isolation with V5 time, source and cost bounds. V7 combines V6 strategy
    with explicitly bounded news. V8 adds independently permitted commercial
    details before root research and after qualified comparison discovery. Its
    optional language contract explicitly selects the expanded IGDB query;
    omission preserves existing V8 plans and query bytes. V9 explicitly adds one
    target web search and one extraction, with separate supplier quotes. It does
    not infer per-page rights from the supplier permission.
    No version activates registration or a disabled account.
    """

    version: Literal[
        "uniform-research-policy-v1",
        "uniform-research-policy-v2",
        "uniform-research-policy-v3",
        "uniform-research-policy-v4",
        "uniform-research-policy-v5",
        "uniform-research-policy-v6",
        "uniform-research-policy-v7",
        "uniform-research-policy-v8",
        "uniform-research-policy-v9",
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
    gamalytic: UniformGamalyticPolicy | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    language_profile: (
        Literal["igdb-language-profile-request-v1", "igdb-language-profile-request-v2"]
        | None
    ) = Field(default=None, exclude_if=lambda value: value is None)
    official_web: UniformOfficialWebPolicy | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    strategic_wait: StrategyWaitProfile | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    root_wait: RootWaitProfile | None = Field(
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
                "uniform-research-policy-v8",
                "uniform-research-policy-v9",
            }
            and self.expires_at is None
        )

    @model_validator(mode="after")
    def consistent_authority(self) -> Self:
        if self.root_wait is not None and self.version != "uniform-research-policy-v9":
            raise ValueError("Root role wait requires the complete product policy.")
        if self.strategic_wait is not None and (
            self.version != "uniform-research-policy-v9" or not self.expanded_strategy
        ):
            raise ValueError("Strategic role wait requires the expanded C policy.")
        permissions = tuple(
            p for p in (self.profile_permission, self.history_permission) if p
        )
        uses = (*permissions, *self.source_grants)
        if self.news is not None:
            cost = self.news.cost
            if not cost.synthetic and cost.synthesis_output > 8192:
                expected = self.strategy_cost.model_copy(
                    update={"synthesis_output": 16_384}
                )
                if (
                    self.version != "uniform-research-policy-v9"
                    or self.strategy_cost.version != C_COST_VERSION
                    or self.strategy_cost.synthesis_output != 8192
                    or cost != expected
                ):
                    raise ValueError("Event review differs from its funded cost.")
            uses += (self.news.permission,)
        if self.gamalytic is not None:
            uses += (self.gamalytic.permission,)
        if self.official_web is not None:
            uses += (self.official_web.provider_permission,)
            if self.official_web.page_permission is not None:
                uses += (self.official_web.page_permission,)
        if (
            (
                self.version
                in {
                    "uniform-research-policy-v4",
                    "uniform-research-policy-v7",
                    "uniform-research-policy-v8",
                    "uniform-research-policy-v9",
                }
            )
            != (self.news is not None)
            or (
                self.version
                in {"uniform-research-policy-v8", "uniform-research-policy-v9"}
            )
            != (self.gamalytic is not None)
            or (self.version == "uniform-research-policy-v9")
            != (self.official_web is not None)
            or (
                self.news is not None
                and (
                    self.news.maximum_subjects > max(1, self.maximum_profiles)
                    or self.news.cost.synthetic != self.strategy_cost.synthetic
                )
            )
            or (
                self.gamalytic is not None
                and self.gamalytic.maximum_comparison_details > self.maximum_comparisons
            )
            or (
                self.expanded_strategy
                and self.version
                not in {"uniform-research-policy-v8", "uniform-research-policy-v9"}
            )
            or (
                self.news is not None
                and self.news.cost.version in {C_COST_VERSION, C_SYNTHETIC_COST_VERSION}
                and not self.expanded_strategy
            )
            or (self.expires_at is None) != self.continuing
            or (
                self.language_profile is not None
                and (
                    self.version
                    not in {"uniform-research-policy-v8", "uniform-research-policy-v9"}
                    or self.profile_permission is None
                )
            )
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
    def expanded_strategy(self) -> bool:
        """Explicit C cost version selects bytes without changing old hashes."""
        return self.strategy_cost.version in {C_COST_VERSION, C_SYNTHETIC_COST_VERSION}

    @property
    def sha256(self) -> Hash:
        payload = self.model_dump(mode="json")
        return fingerprint(payload)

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
            + (self.gamalytic.maximum_details if self.gamalytic else 0)
            + (2 if self.official_web else 0)
        )

    @property
    def budget_version(
        self,
    ) -> Literal[
        "automatic-product-v1",
        "automatic-product-v2",
        "automatic-product-v3",
        "automatic-product-v4",
        "automatic-product-v5",
        "automatic-product-v6",
    ]:
        if self.version == "uniform-research-policy-v9":
            return "automatic-product-v6"
        if self.version == "uniform-research-policy-v8":
            return "automatic-product-v5"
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
                gamalytic_details=self.gamalytic.maximum_details
                if self.gamalytic
                else None,
                source_reservations=self.official_web.reservations
                if self.official_web
                else (),
                official_web_accounting_wait=self.official_web.accounting_wait
                if self.official_web
                else None,
                strategic_wait=self.strategic_wait,
                root_wait=self.root_wait,
            )
            deadline = now + timedelta(seconds=budget.lease_seconds("report"))
        revised_timing = self.version in {
            "uniform-research-policy-v5",
            "uniform-research-policy-v6",
            "uniform-research-policy-v7",
            "uniform-research-policy-v8",
            "uniform-research-policy-v9",
        }
        plan = StrategyPlan(
            version="strategic-plan-v4"
            if self.expanded_strategy
            else "strategic-plan-v3"
            if self.version
            in {
                "uniform-research-policy-v6",
                "uniform-research-policy-v7",
                "uniform-research-policy-v8",
                "uniform-research-policy-v9",
            }
            else "strategic-plan-v2"
            if revised_timing
            else "strategic-plan-v1",
            strategic_wait=self.strategic_wait,
            deadline_seconds=STRATEGY_OPERATION_SECONDS
            if self.strategic_wait is not None
            else 270
            if revised_timing
            else 120,
            owner_user_id=owner,
            authorization_reference=self.authorization_reference,
            expires_at=deadline,
            cost=self.strategy_cost,
            synthesis_input_bytes=(
                C_SYNTHESIS_BYTES if self.expanded_strategy else LEGACY_SYNTHESIS_BYTES
            ),
            review_input_bytes=(
                C_REVIEW_BYTES if self.expanded_strategy else LEGACY_REVIEW_BYTES
            ),
            source_grants=tuple(
                # Keep the original exact execution and source binding.
                grant.for_execution(deadline)
                if isinstance(grant, StandingSourcePermission)
                else grant
                for grant in self.source_grants
            ),
        )
        plan.require_current(owner, now)
        return plan
