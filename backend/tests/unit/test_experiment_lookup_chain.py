"""SC150 lane two, from the first Steam permit to recoverable proposal inputs."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from functools import partial
from time import monotonic
from unittest.mock import MagicMock, Mock

import httpx
import pytest
from test_experiment_acquisition import Sources
from test_experiment_native_reader import fixture
from test_experiment_native_root import _sealed_lane, approve
from test_experiment_quote_timing import Threads

from game_market_intel.research_reports.joint_contract import JointStop, Stream
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    turn,
)
from game_market_intel.services import (
    experiment_acquisition,
    experiment_native_reader,
    experiment_supply,
)
from game_market_intel.services.experiment_bridge import Bridge, Worker
from game_market_intel.services.experiment_native_reader import PendingReader
from game_market_intel.services.experiment_native_root import _assemble
from game_market_intel.services.experiment_timing import Sample, Timing, monitor
from game_market_intel.sources.itad_prices import ItadPriceSource, ItadSourceError
from game_market_intel.storage.postgresql.evaluation_store import Method


@pytest.mark.parametrize("slow_every_call", (False, True))
@pytest.mark.parametrize("lease_seconds", (120, 180))
def test_fresh_lookup_chain(
    monkeypatch: pytest.MonkeyPatch, slow_every_call: bool, lease_seconds: int
) -> None:
    """Share one virtual clock across the scheduler, source, worker and receipts."""
    clocks: list[Sources] = []
    base, steam, _, _, slots, wires = fixture(monkeypatch, 2, clocks=clocks)
    reader = _sealed_lane(base, retry=True)
    link = reader.worker.bridge.registration.continuation
    assert link and link.lookup_retry
    path = link.paths[1]
    provider = clocks[0]
    start = provider.at
    origin = monotonic()
    authorized: list[int] = []
    observed: list[int] = []
    refreshed: list[int] = []
    saved: list[int] = []
    samples: list[Sample] = []
    active = 0

    def clock() -> float:
        return origin + (provider.at - start).total_seconds()

    def advance(ms: int) -> None:
        provider.at += timedelta(milliseconds=ms)

    for module in (experiment_acquisition, experiment_native_reader, experiment_supply):
        monkeypatch.setattr(module, "monotonic", clock)
    monkeypatch.setattr("game_market_intel.source_scheduling.monotonic", clock)
    monkeypatch.setattr(experiment_supply, "Timing", partial(Timing, clock=clock))
    monkeypatch.setattr(
        experiment_native_reader,
        "ItadPriceSource",
        partial(ItadPriceSource, clock=clock),
    )

    # Model Fresh._recheck's 15s cadence. The first snapshot is 3.5s old.
    # The 47 grant crosses the refresh point, and prices cross the next.
    prior = start - timedelta(milliseconds=3500)

    def recheck(worker: Worker) -> None:
        nonlocal prior
        assert worker.bridge.clock() == provider.at < worker.lease.until
        slot = 42 + len(slots)
        if provider.at - prior >= timedelta(seconds=15):
            prior = provider.at
            refreshed.append(slot)
            advance(3001)
        elif slow_every_call and active == 47 and slot == 48:
            # Same local cost on info even when no snapshot refresh is due.
            advance(3001)

    def approval(scope: object, method: str, target: object) -> bool:
        assert scope == reader.worker.bridge.approval.scope
        assert method == "authorized" and target == reader.worker.target
        with pytest.raises(RuntimeError):
            asyncio.get_running_loop()
        authorized.append(slots[-1])
        advance(125)
        return True

    factory = MagicMock()
    factory.return_value.__enter__.return_value.evaluation.apply.side_effect = approval
    bridge = replace(reader.worker.bridge, factory=factory)
    worker = replace(reader.worker, bridge=bridge)
    command = Bridge.apply

    def sql(self: Bridge, method: Method, *args: object) -> object:
        nonlocal active
        if method == "supply":
            advance(750 if active == 47 else 250)
        elif method == "source_result":
            observed.append(slots[-1])
            advance(500 if active == 47 else 125)
        elif method in ("source_save", "source_read"):
            if method == "source_save":
                saved.append(slots[-1])
            elif args[6] == 47 and 49 not in saved:
                return None
            advance(250)
        result = command(self, method, *args)
        if method == "turn":
            if args[-2] == "enter":
                first = args[-4]
                assert type(first) is int
                active = first
                assert type(args[-1]) is int and 0 < args[-1] <= 120_000
                _, duration = turn(path, first, lookup_retry=True)
                advance(500 if first == 47 else 125)
                return dict(outcome="running", remaining_ms=duration * 1000)
            active = 0
        if method == "renew":
            assert isinstance(result, dict)
            expiry = provider.at + timedelta(seconds=lease_seconds)
            result["until"] = expiry.isoformat()
        return result

    monkeypatch.setattr(Bridge, "apply", sql)
    monkeypatch.setattr(Bridge, "current", Mock())
    resources = reader.run.resources
    original = resources.transport_factory

    def transport(stream: Stream) -> httpx.MockTransport:
        assert original is not None
        local = original(stream)

        async def send(request: httpx.Request) -> httpx.Response:
            assert slots == authorized and len(wires) == len(slots) - 1
            if stream == "itad":
                cap = 10 if slots[-1] == 47 else 6
                assert request.extensions["timeout"]["read"] == cap
                advance(cap * 1000 - 10)
            else:
                advance(1500)
            return await local.handle_async_request(request)

        return httpx.MockTransport(send)

    run = replace(
        reader.run,
        worker=worker,
        executor=Threads(),
        resources=replace(resources, transport_factory=transport),
        recheck=recheck,
    )
    reader = replace(reader, run=run)

    async def acquire() -> None:
        monkeypatch.setattr(asyncio.get_running_loop(), "time", clock)
        if slow_every_call:
            with pytest.raises(ItadSourceError) as failure:
                await reader.root(steam)
            assert failure.value.category == "itad_timeout"
            return
        pair, quote = await reader.root(steam)
        assert (pair.captured - start).total_seconds() == pytest.approx(43.847)
        assert (provider.at - start).total_seconds() == pytest.approx(44.347)
        w = reader.worker
        trace = w.trace()
        grants = approve(steam, pair, quote, trace)
        data = _assemble(reader, trace, steam, pair, quote, grants)
        restored, prices = pending().root(steam)
        assert (restored, prices) == (pair, quote)
        assert _assemble(pending(), trace, steam, restored, prices, grants) == data

    def pending() -> PendingReader:
        w = reader.worker
        return PendingReader(
            w, reader.route, reader.parent, w.lease.until, reader.current
        )

    with monitor(samples.extend):
        asyncio.run(acquire())
    assert refreshed == [47, 49]
    expected = list(range(42, 49 if slow_every_call else 50))
    assert slots == authorized == observed == expected
    assert len(wires) == len(slots) == factory.call_count
    if slow_every_call:
        assert (49, "source_budget", 7250, "timeout") in samples
        assert any(
            i == 49 and p == "source_group" and outcome == "timeout"
            for i, p, _, outcome in samples
        )
        with pytest.raises(JointStop):
            pending().root(steam)
        assert saved == [42, 46] and len(slots) == len(wires) == 7
    else:
        assert saved == [42, 46, 49]
        assert (47, "source_recheck", 3001, "ok") in samples
        assert (49, "source_recheck", 3001, "ok") in samples
        assert (47, "network", 9990, "ok") in samples
        for slot in (48, 49):
            assert (slot, "network", 5990, "ok") in samples
