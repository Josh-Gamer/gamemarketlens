"""A long-lived collection grant still uses the shared provider's short turn."""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.market_refresh import PriceRefreshRecord
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.services.owned_price_refresh import OwnedPriceRefresh
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.source_scheduling import (
    SourceTurnResult,
    SourceWaitRejected,
    SourceWork,
    TurnAction,
)
from game_market_intel.sources.itad_history_contract import HISTORY_SECONDS


@pytest.mark.parametrize("remaining", [1800, 40, 7])
def test_price_claim_and_supplier_wait_have_independent_deadlines(
    remaining: int,
) -> None:
    async def run() -> None:
        now = datetime.now(UTC)
        loop = asyncio.get_running_loop()
        owner, operation = uuid4(), uuid4()
        entered: list[SourceWork] = []

        def command(work: SourceWork, action: TurnAction) -> SourceTurnResult:
            assert action == "enter"
            entered.append(work)
            raise SourceWaitRejected("source_queue_full")

        executor = InlineResearchReportExecutor()
        gate = SourceAcquisitionGate(
            scheduler=DurableSourceScheduler(command, executor)
        )
        source = Mock(side_effect=AssertionError("Unadmitted ITAD request"))
        worker = OwnedPriceRefresh(
            Mock(),
            Mock(),
            gate,
            executor,
            source,
            loop=loop,
            clock=lambda: now,
            expiry_changed=Mock(),
        )
        record = Mock(spec=PriceRefreshRecord)
        record.valid_until = now + timedelta(seconds=remaining)
        start = loop.time()
        with pytest.raises(SourceWaitRejected) as failure:
            await worker._collect(owner, operation, record)
        if remaining <= HISTORY_SECONDS:
            assert failure.value.reason == "source_budget_insufficient" and not entered
        else:
            (work,) = entered
            budget = min(remaining, SOURCE_WAIT_SECONDS + HISTORY_SECONDS)
            assert start + budget <= work.deadline <= loop.time() + budget
            assert work.operation == operation and work.owner == owner
            assert work.service_seconds == HISTORY_SECONDS and work.provider == "itad"
        source.assert_not_called()
        await worker.aclose()

    asyncio.run(run())
