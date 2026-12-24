"""Source scheduling for an independently bound root and four review pages.

Use synthetic UTC and elapsed seconds only. The 4736 timings reproduce a
budget shortfall, not the unobserved cause of the original signing failure.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from tools.experiment_source_timing import (
    SourceObserver,
    SourceTiming,
    SourceTimingError,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)
SETUP = 32.110


def _bound(comparison: bool) -> SourceObserver:
    return SourceObserver(
        0,
        0.309,
        "d" * 64,
        lambda _: pytest.fail("Scheduling must not signal the controller."),
        lookup_retry=True,
        lookup_lease=True,
        strategy=comparison,
        reviews_only=comparison,
        cited_only=not comparison,
        cold=15.182,
        receipt_seconds=1.0,
    )


def _plan(
    reader: SourceObserver, *, grant: float = 99.5 - SETUP, window: float = 600
) -> SourceTiming:
    return reader.schedule(
        tick=SETUP,
        now=NOW,
        deadline=NOW + timedelta(seconds=window),
        authorized_until=NOW + timedelta(seconds=grant),
    )


@pytest.mark.parametrize("comparison", [False, True])
def test_bound_path_separates_connection_and_history(comparison: bool) -> None:
    reader = _bound(comparison)
    old = replace(reader, cold=None, receipt_seconds=None, cited_only=False)
    with pytest.raises(SourceTimingError) as failure:
        _plan(old)
    assert ("overlap" if comparison else "acquisition") in failure.value.reasons
    assert failure.value.timings["refresh"] == pytest.approx(SETUP + 2)

    plan = _plan(reader)
    assert plan.refresh_seconds == 24
    assert plan.seal_seconds == pytest.approx(SETUP + 17)
    assert plan.review_seconds == pytest.approx(37.705)
    assert plan.readback_seconds == pytest.approx(7.815)
    assert plan.timings["collection"] == (49 if comparison else 30)
    assert plan.timings["worker"] == plan.timings["acquisition"] == 180
    assert plan.timings["start_limit"] == 82
    assert plan.timings["connection"] == 99.5
    assert plan.timings["transaction"] == 60
    assert plan.timings["snapshot"] == 90
    assert plan.relay_delay == pytest.approx(15.89 if comparison else 0)
    if comparison:
        assert plan.fresh_delay == pytest.approx(50.555)
        assert plan.margins["overlap"] == pytest.approx(3)
        assert plan.margins["lease"] == pytest.approx(38.344)
    else:
        assert plan.fresh_delay is None
        assert plan.margins["lease"] == pytest.approx(64.159)
    assert plan.timings["wait"] == pytest.approx(97.39 if comparison else 81.5)
    assert min(plan.margins.values()) > 0
    assert plan.trigger_before > NOW + timedelta(seconds=4)
    stop = NOW + timedelta(seconds=180)
    for refreshed in (False, True):
        plan.require(
            NOW + timedelta(seconds=56),
            first=NOW,
            lease=stop,
            deadline=stop,
            refreshed=refreshed,
        )


@pytest.mark.parametrize("comparison", [False, True])
def test_4736_slow_receipt_in_each_transaction(comparison: bool) -> None:
    reader = replace(
        _bound(comparison),
        receipt_seconds=13.568,
        first_seconds=23.3,
        second_seconds=25.808,
    )
    with pytest.raises(SourceTimingError) as failure:
        _plan(reader)
    error = failure.value
    assert reader.scope not in str(error)
    assert error.timings["first"] == pytest.approx(23.84)
    assert error.timings["second"] == pytest.approx(26.408)
    assert error.timings["review"] == pytest.approx(57.063)
    assert error.timings["readback"] == pytest.approx(20.383)
    assert error.margins["review"] == pytest.approx(25.937)
    assert error.margins["first_transaction"] > 0
    assert error.margins["second_transaction"] > 0
    assert error.margins["snapshot"] > 0
    assert "review" not in error.reasons and "acquisition" in error.reasons
    if comparison:
        assert "cold_preparation" in error.reasons


def test_delayed_eligible_review_and_inclusive_read_times() -> None:
    reader = replace(_bound(True), rtt=0.35, receipt_seconds=4.5)
    plan = _plan(reader)
    assert plan.review_seconds == pytest.approx(41.45)
    assert plan.timings["wait"] == pytest.approx(86.24)
    assert plan.trigger_before > NOW + timedelta(seconds=14)
    # Supplied times include the lookup. Parallel cold starts and the
    # original 105-RTT floor do not add to this serial critical path.
    slower = _plan(replace(reader, first_seconds=17, second_seconds=19))
    assert slower.review_seconds == pytest.approx(17 + 19 + 7.25)
    assert slower.trigger_before < plan.trigger_before
    for update, reason in (
        (replace(reader, first_seconds=53), "first_transaction"),
        (replace(reader, second_seconds=53), "second_transaction"),
        (replace(reader, collection=85), "acquisition"),
        (replace(reader, dispatch=70), "lease"),
    ):
        with pytest.raises(SourceTimingError) as failure:
            _plan(update)
        assert reason in failure.value.reasons
        assert failure.value.margins[reason] <= 0


def test_expired_or_short_grants_never_restart_elapsed_clocks() -> None:
    reader = _bound(True)
    with pytest.raises(SourceTimingError, match="overlap"):
        _plan(reader, grant=25)
    with pytest.raises(SourceTimingError, match="launch") as failure:
        _plan(reader, window=140)
    assert "wall" in failure.value.reasons
    plan = _plan(reader)
    stop = NOW + timedelta(seconds=180)
    # A fresh review cannot move the original dispatch, lease or deadline.
    with pytest.raises(SourceTimingError) as failure:
        plan.require(
            NOW + timedelta(seconds=100),
            first=NOW,
            lease=NOW + timedelta(seconds=130),
            deadline=stop,
            refreshed=True,
        )
    assert set(failure.value.reasons) == {"lease", "acquisition", "window"}
    assert failure.value.timings["dispatch_age"] == 100
    with pytest.raises(SourceTimingError, match="future_dispatch"):
        plan.require(
            NOW,
            first=NOW + timedelta(microseconds=1),
            lease=stop,
            deadline=stop,
            refreshed=False,
        )


@pytest.mark.parametrize(
    ("setup", "rtt", "cold", "receipt", "previous_margin"),
    [
        (26.7947351, 0.3418696, 11.8146133, 11.3455351, -1.434),
        (25.7675391, 0.3360798, 11.1485628, 11.0279053, -0.295),
        (25.112, 0.323, 10.783, 11.047, 0.805),
    ],
)
def test_measured_review_budget_is_separate_from_transaction(
    setup: float, rtt: float, cold: float, receipt: float, previous_margin: float
) -> None:
    reader = replace(_bound(False), rtt=rtt, cold=cold, receipt_seconds=receipt)
    result = reader.schedule(
        tick=setup,
        now=NOW,
        deadline=NOW + timedelta(seconds=510),
        authorized_until=NOW + timedelta(seconds=99.5 - setup),
    )
    assert result.timings["review_budget"] == 90
    assert result.timings["transaction"] == 60
    assert result.margins["review"] == pytest.approx(previous_margin + 30, abs=0.001)
    assert result.margins["first_transaction"] == pytest.approx(
        60 - result.timings["first"] - 7
    )
    assert result.margins["second_transaction"] == pytest.approx(
        60 - result.timings["second"] - 7
    )


def test_comparison_still_needs_launch_and_handoff_time() -> None:
    setup = 25.2417225
    sample = replace(
        _bound(True), rtt=0.3117642, cold=10.6678853, receipt_seconds=11.4594599
    )

    def measured(reader: SourceObserver, elapsed: float) -> SourceTiming:
        return reader.schedule(
            tick=elapsed,
            now=NOW,
            deadline=NOW + timedelta(seconds=510),
            authorized_until=NOW + timedelta(seconds=99.5 - elapsed),
        )

    with pytest.raises(SourceTimingError) as failure:
        measured(sample, setup)
    error = failure.value
    assert set(error.reasons) == {"cold_preparation", "launch"}
    assert error.margins["launch"] == pytest.approx(-10.474, abs=0.001)
    # An isolated speedup removes elapsed work once, with the same cold start.
    assert sample.receipt_seconds is not None
    reduced = 5.0
    result = measured(
        replace(sample, receipt_seconds=sample.receipt_seconds - reduced),
        setup - reduced,
    )
    assert result.margins["cold_preparation"] > 0
    assert result.margins["launch"] > 0
    assert result.fresh_delay is not None and result.relay_delay > 0
    assert result.margins["review"] > 0


def test_partial_measurements_and_unbound_modes_are_refused() -> None:
    reader = _bound(False)
    for invalid, reason in (
        (replace(reader, cold=None), "missing_cold"),
        (replace(reader, cold=SETUP + 1), "cold"),
        (replace(reader, receipt_seconds=None), "receipt"),
        (replace(reader, receipt_seconds=float("nan")), "receipt"),
        (replace(reader, second_seconds=-0.1), "second"),
        (replace(reader, rtt=float("inf")), "rtt"),
        (replace(reader, lookup_lease=False), "bound_policy"),
        (replace(reader, cited_only=False), "bound_policy"),
        (replace(_bound(True), reviews_only=False), "bound_policy"),
        (replace(_bound(True), cited_only=True), "bound_policy"),
    ):
        with pytest.raises(SourceTimingError) as failure:
            _plan(invalid)
        assert failure.value.reasons == (reason,)
