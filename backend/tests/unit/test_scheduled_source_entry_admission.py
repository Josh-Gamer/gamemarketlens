"""SC23 whole-request bounds must not serialize independent provider turns."""

from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack
from uuid import UUID

import pytest

from game_market_intel.api.bff_research_admission import (
    BffResearchAdmission,
    ResearchAdmissionRejected,
)
from game_market_intel.services.source_scheduler import SourceScheduler, SourceWork


def test_slow_preparation_does_not_block_another_owners_independent_source() -> None:
    async def run() -> None:
        gate = BffResearchAdmission(lambda: 1.0, scheduled=True, source_scheduled=True)
        scheduler = SourceScheduler()
        held, release = asyncio.Event(), asyncio.Event()
        owner, other = UUID(int=1), UUID(int=2)
        deadline = asyncio.get_running_loop().time() + 60

        async def prepare() -> None:
            async with gate.admit_request("search", owner):
                async with scheduler.turn(
                    SourceWork(owner, UUID(int=11), "steam", "prepare", deadline, 14)
                ):
                    held.set()
                    await release.wait()

        task = asyncio.create_task(prepare())
        await held.wait()
        try:
            async with asyncio.timeout(1):
                async with gate.admit_request("search", other):
                    async with scheduler.turn(
                        SourceWork(
                            other, UUID(int=12), "wikidata", "search", deadline, 14
                        )
                    ):
                        assert scheduler.state.active == 2
                        assert set(scheduler.state.providers) == {"steam", "wikidata"}
                        assert not task.done()
                        assert gate._active["search"] == 2
                        assert not gate._search_waiters
        finally:
            release.set()
            await task
        assert scheduler.state.active == scheduler.state.waiting == 0
        assert gate._active["search"] == 0 and not gate._search_owners

    asyncio.run(run())


def test_bounded_requests_and_duplicate_do_not_consume_shared_rate() -> None:
    async def run() -> None:
        gate = BffResearchAdmission(lambda: 1.0, scheduled=True, source_scheduled=True)
        async with AsyncExitStack() as stack:
            for index in range(1, 8):
                await stack.enter_async_context(
                    gate.admit_request("search", UUID(int=index))
                )
            for owner, reason in (
                (UUID(int=1), "identity_queue_duplicate"),
                (UUID(int=8), "identity_queue_full"),
            ):
                with pytest.raises(ResearchAdmissionRejected) as error:
                    async with gate.admit_request("search", owner):
                        pytest.fail("duplicate or eighth request must not enter")
                assert error.value.reason == reason
            assert gate._active["search"] == 7
            assert len(gate._buckets["search"]) == 7
            assert not gate._search_waiters
        assert gate._active["search"] == 0 and not gate._search_owners

    asyncio.run(run())


def test_cancelled_request_releases_its_owner_without_redispatch() -> None:
    async def run() -> None:
        gate = BffResearchAdmission(lambda: 1.0, scheduled=True, source_scheduled=True)
        entered = asyncio.Event()
        calls = 0

        async def operation() -> None:
            nonlocal calls
            async with gate.admit_request("search", UUID(int=1)):
                calls += 1
                entered.set()
                await asyncio.Event().wait()

        pending = asyncio.create_task(operation())
        await entered.wait()
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await pending
        assert calls == 1
        assert gate._active["search"] == 0 and not gate._search_owners
        async with gate.admit_request("search", UUID(int=1)):
            pass
        assert len(gate._buckets["search"]) == 2

    asyncio.run(run())


def test_global_thirty_per_minute_and_clock_failures_remain_fail_closed() -> None:
    async def run() -> None:
        now = [1.0]
        gate = BffResearchAdmission(
            lambda: now[0], scheduled=True, source_scheduled=True
        )
        for _ in range(30):
            with pytest.raises(ValueError):
                async with gate.admit_request("search", UUID(int=1)):
                    raise ValueError("synthetic downstream failure")
        with pytest.raises(ResearchAdmissionRejected) as limited:
            async with gate.admit_request("search", UUID(int=2)):
                pytest.fail("global rate protection must remain")
        assert limited.value.status == 429 and not gate._search_owners
        now[0] = 61.0
        async with gate.admit_request("search", UUID(int=2)):
            pass
        now[0] = 60.0
        with pytest.raises(ResearchAdmissionRejected) as clock:
            async with gate.admit_request("search", UUID(int=3)):
                pytest.fail("invalid clock must fail closed")
        assert clock.value.status == 503 and not gate._search_owners
        assert gate._active["search"] == 0

    asyncio.run(run())
