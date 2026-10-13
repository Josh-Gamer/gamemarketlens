"""Cancellation and deadlines at the collected-source/model handoff."""

from __future__ import annotations

import asyncio
import threading
import time
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
from game_market_intel.services import owned_competition_models
from game_market_intel.services.owned_strategy import StrategyExecutionFailed

if TYPE_CHECKING:
    from test_owned_competition_models import ModelOwner
else:
    from tests.unit.test_owned_competition_models import ModelOwner


@pytest.mark.parametrize("point", ["queue", "reserve", "dispatch", "abandon_unknown"])
def test_cancel_before_transport_preserves_the_exact_registration(point: str) -> None:
    async def run() -> None:
        db = ModelOwner()
        await db.prepare()
        loop = asyncio.get_running_loop()
        entered, release = asyncio.Event(), threading.Event()

        def hold() -> None:
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(5)

        def commit() -> None:
            if db.last_model_action == (
                "reserve" if point == "reserve" else "dispatch"
            ):
                hold()

        def queue(*args: Any, **kwargs: Any) -> None:
            assert not db.open
            hold()
            assert kwargs["cancelled"]()
            raise ModelQueueUnavailable("queue_expired")

        def abandon(binding: ModelRequestBinding) -> None:
            assert not db.open and db.model is not None
            assert binding.operation_id == db.operation.operation_id
            db.recorder.registration_committed.assert_called_once_with(binding)
            if point == "abandon_unknown":
                raise ResearchCostUncertain()
            # Synthetic result of the existing atomic no-invocation owner.
            db.model = StrategyReceipt.model_validate_json(
                db.model.model_copy(
                    update={
                        "state": "failed",
                        "synthesis_state": "released",
                        "review_state": "released",
                        "slot_released": True,
                    }
                ).model_dump_json()
            )

        if point == "queue":
            db.queue.acquire.side_effect = queue
        else:
            db.before_commit = commit
        db.recorder.abandon_before_invocation.side_effect = abandon
        task = asyncio.create_task(db.models())
        try:
            await asyncio.wait_for(entered.wait(), 5)
            for _ in range(2):
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
        finally:
            release.set()
        with pytest.raises(
            ResearchCostUncertain
            if point == "abandon_unknown"
            else asyncio.CancelledError
        ):
            await task
        assert db.transport.requests == [] and not db.open
        db.recorder.invoked.assert_not_called()
        if point == "queue":
            assert db.model_actions == []
        elif point == "reserve":
            assert db.model is not None and db.model.state == "failed"
            db.recorder.abandon_before_invocation.assert_not_called()
        else:
            db.recorder.abandon_before_invocation.assert_called_once()
            if point == "abandon_unknown":
                assert "fail" not in [r[0] for r in db.model_actions]
            else:
                assert db.model is not None and db.model.state == "failed"
                assert db.model.synthesis_spent is None

    asyncio.run(run())


def test_completed_collection_does_not_reuse_its_source_only_deadline() -> None:
    async def run() -> None:
        db = ModelOwner()
        await db.prepare()
        db.clock = db.current.deadline_at + timedelta(seconds=1)
        assert db.clock < db.current.created_at + timedelta(
            seconds=db.current.plan.deadline_seconds - 120
        )
        result = await db.models()
        assert result.model_receipt.state == "completed"
        assert len(db.transport.requests) == 2

    asyncio.run(run())


@pytest.mark.parametrize("budget", ["total", "model"])
def test_settlement_survives_deadline_but_next_role_does_not(
    budget: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        db = ModelOwner()
        await db.prepare()
        elapsed = [0.0]
        if budget == "total":
            db.clock = db.current.created_at + timedelta(
                seconds=db.current.plan.deadline_seconds - 60
            )
        else:
            monkeypatch.setattr(
                owned_competition_models,
                "time",
                SimpleNamespace(monotonic=lambda: time.monotonic() + elapsed[0]),
            )

        def expire() -> None:
            if budget == "total":
                db.clock += timedelta(seconds=60)
            else:
                elapsed[0] = 121.0

        db.on_create = expire
        with pytest.raises(StrategyExecutionFailed):
            await db.models()
        assert len(db.transport.requests) == 1
        assert db.model is not None and db.model.state == "failed"
        assert db.model.synthesis_spent == 440
        assert db.model.review_state == "released"
        assert db.saved_bytes is None
        db.daily_products.finish.assert_not_called()

    asyncio.run(run())
