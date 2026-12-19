"""Only the precommitted physical contacts may join a continuation."""

import asyncio
from dataclasses import replace
from functools import partial
from time import monotonic

import pytest
from test_experiment_bridge import NOW
from test_experiment_prefix_decision import _case
from test_experiment_supply import build, simulate

from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    TURNS,
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
    route,
)
from game_market_intel.services.experiment_supply import Supply


def _gate(monkeypatch: pytest.MonkeyPatch, mapped: bool, lane: int) -> Supply:
    base = build(9)
    packet = _case(monkeypatch)[2].suffix.target
    grant = packet.continuation
    assert grant
    paths = (
        route(completed=True, mapped=False, references=3),
        route(completed=False, mapped=mapped, references=3),
    )
    registration = packet.model_copy(
        update={"continuation": grant.model_copy(update={"paths": paths})}
    )
    worker = replace(
        base.worker,
        bridge=replace(base.worker.bridge, registration=registration),
        ticket=base.worker.ticket.model_copy(update={"lane": lane}),
    )
    return replace(base, worker=worker, first=HISTORY if lane == 1 else 42)


@pytest.mark.parametrize("mapped", (False, True))
@pytest.mark.parametrize("lane", (1, 2))
def test_native_turn_lifecycle(
    monkeypatch: pytest.MonkeyPatch, mapped: bool, lane: int
) -> None:
    base = _gate(monkeypatch, mapped, lane)
    expected = route(completed=lane == 1, mapped=lane == 2 and mapped, references=3)
    visits: list[int] = []

    async def complete(gate: Supply, end: int) -> None:
        positions = tuple(range(gate.first, end + 1))
        for slot, call in zip(positions, contacts(positions), strict=True):
            permit = await gate.issue(call.stage, call.maximum)
            with pytest.raises(ValueError):
                await gate.issue(call.stage, call.maximum)
            assert await gate.observe(permit, 200, call.maximum, True) == NOW
            visits.append(slot)

    for first, last, seconds in TURNS:
        if first not in expected:
            with pytest.raises(ValueError):
                replace(base, first=first)
            continue
        gate = replace(base, first=first, deadline=monotonic() + 53)
        assert gate._work.service_seconds == seconds
        records = simulate(monkeypatch, gate)
        asyncio.run(gate.run(partial(complete, gate, last)))
        assert records == [
            "enter",
            *(["supply", "source_result"] * (last - first + 1)),
            "finish",
        ]
        with pytest.raises(ValueError):
            asyncio.run(gate.run(partial(complete, gate, last)))
    assert tuple(visits) == expected
    for invalid in (1, 17, 41, 44, 55, 68):
        with pytest.raises(ValueError):
            replace(base, first=invalid)
