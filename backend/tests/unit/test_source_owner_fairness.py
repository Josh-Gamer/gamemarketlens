"""Finite owner rotation protects interactive work and older reports alike."""

import asyncio
from functools import partial
from typing import TYPE_CHECKING
from uuid import uuid4

from game_market_intel.services.source_scheduler import SourceProvider, SourceScheduler

if TYPE_CHECKING:
    from test_source_scheduler import work
else:
    from tests.unit.test_source_scheduler import work


def test_third_owner_runs_before_a_finished_reports_remaining_source_burst() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        owners = [uuid4() for _ in range(3)]
        started = [asyncio.Event(), asyncio.Event()]
        release = [asyncio.Event(), asyncio.Event()]
        third_started, third_release = asyncio.Event(), asyncio.Event()
        order: list[str] = []

        async def hold(index: int) -> None:
            started[index].set()
            await release[index].wait()

        first = asyncio.create_task(
            scheduler.run(work("igdb", owner=owners[0]), partial(hold, 0))
        )
        second = asyncio.create_task(
            scheduler.run(work("steam", owner=owners[1]), partial(hold, 1))
        )
        await started[0].wait()
        await started[1].wait()

        async def collect(label: str) -> None:
            order.append(label)

        providers: tuple[SourceProvider, ...] = (
            "igdb",
            "wikidata",
            "opencritic",
            "itad",
        )
        burst = [
            asyncio.create_task(
                scheduler.run(
                    work(provider, owner=owners[0]), partial(collect, provider)
                )
            )
            for provider in providers
        ]

        async def third() -> None:
            order.append("third-search")
            third_started.set()
            await third_release.wait()

        interaction = asyncio.create_task(
            scheduler.run(work("wikidata", owner=owners[2], purpose="search"), third)
        )
        await asyncio.sleep(0)
        assert scheduler.state.active == 2 and scheduler.state.waiting == 5
        release[0].set()
        await third_started.wait()
        assert order == ["third-search"]
        assert scheduler.state.providers == ("steam", "wikidata")
        third_release.set()
        await asyncio.gather(first, interaction, *burst)
        assert order == ["third-search", "igdb", "wikidata", "opencritic", "itad"]
        release[1].set()
        await second
        assert scheduler.state.active == scheduler.state.waiting == 0
        assert not scheduler._owners

    asyncio.run(run())


def test_burst_account_cannot_keep_its_old_turns_ahead_of_older_report_owner() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        active_started, release = asyncio.Event(), asyncio.Event()
        busy_owner, report_owner = uuid4(), uuid4()
        order: list[str] = []

        async def hold() -> None:
            active_started.set()
            await release.wait()

        active = asyncio.create_task(scheduler.run(work(), hold))
        await active_started.wait()

        async def collect(label: str) -> None:
            order.append(label)

        burst = [
            asyncio.create_task(
                scheduler.run(
                    work(owner=busy_owner, purpose="search"),
                    partial(collect, f"burst-{i}"),
                )
            )
            for i in range(6)
        ]
        older = asyncio.create_task(
            scheduler.run(
                work(owner=report_owner, purpose="report"), partial(collect, "report")
            )
        )
        newcomers = [
            asyncio.create_task(
                scheduler.run(work(purpose="search"), partial(collect, f"new-{i}"))
            )
            for i in range(4)
        ]
        await asyncio.sleep(0)
        assert scheduler.state.waiting == 11
        release.set()
        await asyncio.gather(active, *burst, older, *newcomers)
        assert order[:6] == ["burst-0", "report", "new-0", "new-1", "new-2", "new-3"]
        assert order[6:] == [f"burst-{i}" for i in range(1, 6)]
        assert not scheduler._owners

    asyncio.run(run())


def test_canceled_owners_leave_no_rotation_history_or_occupancy() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        entered, release = asyncio.Event(), asyncio.Event()

        async def hold() -> None:
            entered.set()
            await release.wait()

        active = asyncio.create_task(scheduler.run(work(), hold))
        await entered.wait()
        for _ in range(5):
            cancelled = asyncio.create_task(scheduler.run(work(), hold))
            await asyncio.sleep(0)
            assert scheduler.state.waiting == 1
            cancelled.cancel()
            result = await asyncio.gather(cancelled, return_exceptions=True)
            assert isinstance(result[0], asyncio.CancelledError)
            assert scheduler.state.active == 1 and scheduler.state.waiting == 0
            assert len(scheduler._owners) == 1
        release.set()
        await active
        assert not scheduler._owners

    asyncio.run(run())
