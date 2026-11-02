"""Mock-provider collection with actual binding and receipt transitions."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import TYPE_CHECKING

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
)
from game_market_intel.research_reports.gamalytic_collection_receipt import (
    GamalyticOrdinaryFailure,
    GamalyticQueueOmission,
    GamalyticTransportFailure,
)
from game_market_intel.services.gamalytic_collection import collect_gamalytic_detail
from game_market_intel.source_scheduling import SourceWaitRejected
from game_market_intel.sources.gamalytic_detail import GamalyticDetailSnapshot
from game_market_intel.sources.gamalytic_detail_source import GamalyticDetailSourceError

if TYPE_CHECKING:
    from test_gamalytic_collection_receipt import NOW, binding, current, receipt
else:
    from tests.unit.test_gamalytic_collection_receipt import (
        NOW,
        binding,
        current,
        receipt,
    )

BODY = b'{"steamId":"12345","name":"Fixture","itemType":"game","owners":12}'


class Probe:
    """Synthetic commit adapter, not database or production acceptance."""

    def __init__(self) -> None:
        self.binding = binding()
        self.receipt = receipt(self.binding)
        self.saved: list[GamalyticDetailSnapshot] = []
        self.events: list[str] = []
        self.error_at: str | None = None
        self.error: Exception = RuntimeError("Synthetic acknowledgement unknown")
        self.hold_at: str | None = None
        self.entered = asyncio.Event()
        self.queue_error: SourceWaitRejected | None = None
        self.exit_error: Exception | None = None
        self.authority_error = False
        self.revoke_after_queue = False
        self.seconds = 0.0
        self.http_error: httpx.HTTPError | None = None
        self.status = 200
        self.body = BODY

    def require_current(self) -> None:
        if self.authority_error:
            raise PermissionError("Synthetic authority revoked")
        current(self.binding, now=NOW + timedelta(seconds=self.seconds))

    async def _ack(self, name: str) -> None:
        self.events.append(name)
        if self.error_at == name:
            raise self.error
        if self.hold_at == name:
            self.entered.set()
            await asyncio.Event().wait()

    async def dispatch(self) -> None:
        await self._ack("dispatch")
        self.receipt = self.receipt.dispatch(
            self.binding, NOW + timedelta(seconds=self.seconds)
        )

    async def observe(self, observation: CollectionObservation) -> None:
        await self._ack("observe")
        self.receipt = self.receipt.observe(
            observation, NOW + timedelta(seconds=self.seconds)
        )

    async def publish(self, snapshot: GamalyticDetailSnapshot) -> None:
        await self._ack("publish")
        self.receipt = self.receipt.project(
            self.binding, snapshot, NOW + timedelta(seconds=self.seconds)
        )
        self.saved.append(snapshot)

    async def fail(self, reason: GamalyticOrdinaryFailure) -> None:
        await self._ack("fail")
        self.receipt = self.receipt.fail(
            self.binding, reason, NOW + timedelta(seconds=self.seconds)
        )

    async def transport_failed(self, reason: GamalyticTransportFailure) -> None:
        await self._ack("transport_failed")
        self.receipt = self.receipt.transport_failed(
            self.binding, reason, NOW + timedelta(seconds=self.seconds)
        )

    async def release(self, reason: GamalyticQueueOmission) -> None:
        await self._ack("release")
        self.receipt = self.receipt.release(
            self.binding, reason, NOW + timedelta(seconds=self.seconds)
        )

    @asynccontextmanager
    async def turn(self, value: GamalyticCollectionBinding) -> AsyncIterator[None]:
        assert value == self.binding
        self.events.append("queue")
        if self.queue_error:
            raise self.queue_error
        self.authority_error = self.revoke_after_queue
        try:
            yield
        finally:
            self.events.append("leave")
            if self.exit_error:
                raise self.exit_error

    def require_dispatch(self, value: GamalyticCollectionBinding) -> None:
        assert value == self.binding
        assert "queue" in self.events and "leave" not in self.events

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.events.append("http")
        assert self.receipt.state == "dispatched"
        if self.http_error:
            raise self.http_error
        return httpx.Response(
            self.status, content=self.body, headers={"content-type": "application/json"}
        )

    async def collect(self) -> GamalyticDetailSnapshot | None:
        return await collect_gamalytic_detail(
            self,
            turns=self,
            api_key=SecretStr("synthetic-not-a-key"),
            transport=httpx.MockTransport(self.handle),
            utc_clock=lambda: NOW + timedelta(seconds=self.seconds),
            monotonic=lambda: self.seconds,
        )


def test_success_waits_for_dispatch_observation_and_saved_projection() -> None:
    probe = Probe()
    result = asyncio.run(probe.collect())
    assert probe.events == ["queue", "dispatch", "http", "observe", "leave", "publish"]
    assert probe.saved == [result]
    assert probe.receipt.state == "settled"
    assert probe.receipt.dispatched_request_units == 1
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(probe.collect())
    assert probe.events.count("http") == 1


@pytest.mark.parametrize(
    "mode", ["unavailable", "rate", "upstream", "invalid", "timeout"]
)
def test_ordinary_failure_keeps_other_saved_results(mode: str) -> None:
    async def run() -> None:
        first, failed, last = Probe(), Probe(), Probe()
        if mode == "timeout":
            failed.http_error = httpx.ReadTimeout("Synthetic no-response timeout")
        elif mode == "invalid":
            failed.body = b"invalid"
        else:
            failed.status = {"unavailable": 404, "rate": 429, "upstream": 503}[mode]
        earlier = await first.collect()
        assert await failed.collect() is None
        later = await last.collect()
        assert earlier is not None and later is not None
        assert first.saved == [earlier] and last.saved == [later]
        assert not failed.saved
        assert failed.receipt.state == "settled"
        assert failed.receipt.dispatched_request_units == 1
        assert failed.events.count("http") == 1

    asyncio.run(run())


@pytest.mark.parametrize("status", [400, 401, 403])
def test_hard_request_or_permission_refusal_is_not_coverage_loss(status: int) -> None:
    probe = Probe()
    probe.status = status
    with pytest.raises(GamalyticDetailSourceError):
        asyncio.run(probe.collect())
    assert probe.receipt.state == "returned"
    assert probe.receipt.spent_usd_nano is None
    assert not probe.saved
    assert "fail" not in probe.events


@pytest.mark.parametrize(
    "stage", ["dispatch", "observe", "publish", "fail", "transport_failed", "release"]
)
def test_acknowledgement_failure_is_not_success_or_ordinary_omission(
    stage: str,
) -> None:
    probe = Probe()
    probe.error_at = stage
    if stage == "fail":
        probe.status = 503
    elif stage == "transport_failed":
        probe.http_error = httpx.ReadTimeout("Synthetic timeout")
    elif stage == "release":
        probe.queue_error = SourceWaitRejected("source_queue_full")
    with pytest.raises(RuntimeError) as failure:
        asyncio.run(probe.collect())
    assert failure.value is probe.error
    assert probe.receipt.state not in {"settled", "released"}
    assert not probe.saved
    assert probe.receipt.unavailable_request_units == 1
    assert probe.events.count("http") <= 1


@pytest.mark.parametrize("stage", ["dispatch", "observe", "publish"])
def test_journal_error_cannot_impersonate_supplier_failure(stage: str) -> None:
    probe = Probe()
    probe.error_at = stage
    probe.error = GamalyticDetailSourceError("gamalytic_timeout")
    with pytest.raises(ResearchCostUncertain):
        asyncio.run(probe.collect())
    assert not probe.saved
    assert "fail" not in probe.events


@pytest.mark.parametrize("stage", ["dispatch", "observe", "publish"])
def test_cancellation_keeps_unresolved_state_and_does_not_replay(stage: str) -> None:
    async def run() -> None:
        probe = Probe()
        probe.hold_at = stage
        task = asyncio.create_task(probe.collect())
        await asyncio.wait_for(probe.entered.wait(), timeout=1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert probe.receipt.state not in {"settled", "released"}
        assert not probe.saved
        assert probe.events.count("http") <= 1
        assert "release" not in probe.events
        assert probe.receipt.unavailable_request_units == 1

    asyncio.run(run())


def test_queue_full_is_unaccepted_and_does_not_dispatch() -> None:
    probe = Probe()
    probe.queue_error = SourceWaitRejected("source_queue_full")
    assert asyncio.run(probe.collect()) is None
    assert probe.events == ["queue", "release"]
    assert probe.receipt.state == "released"
    assert probe.receipt.unavailable_request_units == 0
    assert probe.receipt.dispatched_request_units == 0


def test_queue_fence_failure_does_not_release_as_congestion() -> None:
    probe = Probe()
    probe.queue_error = SourceWaitRejected("source_turn_inactive")
    with pytest.raises(SourceWaitRejected):
        asyncio.run(probe.collect())
    assert probe.receipt.state == "reserved"
    assert probe.events == ["queue"]


def test_queue_exit_failure_after_http_cannot_refund_request() -> None:
    probe = Probe()
    probe.exit_error = SourceWaitRejected("source_wait_expired")
    with pytest.raises(SourceWaitRejected):
        asyncio.run(probe.collect())
    assert probe.receipt.state == "returned"
    assert probe.receipt.dispatched_request_units == 1
    assert not probe.saved
    assert "release" not in probe.events


def test_revocation_after_queue_stops_before_dispatch() -> None:
    probe = Probe()
    probe.revoke_after_queue = True
    with pytest.raises(PermissionError):
        asyncio.run(probe.collect())
    assert probe.events == ["queue", "leave"]
    assert probe.receipt.state == "reserved"


def test_expired_original_window_does_not_open_another_request() -> None:
    probe = Probe()
    probe.seconds = 100
    with pytest.raises(TimeoutError):
        asyncio.run(probe.collect())
    assert not probe.events


def test_foreign_receipt_is_rejected_before_queue_entry() -> None:
    probe = Probe()
    probe.receipt = receipt(binding(request_sha256="f" * 64))
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(probe.collect())
    assert not probe.events


def test_scheduler_failure_cannot_become_a_supplier_omission() -> None:
    probe = Probe()
    probe.exit_error = GamalyticDetailSourceError("gamalytic_timeout")
    with pytest.raises(GamalyticDetailSourceError):
        asyncio.run(probe.collect())
    assert probe.receipt.state == "returned"
    assert "fail" not in probe.events
    assert not probe.saved


def test_current_authority_failure_cannot_become_a_queue_omission() -> None:
    class FailedAuthority(Probe):
        def require_current(self) -> None:
            raise SourceWaitRejected("source_queue_full")

    probe = FailedAuthority()
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(probe.collect())
    assert not probe.events
    assert probe.receipt.state == "reserved"


def test_expiry_after_save_keeps_evidence_without_releasing_a_late_result() -> None:
    class LateSave(Probe):
        async def publish(self, snapshot: GamalyticDetailSnapshot) -> None:
            await super().publish(snapshot)
            self.seconds = 100

    probe = LateSave()
    assert asyncio.run(probe.collect()) is None
    assert len(probe.saved) == 1
    assert probe.receipt.state == "settled"
    assert probe.receipt.dispatched_request_units == 1
    assert probe.events.count("http") == 1
