"""Bounded source turns and original observations. No external transport."""

import asyncio
from dataclasses import replace
from datetime import timedelta
from time import monotonic
from unittest.mock import Mock
from uuid import uuid4

import pytest
from test_experiment_bridge import NOW, service

from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    CALLS,
    GROUPS,
)
from game_market_intel.services.experiment_bridge import Bridge, Lease, Worker
from game_market_intel.services.experiment_supervisor import dispatch
from game_market_intel.services.experiment_supply import Supply
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.source_scheduling import SourceWaitRejected, current_source_turn

HEAD = "a" * 64


def build(first: int) -> Supply:
    bridge, _, _ = service()
    ticket = Ticket(
        ticket=uuid4(),
        binding=HEAD,
        lane=1,
        opens=NOW,
        deadline=NOW + timedelta(hours=1),
        stopped=None,
    )
    worker = Worker(
        bridge,
        ticket,
        uuid4(),
        Lease(permit=uuid4(), fence=1, until=NOW + timedelta(seconds=60), head=HEAD),
    )
    return Supply(
        worker, HEAD, HEAD, first, InlineResearchReportExecutor(), monotonic() + 53
    )


def simulate(
    monkeypatch: pytest.MonkeyPatch, gate: Supply, fail: str = ""
) -> list[str]:
    records: list[str] = []

    def command(self: Bridge, method: str, *args: object) -> object:
        assert self == gate.worker.bridge
        assert args[:2] == gate.worker.target
        if method == "turn":
            records.append(str(args[-2]))
            if args[-2] == "enter":
                return dict(outcome="running", remaining_ms=10000)
            return dict(outcome="closed")
        records.append(method)
        if method == "supply":
            assert current_source_turn(self.approval.scope.owner) == args[6]
            assert args[-2] == gate.proof
        else:
            assert method == "source_result"
        if method == fail:
            raise TimeoutError
        return NOW

    monkeypatch.setattr(Bridge, "apply", command)
    return records


@pytest.mark.parametrize(("start", "end", "seconds"), GROUPS)
def test_all_groups_one_lease_and_no_replay(
    monkeypatch: pytest.MonkeyPatch, start: int, end: int, seconds: int
) -> None:
    gate = build(start)
    history = simulate(monkeypatch, gate)

    async def collect() -> int:
        assert gate._work.service_seconds == seconds
        for row in CALLS[start - 1 : end]:
            p = await gate.issue(row.stage, row.maximum)
            with pytest.raises(ValueError):
                await gate.issue(row.stage, row.maximum)
            with pytest.raises(ValueError):
                await gate.observe(replace(p, identity=uuid4()), 200, 0, True)
            with pytest.raises(ValueError):
                await gate.observe(p, 200, row.maximum + 1, True)
            assert await gate.observe(p, 200, row.maximum, True) == NOW
            with pytest.raises(ValueError):
                await gate.observe(p, 200, 0, True)
        return end

    assert asyncio.run(gate.run(collect)) == end
    with pytest.raises(ValueError):
        asyncio.run(gate.run(collect))
    assert history == ["enter"] + ["supply", "source_result"] * (end - start + 1) + [
        "finish"
    ]
    assert current_source_turn(gate.worker.bridge.approval.scope.owner) is None


@pytest.mark.parametrize("failure", ["supply", "source_result"])
def test_unknown_commit_stops_business(
    monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    gate = build(1)
    calls = simulate(monkeypatch, gate, failure)

    async def collect() -> None:
        with pytest.raises(TimeoutError):
            permit = await gate.issue("token", CALLS[0].maximum)
            await gate.observe(permit, 200, 26, True)
        for step in CALLS[:3]:
            with pytest.raises(ValueError):
                await gate.issue(step.stage, step.maximum)

    with pytest.raises(ValueError, match="Incomplete"):
        asyncio.run(gate.run(collect))
    assert calls.count(failure) == 1
    assert calls[-1] == "cancel"


def test_failed_validation_allows_only_revoke(monkeypatch: pytest.MonkeyPatch) -> None:
    gate = build(1)
    calls = simulate(monkeypatch, gate)

    async def collect() -> None:
        for step in CALLS[:2]:
            p = await gate.issue(step.stage, step.maximum)
            await gate.observe(p, 200 if step.stage == "token" else 403, 15, True)
        with pytest.raises(ValueError):
            await gate.issue("games", CALLS[2].maximum)
        p = await gate.issue("revoke", CALLS[3].maximum)
        await gate.observe(p, 200, 0, True)

    with pytest.raises(ValueError, match="Incomplete"):
        asyncio.run(gate.run(collect))
    assert calls == ["enter"] + ["supply", "source_result"] * 3 + ["cancel"]


def test_wrong_binding_phase_or_expiry_cannot_issue(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gate = build(1)
    calls = simulate(monkeypatch, gate)
    for invalid in (0, 2, 42):
        with pytest.raises(ValueError):
            replace(gate, first=invalid)
    with pytest.raises(ValueError):
        replace(gate, proof="b" * 64)
    with pytest.raises(SourceWaitRejected):
        asyncio.run(gate.issue("token", CALLS[0].maximum))

    async def never() -> None:
        raise AssertionError

    with pytest.raises(ValueError):
        asyncio.run(replace(gate, deadline=monotonic() + 70).run(never))
    assert not calls


def test_slow_authorization_stops_before_contact() -> None:
    worker = build(1).worker
    ticks = [NOW]
    worker = replace(worker, bridge=replace(worker.bridge, clock=lambda: ticks[0]))
    client = Mock()

    def slow() -> None:
        ticks[0] += timedelta(seconds=4)

    with pytest.raises(PermissionError, match="too slow"):
        dispatch(
            worker,
            client,
            Mock(),
            0,
            panel=None,
            check=slow,
            isolated=True,
            observed_until=NOW + timedelta(seconds=30),
        )
    client.assert_not_called()


def test_wrong_trace_order_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    w = build(1).worker
    row = dict(
        slot=1,
        scope=HEAD,
        permit=str(uuid4()),
        issued=NOW.isoformat(),
        observed=None,
        status=None,
        received=None,
        complete=False,
        cost_nano=None,
    )
    for invalid in ([row, row], [dict(row, slot=True)], [dict(row, slot=42)], [None]):
        monkeypatch.setattr(Bridge, "apply", lambda *args: invalid)
        with pytest.raises(ValueError):
            w.trace()
