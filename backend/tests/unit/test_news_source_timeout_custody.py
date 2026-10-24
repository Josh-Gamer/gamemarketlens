"""Source timeouts cannot relabel uncertain accounting or caller cancellation."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.source_scheduling import SourceTurnExpired

if TYPE_CHECKING:
    from test_news_source_turns import Probe
else:
    from tests.unit.test_news_source_turns import Probe


@pytest.mark.parametrize("callback", ["dispatched", "observed"])
@pytest.mark.parametrize("failure", ["deadline", "unrelated_timeout", "cancelled"])
def test_unacknowledged_accounting_stays_a_hard_stop(
    callback: str, failure: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "game_market_intel.services.news_source_turns.NEWS_SECONDS", 0.05
    )

    async def scenario() -> None:
        probe = Probe()
        original = getattr(probe, callback)
        unexpected = TimeoutError("Synthetic accounting timeout.")

        async def uncertain(*args: object) -> None:
            if callback == "dispatched":
                # A write may have committed, but its caller receives no ack.
                await original(*args)
            if failure == "unrelated_timeout":
                raise unexpected
            if failure == "cancelled":
                raise asyncio.CancelledError()
            await asyncio.Event().wait()

        monkeypatch.setattr(probe, callback, uncertain)
        turns = probe.turns()
        expected = (
            SourceTurnExpired
            if failure == "deadline"
            else TimeoutError
            if failure == "unrelated_timeout"
            else asyncio.CancelledError
        )
        with pytest.raises(expected) as caught:
            await turns.acquire(probe.plan.sources[0])
        if failure == "unrelated_timeout":
            assert caught.value is unexpected
        assert probe.states == {"target": "dispatched"}
        assert not probe.observations
        assert len(probe.requests) == (callback == "observed")
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0
        with pytest.raises(ResearchCostUnavailable):
            await turns.acquire(probe.plan.sources[1])
        assert len(probe.requests) == (callback == "observed")

    asyncio.run(scenario())
