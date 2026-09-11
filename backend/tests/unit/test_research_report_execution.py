"""Inline compatibility and owned-worker cancellation settlement."""

from __future__ import annotations

import asyncio
from threading import Event, get_ident

import pytest

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)


def test_inline_preserves_result_exception_identity_and_thread() -> None:
    async def run() -> None:
        executor = InlineResearchReportExecutor()
        value = object()
        assert await executor.run(lambda: value) is value
        assert await executor.run(get_ident) == get_ident()
        error = ValueError("synthetic")

        def fail() -> None:
            raise error

        with pytest.raises(ValueError) as caught:
            await executor.run(fail)
        assert caught.value is error

    asyncio.run(run())


def test_worker_cancel_drains_before_caller_guard_releases() -> None:
    async def run() -> None:
        loop = asyncio.get_running_loop()
        started = asyncio.Event()
        release, finished = Event(), Event()
        guard = [False]
        threads: list[int] = []

        def operation() -> int:
            threads.append(get_ident())
            loop.call_soon_threadsafe(started.set)
            assert release.wait(10)
            finished.set()
            return 1

        async def guarded() -> None:
            guard[0] = True
            try:
                await BffWorkerExecutor().run(operation)
            finally:
                assert finished.is_set()
                guard[0] = False

        task = asyncio.create_task(guarded())
        try:
            await asyncio.wait_for(started.wait(), 5)
            task.cancel()
            await asyncio.sleep(0)
            assert guard[0] and not task.done()
            assert threads[0] != get_ident()
            task.cancel()
            await asyncio.sleep(0)
            assert guard[0] and not task.done()
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not guard[0]

    asyncio.run(run())


def test_cancel_before_dispatch_starts_no_worker() -> None:
    async def run() -> None:
        calls: list[int] = []
        task = asyncio.create_task(BffWorkerExecutor().run(lambda: calls.append(1)))
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert calls == []

    asyncio.run(run())
