"""Delayed lookup lifecycle uses committed claims and preserves shutdown draining."""

from __future__ import annotations

import asyncio
from contextvars import ContextVar
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.official_web_wait_claim import (
    WebAccountingClaim,
)
from game_market_intel.services.official_web_wait_background import (
    OfficialWebWaitBackground,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)

if TYPE_CHECKING:
    from test_official_web_wait_completion import Store
else:
    from tests.unit.test_official_web_wait_completion import Store


class Schedule:
    def __init__(self) -> None:
        self.fees = Store()
        self.calls: list[str] = []
        self.claims: list[WebAccountingClaim] = []
        self.fail_claim = False
        self.due = self.fees.now + timedelta(seconds=300)

    def reconcile(self) -> int:
        self.calls.append("reconcile")
        return 0

    def claim(self, worker: UUID) -> WebAccountingClaim | None:
        self.calls.append("claim")
        if self.fail_claim:
            raise RuntimeError("synthetic unconfirmed commit, PRIVATE marker")
        if self.claims:
            return None
        data = self.fees.claim.model_dump()
        data["wait"]["lookups"][-1]["worker_id"] = worker
        claim = WebAccountingClaim.model_validate(data)
        self.claims.append(claim)
        return claim

    def next_lookup_at(self) -> datetime | None:
        self.calls.append("next")
        return self.due


async def run_step(schedule: Schedule) -> tuple[float, list[WebAccountingClaim]]:
    seen: list[WebAccountingClaim] = []

    async def lookup(claim: WebAccountingClaim) -> OfficialWebAccountingWait:
        seen.append(claim)
        schedule.calls.append("lookup")
        return claim.wait

    worker = OfficialWebWaitBackground(
        schedule,
        InlineResearchReportExecutor(),
        lookup,
        clock=lambda: schedule.fees.now,
    )
    delay = await worker.step()
    await worker.aclose()
    return delay, seen


def test_committed_claim_precedes_lookup_and_reconcile_without_product_slot() -> None:
    schedule = Schedule()
    before = schedule.fees.attempt
    delay, seen = asyncio.run(run_step(schedule))
    assert delay == 30.0
    assert seen == schedule.claims
    assert schedule.calls == ["reconcile", "claim", "lookup", "reconcile", "next"]
    assert schedule.fees.attempt == before
    assert schedule.fees.actions == []


@pytest.mark.parametrize(
    "seconds,expected", [(-1, 1.0), (0, 1.0), (7, 7.0), (900, 30.0)]
)
def test_due_time_bounds_do_not_locally_dispatch_early(
    seconds: int, expected: float
) -> None:
    schedule = Schedule()
    schedule.claims.append(schedule.fees.claim)
    schedule.due = schedule.fees.now + timedelta(seconds=seconds)
    delay, seen = asyncio.run(run_step(schedule))
    assert delay == expected and seen == []
    assert schedule.calls == ["reconcile", "claim", "next"]


def test_unconfirmed_claim_never_dispatches_or_retries() -> None:
    schedule = Schedule()
    schedule.fail_claim = True
    with pytest.raises(RuntimeError, match="unconfirmed"):
        asyncio.run(run_step(schedule))
    assert schedule.calls == ["reconcile", "claim"]
    assert schedule.claims == []


def test_lookup_error_requires_new_committed_claim_and_is_not_retried() -> None:
    schedule = Schedule()

    async def scenario() -> None:
        seen: list[WebAccountingClaim] = []

        async def lookup(claim: WebAccountingClaim) -> OfficialWebAccountingWait:
            seen.append(claim)
            raise RuntimeError("synthetic response acknowledgement lost")

        worker = OfficialWebWaitBackground(
            schedule,
            InlineResearchReportExecutor(),
            lookup,
            clock=lambda: schedule.fees.now,
        )
        with pytest.raises(RuntimeError, match="acknowledgement"):
            await worker.step()
        assert await worker.step() == 30.0
        assert len(seen) == len(schedule.claims) == 1
        assert schedule.calls == ["reconcile", "claim", "reconcile", "claim", "next"]
        await worker.aclose()

    asyncio.run(scenario())


def test_start_drops_private_context_and_close_drains_once() -> None:
    schedule = Schedule()
    marker: ContextVar[str] = ContextVar("private-wait-test", default="absent")

    async def scenario() -> None:
        entered, draining, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        cancellations: list[str] = []

        async def lookup(claim: WebAccountingClaim) -> OfficialWebAccountingWait:
            assert marker.get() == "absent"
            entered.set()
            try:
                await asyncio.Future[None]()
            except asyncio.CancelledError:
                cancellations.append("cancelled")
                draining.set()
                await release.wait()
                raise
            raise AssertionError("unreachable")

        worker = OfficialWebWaitBackground(
            schedule,
            InlineResearchReportExecutor(),
            lookup,
            clock=lambda: schedule.fees.now,
        )
        token = marker.set("private account context")
        worker.start()
        marker.reset(token)
        await asyncio.wait_for(entered.wait(), 1)
        first = asyncio.create_task(worker.aclose())
        await asyncio.wait_for(draining.wait(), 1)
        second = asyncio.create_task(worker.aclose())
        await asyncio.sleep(0)
        assert not first.done() and not second.done()
        release.set()
        await asyncio.wait_for(asyncio.gather(first, second), 1)
        assert cancellations == ["cancelled"]
        assert schedule.calls == ["reconcile", "claim"]
        assert await worker.step() == 30.0
        with pytest.raises(RuntimeError, match="already"):
            worker.start()

    asyncio.run(scenario())


def test_background_failure_logs_no_private_error_and_closes(
    caplog: pytest.LogCaptureFixture,
) -> None:
    schedule = Schedule()
    schedule.fail_claim = True

    async def scenario() -> None:
        async def lookup(claim: WebAccountingClaim) -> OfficialWebAccountingWait:
            raise AssertionError("No uncommitted lookup")

        worker = OfficialWebWaitBackground(
            schedule,
            InlineResearchReportExecutor(),
            lookup,
            clock=lambda: schedule.fees.now,
        )
        worker.start()
        await asyncio.sleep(0.01)
        await worker.aclose()
        assert schedule.calls == ["reconcile", "claim"]

    asyncio.run(scenario())
    assert "stored recovery" in caplog.text
    assert "PRIVATE" not in caplog.text
