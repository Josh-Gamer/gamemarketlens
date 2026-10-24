"""Offline news turns share source fairness and retain exact durable fences."""

from __future__ import annotations

import asyncio
import json
from contextlib import AbstractAsyncContextManager
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid5

import httpx
import pytest

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.news_collection_completion import (
    NewsTransportFailure,
)
from game_market_intel.research_reports.news_plan import (
    NewsExecutionPlan,
    PlannedNewsSource,
)
from game_market_intel.services.news_source_turns import NewsSourceTurns
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.source_scheduling import SourceWaitRejected, SourceWork
from game_market_intel.sources.steam_news_source import SteamNewsSourceError

if TYPE_CHECKING:
    from test_news_evidence import NOW
    from test_news_plan import plan, source
    from test_steam_news_source import WaitingBody
else:
    from tests.unit.test_news_evidence import NOW
    from tests.unit.test_news_plan import plan, source
    from tests.unit.test_steam_news_source import WaitingBody

OPERATION = UUID(int=905)


class Scheduler(SourceScheduler):
    def __init__(self) -> None:
        super().__init__()
        self.works: list[SourceWork] = []

    def turn(self, work: SourceWork) -> AbstractAsyncContextManager[None]:
        self.works.append(work)
        return super().turn(work)


class Probe:
    def __init__(self) -> None:
        self.plan = plan(sources=(source(), source(1)))
        self.scheduler = Scheduler()
        self.gate = SourceAcquisitionGate(scheduler=self.scheduler)
        self.states: dict[str, str] = {}
        self.observations: list[CollectionObservation] = []
        self.requests: list[httpx.Request] = []
        self.now = NOW
        self.denied = False
        self.deny_after_dispatch = False
        self.fail_dispatch = False
        self.fail_observe = False
        self.fail_transport = False
        self.network_error = False
        self.status = 200
        self.stream: WaitingBody | None = None
        self.known_checks = 0

    def check(self) -> None:
        if self.denied:
            raise PermissionError("Current news authority revoked.")

    def require_dispatch(
        self, value: NewsExecutionPlan, operation: UUID, requested: PlannedNewsSource
    ) -> None:
        self.check()
        assert value == self.plan and operation == OPERATION
        assert requested in value.sources
        assert self.scheduler.state.providers == ("steam",)

    async def dispatched(
        self, value: NewsExecutionPlan, operation: UUID, requested: PlannedNewsSource
    ) -> None:
        self.require_dispatch(value, operation, requested)
        key = requested.request.subject_id
        if key in self.states:
            raise ResearchCostUnavailable()
        if self.fail_dispatch:
            raise ResearchCostUncertain()
        self.states[key] = "dispatched"
        if self.deny_after_dispatch:
            self.denied = True

    async def observed(
        self,
        value: NewsExecutionPlan,
        operation: UUID,
        requested: PlannedNewsSource,
        observation: CollectionObservation,
    ) -> None:
        assert value == self.plan and operation == OPERATION
        assert self.states[requested.request.subject_id] == "dispatched"
        self.observations.append(observation)
        if self.fail_observe:
            raise ResearchCostUncertain()
        self.states[requested.request.subject_id] = "settled"

    async def transport_failed(
        self,
        value: NewsExecutionPlan,
        operation: UUID,
        requested: PlannedNewsSource,
        reason: NewsTransportFailure,
    ) -> None:
        assert value == self.plan and operation == OPERATION
        assert requested.source_charge == "explicitly-included-no-incremental-charge"
        assert self.states[requested.request.subject_id] == "dispatched"
        assert reason in {"news_timeout", "news_upstream"}
        if self.fail_transport:
            raise ResearchCostUncertain()
        self.states[requested.request.subject_id] = "transport_failed"

    async def require_known(self) -> None:
        self.known_checks += 1
        if "dispatched" in self.states.values():
            raise ResearchCostUncertain()

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        assert self.scheduler.state.providers == ("steam",)
        if self.network_error:
            raise httpx.ConnectError("Synthetic transport failure")
        if self.stream is not None:
            return httpx.Response(
                200, stream=self.stream, headers={"content-type": "application/json"}
            )
        body = json.dumps(
            {"appnews": {"appid": int(request.url.params["appid"]), "newsitems": []}}
        ).encode()
        return httpx.Response(
            self.status, content=body, headers={"content-type": "application/json"}
        )

    def turns(self) -> NewsSourceTurns:
        return NewsSourceTurns(
            self.gate,
            self.plan,
            OPERATION,
            self,
            check=self.check,
            transport=httpx.MockTransport(self.handle),
            clock=lambda: self.now,
        )


def test_exact_source_turns_release_between_subjects_and_do_not_replay() -> None:
    async def scenario() -> None:
        probe = Probe()
        turns = probe.turns()
        for index, planned in enumerate(probe.plan.sources):
            result = await turns.acquire(planned)
            assert result.request == planned.request and result.items == ()
            assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0
            work = probe.scheduler.works[index]
            assert work.owner == probe.plan.owner_user_id
            assert work.request == uuid5(OPERATION, f"news:{probe.plan.sha256}:{index}")
            assert work.provider == "steam" and work.purpose == "report"
            assert work.operation == OPERATION and work.step == f"news-{index}"
            assert work.service_seconds == 8
            assert work.deadline - asyncio.get_running_loop().time() <= 98
            with pytest.raises(ResearchCostUnavailable):
                await turns.acquire(planned)
        assert len(probe.requests) == len(probe.observations) == 2
        assert probe.states == {"target": "settled", "subject-1": "settled"}
        assert probe.known_checks == 2

    asyncio.run(scenario())


@pytest.mark.parametrize("case", ["unscheduled", "operation", "real_transport"])
def test_no_legacy_gate_or_unbound_synthetic_transport(case: str) -> None:
    probe = Probe()
    with pytest.raises((ResearchCostUnavailable, ValueError)):
        NewsSourceTurns(
            SourceAcquisitionGate() if case == "unscheduled" else probe.gate,
            probe.plan,
            UUID(int=0) if case == "operation" else OPERATION,
            probe,
            check=probe.check,
            transport=None
            if case == "real_transport"
            else httpx.MockTransport(probe.handle),
        )
    assert not probe.requests


def test_unplanned_subject_does_not_enter_the_scheduler() -> None:
    async def scenario() -> None:
        probe = Probe()
        with pytest.raises(ResearchCostUnavailable):
            await probe.turns().acquire(source(2))
        assert not probe.scheduler.works and not probe.requests

    asyncio.run(scenario())


@pytest.mark.parametrize("status", [404, 429, 503])
def test_known_ordinary_failure_keeps_later_independent_source_usable(
    status: int,
) -> None:
    async def scenario() -> None:
        probe = Probe()
        turns = probe.turns()
        probe.status = status
        with pytest.raises(SteamNewsSourceError):
            await turns.acquire(probe.plan.sources[0])
        probe.status = 200
        assert (await turns.acquire(probe.plan.sources[1])).items == ()
        assert len(probe.requests) == 2
        assert set(probe.states.values()) == {"settled"}
        with pytest.raises(ResearchCostUnavailable):
            await turns.acquire(probe.plan.sources[0])

    asyncio.run(scenario())


@pytest.mark.parametrize("status", [400, 401, 403])
def test_permission_or_request_rejection_stops_remaining_dispatch(status: int) -> None:
    async def scenario() -> None:
        probe = Probe()
        probe.status = status
        turns = probe.turns()
        with pytest.raises(SteamNewsSourceError):
            await turns.acquire(probe.plan.sources[0])
        probe.status = 200
        with pytest.raises(ResearchCostUnavailable):
            await turns.acquire(probe.plan.sources[1])
        assert len(probe.requests) == 1 and probe.scheduler.state.active == 0

    asyncio.run(scenario())


@pytest.mark.parametrize("case", ["dispatch", "observe", "transport_ack"])
def test_unknown_accounting_stops_the_instance_without_refund_or_retry(
    case: str,
) -> None:
    async def scenario() -> None:
        probe = Probe()
        probe.fail_dispatch = case == "dispatch"
        probe.fail_observe = case == "observe"
        probe.network_error = probe.fail_transport = case == "transport_ack"
        turns = probe.turns()
        with pytest.raises(ResearchCostUncertain):
            await turns.acquire(probe.plan.sources[0])
        with pytest.raises(ResearchCostUnavailable):
            await turns.acquire(probe.plan.sources[1])
        assert len(probe.requests) == (0 if case == "dispatch" else 1)
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0
        if case != "dispatch":
            assert probe.states["target"] == "dispatched"

    asyncio.run(scenario())


def test_reconstructed_adapter_still_needs_durable_single_dispatch_fence() -> None:
    async def scenario() -> None:
        probe = Probe()
        await probe.turns().acquire(probe.plan.sources[0])
        with pytest.raises(ResearchCostUnavailable):
            await probe.turns().acquire(probe.plan.sources[0])
        assert len(probe.requests) == 1

    asyncio.run(scenario())


def test_revocation_after_dispatch_acknowledgement_prevents_http() -> None:
    async def scenario() -> None:
        probe = Probe()
        probe.deny_after_dispatch = True
        turns = probe.turns()
        with pytest.raises(PermissionError):
            await turns.acquire(probe.plan.sources[0])
        probe.denied = False
        with pytest.raises(ResearchCostUnavailable):
            await turns.acquire(probe.plan.sources[1])
        assert not probe.requests and probe.states == {"target": "dispatched"}

    asyncio.run(scenario())


def test_revocation_before_queue_entry_stops_without_source_side_effects() -> None:
    async def scenario() -> None:
        probe = Probe()
        turns = probe.turns()
        probe.denied = True
        with pytest.raises(PermissionError):
            await turns.acquire(probe.plan.sources[0])
        probe.denied = False
        with pytest.raises(ResearchCostUnavailable):
            await turns.acquire(probe.plan.sources[1])
        assert not probe.requests and not probe.scheduler.works and not probe.states

    asyncio.run(scenario())


def blocker(probe: Probe, provider: str = "steam") -> SourceWork:
    return SourceWork(
        UUID(int=908),
        UUID(int=909 if provider == "steam" else 910),
        "steam" if provider == "steam" else "wikidata",
        "report",
        asyncio.get_running_loop().time() + 20,
        10,
    )


def test_waiting_news_uses_no_turn_or_http_and_independent_provider_continues() -> None:
    async def scenario() -> None:
        probe = Probe()
        gate = probe.scheduler
        entered, release = asyncio.Event(), asyncio.Event()

        async def hold() -> None:
            entered.set()
            await release.wait()

        held = asyncio.create_task(gate.run(blocker(probe), hold))
        await entered.wait()
        turns = probe.turns()
        queued = asyncio.create_task(turns.acquire(probe.plan.sources[0]))
        await asyncio.sleep(0)
        assert gate.state.active == gate.state.waiting == 1
        assert not probe.states and not probe.requests

        async def independent() -> int:
            return 42

        assert await gate.run(blocker(probe, "wikidata"), independent) == 42
        release.set()
        await asyncio.gather(held, queued)
        assert len(probe.requests) == 1 and gate.state.active == gate.state.waiting == 0

    asyncio.run(scenario())


def test_queue_cancellation_never_dispatches_or_reenters() -> None:
    async def scenario() -> None:
        probe = Probe()
        turns = probe.turns()
        entered, release = asyncio.Event(), asyncio.Event()

        async def hold() -> None:
            entered.set()
            await release.wait()

        held = asyncio.create_task(probe.scheduler.run(blocker(probe), hold))
        await entered.wait()
        queued = asyncio.create_task(turns.acquire(probe.plan.sources[0]))
        await asyncio.sleep(0)
        assert probe.scheduler.state.waiting == 1
        queued.cancel()
        with pytest.raises(asyncio.CancelledError):
            await queued
        release.set()
        await held
        with pytest.raises(ResearchCostUnavailable):
            await turns.acquire(probe.plan.sources[1])
        assert not probe.requests and not probe.states
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0

    asyncio.run(scenario())


def test_stream_cancellation_preserves_observation_and_releases_turn() -> None:
    async def scenario() -> None:
        probe = Probe()
        probe.stream = WaitingBody()
        turns = probe.turns()
        task = asyncio.create_task(turns.acquire(probe.plan.sources[0]))
        await asyncio.wait_for(probe.stream.entered.wait(), 1)
        with pytest.raises(ResearchCostUnavailable):
            await turns.acquire(probe.plan.sources[1])
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert probe.stream.closed
        assert len(probe.observations) == 1
        assert probe.observations[0].received_bytes == 8192
        assert not probe.observations[0].body_complete
        assert probe.states == {"target": "settled"}
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0
        with pytest.raises(ResearchCostUnavailable):
            await turns.acquire(probe.plan.sources[1])

    asyncio.run(scenario())


def test_source_cutoff_keeps_later_service_and_model_time_reserved() -> None:
    async def scenario() -> None:
        probe = Probe()
        # Two sources reserve196 seconds before the model stage. At185, the
        # first cannot steal the second source's eight-second service allowance.
        probe.now = NOW + timedelta(seconds=185)
        turns = probe.turns()
        with pytest.raises(SourceWaitRejected, match="source_budget_insufficient"):
            await turns.acquire(probe.plan.sources[0])
        assert not probe.requests
        await turns.acquire(probe.plan.sources[1])
        assert len(probe.requests) == 1
        assert probe.scheduler.works[0].deadline < probe.scheduler.works[1].deadline

    asyncio.run(scenario())


def test_wall_clock_rollback_cannot_extend_frozen_collection_deadline() -> None:
    async def scenario() -> None:
        probe = Probe()
        probe.now = NOW + timedelta(seconds=150)
        turns = probe.turns()
        await turns.acquire(probe.plan.sources[0])
        first = probe.scheduler.works[0].deadline
        probe.now = NOW
        await turns.acquire(probe.plan.sources[1])
        assert probe.scheduler.works[1].deadline == first + 8
        assert len(probe.requests) == 2

    asyncio.run(scenario())


@pytest.mark.parametrize("blocked_index", [0, 1])
@pytest.mark.parametrize("timeout_owner", ["transport", "scheduler"])
def test_blocked_body_times_out_without_losing_other_news_subjects(
    blocked_index: int,
    timeout_owner: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Exercise each competing deadline independently. Native whole-worker proof
    # retains both real eight-second limits and PostgreSQL scheduling.
    module = (
        "sources.steam_news_source"
        if timeout_owner == "transport"
        else "services.news_source_turns"
    )
    monkeypatch.setattr(f"game_market_intel.{module}.NEWS_SECONDS", 0.05)

    async def scenario() -> None:
        probe = Probe()
        probe.plan = plan(sources=tuple(source(index) for index in range(3)))
        turns = probe.turns()
        stream = WaitingBody()
        retained = []
        for index, planned in enumerate(probe.plan.sources):
            probe.stream = stream if index == blocked_index else None
            if index == blocked_index:
                with pytest.raises(SteamNewsSourceError, match="news_timeout"):
                    await turns.acquire(planned)
                assert stream.entered.is_set() and stream.closed
                observed = probe.observations[-1]
                assert observed.status_code == 200 and not observed.body_complete
                assert observed.received_bytes == 8192
            else:
                retained.append(await turns.acquire(planned))
            assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0
        assert [item.request.subject_id for item in retained] == [
            row.request.subject_id
            for index, row in enumerate(probe.plan.sources)
            if index != blocked_index
        ]
        assert len(probe.requests) == len(probe.observations) == 3
        assert set(probe.states.values()) == {"settled"}
        with pytest.raises(ResearchCostUnavailable):
            await turns.acquire(probe.plan.sources[blocked_index])

    asyncio.run(scenario())


@pytest.mark.parametrize("blocked_index", [0, 1])
@pytest.mark.parametrize("timeout_owner", ["transport", "scheduler"])
def test_block_before_headers_preserves_no_response_and_other_source(
    blocked_index: int,
    timeout_owner: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = (
        "sources.steam_news_source"
        if timeout_owner == "transport"
        else "services.news_source_turns"
    )
    monkeypatch.setattr(f"game_market_intel.{module}.NEWS_SECONDS", 0.05)

    async def scenario() -> None:
        probe = Probe()
        entered, drained = asyncio.Event(), asyncio.Event()

        async def blocked(request: httpx.Request) -> httpx.Response:
            if int(request.url.params["appid"]) != (
                probe.plan.sources[blocked_index].request.steam_app_id
            ):
                return probe.handle(request)
            probe.requests.append(request)
            entered.set()
            try:
                await asyncio.Event().wait()
                raise AssertionError(
                    "Synthetic blocked transport unexpectedly resumed."
                )
            finally:
                drained.set()

        turns = NewsSourceTurns(
            probe.gate,
            probe.plan,
            OPERATION,
            probe,
            check=probe.check,
            transport=httpx.MockTransport(blocked),
            clock=lambda: probe.now,
        )
        for index, planned in enumerate(probe.plan.sources):
            if index == blocked_index:
                with pytest.raises(SteamNewsSourceError, match="news_timeout"):
                    await turns.acquire(planned)
            else:
                assert (await turns.acquire(planned)).request == planned.request
        assert entered.is_set() and drained.is_set()
        assert len(probe.requests) == 2 and len(probe.observations) == 1
        assert probe.states[probe.plan.sources[blocked_index].request.subject_id] == (
            "transport_failed"
        )
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0
        with pytest.raises(ResearchCostUnavailable):
            await turns.acquire(probe.plan.sources[blocked_index])

    asyncio.run(scenario())
