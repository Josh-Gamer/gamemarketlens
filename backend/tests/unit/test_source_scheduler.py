"""Offline event-driven scheduling regressions, not provider latency evidence."""

import asyncio
from dataclasses import replace
from functools import partial
from uuid import UUID, uuid4

import pytest

from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.services.source_scheduler import (
    SourceProvider,
    SourcePurpose,
    SourceScheduler,
    SourceWaitRejected,
    SourceWork,
)


def work(
    provider: SourceProvider = "igdb",
    *,
    owner: UUID | None = None,
    purpose: SourcePurpose = "report",
) -> SourceWork:
    return SourceWork(
        owner or uuid4(),
        uuid4(),
        provider,
        purpose,
        asyncio.get_running_loop().time() + 30,
        10,
    )


async def value() -> int:
    return 42


def test_slow_provider_does_not_hold_independent_provider_or_total_wait_slot() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        slow_started, release = asyncio.Event(), asyncio.Event()
        order: list[str] = []

        async def slow() -> int:
            order.append("slow")
            slow_started.set()
            await release.wait()
            return 1

        first = asyncio.create_task(scheduler.run(work("steam"), slow))
        await slow_started.wait()

        async def blocked() -> int:
            order.append("same-provider")
            return 2

        waiting = asyncio.create_task(scheduler.run(work("steam"), blocked))
        await asyncio.sleep(0)
        assert scheduler.state.active == scheduler.state.waiting == 1
        assert await scheduler.run(work("wikidata", purpose="search"), value) == 42
        assert order == ["slow"]
        assert scheduler.state.active == scheduler.state.waiting == 1
        release.set()
        results = await asyncio.gather(first, waiting)
        assert list(results) == [1, 2]
        assert order == ["slow", "same-provider"]
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("older", ["search", "prepare", "report"])
def test_both_task_types_keep_fifo_service_against_new_arrivals(
    older: SourcePurpose,
) -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        started, release = asyncio.Event(), asyncio.Event()
        order: list[str] = []

        async def slow() -> None:
            started.set()
            await release.wait()

        active = asyncio.create_task(scheduler.run(work(), slow))
        await started.wait()

        async def collect(label: str) -> None:
            order.append(label)

        first = asyncio.create_task(
            scheduler.run(work(purpose=older), lambda: collect("older"))
        )
        await asyncio.sleep(0)
        newer = [
            asyncio.create_task(
                scheduler.run(
                    work(purpose="report" if older != "report" else "search"),
                    partial(collect, str(i)),
                )
            )
            for i in range(5)
        ]
        await asyncio.sleep(0)
        assert not order
        release.set()
        await asyncio.gather(active, first, *newer)
        assert order == ["older", "0", "1", "2", "3", "4"]
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_global_cap_shared_between_three_different_providers() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        ready = [asyncio.Event() for _ in range(3)]
        release = [asyncio.Event() for _ in range(3)]
        counts: list[int] = []

        async def collect(index: int) -> None:
            counts.append(scheduler.state.active)
            ready[index].set()
            await release[index].wait()

        providers: tuple[SourceProvider, ...] = ("steam", "igdb", "wikidata")
        tasks = [
            asyncio.create_task(scheduler.run(work(provider), partial(collect, i)))
            for i, provider in enumerate(providers)
        ]
        await ready[0].wait()
        await ready[1].wait()
        assert not ready[2].is_set()
        assert scheduler.state.active == 2 and scheduler.state.waiting == 1
        release[0].set()
        await ready[2].wait()
        assert scheduler.state.active == 2
        release[1].set()
        release[2].set()
        await asyncio.gather(*tasks)
        assert max(counts) == 2
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_duplicate_and_owner_queue_cap_preserve_another_owners_turn() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        ready, release = asyncio.Event(), asyncio.Event()

        async def slow() -> None:
            ready.set()
            await release.wait()

        active = asyncio.create_task(scheduler.run(work(), slow))
        await ready.wait()
        owner = uuid4()
        scopes = [work(owner=owner) for _ in range(6)]
        waiting = [asyncio.create_task(scheduler.run(scope, value)) for scope in scopes]
        await asyncio.sleep(0)
        with pytest.raises(SourceWaitRejected, match="source_queue_duplicate"):
            await scheduler.run(scopes[0], value)
        with pytest.raises(SourceWaitRejected, match="source_owner_queue_full"):
            await scheduler.run(work(owner=owner), value)
        other = asyncio.create_task(scheduler.run(work(), value))
        await asyncio.sleep(0)
        assert scheduler.state.waiting == 7
        release.set()
        assert await asyncio.gather(*waiting, other) == [42] * 7
        await active
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_full_queue_rejects_before_callback_and_cancel_does_not_leak() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        ready, release = asyncio.Event(), asyncio.Event()

        async def slow() -> None:
            ready.set()
            await release.wait()

        active = asyncio.create_task(scheduler.run(work(), slow))
        await ready.wait()
        waiting = [asyncio.create_task(scheduler.run(work(), value)) for _ in range(12)]
        await asyncio.sleep(0)
        called = False

        async def rejected() -> None:
            nonlocal called
            called = True

        with pytest.raises(SourceWaitRejected, match="source_queue_full"):
            await scheduler.run(work(), rejected)
        assert not called
        for task in waiting:
            task.cancel()
        results = await asyncio.gather(*waiting, return_exceptions=True)
        assert all(isinstance(result, asyncio.CancelledError) for result in results)
        assert scheduler.state.waiting == 0 and scheduler.state.active == 1
        release.set()
        await active
        assert await scheduler.run(work(), value) == 42

    asyncio.run(run())


def test_cancel_after_claim_before_resume_never_invokes_provider() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        ready, release = asyncio.Event(), asyncio.Event()
        dispatched = False
        waiting: asyncio.Task[None]

        async def first() -> None:
            ready.set()
            await release.wait()
            asyncio.get_running_loop().call_soon(waiting.cancel)

        active = asyncio.create_task(scheduler.run(work(), first))
        await ready.wait()

        async def never() -> None:
            nonlocal dispatched
            dispatched = True

        waiting = asyncio.create_task(scheduler.run(work(), never))
        await asyncio.sleep(0)
        release.set()
        await active
        with pytest.raises(asyncio.CancelledError):
            await waiting
        assert not dispatched
        assert scheduler.state.active == scheduler.state.waiting == 0
        assert await scheduler.run(work(), value) == 42

    asyncio.run(run())


def test_cancellation_keeps_turn_until_bounded_cleanup_finishes() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        ready, cleanup_started, cleanup_done = (
            asyncio.Event(),
            asyncio.Event(),
            asyncio.Event(),
        )
        next_called = False

        async def active_operation() -> None:
            ready.set()
            try:
                await asyncio.Event().wait()
            finally:
                cleanup_started.set()
                await cleanup_done.wait()

        first = asyncio.create_task(scheduler.run(work(), active_operation))
        await ready.wait()

        async def following() -> None:
            nonlocal next_called
            next_called = True

        second = asyncio.create_task(scheduler.run(work(), following))
        first.cancel()
        await cleanup_started.wait()
        assert not next_called
        assert scheduler.state.active == scheduler.state.waiting == 1
        cleanup_done.set()
        with pytest.raises(asyncio.CancelledError):
            await first
        await second
        assert next_called
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_latest_start_expires_without_dispatch_or_extending_product_deadline() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        ready, release = asyncio.Event(), asyncio.Event()

        async def slow() -> None:
            ready.set()
            await release.wait()

        active = asyncio.create_task(scheduler.run(work(), slow))
        await ready.wait()
        called = False

        async def never() -> None:
            nonlocal called
            called = True

        scope = replace(
            work(),
            deadline=asyncio.get_running_loop().time() + 0.2,
            service_seconds=0.1,
        )
        with pytest.raises(SourceWaitRejected, match="source_wait_expired"):
            await scheduler.run(scope, never)
        assert not called
        assert scheduler.state.active == 1 and scheduler.state.waiting == 0
        release.set()
        await active
        with pytest.raises(SourceWaitRejected, match="source_budget_insufficient"):
            await scheduler.run(
                replace(work(), deadline=asyncio.get_running_loop().time()), never
            )
        assert not called

    asyncio.run(run())


@pytest.mark.parametrize("late_value", [False, True])
def test_service_timeout_rejects_late_success_without_retry(late_value: bool) -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        calls = 0

        async def slow() -> int:
            nonlocal calls
            calls += 1
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                if not late_value:
                    raise
            return 42

        with pytest.raises(TimeoutError):
            await scheduler.run(replace(work(), service_seconds=0.02), slow)
        assert calls == 1
        assert scheduler.state.active == scheduler.state.waiting == 0
        assert await scheduler.run(work(), value) == 42

    asyncio.run(run())


@pytest.mark.parametrize("child_task", [False, True])
def test_nested_acquisition_rejected_before_holding_another_provider(
    child_task: bool,
) -> None:
    async def run() -> None:
        scheduler = SourceScheduler()

        async def parent() -> None:
            with pytest.raises(SourceWaitRejected, match="source_nested_acquisition"):
                if child_task:
                    await asyncio.create_task(scheduler.run(work("steam"), value))
                else:
                    await scheduler.run(work("steam"), value)
            assert scheduler.state.providers == ("igdb",)

        await scheduler.run(work(), parent)
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize(
    "unknown",
    [
        RuntimeError("synthetic dispatch outcome unknown"),
        IdentityServiceError("identity_cleanup_uncertain", "Synthetic cleanup", 503),
    ],
)
def test_remote_unknown_exception_is_preserved_local_release_is_not_refund(
    unknown: Exception,
) -> None:
    async def run() -> None:
        scheduler = SourceScheduler()

        async def fail() -> None:
            raise unknown

        with pytest.raises(type(unknown)) as error:
            await scheduler.run(work(), fail)
        assert error.value is unknown
        assert scheduler.state.active == scheduler.state.waiting == 0
        assert await scheduler.run(work("wikidata"), value) == 42

    asyncio.run(run())


@pytest.mark.parametrize("budget", [0.0, -1.0, 45.0, float("nan"), float("inf")])
def test_invalid_service_bounds_do_not_allocate(budget: float) -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        with pytest.raises(ValueError, match="Invalid source"):
            await scheduler.run(replace(work(), service_seconds=budget), value)
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_scheduler_rejects_another_event_loop() -> None:
    scheduler = SourceScheduler()

    async def run() -> int:
        return await scheduler.run(work(), value)

    assert asyncio.run(run()) == 42
    with pytest.raises(RuntimeError, match="another event loop"):
        asyncio.run(run())
