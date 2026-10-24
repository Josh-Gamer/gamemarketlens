"""Collector failure closure with real worker ownership and synthetic SQL/HTTP."""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import Callable
from typing import TYPE_CHECKING

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.services.competition_collection import collect_competition
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competition_transport import CollectionAccounting
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileUse,
    RetainedCompetitiveProfile,
)
from game_market_intel.sources.itad_prices import ItadSourceError

if TYPE_CHECKING:
    from test_competition_accounting import OBSERVATION, Transactions
    from test_competition_collection import ProfileFixture, setup
    from test_competition_source_turns import search_work
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_accounting import OBSERVATION, Transactions
    from tests.unit.test_competition_collection import ProfileFixture, setup
    from tests.unit.test_competition_source_turns import search_work
    from tests.unit.test_strategy_core import NOW


def database() -> Transactions:
    db = Transactions()
    _, _, current = setup(maximum=0)
    plan = current.model_dump(mode="json")
    plan.update(
        version="strategic-competition-plan-v2",
        deadline_seconds=CompetitionBudget(
            len(current.profiles), len(current.histories)
        ).strategy_seconds,
    )
    current = CompetitionPlan.model_validate_json(json.dumps(plan))
    payload = db.current.model_dump(mode="json")
    payload.update(
        plan=current.model_dump(mode="json"),
        collection_receipts=[
            CollectionReceipt(call=call).model_dump(mode="json")
            for call in current.calls
        ],
    )
    db.current = CompetitionCollectionRun.model_validate_json(json.dumps(payload))
    db.pending = db.current
    assert db.current.plan.model_plan.cost == db.operation.policy
    return db


async def collect(
    db: Transactions,
    scheduler: SourceScheduler,
    *,
    status: int = 200,
    profiles: ProfileFixture | None = None,
    missing_subject: bool = False,
) -> CompetitionBundle:
    base, request, _ = setup(maximum=0)
    current = db.current.plan

    def handle(request: httpx.Request) -> httpx.Response:
        assert not db.open
        if status == 0:
            raise httpx.ReadTimeout("Synthetic unknown history response.")
        return httpx.Response(status, json=[])

    history = CompetitiveHistorySource(
        SecretStr("synthetic-history-key"),
        transport=httpx.MockTransport(handle),
        utc_clock=lambda: NOW,
    )
    return await collect_competition(
        request,
        base,
        current,
        db.adapter(),
        profiles=profiles or ProfileFixture(),
        history=history,
        history_subjects=(
            {}
            if missing_subject
            else {current.histories[0].request.sha256: "subject-0"}
        ),
        source_gate=SourceAcquisitionGate(scheduler=scheduler),
        operation=db.current.run_id,
        source_deadline=asyncio.get_running_loop().time() + 600,
        clock=lambda: NOW,
        check=db.check,
    )


def assert_closed_once(db: Transactions, scheduler: SourceScheduler) -> None:
    assert [action[0] for action in db.actions].count("fail") == 1
    assert db.current.closed_at is not None
    assert db.current.bundle_sha256 is None
    assert not db.open
    assert scheduler.state.active == scheduler.state.waiting == 0
    assert all(row.state != "reserved" for row in db.current.collection_receipts)
    db.strategy.command.assert_not_called()


def test_success_is_not_failed_or_published_by_collection() -> None:
    async def run() -> None:
        db, scheduler = database(), SourceScheduler()
        result = await collect(db, scheduler)
        assert len(result.histories) == 1
        assert db.current.state == "collecting" and db.current.closed_at is None
        assert db.current.bundle_sha256 is None
        assert "fail" not in [action[0] for action in db.actions]
        assert scheduler.state.active == scheduler.state.waiting == 0
        db.strategy.command.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("status", [401, 403])
def test_provider_permission_failure_closes_once(status: int) -> None:
    async def run() -> None:
        db, scheduler = database(), SourceScheduler()
        with pytest.raises(ItadSourceError):
            await collect(db, scheduler, status=status)
        assert_closed_once(db, scheduler)
        assert db.current.state == "failed"
        history = db.current.collection_receipts[-1]
        assert history.state == "settled"
        assert history.spent_usd_nano == 0

    asyncio.run(run())


@pytest.mark.parametrize("receipt_lost", [False, True])
def test_included_history_timeout_requires_confirmed_accounting(
    receipt_lost: bool,
) -> None:
    async def run() -> None:
        db, scheduler = database(), SourceScheduler()

        def lose_timeout_receipt() -> None:
            if receipt_lost and db.actions[-1][0] == "source_timeout":
                raise RuntimeError("Synthetic timeout receipt commit failure.")

        db.before_commit = lose_timeout_receipt
        if receipt_lost:
            with pytest.raises(ResearchCostUncertain):
                await collect(db, scheduler, status=0)
            assert_closed_once(db, scheduler)
            assert db.current.state == "uncertain"
        else:
            result = await collect(db, scheduler, status=0)
            assert result.evidence and result.histories == ()
            assert db.current.state == "collecting"
            assert db.current.closed_at is None
            assert "fail" not in [action[0] for action in db.actions]
        history = db.current.collection_receipts[-1]
        assert history.state == ("dispatched" if receipt_lost else "transport_timeout")
        assert history.spent_usd_nano == (None if receipt_lost else 0)
        assert history.observation is None
        assert [action[0] for action in db.actions].count("source_timeout") == 1
        assert scheduler.state.active == scheduler.state.waiting == 0
        assert not db.open
        db.strategy.command.assert_not_called()

    asyncio.run(run())


def test_pre_dispatch_stop_releases_only_reserved_rows() -> None:
    async def run() -> None:
        db, scheduler = database(), SourceScheduler()
        db.allowed = False
        with pytest.raises(ResearchCostUnavailable):
            await collect(db, scheduler)
        assert_closed_once(db, scheduler)
        assert db.current.state == "failed"
        assert all(row.state == "released" for row in db.current.collection_receipts)
        assert all(row.spent_usd_nano is None for row in db.current.collection_receipts)

    asyncio.run(run())


def test_invalid_collected_binding_cannot_escape_as_a_bundle() -> None:
    async def run() -> None:
        db, scheduler = database(), SourceScheduler()
        with pytest.raises(KeyError):
            await collect(db, scheduler, missing_subject=True)
        assert_closed_once(db, scheduler)
        assert db.current.state == "failed"

    asyncio.run(run())


@pytest.mark.parametrize("commit_loss", [False, True])
def test_repeated_cancellation_owns_close_until_its_worker_finishes(
    commit_loss: bool,
) -> None:
    async def run() -> None:
        db, scheduler = database(), SourceScheduler()
        db.allowed = False
        entered, release = asyncio.Event(), threading.Event()
        loop = asyncio.get_running_loop()

        def hold() -> None:
            assert db.actions[-1][0] == "fail"
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(5)
            db.fail_commit = commit_loss

        db.before_commit = hold
        task = asyncio.create_task(collect(db, scheduler))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            for _ in range(2):
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done() and db.open
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError) as raised:
            await task
        assert_closed_once(db, scheduler)
        assert db.commits == 1
        if commit_loss:
            assert isinstance(raised.value.__cause__, ResearchCostUncertain)

    asyncio.run(run())


def test_close_acknowledgement_loss_is_not_silenced_or_retried() -> None:
    async def run() -> None:
        db, scheduler = database(), SourceScheduler()
        db.allowed = False
        db.fail_commit = True
        with pytest.raises(ResearchCostUncertain) as raised:
            await collect(db, scheduler)
        assert isinstance(raised.value.__cause__, ResearchCostUncertain)
        assert_closed_once(db, scheduler)
        assert db.commits == 1

    asyncio.run(run())


def test_rejected_close_keeps_original_state_and_requires_recovery() -> None:
    async def run() -> None:
        db, scheduler = database(), SourceScheduler()
        original = db.current
        db.allowed = False
        db.strategy.collection_command.side_effect = RuntimeError(
            "Synthetic unavailable collection command."
        )
        with pytest.raises(ResearchCostUncertain) as raised:
            await collect(db, scheduler)
        assert isinstance(raised.value.__cause__, RuntimeError)
        assert db.strategy.collection_command.call_count == 1
        assert db.current == original and db.commits == 0 and not db.open
        assert scheduler.state.active == scheduler.state.waiting == 0
        db.strategy.command.assert_not_called()

    asyncio.run(run())


def test_cancelled_active_source_unwinds_before_closing_unknown_custody() -> None:
    async def run() -> None:
        db, scheduler = database(), SourceScheduler()
        entered = asyncio.Event()
        provider_exited = False

        class ActiveProfile(ProfileFixture):
            async def acquire(
                self,
                current: CompetitionPlan,
                use: CompetitiveProfileUse,
                accounting: CollectionAccounting,
                *,
                check: Callable[[], None],
            ) -> RetainedCompetitiveProfile:
                nonlocal provider_exited
                token = current.calls[0]
                await accounting.transition(token, "dispatched")
                await accounting.transition(token, "returned", OBSERVATION)
                await accounting.transition(token, "settled")
                try:
                    entered.set()
                    await asyncio.Event().wait()
                    raise AssertionError("Unreachable synthetic provider success.")
                finally:
                    provider_exited = True

        def check_close() -> None:
            if db.actions[-1][0] == "fail":
                assert provider_exited
                assert scheduler.state.active == scheduler.state.waiting == 0

        db.before_commit = check_close
        task = asyncio.create_task(collect(db, scheduler, profiles=ActiveProfile()))
        await asyncio.wait_for(entered.wait(), 5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert_closed_once(db, scheduler)
        assert db.current.state == "uncertain"
        assert db.current.collection_receipts[0].state == "settled"
        assert db.current.collection_receipts[3].state == "released"

    asyncio.run(run())


def test_cancelled_queued_collection_does_not_dispatch() -> None:
    async def run() -> None:
        db, scheduler = database(), SourceScheduler()
        entered, release = asyncio.Event(), asyncio.Event()

        async def occupy() -> None:
            async with scheduler.turn(search_work()):
                entered.set()
                await release.wait()

        active = asyncio.create_task(occupy())
        await asyncio.wait_for(entered.wait(), 5)
        pending = asyncio.create_task(collect(db, scheduler))
        try:
            await asyncio.sleep(0)
            assert scheduler.state.waiting == 1
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await pending
            assert scheduler.state.waiting == 0 and scheduler.state.active == 1
        finally:
            release.set()
            await active
        assert_closed_once(db, scheduler)
        assert db.current.state == "failed"
        assert all(row.state == "released" for row in db.current.collection_receipts)

    asyncio.run(run())
