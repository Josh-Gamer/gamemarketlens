"""Disconnect cancels queued work while the owner still drains racing commits."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from threading import Event
from typing import cast
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest

from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    _PaidResearchExecution,
)
from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission


def test_worker_cancellation_is_signalled_once_and_drained() -> None:
    async def run() -> None:
        started, finished, cancelled, release = Event(), Event(), Event(), Event()
        signals: list[None] = []

        def signal() -> None:
            signals.append(None)
            cancelled.set()

        def work() -> int:
            started.set()
            try:
                assert cancelled.wait(2)
                assert release.wait(2)
                return 42
            finally:
                finished.set()

        task = asyncio.create_task(await_worker(work, on_cancel=signal))
        try:
            assert await asyncio.to_thread(started.wait, 2)
            task.cancel()
            assert await asyncio.to_thread(cancelled.wait, 2)
            assert not task.done() and not finished.is_set()
            task.cancel()
            await asyncio.sleep(0)
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert signals == [None] and finished.is_set()
        finally:
            cancelled.set()
            release.set()
            await asyncio.gather(task, return_exceptions=True)

    asyncio.run(run())


def test_cancel_before_worker_entry_creates_no_work() -> None:
    async def run() -> None:
        operation, signal = Mock(), Mock()
        task = asyncio.create_task(await_worker(operation, on_cancel=signal))
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        operation.assert_not_called()
        signal.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("commit_race", [False, True])
def test_paid_owner_stops_queue_or_closes_racing_reservation(
    commit_race: bool,
) -> None:
    async def run() -> None:
        runtime = Mock()
        runtime.controlled_research = None
        runtime._settings.research_report_openai_model = "synthetic-model"
        for name in ("igdb", "wikidata", "combined", "steam", "feedback"):
            setattr(runtime, "_" + name + "_providers", None)
        started, signalled, release = Event(), Event(), Event()
        receipt = Mock()
        admission = runtime._cost_admission

        def reserve(
            owner: UUID, model: str, *, cancelled: Callable[[], bool]
        ) -> object:
            assert owner == UUID(int=1) and model == "synthetic-model"
            started.set()
            # A bounded worker double observes the actual caller-supplied signal.
            for _ in range(200):
                if cancelled():
                    signalled.set()
                    break
                release.wait(0.01)
            assert signalled.is_set()
            if commit_race:
                return receipt
            raise ResearchCostUnavailable()

        admission.reserve.side_effect = reserve
        paid = _PaidResearchExecution(
            cast(BffDirectResearchRuntime, runtime), UUID(int=1), None
        )
        task = asyncio.create_task(paid.__aenter__())
        try:
            assert await asyncio.to_thread(started.wait, 2)
            task.cancel()
            with pytest.raises(
                asyncio.CancelledError if commit_race else ResearchCostUnavailable
            ):
                await task
            assert signalled.is_set() and paid.client is None
            if commit_race:
                admission.close.assert_called_once_with(receipt)
            else:
                admission.close.assert_not_called()
        finally:
            release.set()
            await asyncio.gather(task, return_exceptions=True)

    asyncio.run(run())


@pytest.mark.parametrize("cancel_at", ["before_entry", "after_claim"])
def test_cancelled_reservation_creates_no_cost_transaction(cancel_at: str) -> None:
    factory, queue = MagicMock(), Mock()
    stopped = Event()
    if cancel_at == "before_entry":
        stopped.set()
    else:
        queue.acquire.side_effect = lambda *args, **kwargs: stopped.set()
    admission = ResearchCostAdmission(factory, queue=queue)
    with pytest.raises(ResearchCostUnavailable):
        admission.reserve(UUID(int=1), "synthetic-model", cancelled=stopped.is_set)
    factory.assert_not_called()
    if cancel_at == "after_claim":
        queue.cancel.assert_called_once()
        assert queue.acquire.call_args.kwargs["cancelled"]() is True
    else:
        queue.cancel.assert_not_called()
        queue.acquire.assert_not_called()
