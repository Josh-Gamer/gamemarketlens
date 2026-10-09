"""FIFO identity admission, cancellation cleanup and independent model capacity."""

from __future__ import annotations

import asyncio
from contextlib import ExitStack
from uuid import UUID, uuid4

import pytest

from game_market_intel.api.bff_research_admission import (
    BffResearchAdmission,
    ResearchAdmissionRejected,
)


def test_three_owners_search_serially_while_model_slots_remain_available() -> None:
    async def run() -> None:
        now = [1.0]
        gate = BffResearchAdmission(lambda: now[0], scheduled=True)
        entered: list[int] = []
        release = asyncio.Event()

        async def search(index: int) -> None:
            async with gate.admit_request("search", UUID(int=index + 1)):
                entered.append(index)
                if index == 0:
                    await release.wait()

        tasks = [asyncio.create_task(search(i)) for i in range(3)]
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        # Model admission remains bounded by its separate downstream SQL queue.
        with ExitStack() as stack:
            for index in range(15):
                # Keep every lease active while separating rate from capacity.
                now[0] += 61.0
                stack.enter_context(gate.admit("generation", owner=UUID(int=index + 1)))
            with pytest.raises(ResearchAdmissionRejected):
                with gate.admit("generation", owner=UUID(int=100)):
                    pytest.fail("outer request bound must remain finite")
        release.set()
        await asyncio.gather(*tasks)
        assert entered == [0, 1, 2]
        assert gate._active["search"] == 0
        assert not gate._search_waiters and not gate._search_owners

    asyncio.run(run())


def test_duplicate_and_queue_overflow_do_not_take_a_source_slot() -> None:
    async def run() -> None:
        gate = BffResearchAdmission(lambda: 1.0, scheduled=True)
        owners = [uuid4() for _ in range(8)]
        entered = asyncio.Event()
        release = asyncio.Event()

        async def search(owner: UUID) -> None:
            async with gate.admit_request("search", owner):
                entered.set()
                await release.wait()

        active = asyncio.create_task(search(owners[0]))
        await entered.wait()
        with pytest.raises(ResearchAdmissionRejected) as duplicate:
            async with gate.admit_request("search", owners[0]):
                pytest.fail("same owner may not occupy another identity position")
        assert duplicate.value.reason == "identity_queue_duplicate"
        waiting = [asyncio.create_task(search(owner)) for owner in owners[1:7]]
        await asyncio.sleep(0)
        with pytest.raises(ResearchAdmissionRejected) as full:
            async with gate.admit_request("search", owners[7]):
                pytest.fail("six waiting positions are the maximum")
        assert full.value.reason == "identity_queue_full"
        assert gate._active["search"] == 1 and len(gate._buckets["search"]) == 1
        for task in waiting:
            task.cancel()
        await asyncio.gather(*waiting, return_exceptions=True)
        release.set()
        await active
        assert not gate._search_owners and not gate._search_waiters

    asyncio.run(run())


def test_cancelled_waiter_never_dispatches_and_successor_advances() -> None:
    async def run() -> None:
        gate = BffResearchAdmission(lambda: 1.0, scheduled=True)
        release = asyncio.Event()
        entered = asyncio.Event()
        calls: list[int] = []

        async def work(index: int) -> None:
            async with gate.admit_request("search", UUID(int=index + 1)):
                calls.append(index)
                if index == 0:
                    entered.set()
                    await release.wait()

        first = asyncio.create_task(work(0))
        await entered.wait()
        cancelled = asyncio.create_task(work(1))
        next_owner = asyncio.create_task(work(2))
        await asyncio.sleep(0)
        cancelled.cancel()
        with pytest.raises(asyncio.CancelledError):
            await cancelled
        release.set()
        await asyncio.gather(first, next_owner)
        assert calls == [0, 2]
        assert not gate._search_owners and not gate._search_waiters

    asyncio.run(run())


def test_wait_deadline_is_ten_seconds_without_dispatch() -> None:
    async def run() -> None:
        gate = BffResearchAdmission(lambda: 1.0, scheduled=True)
        entered, release = asyncio.Event(), asyncio.Event()

        async def active() -> None:
            async with gate.admit_request("search", uuid4()):
                entered.set()
                await release.wait()

        task = asyncio.create_task(active())
        await entered.wait()
        loop = asyncio.get_running_loop()
        started = loop.time()
        try:
            with pytest.raises(ResearchAdmissionRejected) as expired:
                async with gate.admit_request("search", uuid4()):
                    pytest.fail("waiter must not dispatch after its deadline")
            assert expired.value.reason == "identity_queue_expired"
            assert 10 <= loop.time() - started < 12
            assert len(gate._buckets["search"]) == 1
        finally:
            release.set()
            await task
        assert not gate._search_owners and not gate._search_waiters

    asyncio.run(run())


def test_legacy_mode_keeps_immediate_search_and_generation_limits() -> None:
    async def run() -> None:
        gate = BffResearchAdmission(lambda: 1.0)
        for flow in ("search", "generation"):
            async with gate.admit_request(flow, uuid4()):
                with pytest.raises(ResearchAdmissionRejected) as rejected:
                    async with gate.admit_request(flow, uuid4()):
                        pytest.fail("legacy scope does not gain concurrency")
                assert rejected.value.reason == "research_rate_limited"
        assert not gate._search_owners

    asyncio.run(run())
