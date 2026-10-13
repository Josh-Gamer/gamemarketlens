"""Real async source adapters plus worker transactions, with only fake HTTP/SQL."""

from __future__ import annotations

import asyncio
import threading
from typing import TYPE_CHECKING

import httpx
import pytest

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.services.competition_source_turns import CompetitionSourceTurns
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler

if TYPE_CHECKING:
    from test_competition_accounting import Transactions
    from test_competition_transport import Ledger, Upstream, source
else:
    from tests.unit.test_competition_accounting import Transactions
    from tests.unit.test_competition_transport import Ledger, Upstream, source


@pytest.mark.parametrize("fault", [None, "returned_commit", "stopped", "cancelled"])
def test_source_pipeline_does_not_overlap_sql_or_replay_unknown_collection(
    fault: str | None,
) -> None:
    async def run() -> None:
        db = Transactions()
        current = db.current.plan
        accounting = db.adapter()
        loop_thread = threading.get_ident()
        loop = asyncio.get_running_loop()
        entered = asyncio.Event()
        release = threading.Event()
        target_task = asyncio.current_task()
        assert target_task is not None

        class CheckedUpstream(Upstream):
            def handle(self, request: httpx.Request) -> httpx.Response:
                stage = request.url.path.rsplit("/", 1)[-1]
                row = next(
                    row
                    for row in db.current.collection_receipts
                    if row.call.stage == stage
                )
                assert row.state == "dispatched" and not db.open
                assert threading.get_ident() == loop_thread
                self.ledger.events.append((stage, "dispatched"))
                return super().handle(request)

        upstream = CheckedUpstream(Ledger(current))
        scheduler = SourceScheduler()
        turns = CompetitionSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler),
            current,
            db.current.run_id,
            loop.time() + 60,
            accounting,
            db.check,
        )

        def commit_hook() -> None:
            db.fail_commit = False
            action = db.actions[-1][0]
            if action == "source_return" and upstream.stages == ["token"]:
                if fault == "returned_commit":
                    db.fail_commit = True
                elif fault == "stopped":
                    db.allowed = False
                elif fault == "cancelled":
                    loop.call_soon_threadsafe(entered.set)
                    assert release.wait(5)

        db.before_commit = commit_hook

        async def cancel_after_response() -> None:
            await asyncio.wait_for(entered.wait(), 5)
            target_task.cancel()
            await asyncio.sleep(0)
            assert db.open
            release.set()

        canceller = (
            asyncio.create_task(cancel_after_response())
            if fault == "cancelled"
            else None
        )
        try:
            if fault is None:
                result = await turns.profile(source(upstream), current.profiles[0])
                assert (
                    result.content.profile.source_game_id == current.profiles[0].igdb_id
                )
            else:
                expected = (
                    asyncio.CancelledError
                    if fault == "cancelled"
                    else ResearchCostUnavailable
                    if fault == "stopped"
                    else ResearchCostUncertain
                )
                with pytest.raises(expected):
                    await turns.profile(source(upstream), current.profiles[0])
        finally:
            release.set()
            if canceller is not None:
                await canceller
        assert not db.open
        assert all(thread != loop_thread for _, _, thread in db.actions)
        assert upstream.stages == (
            ["token", "validate", "games", "revoke"]
            if fault is None
            else ["token", "revoke"]
        )
        assert len(upstream.stages) == len(set(upstream.stages))
        assert db.current.collection_receipts[3].state == "settled"
        assert scheduler.state.active == scheduler.state.waiting == 0
        await accounting.release_reserved()
        if fault in {"returned_commit", "cancelled"}:
            assert db.current.collection_receipts[0].state == "returned"
            assert db.current.collection_receipts[0].spent_usd_nano is None
            with pytest.raises(ResearchCostUncertain):
                await accounting.require_known()
        else:
            await accounting.require_known()
        db.strategy.command.assert_not_called()
        assert db.current.state == "collecting"
        assert db.current.closed_at is None
        assert db.current.bundle_sha256 is None

    asyncio.run(run())


def test_failed_accounting_confirmation_rolls_back_without_new_dispatch() -> None:
    async def run() -> None:
        db = Transactions()
        db.strategy.collection_command.side_effect = None
        db.strategy.collection_command.return_value = db.current
        with pytest.raises(ResearchCostUncertain):
            await db.adapter().transition(db.current.plan.calls[-1], "dispatched")
        assert db.commits == 0 and not db.open
        assert db.current.collection_receipts[-1].state == "reserved"

    asyncio.run(run())
