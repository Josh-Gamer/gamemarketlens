"""Adapt a live, already scheduled competitive profile to the scoped host."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from threading import Event

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.services.competition_source_turns import TurnAccounting
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.sources.competition_profile_source import ProfileUnavailable
from game_market_intel.sources.competition_transport import CollectionAccounting
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileUse
from game_market_intel.sources.igdb_game_profile import ProjectedIgdbGameProfile
from game_market_intel.storage.postgresql.product_observation_catalog import (
    CONTRACT as PRODUCT,
)

from .bff_http_common import await_worker
from .bff_provider_query import GameRead
from .bff_provider_window import Discovery, NoProductObservation


@dataclass(frozen=True, repr=False)
class ReviewedCompetition:
    """Resolve the current binding after each acknowledged automatic append."""

    current: Callable[[], Discovery | None]

    def available(self, *, reference: bool) -> bool:
        owner = self.current()
        purpose = "reference" if reference else "discovery"
        return (
            owner is not None
            and owner.window.purpose == "product"
            and purpose in owner.window.uses
            and owner.active()
        )

    async def project(
        self,
        plan: CompetitionPlan,
        use: CompetitiveProfileUse,
        accounting: CollectionAccounting,
        check: Callable[[], None],
    ) -> ProjectedIgdbGameProfile:
        check()
        owner = self.current()
        auth = current_authorization()
        if (
            owner is None
            or auth is None
            or auth.owner != plan.model_plan.owner_user_id
            or not isinstance(accounting, TurnAccounting)
        ):
            raise ResearchCostUnavailable()
        run, target, binding = accounting.profile_binding(plan, use)
        number = use.igdb_id
        if not self.available(reference=number != target):
            # The scheduler may have waited past the standing grant. No read
            # has started. Never treat an owner or scope change as an expiry.
            if (
                self.current() is owner
                and owner.controller.contract == PRODUCT
                and owner.window.purpose == "product"
                and ("reference" if number != target else "discovery")
                in owner.window.uses
                and not owner.window.in_period()
            ):
                raise ProfileUnavailable()
            raise ResearchCostUnavailable()
        item = GameRead(
            purpose="discovery" if number == target else "reference",
            trial=owner.controller.trial,
            owner=auth.owner,
            parent=run,
            slot=number,
            game=number,
            target=target,
            rights=binding,
            until=min(
                auth.admission_deadline,
                plan.model_plan.expires_at,
                use.expires_at,
                use.retention_until or use.expires_at,
            ),
            version=(
                "play"
                if plan.supports_language_profile
                and plan.language_profile_version == "igdb-language-profile-request-v2"
                else "languages"
                if plan.supports_language_profile
                else "news"
                if plan.supports_news_identity
                else "similar"
            ),
        )
        if item.query != plan.profile_query(number):
            raise ResearchCostUnavailable()
        stop = Event()

        def current(value: GameRead) -> bool:
            if stop.is_set() or self.current() is not owner or value != item:
                return False
            check()
            return value.report_turn() is not None

        try:
            projection = await await_worker(
                lambda: owner.read(item, auth.session, current), on_cancel=stop.set
            )
        except NoProductObservation:
            check()
            if self.current() is not owner or accounting.profile_binding(plan, use) != (
                run,
                target,
                binding,
            ):
                raise ResearchCostUncertain() from None
            raise ProfileUnavailable() from None
        except Unconfirmed:
            raise ResearchCostUncertain() from None
        if (
            not isinstance(projection, ProjectedIgdbGameProfile)
            or projection.source_game_id != number
            or not current(item)
            or accounting.profile_binding(plan, use) != (run, target, binding)
        ):
            raise ResearchCostUncertain()
        return projection
