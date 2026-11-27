"""Look up unsettled Tavily charges on terminal reports using the shared source lane."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime
from functools import partial

import httpx
from pydantic import SecretStr

from game_market_intel.research_reports.official_web_reconciliation import (
    WebCreditVerification,
    WebLogMissing,
    WebLogPageIncomplete,
    WebLogUnavailable,
)
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.services.official_web_log_read import (
    WEB_LOG_SECONDS,
    OfficialWebLogRead,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.source_scheduling import SourceWaitRejected, SourceWork
from game_market_intel.storage.postgresql.closed_web_fee_store import (
    ClosedFeeClaim,
    ClosedWebFeeStore,
    FeeLookupOutcome,
)

_LOG = logging.getLogger(__name__)


class ClosedWebFeeBackground:
    def __init__(
        self,
        store: ClosedWebFeeStore,
        executor: ResearchReportSyncExecutor,
        account: str,
        api_key: Callable[[], SecretStr],
        clock: Callable[[], datetime],
        transport: Callable[[], httpx.AsyncBaseTransport] | None,
    ) -> None:
        self._store, self._executor = store, executor
        self._account, self._api_key = account, api_key
        self._clock, self._transport = clock, transport
        self._scheduler = DurableSourceScheduler(store.turn, executor)

    async def _lookup(self, claim: ClosedFeeClaim) -> None:
        if claim.identity is None:
            raise ValueError("Closed source fee claim has no lookup identity.")
        loop = asyncio.get_running_loop()
        remaining = (claim.expires_at - self._clock()).total_seconds()
        work = SourceWork(
            owner=claim.owner_id,
            request=claim.read_id,
            operation=claim.read_id,
            provider="tavily",
            purpose="fee_read",
            step="official-web-logs",
            service_seconds=WEB_LOG_SECONDS,
            deadline=loop.time()
            + min(remaining, SOURCE_WAIT_SECONDS + WEB_LOG_SECONDS),
        )

        def current() -> None:
            if self._clock() >= claim.expires_at:
                raise WebLogUnavailable()
            self._scheduler.require_dispatch(
                work.owner, work.provider, requests=(claim.read_id,)
            )

        proof: WebCreditVerification | None = None
        verified_at: datetime | None = None
        outcome: FeeLookupOutcome = "unavailable"
        try:
            async with self._scheduler.turn(work):
                reader = OfficialWebLogRead(
                    claim.identity,
                    authenticated_account_sha256=self._account,
                    api_key=self._api_key,
                    check=current,
                    deadline=work.deadline,
                    transport=self._transport() if self._transport else None,
                    clock=loop.time,
                    utc_clock=self._clock,
                )
                permission = await self._executor.run(
                    partial(self._store.turn, work, "dispatch")
                )
                if permission.outcome != "authorized":
                    raise ValueError("Closed source lookup was not authorized.")
                proof = await reader.read()
                verified_at = self._clock()
                outcome = "matched"
        except WebLogMissing:
            outcome = "missing"
        except WebLogPageIncomplete:
            outcome = "page_incomplete"
        except WebLogUnavailable:
            outcome = "unavailable"
        except SourceWaitRejected as error:
            if error.outcome_reason is None:
                raise
            outcome = "source_busy"
        finally:
            # Even if source-lane cleanup raised, deposit a received receipt.
            # Process death leaves the original hold and an expiring lookup lease.
            await self._executor.run(
                partial(self._store.record, claim, outcome, proof, verified_at)
            )

    async def step(self) -> bool:
        await self._executor.run(self._store.discover)
        claim = await self._executor.run(partial(self._store.claim, self._account))
        if claim is None:
            return False
        if claim.action == "post":
            await self._executor.run(partial(self._store.assess, claim))
        else:
            await self._lookup(claim)
        return True

    async def run(self) -> None:
        while True:
            try:
                worked = await self.step()
            except Exception:
                # Database leases and the individual case own retries after failure.
                _LOG.warning("Closed source fee follow-up requires stored recovery.")
                worked = False
            await asyncio.sleep(1 if worked else 30)
