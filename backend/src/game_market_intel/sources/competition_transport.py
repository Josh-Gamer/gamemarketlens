"""Per-run IGDB accounting around the existing exact-ID token lifecycle."""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Protocol

import httpx

from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.identity.transport import (
    HttpxIgdbIdentityTransport,
    IdentityHttpResponse,
    IdentityStage,
    IdentityTransport,
    IdentityTransportResponseInvalidError,
)
from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionState,
)
from game_market_intel.research_reports.competition_plan import (
    CollectionCall,
    CompetitionPlan,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileUse,
    RetainedCompetitiveProfile,
)
from game_market_intel.sources.igdb_competitive_profile import (
    CompetitiveIgdbProfile,
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceService,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.igdb_language_profile import (
    IgdbLanguageProfileAdapter,
    LanguageIgdbProfile,
    RetainedLanguageProfile,
)
from game_market_intel.sources.igdb_news_identity import (
    IgdbNewsIdentityAdapter,
    NewsIgdbProfile,
    RetainedNewsIdentity,
)


class CollectionAccounting(Protocol):
    """The owner must durably commit each transition before returning.

    A run reserves all calls, including exactly one cleanup per profile, before
    constructing a source. Completion writes contain no provider payload.
    """

    def require_dispatch(self, call: CollectionCall) -> None:
        """Fence the exact call immediately before HTTP, including cleanup."""
        ...

    async def transition(
        self,
        call: CollectionCall,
        state: CollectionState,
        observation: CollectionObservation | None = None,
    ) -> None: ...


class AccountedProfileTransport:
    """One exact profile, no retries or transport-created authority.

    A failed observation commit after token issuance must not discard the token
    before cleanup. It blocks further collection, allows the already-reserved
    single revoke, then reports uncertainty. Cleanup is also attempted if its
    accounting write fails; it cannot acquire a token or new source material.
    """

    def __init__(
        self,
        plan: CompetitionPlan,
        use: CompetitiveProfileUse,
        transport: IdentityTransport,
        accounting: CollectionAccounting,
        *,
        check: Callable[[], None],
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if use not in plan.profiles:
            raise ResearchCostUnavailable()
        self._use, self._transport, self._accounting = use, transport, accounting
        self._query = plan.profile_query(use.igdb_id)
        self._check, self._utc, self._clock = check, utc_clock, clock
        self._calls = {
            row.stage: row
            for row in plan.calls
            if row.call_id.startswith(f"igdb-{use.igdb_id}-")
        }
        self._attempted: set[IdentityStage] = set()
        self._response_stages: set[IdentityStage] = set()
        self._uncertain = False
        self._cancelled = False
        self._token: str | None = None
        self._client_id: str | None = None

    def require_settled(self) -> None:
        if self._cancelled:
            raise asyncio.CancelledError()
        if self._uncertain:
            raise ResearchCostUncertain()

    async def _call(
        self,
        stage: IdentityStage,
        timeout_seconds: float,
        factory: Callable[[], Awaitable[IdentityHttpResponse]],
    ) -> IdentityHttpResponse:
        call = self._calls[stage]
        if (
            stage in self._attempted
            or not math.isfinite(timeout_seconds)
            or not 0 < timeout_seconds <= call.timeout_seconds
            or (stage != "token" and "token" not in self._response_stages)
            or (stage == "games" and "validate" not in self._response_stages)
        ):
            raise ResearchCostUnavailable()
        if stage != "revoke":
            self.require_settled()
            self._check()
            self._use.authorize(self._use.igdb_id, self._utc())
        self._attempted.add(stage)
        try:
            await self._accounting.transition(call, "dispatched")
        except (Exception, asyncio.CancelledError) as exc:
            self._uncertain = True
            self._cancelled |= isinstance(exc, asyncio.CancelledError)
            if stage != "revoke":
                self.require_settled()
        if stage != "revoke":
            self._check()
            self._use.authorize(self._use.igdb_id, self._utc())
        self._accounting.require_dispatch(call)
        started = self._clock()
        # Transport exceptions leave the durable dispatch open, even when the
        # plan's explicitly included source charge is zero.
        response = await factory()
        elapsed = max(0, math.ceil((self._clock() - started) * 1000))
        if len(response.body) > call.response_bytes or elapsed > 300_000:
            raise IdentityTransportResponseInvalidError()
        self._response_stages.add(stage)
        observation = CollectionObservation(
            status_code=response.status_code,
            received_bytes=len(response.body),
            body_complete=True,
            elapsed_ms=elapsed,
        )
        try:
            await self._accounting.transition(call, "returned", observation)
            await self._accounting.transition(call, "settled")
        except (Exception, asyncio.CancelledError) as exc:
            self._uncertain = True
            self._cancelled |= isinstance(exc, asyncio.CancelledError)
        return response

    async def acquire_app_token(
        self, client_id: str, client_secret: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        self._client_id = client_id
        return await self._call(
            "token",
            timeout_seconds,
            lambda: self._transport.acquire_app_token(
                client_id, client_secret, timeout_seconds=timeout_seconds
            ),
        )

    async def validate_app_token(
        self, token: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        self._token = token
        return await self._call(
            "validate",
            timeout_seconds,
            lambda: self._transport.validate_app_token(
                token, timeout_seconds=timeout_seconds
            ),
        )

    async def query_games(
        self, client_id: str, token: str, query: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        if client_id != self._client_id or token != self._token or query != self._query:
            raise ResearchCostUnavailable()
        return await self._call(
            "games",
            timeout_seconds,
            lambda: self._transport.query_games(
                client_id, token, query, timeout_seconds=timeout_seconds
            ),
        )

    async def revoke_app_token(
        self, client_id: str, token: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        if client_id != self._client_id or token != self._token:
            raise ResearchCostUnavailable()
        try:
            return await self._call(
                "revoke",
                timeout_seconds,
                lambda: self._transport.revoke_app_token(
                    client_id, token, timeout_seconds=timeout_seconds
                ),
            )
        finally:
            self._token = None


async def _acquire_profile(
    plan: CompetitionPlan,
    use: CompetitiveProfileUse,
    credentials: IdentityCredentials | Callable[[], IdentityCredentials],
    accounting: CollectionAccounting,
    *,
    check: Callable[[], None],
    on_custody_uncertain: Callable[[], None],
    transport: httpx.AsyncBaseTransport | None = None,
    utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    clock: Callable[[], float] = time.monotonic,
) -> RetainedCompetitiveProfile | RetainedNewsIdentity | RetainedLanguageProfile:
    """Reuse the guarded token lifecycle for the exact versioned query."""
    check()
    plan.require_current(plan.model_plan.owner_user_id, utc_clock())
    use.authorize(use.igdb_id, utc_clock())
    if use not in plan.profiles or (
        use.synthetic and not isinstance(transport, httpx.MockTransport)
    ):
        raise ResearchCostUnavailable()
    resolved_credentials = credentials() if callable(credentials) else credentials
    wrapped = AccountedProfileTransport(
        plan,
        use,
        HttpxIgdbIdentityTransport(transport=transport),
        accounting,
        check=check,
        utc_clock=utc_clock,
        clock=clock,
    )
    service = IgdbGameProfileSourceService(
        wrapped,
        resolved_credentials,
        adapter=IgdbLanguageProfileAdapter(plan.language_profile_version)
        if plan.supports_language_profile
        else IgdbNewsIdentityAdapter()
        if plan.supports_news_identity
        else IgdbCompetitiveProfileAdapter(),
        deadline_clock=clock,
        utc_clock=utc_clock,
    )
    try:
        result = await service.acquire(use.igdb_id)
    finally:
        if service.authentication_uncertain:
            on_custody_uncertain()
    wrapped.require_settled()
    check()
    return retain_profile(plan, use, result, utc_clock())


def retain_profile(
    plan: CompetitionPlan,
    use: CompetitiveProfileUse,
    result: ProjectedIgdbGameProfile,
    now: datetime,
) -> RetainedCompetitiveProfile | RetainedNewsIdentity | RetainedLanguageProfile:
    use.authorize(use.igdb_id, now)
    if plan.supports_language_profile:
        if not isinstance(result, LanguageIgdbProfile):
            raise ResearchCostUnavailable()
        return RetainedLanguageProfile.retain(result, plan.language_use(use))
    elif plan.supports_news_identity:
        if not isinstance(result, NewsIgdbProfile):
            raise ResearchCostUnavailable()
        return RetainedNewsIdentity.retain(result, use)
    if not isinstance(result, CompetitiveIgdbProfile):
        raise ResearchCostUnavailable()
    return RetainedCompetitiveProfile.retain(result, use)
