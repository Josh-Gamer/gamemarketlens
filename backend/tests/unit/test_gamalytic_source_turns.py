"""Real scheduler scopes and mock HTTP; no provider or production authority."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.services.gamalytic_collection import collect_gamalytic_detail
from game_market_intel.services.gamalytic_source_turns import GamalyticSourceTurns
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.source_scheduling import (
    SourceTurnExpired,
    SourceTurnResult,
    SourceWaitRejected,
    SourceWork,
    TurnAction,
)
from game_market_intel.sources.gamalytic_detail import GamalyticDetailSnapshot

if TYPE_CHECKING:
    from test_gamalytic_collection import Probe
    from test_gamalytic_collection_receipt import NOW, binding
else:
    from tests.unit.test_gamalytic_collection import Probe
    from tests.unit.test_gamalytic_collection_receipt import NOW, binding


class RecordingScheduler(SourceScheduler):
    def __init__(self) -> None:
        super().__init__()
        self.work: list[SourceWork] = []

    def turn(self, work: SourceWork) -> AbstractAsyncContextManager[None]:
        self.work.append(work)
        return super().turn(work)


def test_no_unscheduled_fallback() -> None:
    with pytest.raises(ResearchCostUnavailable):
        GamalyticSourceTurns(SourceAcquisitionGate(), binding())


def test_exact_turn_identity_closed_scope_and_fixed_original_deadline() -> None:
    async def run() -> None:
        scheduler = RecordingScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        value = binding()
        seconds = 0
        turns = GamalyticSourceTurns(
            gate, value, clock=lambda: NOW + timedelta(seconds=seconds)
        )
        with pytest.raises(ResearchCostUnavailable):
            turns.require_dispatch(value)
        before = asyncio.get_running_loop().time()
        async with turns.turn(value):
            turns.require_dispatch(value)
            item = scheduler.work[0]
            assert item.owner == value.owner_user_id
            assert item.operation == value.operation_id
            assert (item.provider, item.purpose, item.step) == (
                "gamalytic",
                "report",
                "gamalytic-detail",
            )
            assert item.service_seconds == 30
            assert before + 100 <= item.deadline <= before + 100.1
            with pytest.raises(ResearchCostUnavailable):
                turns.require_dispatch(binding(request_sha256="f" * 64))
            seconds = -1
            with pytest.raises(TimeoutError):
                turns.require_dispatch(value)
            seconds = 0
            turns.require_dispatch(value)
        with pytest.raises(SourceWaitRejected):
            turns.require_dispatch(value)
        with pytest.raises(ResearchCostUnavailable):
            turns.turn(value)
        # Reconstructed identities are stable, but SQL/receipt owns no-replay.
        replay = GamalyticSourceTurns(gate, value, clock=lambda: NOW)
        async with replay.turn(value):
            assert scheduler.work[1].request == scheduler.work[0].request
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("seconds", [-1, 100, 101])
def test_expired_or_not_started_window_never_enters_queue(seconds: int) -> None:
    async def run() -> None:
        scheduler = RecordingScheduler()
        value = binding()
        turns = GamalyticSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler),
            value,
            clock=lambda: NOW + timedelta(seconds=seconds),
        )
        with pytest.raises(TimeoutError):
            turns.turn(value)
        assert not scheduler.work

    asyncio.run(run())


def test_late_entry_preserves_service_room_or_omits_without_http() -> None:
    async def run() -> None:
        probe = Probe()
        probe.seconds = 80
        scheduler = RecordingScheduler()
        turns = GamalyticSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler),
            probe.binding,
            clock=lambda: NOW + timedelta(seconds=80),
        )
        result = await collect_gamalytic_detail(
            probe,
            turns=turns,
            api_key=SecretStr("synthetic"),
            transport=httpx.MockTransport(probe.handle),
            utc_clock=lambda: NOW + timedelta(seconds=80),
        )
        assert result is None
        assert probe.events == ["release"]
        assert probe.receipt.state == "released"
        assert probe.receipt.dispatched_request_units == 0
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_waiting_commercial_leaves_search_and_other_supplier_available() -> None:
    async def run() -> None:
        scheduler = RecordingScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        probe = Probe()
        value = probe.binding
        blocker = SourceWork(
            UUID(int=10),
            UUID(int=11),
            "gamalytic",
            "report",
            asyncio.get_running_loop().time() + 100,
            30,
            UUID(int=12),
            "gamalytic-detail",
        )
        entered, release = asyncio.Event(), asyncio.Event()

        async def hold_supplier() -> None:
            async with gate.provider(blocker):
                entered.set()
                await release.wait()

        holding = asyncio.create_task(hold_supplier())
        await entered.wait()
        turns = GamalyticSourceTurns(gate, value, clock=lambda: NOW)
        waiting = asyncio.create_task(
            collect_gamalytic_detail(
                probe,
                turns=turns,
                api_key=SecretStr("synthetic"),
                transport=httpx.MockTransport(probe.handle),
                utc_clock=lambda: NOW,
            )
        )
        try:
            await asyncio.sleep(0)
            assert scheduler.state.active == 1 and scheduler.state.waiting == 1
            assert not probe.events
            search = replace(
                blocker,
                owner=UUID(int=13),
                request=UUID(int=14),
                provider="igdb",
                purpose="search",
                operation=UUID(int=15),
                step="primary",
            )
            async with gate.provider(search):
                gate.require_dispatch(search.owner, "igdb", requests=(search.request,))
                assert scheduler.state.active == 2
                assert scheduler.state.waiting == 1
                assert not probe.events
        finally:
            waiting.cancel()
            with pytest.raises(asyncio.CancelledError):
                await waiting
            release.set()
            await holding
        assert not probe.events
        assert probe.receipt.state == "reserved"
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("with_headers", [False, True])
def test_scheduler_timeout_is_source_gap_and_next_source_still_runs(
    with_headers: bool,
) -> None:
    async def run() -> None:
        probe = Probe()
        commands: list[str] = []

        def command(work: SourceWork, action: TurnAction) -> SourceTurnResult:
            assert (
                work.provider == "gamalytic"
                and work.operation == probe.binding.operation_id
            )
            commands.append(action)
            # Inject a shortened, acknowledged remaining lease. Do not change
            # application budgets or wait for an actual provider.
            return (
                SourceTurnResult("running", 500)
                if action == "enter"
                else SourceTurnResult("closed")
            )

        class SlowBody(httpx.AsyncByteStream):
            async def __aiter__(self) -> AsyncIterator[bytes]:
                await asyncio.Event().wait()
                yield b""

        async def handle(request: httpx.Request) -> httpx.Response:
            probe.events.append("http")
            if not with_headers:
                await asyncio.Event().wait()
            return httpx.Response(
                200, stream=SlowBody(), headers={"content-type": "application/json"}
            )

        scheduler = DurableSourceScheduler(command, InlineResearchReportExecutor())
        turns = GamalyticSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler),
            probe.binding,
            clock=lambda: NOW,
        )
        before = Probe()
        retained = await before.collect()
        assert retained is not None
        assert (
            await collect_gamalytic_detail(
                probe,
                turns=turns,
                api_key=SecretStr("synthetic"),
                transport=httpx.MockTransport(handle),
                utc_clock=lambda: NOW,
            )
            is None
        )
        assert commands == ["enter", "cancel"]
        assert probe.events.count("http") == 1
        assert probe.receipt.state == "settled"
        assert probe.receipt.spent_usd_nano == 0
        assert probe.receipt.dispatched_request_units == 1
        assert probe.receipt.unavailable_request_units == 1
        assert probe.receipt.outcome is not None
        assert probe.receipt.outcome.kind == (
            "ordinary_failure" if with_headers else "transport_failure"
        )
        assert not probe.saved and before.saved == [retained]
        after = Probe()
        assert await after.collect() is not None
        with pytest.raises(ResearchCostUnavailable):
            await collect_gamalytic_detail(
                probe,
                turns=turns,
                api_key=SecretStr("synthetic"),
                transport=httpx.MockTransport(handle),
                utc_clock=lambda: NOW,
            )
        assert probe.events.count("http") == 1

    asyncio.run(run())


@pytest.mark.parametrize("status", [400, 401, 403])
def test_turn_expiry_never_converts_permission_or_request_refusal(status: int) -> None:
    probe = Probe()
    probe.status = status
    probe.exit_error = SourceTurnExpired()
    with pytest.raises((SourceTurnExpired, ValueError)):
        asyncio.run(probe.collect())
    assert probe.receipt.state == "returned"
    assert probe.receipt.spent_usd_nano is None
    assert "fail" not in probe.events and "transport_failed" not in probe.events


@pytest.mark.parametrize("stage", ["dispatch", "observe", "fail", "transport_failed"])
def test_lease_expiry_during_journal_ack_is_not_retried_or_settled(stage: str) -> None:
    async def run() -> None:
        probe = Probe()
        probe.hold_at = stage
        if stage == "fail":
            probe.status = 503
        if stage == "transport_failed":
            probe.http_error = httpx.ReadTimeout("Synthetic transport timeout")
        actions: list[str] = []

        def command(work: SourceWork, action: TurnAction) -> SourceTurnResult:
            actions.append(action)
            return (
                SourceTurnResult("running", 500)
                if action == "enter"
                else SourceTurnResult("closed")
            )

        scheduler = DurableSourceScheduler(command, InlineResearchReportExecutor())
        turns = GamalyticSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler), probe.binding, clock=lambda: NOW
        )
        with pytest.raises(SourceTurnExpired):
            await collect_gamalytic_detail(
                probe,
                turns=turns,
                api_key=SecretStr("synthetic"),
                transport=httpx.MockTransport(probe.handle),
                utc_clock=lambda: NOW,
            )
        assert actions == ["enter", "cancel"]
        assert probe.events.count(stage) == 1
        assert (
            probe.receipt.state
            == {
                "dispatch": "reserved",
                "observe": "dispatched",
                "fail": "returned",
                "transport_failed": "dispatched",
            }[stage]
        )
        assert probe.receipt.spent_usd_nano is None
        assert probe.receipt.unavailable_request_units == 1
        assert "release" not in probe.events and "publish" not in probe.events

    asyncio.run(run())


def test_caller_cancellation_during_http_is_not_supplier_timeout() -> None:
    async def run() -> None:
        probe = Probe()
        entered = asyncio.Event()
        scheduler = RecordingScheduler()

        async def handle(request: httpx.Request) -> httpx.Response:
            probe.events.append("http")
            entered.set()
            await asyncio.Event().wait()
            raise AssertionError("Synthetic operation must be cancelled.")

        turns = GamalyticSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler), probe.binding, clock=lambda: NOW
        )
        task = asyncio.create_task(
            collect_gamalytic_detail(
                probe,
                turns=turns,
                api_key=SecretStr("synthetic"),
                transport=httpx.MockTransport(handle),
                utc_clock=lambda: NOW,
            )
        )
        await entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert probe.events == ["dispatch", "http"]
        assert probe.receipt.state == "dispatched"
        assert probe.receipt.spent_usd_nano is None
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_success_saves_after_releasing_shared_supplier_turn() -> None:
    async def run() -> None:
        scheduler = RecordingScheduler()

        class SavingProbe(Probe):
            async def publish(self, snapshot: GamalyticDetailSnapshot) -> None:
                assert scheduler.state.active == scheduler.state.waiting == 0
                await super().publish(snapshot)

        probe = SavingProbe()
        turns = GamalyticSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler), probe.binding, clock=lambda: NOW
        )
        result = await collect_gamalytic_detail(
            probe,
            turns=turns,
            api_key=SecretStr("synthetic"),
            transport=httpx.MockTransport(probe.handle),
            utc_clock=lambda: NOW,
        )
        assert result is not None and probe.saved == [result]
        assert probe.events == ["dispatch", "http", "observe", "publish"]
        assert probe.receipt.state == "settled"
        assert probe.receipt.dispatched_request_units == 1

    asyncio.run(run())
