"""Process-lived custody guard for new-purpose exact-ID competitive collection."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol

import httpx

from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.sources.competition_transport import (
    CollectionAccounting,
    _acquire_profile,
    retain_profile,
)
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileUse,
    RetainedCompetitiveProfile,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceError,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.igdb_language_profile import RetainedLanguageProfile
from game_market_intel.sources.igdb_news_identity import (
    RetainedNewsIdentity,
)


class ProfileUnavailable(RuntimeError):
    """A reviewed profile had no observation and made no provider request."""


class ReviewedProfiles(Protocol):
    def available(self, *, reference: bool) -> bool: ...

    async def project(
        self,
        plan: CompetitionPlan,
        use: CompetitiveProfileUse,
        accounting: CollectionAccounting,
        check: Callable[[], None],
    ) -> ProjectedIgdbGameProfile: ...


class CompetitiveProfileSource:
    """Keep this service alive with the runtime; never recreate it to clear a latch."""

    reviewed: ReviewedProfiles | None = None

    def __init__(
        self,
        credentials: IdentityCredentials | Callable[[], IdentityCredentials],
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        reviewed: ReviewedProfiles | None = None,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.reviewed = reviewed
        self._credentials, self._transport = credentials, transport
        self._utc, self._clock = utc_clock, clock
        self._guard = threading.Lock()
        self._uncertain = False

    def _latch(self) -> None:
        self._uncertain = True

    async def acquire(
        self,
        plan: CompetitionPlan,
        use: CompetitiveProfileUse,
        accounting: CollectionAccounting,
        *,
        check: Callable[[], None],
    ) -> RetainedCompetitiveProfile:
        if plan.supports_news_identity:
            raise ResearchCostUnavailable()
        result = await self._acquire(plan, use, accounting, check=check)
        if not isinstance(result, RetainedCompetitiveProfile):
            raise ResearchCostUnavailable()
        return result

    async def acquire_news_identity(
        self,
        plan: CompetitionPlan,
        use: CompetitiveProfileUse,
        accounting: CollectionAccounting,
        *,
        check: Callable[[], None],
    ) -> RetainedNewsIdentity:
        if not plan.supports_news_identity or plan.supports_language_profile:
            raise ResearchCostUnavailable()
        result = await self._acquire(plan, use, accounting, check=check)
        if not isinstance(result, RetainedNewsIdentity):
            raise ResearchCostUnavailable()
        return result

    async def acquire_language_profile(
        self,
        plan: CompetitionPlan,
        use: CompetitiveProfileUse,
        accounting: CollectionAccounting,
        *,
        check: Callable[[], None],
    ) -> RetainedLanguageProfile:
        if not plan.supports_language_profile:
            raise ResearchCostUnavailable()
        result = await self._acquire(plan, use, accounting, check=check)
        if not isinstance(result, RetainedLanguageProfile):
            raise ResearchCostUnavailable()
        return result

    async def _acquire(
        self,
        plan: CompetitionPlan,
        use: CompetitiveProfileUse,
        accounting: CollectionAccounting,
        *,
        check: Callable[[], None],
    ) -> RetainedCompetitiveProfile | RetainedNewsIdentity | RetainedLanguageProfile:
        if not self._guard.acquire(blocking=False):
            raise IgdbGameProfileSourceError(
                "identity_busy", "A competitive profile request is active.", 409
            )
        try:
            if self._uncertain:
                raise IgdbGameProfileSourceError(
                    "identity_cleanup_uncertain",
                    "Competitive token custody is uncertain; collection is disabled.",
                    503,
                )
            if self.reviewed is not None:
                check()
                plan.require_current(plan.model_plan.owner_user_id, self._utc())
                if use not in plan.profiles or (
                    use.synthetic
                    and not isinstance(self._transport, httpx.MockTransport)
                ):
                    raise ResearchCostUnavailable()
                # The reviewed owner durably latches any custody uncertainty.
                # A denial or lost acknowledgement cannot enter legacy issuance.
                result = await self.reviewed.project(plan, use, accounting, check)
                check()
                return retain_profile(plan, use, result, self._utc())
            return await _acquire_profile(
                plan,
                use,
                self._credentials,
                accounting,
                check=check,
                on_custody_uncertain=self._latch,
                transport=self._transport,
                utc_clock=self._utc,
                clock=self._clock,
            )
        finally:
            self._guard.release()
