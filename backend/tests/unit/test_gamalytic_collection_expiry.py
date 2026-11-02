"""Only this collection's source clock may become an ordinary coverage gap."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import TYPE_CHECKING

import httpx
import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
)
from game_market_intel.sources.gamalytic_detail_source import GamalyticDetailSourceError

if TYPE_CHECKING:
    from test_gamalytic_collection import Probe
    from test_gamalytic_collection_receipt import NOW, receipt
else:
    from tests.unit.test_gamalytic_collection import Probe
    from tests.unit.test_gamalytic_collection_receipt import NOW, receipt

SECONDS = 0.05


def short_clock(probe: Probe) -> None:
    probe.binding = probe.binding.model_copy(
        update=dict(deadline_at=NOW + timedelta(seconds=SECONDS))
    )
    probe.receipt = receipt(probe.binding)


def test_source_timer_releases_only_the_unsent_waiting_reservation() -> None:
    class Waiting(Probe):
        @asynccontextmanager
        async def turn(self, value: GamalyticCollectionBinding) -> AsyncIterator[None]:
            assert value == self.binding
            self.events.append("queue")
            try:
                await asyncio.Event().wait()
                yield
            finally:
                self.seconds = SECONDS
                self.events.append("leave")

    probe = Waiting()
    short_clock(probe)
    assert asyncio.run(probe.collect()) is None
    assert probe.events == ["queue", "leave", "release"]
    assert probe.receipt.state == "released"
    assert probe.receipt.dispatched_request_units == 0
    assert probe.receipt.unavailable_request_units == 0


class SlowBody(httpx.AsyncByteStream):
    def __init__(self, probe: Probe) -> None:
        self.probe = probe

    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield b"x" * 8192
        self.probe.entered.set()
        try:
            await asyncio.Event().wait()
        finally:
            self.probe.seconds = max(self.probe.seconds, SECONDS)


@pytest.mark.parametrize("headers", [False, True])
def test_source_timer_preserves_response_presence_and_consumed_allowance(
    headers: bool,
) -> None:
    class Waiting(Probe):
        async def handle(self, request: httpx.Request) -> httpx.Response:  # type: ignore[override]
            self.events.append("http")
            assert self.receipt.state == "dispatched"
            if headers:
                return httpx.Response(
                    200,
                    headers={"content-type": "application/json"},
                    stream=SlowBody(self),
                )
            try:
                await asyncio.Event().wait()
            finally:
                self.seconds = SECONDS
            raise AssertionError("Synthetic stalled transport must be cancelled")

    probe = Waiting()
    short_clock(probe)
    assert asyncio.run(probe.collect()) is None
    assert probe.receipt.state == "settled"
    assert probe.receipt.dispatched_request_units == 1
    assert probe.receipt.spent_usd_nano == 0
    assert probe.events.count("http") == 1 and not probe.saved
    assert "release" not in probe.events
    observation = probe.receipt.observation
    if headers:
        assert observation is not None
        assert observation.status_code == 200 and not observation.body_complete
        assert observation.received_bytes == 8192
        assert probe.events.count("observe") == probe.events.count("fail") == 1
    else:
        assert observation is None and "observe" not in probe.events
        assert probe.events.count("transport_failed") == 1


@pytest.mark.parametrize("stage", ["dispatch", "observe", "publish"])
def test_source_timer_during_journal_acknowledgement_stays_uncertain(
    stage: str,
) -> None:
    probe = Probe()
    short_clock(probe)
    probe.hold_at = stage
    with pytest.raises(ResearchCostUncertain):
        asyncio.run(probe.collect())
    assert probe.receipt.state not in {"settled", "released"}
    assert probe.events.count(stage) == 1 and probe.events.count("http") <= 1
    assert not probe.saved and "release" not in probe.events
    assert "fail" not in probe.events and "transport_failed" not in probe.events


@pytest.mark.parametrize("status", [200, 400, 401, 403])
def test_headers_arriving_at_source_expiry_cannot_hide_a_permission_denial(
    status: int,
) -> None:
    class LateHeaders(Probe):
        def handle(self, request: httpx.Request) -> httpx.Response:
            response = super().handle(request)
            self.seconds = 100
            return response

    probe = LateHeaders()
    probe.status = status
    if status == 200:
        assert asyncio.run(probe.collect()) is None
        assert probe.receipt.state == "settled"
    else:
        with pytest.raises(GamalyticDetailSourceError) as error:
            asyncio.run(probe.collect())
        assert error.value.code == (
            "gamalytic_request_rejected" if status == 400 else "gamalytic_permission"
        )
        assert probe.receipt.state == "returned"
        assert probe.receipt.spent_usd_nano is None
        assert "fail" not in probe.events
    assert probe.receipt.observation is not None
    assert probe.receipt.observation.status_code == status
    assert probe.events.count("http") == probe.events.count("observe") == 1
    assert not probe.saved and "release" not in probe.events


def test_unrelated_timeout_is_not_the_source_clock() -> None:
    probe = Probe()
    probe.exit_error = TimeoutError("Synthetic unrelated dependency timeout")
    with pytest.raises(TimeoutError) as error:
        asyncio.run(probe.collect())
    assert error.value is probe.exit_error
    assert probe.receipt.state == "returned"
    assert not probe.saved and "fail" not in probe.events


def test_external_cancellation_at_clock_boundary_stays_cancelled() -> None:
    class Waiting(Probe):
        def handle(self, request: httpx.Request) -> httpx.Response:
            self.events.append("http")
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                stream=SlowBody(self),
            )

    async def run() -> None:
        probe = Waiting()
        task = asyncio.create_task(probe.collect())
        await asyncio.wait_for(probe.entered.wait(), timeout=1)
        # End this bound clock too; external cancellation is still not its timer.
        probe.seconds = 100
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert probe.receipt.state in {"dispatched", "returned"}
        assert probe.receipt.dispatched_request_units == 1
        assert not probe.saved and "fail" not in probe.events
        assert "release" not in probe.events and "transport_failed" not in probe.events

    asyncio.run(run())
