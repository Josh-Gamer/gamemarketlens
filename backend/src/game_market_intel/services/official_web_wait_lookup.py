"""One committed delayed-log lookup through the shared Tavily lane.

No claim polling, paid collection, product worker or model permit is created here.
A valid receipt survives source cleanup failure; finite completion drains caller
cancellation before returning it. Production composition remains separately gated.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

import httpx
from pydantic import SecretStr

from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebCreditVerification,
)
from game_market_intel.research_reports.official_web_wait_claim import (
    WebAccountingClaim,
)
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.services.official_web_budget_completion import (
    WebBudgetPostingPending,
)
from game_market_intel.services.official_web_log_read import (
    WEB_LOG_SECONDS,
    OfficialWebLogRead,
)
from game_market_intel.services.official_web_wait_completion import (
    WebWaitFeeStore,
    complete_wait_web_receipt,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.source_scheduling import SourceTurnResult, SourceWork


class WebWaitLookupStore(Protocol):
    def check(self, claim: WebAccountingClaim) -> None: ...
    def source_command(
        self,
        claim: WebAccountingClaim,
        work: SourceWork,
        action: Literal["enter", "claim", "dispatch", "finish", "cancel"],
    ) -> SourceTurnResult: ...
    def finish(
        self,
        claim: WebAccountingClaim,
        outcome: Literal["missing", "matched", "unavailable"],
        *,
        response_sha256: str | None = None,
        matched: tuple[UUID, ...] = (),
    ) -> OfficialWebAccountingWait: ...


async def run_official_web_wait_lookup(
    store: WebWaitLookupStore,
    fees: WebWaitFeeStore,
    executor: ResearchReportSyncExecutor,
    claim: WebAccountingClaim,
    *,
    authenticated_account_sha256: str,
    api_key: Callable[[], SecretStr],
    clock: Callable[[], datetime],
    transport: httpx.AsyncBaseTransport | None = None,
) -> OfficialWebAccountingWait:
    checked = WebAccountingClaim.model_validate_json(claim.model_dump_json())
    checked.require_live(checked.lookup.worker_id, now=clock())
    loop = asyncio.get_running_loop()
    remaining = (checked.lookup.lease_expires_at - clock()).total_seconds()
    work = SourceWork(
        owner=checked.wait.owner_user_id,
        request=checked.lookup.lookup_id,
        operation=checked.lookup.lookup_id,
        provider="tavily",
        purpose="report",
        step="official-web-logs",
        service_seconds=WEB_LOG_SECONDS,
        deadline=loop.time() + min(remaining, SOURCE_WAIT_SECONDS + WEB_LOG_SECONDS),
    )
    scheduler = DurableSourceScheduler(
        lambda item, action: store.source_command(checked, item, action), executor
    )

    def current() -> None:
        checked.require_live(checked.lookup.worker_id, now=clock())
        scheduler.require_dispatch(work.owner, "tavily", requests=(work.request,))

    acknowledged = {
        operation
        for prior in checked.wait.lookups[:-1]
        for operation in prior.matched_operations
    }
    journals = tuple(
        row for row in checked.journals if row.binding.operation_id not in acknowledged
    )
    if not journals:
        # This claim adds no evidence. SQL checks the prior receipts and balances.
        await executor.run(lambda: store.check(checked))
        return await executor.run(lambda: store.finish(checked, "unavailable"))

    receipts: tuple[WebCreditVerification | None, ...] | None = None
    source_error: BaseException | None = None
    try:
        await executor.run(lambda: store.check(checked))
        async with scheduler.turn(work):
            await executor.run(lambda: store.source_command(checked, work, "dispatch"))
            current()
            reader = OfficialWebLogRead(
                journals,
                authenticated_account_sha256=authenticated_account_sha256,
                api_key=api_key,
                check=current,
                deadline=work.deadline,
                transport=transport,
                clock=loop.time,
                utc_clock=clock,
            )
            # Assign before context exit: queue cleanup cannot erase this result.
            receipts = await reader.read_many()
    except BaseException as error:
        source_error = error

    async def complete() -> OfficialWebAccountingWait:
        matched: list[UUID] = []
        errors: list[Exception] = []
        response: str | None = None
        if receipts is not None:
            for original, verification in zip(journals, receipts, strict=True):
                if verification is None:
                    continue
                operation = original.binding.operation_id
                try:
                    await complete_wait_web_receipt(
                        fees, executor, checked, operation, verification, clock=clock
                    )
                except WebBudgetPostingPending as pending:
                    # Credits may be durable while a money receipt still awaits
                    # posting. Keep both facts; SQL alone decides readiness.
                    if pending.snapshot.journal.credits == verification.evidence:
                        matched.append(operation)
                    errors.append(pending)
                except Exception as error:
                    errors.append(error)
                else:
                    matched.append(operation)
                if operation in matched:
                    if response not in (None, verification.log_response_sha256):
                        raise ValueError("Lookup response identity differs.")
                    response = verification.log_response_sha256
        outcome: Literal["missing", "matched", "unavailable"] = "unavailable"
        if matched:
            outcome = "matched"
        elif receipts is not None and not any(receipts):
            outcome = "missing"
        try:
            result = await executor.run(
                lambda: store.finish(
                    checked, outcome, response_sha256=response, matched=tuple(matched)
                )
            )
        except Exception as error:
            errors.append(error)
        if errors:
            raise ExceptionGroup(
                "Web accounting completion remains unconfirmed.", errors
            )
        return result

    completion = asyncio.create_task(complete())
    cancelled = False
    while True:
        try:
            result = await asyncio.shield(completion)
            break
        except asyncio.CancelledError:
            if completion.cancelled():
                raise
            cancelled = True
        except Exception as error:
            if source_error is not None:
                raise error from source_error
            raise
    if source_error is not None:
        raise source_error
    if cancelled:
        raise asyncio.CancelledError()
    return result
