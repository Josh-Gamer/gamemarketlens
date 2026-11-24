"""Attach one request-scoped site verification to the worker's research handoff."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime
from uuid import UUID, uuid5

from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.research_reports.official_site_observation import (
    CheckedPage,
    SavedCheckContext,
    SiteObservationUnavailable,
    prepare_saved_observation,
)
from game_market_intel.research_reports.official_site_verification import (
    RequestSiteCheck,
    RequestSiteReceipt,
    ReviewedGamePage,
)
from game_market_intel.services.owned_product_phase import ProductPhaseProgress
from game_market_intel.services.owned_site_refresh import (
    OriginAction,
    OriginState,
    refresh_saved_site,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.source_scheduling import (
    SourceTurnExpired,
    SourceWaitRejected,
    SourceWork,
)
from game_market_intel.sources.official_site_transport import (
    OriginLeg,
    OriginUnavailable,
    read_claimed_leg,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

type SiteObserver = Callable[
    [
        RequestSiteCheck,
        ReviewedGamePage,
        OriginLeg,
        Callable[[], None],
        Callable[[], datetime],
    ],
    Awaitable[CheckedPage | None],
]


async def observe(
    binding: RequestSiteCheck,
    subject: ReviewedGamePage,
    leg: OriginLeg,
    active: Callable[[], None],
    clock: Callable[[], datetime],
) -> CheckedPage | None:
    return await read_claimed_leg(
        binding, subject, leg, require_dispatch=active, clock=clock
    )


class _Journal:
    def __init__(
        self,
        command: Callable[
            [str, bytes | None, str | None, bytes | None], Awaitable[dict[str, object]]
        ],
    ) -> None:
        self.command = command

    async def state(self, binding: RequestSiteCheck) -> OriginState | None:
        result = await self.command("state", canonical(binding), None, None)
        value = result.get("state")
        if set(result) != {"state"} or value not in (
            None,
            "robots_claimed",
            "robots_allowed",
            "page_claimed",
            "omitted",
            "verified",
        ):
            raise PersistenceConflictError()
        return value

    async def change(
        self,
        binding: RequestSiteCheck,
        action: OriginAction,
        *,
        receipt: RequestSiteReceipt | None = None,
        reason: str | None = None,
    ) -> bool:
        reply = await self.command(
            action, canonical(binding), reason, canonical(receipt) if receipt else None
        )
        if set(reply) != {"changed"} or type(reply["changed"]) is not bool:
            raise PersistenceConflictError()
        return reply["changed"]


class OwnedOfficialSite:
    def __init__(
        self,
        factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
        executor: ResearchReportSyncExecutor,
        gate: SourceAcquisitionGate,
        clock: Callable[[], datetime],
        observer: SiteObserver,
    ) -> None:
        if not gate.scheduled:
            raise ValueError("Official site observations require scheduled sources.")
        self.factory, self.executor, self.gate, self.clock, self.observer = (
            factory,
            executor,
            gate,
            clock,
            observer,
        )

    async def run(
        self,
        claim: ProductJobClaim,
        progress: ProductPhaseProgress,
        check: Callable[[], None],
    ) -> None:
        plan = progress.execution
        web = plan.policy.official_web
        if web is None or not web.origin_refresh:
            return

        async def command(
            name: str, binding: bytes | None, reason: str | None, receipt: bytes | None
        ) -> dict[str, object]:
            check()

            def execute() -> dict[str, object]:
                with self.factory(claim.context.owner_user_id) as uow:
                    result = uow.strategy.site_check_command(
                        claim.context.attempt_id, name, binding, reason, receipt
                    )
                    if name in {"state", "capture"}:
                        uow.rollback()
                    else:
                        uow.commit()
                    return result

            result = await self.executor.run(execute)
            check()
            return result

        data = await command("capture", None, None, None)
        raw = data.get("original")
        if (
            data.get("plan_sha256") != plan.sha256
            or not isinstance(raw, str)
            or not 0 < len(raw) <= 2_097_152
        ):
            raise PersistenceConflictError()
        original = bytes.fromhex(raw)
        saved = SavedCheckContext(
            owner_user_id=claim.context.owner_user_id,
            attempt_id=claim.context.attempt_id,
            request_sha256=claim.context.request_sha256,
            plan=plan,
            current_policy=plan.policy,
            quote=claim.quote,
            checkpoint=progress.checkpoint,
            attempt=progress.attempt,
        )
        for target in web.origin_refresh:
            try:
                binding = prepare_saved_observation(
                    saved,
                    original,
                    target.subject,
                    target.site_grant,
                    now=self.clock(),
                    valid_until=plan.deadline_at,
                )
            except SiteObservationUnavailable:
                continue
            if binding is None:
                continue
            journal = _Journal(command)

            async def fetch(
                bound: RequestSiteCheck, leg: OriginLeg
            ) -> CheckedPage | None:
                phase = progress.checkpoint.current
                if phase is None or phase.phase != "research":
                    raise PersistenceConflictError()
                left = (
                    min(phase.deadline_at, plan.deadline_at) - self.clock()
                ).total_seconds()
                if left <= 8:
                    raise OriginUnavailable("source_busy")
                work = SourceWork(
                    owner=bound.owner_user_id,
                    request=uuid5(bound.operation_id, leg),
                    provider="official_site",
                    purpose="report",
                    deadline=asyncio.get_running_loop().time() + min(16, left),
                    service_seconds=8,
                    operation=bound.operation_id,
                    step="official-origin-" + leg,
                )

                def active() -> None:
                    check()
                    self.gate.require_dispatch(
                        bound.owner_user_id, "official_site", requests=(work.request,)
                    )

                try:
                    async with self.gate.provider(work):
                        active()
                        return await self.observer(
                            bound, target.subject, leg, active, self.clock
                        )
                except SourceWaitRejected as exc:
                    if exc.outcome_reason is None:
                        raise
                    raise OriginUnavailable("source_busy") from None
                except SourceTurnExpired:
                    raise OriginUnavailable("timeout") from None

            await refresh_saved_site(
                saved, original, target, journal, fetch, clock=self.clock, check=check
            )
            return
