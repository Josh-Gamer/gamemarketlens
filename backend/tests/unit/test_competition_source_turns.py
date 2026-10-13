"""Event-driven competition fairness and dispatch fences; no live providers."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionState,
)
from game_market_intel.research_reports.competition_plan import (
    CollectionCall,
    CompetitionPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.competition_collection import collect_competition
from game_market_intel.services.competition_source_turns import CompetitionSourceTurns
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import (
    SourceProvider,
    SourceScheduler,
    SourceWaitRejected,
    SourceWork,
)
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competition_profile_source import (
    CompetitiveProfileSource,
)
from game_market_intel.sources.competition_transport import CollectionAccounting
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileUse,
    RetainedCompetitiveProfile,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError

if TYPE_CHECKING:
    from test_competition_collection import ProfileFixture, Run, setup
    from test_competition_transport import Ledger, Upstream, plan, source
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_collection import ProfileFixture, Run, setup
    from tests.unit.test_competition_transport import Ledger, Upstream, plan, source
    from tests.unit.test_strategy_core import NOW


def turns(
    scheduler: SourceScheduler,
    current: CompetitionPlan,
    ledger: Ledger,
    *,
    remaining: float = 120,
) -> CompetitionSourceTurns:
    return CompetitionSourceTurns(
        SourceAcquisitionGate(scheduler=scheduler),
        current,
        UUID(int=701),
        asyncio.get_running_loop().time() + remaining,
        ledger,
        lambda: None,
    )


def search_work(provider: SourceProvider = "igdb") -> SourceWork:
    return SourceWork(
        UUID(int=702),
        uuid4(),
        provider,
        "search",
        asyncio.get_running_loop().time() + 120,
        24,
    )


def test_other_owner_search_runs_between_competitor_profiles() -> None:
    async def run() -> None:
        base, request, current = setup()
        ledger, scheduler = Run(current), SourceScheduler()
        entered, release = asyncio.Event(), asyncio.Event()
        order: list[str] = []

        class SlowTarget(ProfileFixture):
            async def acquire(
                self,
                current: CompetitionPlan,
                use: CompetitiveProfileUse,
                accounting: CollectionAccounting,
                *,
                check: Callable[[], None],
            ) -> RetainedCompetitiveProfile:
                order.append(str(use.igdb_id))
                if use.igdb_id == 100:
                    entered.set()
                    await release.wait()
                return await super().acquire(current, use, accounting, check=check)

        history = CompetitiveHistorySource(
            SecretStr("synthetic-history-key"),
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json=[])),
            utc_clock=lambda: NOW,
        )
        collect = asyncio.create_task(
            collect_competition(
                request,
                base,
                current,
                ledger,
                profiles=SlowTarget(),
                history=history,
                history_subjects={current.histories[0].request.sha256: "subject-0"},
                source_gate=SourceAcquisitionGate(scheduler=scheduler),
                operation=UUID(int=701),
                source_deadline=asyncio.get_running_loop().time() + 300,
                clock=lambda: NOW,
                check=lambda: None,
            )
        )
        await entered.wait()

        async def search() -> None:
            async with scheduler.turn(search_work()):
                order.append("search")

        waiting = asyncio.create_task(search())
        await asyncio.sleep(0)
        assert scheduler.state.waiting == 1
        release.set()
        result, _ = await asyncio.gather(collect, waiting)
        assert order == ["100", "search", "101", "102"]
        assert len(result.scope.subjects) == 3
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_cancelled_profile_holds_turn_until_single_cleanup_finishes() -> None:
    async def run() -> None:
        current, scheduler = plan(), SourceScheduler()
        ledger = Ledger(current)
        upstream = Upstream(ledger)
        games, cleanup, release_cleanup = (
            asyncio.Event(),
            asyncio.Event(),
            asyncio.Event(),
        )
        search_entered = asyncio.Event()

        async def handle(request: httpx.Request) -> httpx.Response:
            stage = request.url.path.rsplit("/", 1)[-1]
            if stage == "games":
                games.set()
                await asyncio.Event().wait()
            if stage == "revoke":
                cleanup.set()
                await release_cleanup.wait()
            return upstream.handle(request)

        profiles = CompetitiveProfileSource(
            IdentityCredentials("synthetic-client", "synthetic-secret"),
            transport=httpx.MockTransport(handle),
            utc_clock=lambda: NOW,
        )
        active = asyncio.create_task(
            turns(scheduler, current, ledger).profile(profiles, current.profiles[0])
        )
        await games.wait()

        async def search() -> None:
            async with scheduler.turn(search_work()):
                search_entered.set()

        waiting = asyncio.create_task(search())
        await asyncio.sleep(0)
        async with scheduler.turn(search_work("steam")):
            assert scheduler.state.active == 2
            assert not search_entered.is_set()
        active.cancel()
        await cleanup.wait()
        assert not search_entered.is_set()
        assert scheduler.state.active == scheduler.state.waiting == 1
        release_cleanup.set()
        with pytest.raises(asyncio.CancelledError):
            await active
        await waiting
        assert upstream.stages == ["token", "validate", "revoke"]
        prefix = f"igdb-{current.profiles[0].igdb_id}"
        assert ledger.rows[f"{prefix}-games"].state == "dispatched"
        assert ledger.rows[f"{prefix}-games"].spent_usd_nano is None
        assert ledger.rows[f"{prefix}-revoke"].state == "settled"
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_cancelled_queued_profile_never_dispatches_or_takes_capacity() -> None:
    async def run() -> None:
        current, scheduler = plan(), SourceScheduler()
        ledger = Ledger(current)
        upstream = Upstream(ledger)
        entered, release = asyncio.Event(), asyncio.Event()

        async def occupy() -> None:
            async with scheduler.turn(search_work()):
                entered.set()
                await release.wait()

        active = asyncio.create_task(occupy())
        await entered.wait()
        pending = asyncio.create_task(
            turns(scheduler, current, ledger).profile(
                source(upstream), current.profiles[0]
            )
        )
        await asyncio.sleep(0)
        assert scheduler.state.waiting == 1
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await pending
        assert scheduler.state.active == 1 and scheduler.state.waiting == 0
        release.set()
        await active
        assert scheduler.state.active == scheduler.state.waiting == 0
        assert not upstream.stages and not ledger.events
        assert all(row.state == "reserved" for row in ledger.rows.values())

    asyncio.run(run())


@pytest.mark.parametrize("stage", ["token", "history", "revoke"])
def test_dispatch_fence_is_rechecked_after_receipt_await(stage: str) -> None:
    class ClosingScheduler(SourceScheduler):
        denied = False

        def require_dispatch(
            self,
            owner: UUID,
            provider: SourceProvider,
            *,
            requests: tuple[UUID, ...] | None = None,
        ) -> None:
            if self.denied:
                raise SourceWaitRejected("source_turn_inactive")
            super().require_dispatch(owner, provider, requests=requests)

    async def run() -> None:
        current, scheduler = plan(), ClosingScheduler()

        class ClosingLedger(Ledger):
            async def transition(
                self,
                call: CollectionCall,
                state: CollectionState,
                observation: CollectionObservation | None = None,
            ) -> None:
                await super().transition(call, state, observation)
                if call.stage == stage and state == "dispatched":
                    await asyncio.sleep(0)
                    scheduler.denied = True

        ledger = ClosingLedger(current)
        upstream = Upstream(ledger)
        scheduled = turns(scheduler, current, ledger)
        if stage == "history":
            calls: list[httpx.Request] = []

            def handle(request: httpx.Request) -> httpx.Response:
                calls.append(request)
                return httpx.Response(200, json=[])

            history = CompetitiveHistorySource(
                SecretStr("synthetic-history-key"),
                transport=httpx.MockTransport(handle),
                utc_clock=lambda: NOW,
            )
            with pytest.raises(SourceWaitRejected):
                await scheduled.history(history, current.histories[0])
            assert not calls
            row = ledger.rows["history-0"]
        else:
            profiles = source(upstream)
            with pytest.raises(IgdbGameProfileSourceError) as error:
                await scheduled.profile(profiles, current.profiles[0])
            assert error.value.category == (
                "identity_authentication"
                if stage == "token"
                else "identity_cleanup_uncertain"
            )
            assert upstream.stages == (
                [] if stage == "token" else ["token", "validate", "games"]
            )
            row = ledger.rows[f"igdb-{current.profiles[0].igdb_id}-{stage}"]
            # A second run cannot reset uncertain token custody.
            scheduler.denied = False
            with pytest.raises(IgdbGameProfileSourceError) as repeated:
                await scheduled.profile(profiles, current.profiles[0])
            assert repeated.value.category == "identity_cleanup_uncertain"
        assert row.state == "dispatched" and row.spent_usd_nano is None
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("history", [False, True])
def test_insufficient_parent_budget_rejects_before_source_dispatch(
    history: bool,
) -> None:
    async def run() -> None:
        current, scheduler = plan(), SourceScheduler()
        ledger = Ledger(current)
        upstream = Upstream(ledger)
        scheduled = turns(scheduler, current, ledger, remaining=1)
        with pytest.raises(SourceWaitRejected) as error:
            if history:
                await scheduled.history(
                    CompetitiveHistorySource(
                        SecretStr("synthetic-key"),
                        transport=httpx.MockTransport(
                            lambda _: pytest.fail("HTTP must not dispatch")
                        ),
                        utc_clock=lambda: NOW,
                    ),
                    current.histories[0],
                )
            else:
                await scheduled.profile(source(upstream), current.profiles[0])
        assert error.value.reason == "source_budget_insufficient"
        assert not ledger.events and not upstream.stages
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_legacy_gate_cannot_silently_bypass_competition_scheduling() -> None:
    current = plan()
    with pytest.raises(ResearchCostUnavailable):
        CompetitionSourceTurns(
            SourceAcquisitionGate(),
            current,
            UUID(int=701),
            100,
            Ledger(current),
            lambda: None,
        )
