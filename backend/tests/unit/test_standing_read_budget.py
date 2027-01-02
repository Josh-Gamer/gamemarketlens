"""The read allowance and the business and transaction cutoffs are independent."""

from datetime import UTC, datetime, timedelta

import pytest

from game_market_intel.api import bff_standing_exchange as web
from tools import (
    standing_control,
    standing_inventory,
    standing_observation,
    standing_offer,
    standing_read_budget,
    standing_render,
)
from tools.database_plan import Purpose
from tools.standing_read_budget import Headroom, read_until

_START = datetime(2026, 12, 31, 18, 30, 39, 143000, tzinfo=UTC)


def test_submission_and_observation_limits_agree() -> None:
    # Check the values actually loaded by each caller, including its private imports.
    assert vars(web)["WRITE_MARGIN"] == standing_read_budget.WRITE_MARGIN == 77
    assert (standing_render.SEND_SECONDS, standing_render.RESPONSE_SECONDS) == (8, 14)
    assert standing_inventory.SAMPLE_SECONDS == 30
    for module in (
        standing_render,
        standing_offer,
        standing_control,
        standing_inventory,
    ):
        limits = vars(module)["budget"]
        assert limits is standing_observation.budget
        assert limits(33) == limits(40) == (8, 14, 30)
        assert limits(34) == (16, 20, 60)
        assert limits(35) == limits(39) == (38, 46, 150)


def test_opening_read_caps_are_not_ordinary_read_or_source_caps() -> None:
    later = _START + timedelta(minutes=5)
    for cycle in (33, 34, 35, 39, 40):
        cap = timedelta(seconds=240 if cycle in (35, 39) else 180)
        assert standing_read_budget.first_ticket(cycle) == cap
        assert standing_read_budget.first_until(cycle, _START, later) == _START + cap
        earlier = _START + timedelta(seconds=92)
        assert standing_read_budget.first_until(cycle, _START, earlier) == earlier
        with pytest.raises(ValueError):
            standing_read_budget.first_until(cycle, _START, _START)
    with pytest.raises(ValueError):
        standing_read_budget.first_ticket(True)
    assert read_until(Purpose.READ, _START, later) == _START + timedelta(seconds=180)


def test_issue_at_most_180_seconds_only_for_new_standing_reads() -> None:
    assert read_until(Purpose.READ, _START, _START + timedelta(minutes=4)) == (
        _START + timedelta(minutes=3)
    )
    for seconds in (0.25, 100, 179.999999, 180):
        earlier = _START + timedelta(seconds=seconds)
        assert read_until(Purpose.READ, _START, earlier) == earlier
    with pytest.raises(ValueError):
        read_until(Purpose.READ, _START, _START)
    with pytest.raises(ValueError):
        read_until(Purpose.MIGRATE, _START, _START + timedelta(minutes=4))


@pytest.mark.parametrize("issued_ms", [0, 2232])
def test_both_operators_at_historical_ready_and_late_arrival(issued_ms: int) -> None:
    issued = _START + timedelta(milliseconds=issued_ms)
    ready = _START.replace(minute=31, second=29, microsecond=572617)
    old = (issued + timedelta(seconds=100) - ready).total_seconds()
    new = read_until(Purpose.READ, issued, issued + timedelta(hours=1)) - ready
    for left, fits in ((old, False), (new.total_seconds(), True)):
        kind, spare = Headroom(left, None, None, 400, 400).tightest(ready=True)
        assert kind == "ticket" and (spare > 0) is fits
        # End the previous transaction before waiting. Recheck the same
        # ticket after a late task and both independent verification cuts.
        cut = Headroom(left - 41.13, 40, 150, 400, 400)
        assert (cut.tightest()[1] > 0) is fits
        assert (Headroom(left - 41.14, None, 150, 400, 400).tightest()[1] > 0) is fits


def test_ready_and_execution_on_strict_boundaries() -> None:
    for left in (99.999999, 100, 100.000001):
        room = Headroom(left, None, None, 400, 400)
        assert (room.tightest(ready=True)[1] > 0) is (left > 100)
    assert Headroom(150, None, None, 165, 400).tightest(ready=True) == ("lease", 0)
    assert Headroom(176, None, None, 400, 164).tightest(ready=True) == (
        "authority",
        -1,
    )
    assert Headroom(12, 60, 150, 400, 400).tightest() == ("ticket", 0)
    assert Headroom(130, 12, 150, 400, 400).tightest() == ("transaction", 0)
    assert Headroom(130, 14, 77, 400, 400).tightest() == ("task", 0)
    for tx, task in ((70, None), (None, 180)):
        with pytest.raises(ValueError):
            Headroom(180, tx, task, 400, 400).tightest(ready=True)
    with pytest.raises(ValueError):
        Headroom(float("nan"), None, None, 400, 400).tightest()
