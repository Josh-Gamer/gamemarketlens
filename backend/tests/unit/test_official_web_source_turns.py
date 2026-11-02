"""One Tavily lane, stable exact identity and bounded source waiting."""

from __future__ import annotations

import asyncio
from contextlib import AbstractAsyncContextManager
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
import pytest

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.services.official_web_collection import collect_official_web
from game_market_intel.services.official_web_source_turns import OfficialWebSourceTurns
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.source_scheduling import (
    SourceTurnResult,
    SourceWaitRejected,
    SourceWork,
    TurnAction,
)
from game_market_intel.sources.official_web_source import (
    OfficialWebExecutionExpired,
    WebSnapshot,
)

if TYPE_CHECKING:
    from test_official_web_binding import binding
    from test_official_web_collection import Probe
    from test_official_web_projection import NOW, discovery
else:
    from tests.unit.test_official_web_binding import binding
    from tests.unit.test_official_web_collection import Probe
    from tests.unit.test_official_web_projection import NOW, discovery


class RecordingScheduler(SourceScheduler):
    def __init__(self) -> None:
        super().__init__()
        self.work: list[SourceWork] = []

    def turn(self, work: SourceWork) -> AbstractAsyncContextManager[None]:
        self.work.append(work)
        return super().turn(work)


class SharedProbe(Probe):
    async def project(self, snapshot: WebSnapshot) -> None:
        await self.ack("project")
        self.journal = self.journal.project(
            snapshot, NOW + timedelta(seconds=self.seconds)
        )


def test_no_unscheduled_fallback() -> None:
    with pytest.raises(ResearchCostUnavailable):
        OfficialWebSourceTurns(SourceAcquisitionGate(), binding())


def test_exact_scope_stable_identity_and_original_deadline() -> None:
    async def run() -> None:
        scheduler = RecordingScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        value = binding()
        turns = OfficialWebSourceTurns(gate, value, clock=lambda: NOW)
        with pytest.raises(ResearchCostUnavailable):
            turns.require_dispatch(value)
        before = asyncio.get_running_loop().time()
        async with turns.turn(value):
            turns.require_dispatch(value)
            work = scheduler.work[0]
            assert (work.provider, work.purpose, work.step) == (
                "tavily",
                "report",
                "official-web-search",
            )
            assert (
                work.owner == value.owner_user_id
                and work.operation == value.operation_id
            )
            assert work.service_seconds == 30
            assert before + 60 <= work.deadline <= before + 60.1
            changed = value.model_copy(update={"request_sha256": "f" * 64})
            with pytest.raises(ResearchCostUnavailable):
                turns.require_dispatch(changed)
        with pytest.raises(SourceWaitRejected):
            turns.require_dispatch(value)
        with pytest.raises(ResearchCostUnavailable):
            turns.turn(value)
        again = OfficialWebSourceTurns(gate, value, clock=lambda: NOW)
        async with again.turn(value):
            assert scheduler.work[1].request == work.request
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("seconds", [-1, 60, 61])
def test_outside_original_window_never_enters_queue(seconds: int) -> None:
    async def run() -> None:
        scheduler = RecordingScheduler()
        turns = OfficialWebSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler),
            binding(),
            clock=lambda: NOW + timedelta(seconds=seconds),
        )
        expected = (
            ResearchCostUnavailable if seconds < 0 else OfficialWebExecutionExpired
        )
        with pytest.raises(expected):
            turns.turn(binding())
        assert scheduler.work == []

    asyncio.run(run())


def test_short_remaining_time_releases_unsent_without_key_or_http() -> None:
    async def run() -> None:
        probe = SharedProbe()
        probe.seconds = 40
        scheduler = RecordingScheduler()
        turns = OfficialWebSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler),
            probe.binding,
            clock=lambda: NOW + timedelta(seconds=40),
        )
        result = await collect_official_web(
            probe,
            turns=turns,
            api_key=probe.key,
            transport=httpx.MockTransport(probe.handle),
            utc_clock=lambda: NOW + timedelta(seconds=40),
        )
        assert result is None and probe.events == ["release"]
        assert probe.journal.state == "released"
        assert probe.journal.actual_usd_nano == 0
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_waiting_extract_does_not_block_interactive_search_or_other_suppliers() -> None:
    async def run() -> None:
        scheduler = RecordingScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        loop = asyncio.get_running_loop()
        release, entered = asyncio.Event(), asyncio.Event()
        blocker = SourceWork(
            UUID(int=20),
            UUID(int=21),
            "tavily",
            "report",
            loop.time() + 60,
            30,
            UUID(int=22),
            "official-web-search",
        )

        async def hold() -> None:
            async with gate.provider(blocker):
                entered.set()
                await release.wait()

        holding = asyncio.create_task(hold())
        await asyncio.wait_for(entered.wait(), 1)
        request = discovery().extraction((0, 1))
        value = binding(request)
        probe = SharedProbe(value)
        probe.body = {
            "results": [{"url": request.pages[0].url, "raw_content": "Useful text."}],
            "failed_results": [],
        }
        turns = OfficialWebSourceTurns(gate, value, clock=lambda: NOW)
        waiting = asyncio.create_task(
            collect_official_web(
                probe,
                turns=turns,
                api_key=probe.key,
                transport=httpx.MockTransport(probe.handle),
                utc_clock=lambda: NOW,
            )
        )
        try:
            await asyncio.sleep(0)
            assert scheduler.state.waiting == 1 and not probe.events
            search = SourceWork(
                UUID(int=30), UUID(int=31), "igdb", "search", loop.time() + 60, 10
            )
            async with gate.provider(search):
                gate.require_dispatch(search.owner, "igdb", requests=(search.request,))
                assert scheduler.state.active == 2
                assert scheduler.state.waiting == 1
                assert "key" not in probe.events
            release.set()
            assert await asyncio.wait_for(waiting, 1) is not None
            assert probe.events == ["key", "dispatch", "http", "observe", "project"]
            assert scheduler.work[1].step == "official-web-extract"
            assert probe.journal.held_usd_nano == 100
        finally:
            release.set()
            waiting.cancel()
            await asyncio.gather(waiting, holding, return_exceptions=True)
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("action", ["http", "observe"])
def test_actual_turn_expiry_distinguishes_slow_http_and_pending_accounting(
    action: str,
) -> None:
    async def run() -> None:
        events: list[TurnAction] = []

        def command(work: SourceWork, operation: TurnAction) -> SourceTurnResult:
            events.append(operation)
            return (
                SourceTurnResult("running", 100)
                if operation == "enter"
                else SourceTurnResult("closed")
            )

        scheduler = DurableSourceScheduler(command, InlineResearchReportExecutor())
        probe = SharedProbe()
        probe.hold_at = action
        turns = OfficialWebSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler), probe.binding, clock=lambda: NOW
        )

        async def collect() -> WebSnapshot | None:
            return await collect_official_web(
                probe,
                turns=turns,
                api_key=probe.key,
                transport=httpx.MockTransport(probe.handle),
                utc_clock=lambda: NOW,
            )

        if action == "observe":
            with pytest.raises(ResearchCostUncertain):
                await collect()
            assert probe.journal.state == "dispatched"
            assert "fail" not in probe.events
        else:
            assert await collect() is None
            assert probe.journal.failure == "web_timeout"
        assert events == ["enter", "cancel"]
        assert probe.events.count(action) == 1
        assert "release" not in probe.events and "project" not in probe.events
        assert probe.journal.held_usd_nano == 100

    asyncio.run(run())


def test_durable_scheduler_receives_exact_work_and_releases_before_projection() -> None:
    """A completed transport frees its turn before saving the projection."""

    async def run() -> None:
        events: list[tuple[SourceWork, TurnAction]] = []

        def command(work: SourceWork, action: TurnAction) -> SourceTurnResult:
            events.append((work, action))
            return (
                SourceTurnResult("running", 30_000)
                if action == "enter"
                else SourceTurnResult("closed")
            )

        scheduler = DurableSourceScheduler(command, InlineResearchReportExecutor())
        probe = SharedProbe()
        turns = OfficialWebSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler), probe.binding, clock=lambda: NOW
        )
        original = probe.project

        async def project(snapshot: WebSnapshot) -> None:
            assert events[-1][1] == "finish"
            with pytest.raises(SourceWaitRejected):
                turns.require_dispatch(probe.binding)
            await original(snapshot)

        probe.project = project  # type: ignore[method-assign]
        result = await collect_official_web(
            probe,
            turns=turns,
            api_key=probe.key,
            transport=httpx.MockTransport(probe.handle),
            utc_clock=lambda: NOW,
        )
        assert result == probe.journal.snapshot
        assert [action for _, action in events] == ["enter", "finish"]
        assert events[0][0] == events[1][0]
        assert events[0][0].provider == "tavily"

    asyncio.run(run())
