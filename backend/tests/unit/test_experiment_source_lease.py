"""Exercise real second-lane scheduling after renewal with no external traffic."""

import asyncio
from datetime import timedelta
from time import monotonic

import pytest
from test_experiment_native_reader import fixture
from test_experiment_native_root import _sealed_lane

from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.storage.postgresql.evaluation_store import Method


@pytest.mark.parametrize(("first", "service"), ((43, 44), (47, 38), (52, 12), (54, 44)))
@pytest.mark.parametrize(
    ("seconds", "outer", "limit"),
    ((180, 179, 120), (120, 179, 119.5), (180, 55, 55)),
)
def test_fresh_lease_keeps_scheduler_and_parent_bounds(
    monkeypatch: pytest.MonkeyPatch,
    first: int,
    service: int,
    seconds: int,
    outer: int,
    limit: float,
) -> None:
    base, _, _, _, slots, wires = fixture(monkeypatch, 2)
    reader = _sealed_lane(base, retry=True)
    command = Bridge.apply
    generation = reader.worker.lease.fence

    def sql(self: Bridge, method: Method, *args: object) -> object:
        assert method == "renew"
        row = command(self, method, *args)
        assert isinstance(row, dict)
        row["until"] = (self.clock() + timedelta(seconds=seconds)).isoformat()
        return row

    now = monotonic()
    monkeypatch.setattr(Bridge, "apply", sql)
    monkeypatch.setattr(
        "game_market_intel.services.experiment_acquisition.monotonic", lambda: now
    )
    gate = asyncio.run(
        reader.run.reserve_turn(first, "a" * 64, lambda: None, now + outer)
    )
    assert gate.worker.lease.fence == generation + 1
    assert gate.deadline == now + limit
    assert gate._work.service_seconds == service
    assert not slots and not wires
