"""Execute the two independently claimed reads while the original is still owned."""

from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Literal, Protocol

from game_market_intel.research_reports.official_site_observation import (
    CheckedPage,
    SavedCheckContext,
    SiteObservationUnavailable,
    issue_saved,
    prepare_saved_observation,
)
from game_market_intel.research_reports.official_site_verification import (
    RequestSiteCheck,
    RequestSiteReceipt,
)
from game_market_intel.research_reports.uniform_research_policy import (
    OfficialSiteRefresh,
)
from game_market_intel.sources.official_site_transport import (
    OriginLeg,
    OriginUnavailable,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError

type OriginAction = Literal[
    "claim_robots", "allow_robots", "claim_page", "omit", "verify"
]
type OriginState = Literal[
    "robots_claimed", "robots_allowed", "page_claimed", "omitted", "verified"
]


class OriginJournal(Protocol):
    async def state(self, binding: RequestSiteCheck) -> OriginState | None: ...

    async def change(
        self,
        binding: RequestSiteCheck,
        action: OriginAction,
        *,
        receipt: RequestSiteReceipt | None = None,
        reason: str | None = None,
    ) -> bool:
        """Acknowledge a committed, owner/fence-checked transition."""
        ...


async def refresh_saved_site(
    saved: SavedCheckContext,
    original: bytes,
    target: OfficialSiteRefresh,
    journal: OriginJournal,
    fetch: Callable[[RequestSiteCheck, OriginLeg], Awaitable[CheckedPage | None]],
    *,
    clock: Callable[[], datetime],
    check: Callable[[], None],
) -> None:
    """Leave a consumed claim unresolved after cancellation or unknown commit.

    A confirmed robots allowance may continue to the page on takeover. A claimed
    HTTP operation is never reissued. The caller advances the research phase once
    this optional source finishes or its outstanding claim is accounted for.
    """
    web = saved.current_policy.official_web
    if web is None or target not in web.origin_refresh:
        raise ValueError("Site refresh is outside the frozen policy.")
    deadline = saved.plan.deadline_at

    def eligible() -> RequestSiteCheck | None:
        check()
        return prepare_saved_observation(
            saved,
            original,
            target.subject,
            target.site_grant,
            now=clock(),
            valid_until=deadline,
        )

    try:
        binding = eligible()
    except SiteObservationUnavailable:
        return
    if binding is None:
        return

    async def transition(
        action: OriginAction,
        *,
        receipt: RequestSiteReceipt | None = None,
        reason: str | None = None,
    ) -> None:
        if not await journal.change(binding, action, receipt=receipt, reason=reason):
            raise PersistenceConflictError()

    status = await journal.state(binding)
    if status in ("verified", "omitted"):
        return
    if status in ("robots_claimed", "page_claimed"):
        # The prior HTTP outcome is unknown. Only the journal can fence the
        # old worker and mark the source unavailable without resending.
        await transition("omit", reason="prior_dispatch_unconfirmed")
        return
    if status is None:
        await transition("claim_robots")
        try:
            await fetch(binding, "robots")
        except OriginUnavailable as failure:
            await transition("omit", reason=str(failure))
            return
        check()
        await transition("allow_robots")
    try:
        if eligible() != binding:
            raise PersistenceConflictError()
    except SiteObservationUnavailable:
        await transition("omit", reason="permission")
        return
    await transition("claim_page")
    try:
        page = await fetch(binding, "page")
    except OriginUnavailable as failure:
        await transition("omit", reason=str(failure))
        return
    check()
    if page is None:
        raise ValueError("The page claim returned no TLS observation.")
    try:
        receipt = issue_saved(
            saved,
            original,
            target.subject,
            page,
            target.site_grant,
            now=clock(),
            valid_until=deadline,
        )
    except SiteObservationUnavailable:
        await transition("omit", reason="observation_expired")
        return
    await transition("verify", receipt=receipt)
