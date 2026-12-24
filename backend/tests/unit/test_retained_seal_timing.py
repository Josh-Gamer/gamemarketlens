"""SC159 timing regressions. No transport, clocks or live material."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from tools.experiment_review_window import Pending, source_snapshot
from tools.experiment_source_timing import (
    SourceObserver,
    SourceTiming,
    SourceTimingError,
)

CHECKED = datetime(2026, 1, 1, tzinfo=UTC)
SETUP = 29.065


def _at(seconds: float) -> datetime:
    return CHECKED + timedelta(seconds=seconds)


def _observer() -> SourceObserver:
    return SourceObserver(
        0,
        0.319,
        "e" * 64,
        lambda _: pytest.fail("The schedule must not signal."),
        lookup_retry=True,
        lookup_lease=True,
        cited_only=True,
        cold=15.0,
        receipt_seconds=1.0,
        seal_ack_seconds=8.0,
    )


def _plan(observer: SourceObserver, *, deadline: float = 500) -> SourceTiming:
    return observer.schedule(
        tick=SETUP,
        now=CHECKED,
        deadline=_at(deadline),
        authorized_until=_at(99.5 - SETUP),
    )


@pytest.mark.parametrize("refreshed", [False, True])
def test_5274_same_origin_distinct_seal_deadline(refreshed: bool) -> None:
    # Reproduce the observed 136.064 s + 46.065 s budget overrun. The
    # component split is synthetic and does not identify the original error.
    observer = replace(_observer(), receipt_seconds=11.2)
    plan = _plan(observer)
    old = _plan(replace(observer, seal_ack_seconds=None))
    # Match the elapsed review in both forecasts. Only the service handoff
    # and cutoff differ. A late second observation is tested separately.
    old = replace(old, review_seconds=plan.review_seconds)
    preparation = 0 if refreshed else old.refresh_seconds
    seen = _at(136.064 - preparation - old.review_seconds - old.readback_seconds)
    with pytest.raises(SourceTimingError) as failure:
        old.require(
            seen, first=CHECKED, lease=_at(180), deadline=_at(300), refreshed=refreshed
        )
    assert failure.value.reasons == ("acquisition",)
    assert failure.value.margins["acquisition"] == pytest.approx(-2.129)
    assert plan.review_seconds == old.review_seconds >= 35
    assert plan.readback_seconds == old.readback_seconds
    assert plan.seal_ack_seconds == 8
    assert plan.timings["seal_limit"] == 240
    assert plan.timings["worker"] == plan.timings["acquisition"] == 180
    assert plan.timings["snapshot"] == 90
    assert plan.seal_seconds == pytest.approx(46.065 + 7 + 16 * 0.321)
    # The original lease covers notification and its guard, not the new
    # service's entire independent renewal and sealing period.
    plan.require(
        seen, first=CHECKED, lease=_at(152), deadline=_at(300), refreshed=refreshed
    )
    with pytest.raises(SourceTimingError) as failure:
        plan.require(
            seen,
            first=CHECKED,
            lease=_at(151.064),
            deadline=_at(200),
            refreshed=refreshed,
        )
    assert set(failure.value.reasons) == {"lease", "window"}
    assert failure.value.margins["lease"] == 0
    assert failure.value.margins["window"] == pytest.approx(
        200 - 136.064 - 8 - plan.seal_seconds
    )


@pytest.mark.parametrize("refreshed", [False, True])
@pytest.mark.parametrize("extra", [-1, 0, 1])
def test_second_pending_uses_observation_not_submission(
    refreshed: bool, extra: int
) -> None:
    plan = _plan(_observer())
    sample = _at(105) + timedelta(microseconds=extra)
    offset = plan.timings["second_observation"]
    preparation = 0 if refreshed else plan.refresh_seconds
    start = sample - timedelta(seconds=offset + preparation)
    pending = Pending(sample, _at(180), CHECKED)

    def forecast() -> None:
        plan.require(
            start,
            first=CHECKED,
            lease=pending.lease,
            deadline=_at(300),
            refreshed=refreshed,
        )

    def actual() -> None:
        pending.require(
            draft=False, deadline=_at(180), lookup_lease=True, acquisition_seconds=180
        )

    if extra < 0:
        # The second read completes after 105s. Its DB sample was still valid.
        forecast()
        actual()
        return
    with pytest.raises(SourceTimingError) as failure:
        forecast()
    assert failure.value.reasons == ("pending",)
    assert failure.value.margins["pending"] == -extra / 1_000_000
    with pytest.raises(TimeoutError, match="acquisition"):
        actual()


def test_5267_distinct_snapshots_and_final_margin() -> None:
    plan = _plan(replace(_observer(), first_seconds=27.453, second_seconds=27.404))
    costs = plan.timings
    assert (costs["first"], costs["baseline"], costs["second"]) == (28, 8, 28)
    assert costs["second_observation"] == pytest.approx(28 + 8 + 21 + 0.321)
    assert plan.review_seconds == pytest.approx(28 + 8 + 28 + costs["final"])
    assert plan.readback_seconds == 10
    assert plan.reader_seconds == 64 + 7
    assert plan.margins["pending"] == pytest.approx(
        105 - costs["ready_age"] - costs["second_observation"]
    )
    # 5267 first review began ~20.506s after checked. Each read has a
    # separate snapshot. The 35s is a minimum residual, not a waiting period.
    start = _at(20.506)
    second = start + timedelta(seconds=36)
    end = second + timedelta(seconds=28)
    lease = end + timedelta(seconds=35)
    initial = start + timedelta(seconds=90)
    fresh = second + timedelta(seconds=90)
    source_snapshot(start, initial, start + timedelta(seconds=28), lease)
    with pytest.raises(TimeoutError, match="review time"):
        source_snapshot(second, fresh, end, lease, previous=(start, initial))
    with pytest.raises(SourceTimingError) as failure:
        plan.require(
            start, first=CHECKED, lease=lease, deadline=_at(300), refreshed=True
        )
    assert failure.value.reasons == ("review_margin",)
    longer = lease + timedelta(microseconds=1)
    source_snapshot(second, fresh, end, longer, previous=(start, initial))
    plan.require(start, first=CHECKED, lease=longer, deadline=_at(300), refreshed=True)


def test_slow_second_observation_stops_before_invitation() -> None:
    with pytest.raises(SourceTimingError) as failure:
        _plan(replace(_observer(), second_seconds=40))
    assert failure.value.margins["pending"] < 0
    assert failure.value.timings["second_observation"] == pytest.approx(69.321)


def test_notification_keeps_original_acquisition_deadline() -> None:
    plan = _plan(_observer())
    observed = _at(180 - 7 - 8 - plan.review_seconds - plan.readback_seconds)
    with pytest.raises(SourceTimingError) as failure:
        plan.require(
            observed, first=CHECKED, lease=_at(210), deadline=_at(300), refreshed=True
        )
    assert set(failure.value.reasons) == {"pending", "review_margin", "acquisition"}
    assert failure.value.margins["acquisition"] == 0
    assert failure.value.margins["retained_seal"] > 0


def test_service_cannot_reset_the_original_seal_clock() -> None:
    plan = _plan(replace(_observer(), seal_service_seconds=95.0))
    assert plan.seal_seconds == pytest.approx(95 + 7 + plan.timings["seal_latency"])
    observed = _at(
        240 - plan.seal_seconds - 8 - plan.review_seconds - plan.readback_seconds
    )
    with pytest.raises(SourceTimingError) as failure:
        plan.require(
            observed, first=CHECKED, lease=_at(180), deadline=_at(300), refreshed=True
        )
    assert failure.value.reasons == ("retained_seal",)
    assert failure.value.margins["retained_seal"] == 0
    plan.require(
        observed - timedelta(microseconds=1),
        first=CHECKED,
        lease=_at(180),
        deadline=_at(300),
        refreshed=True,
    )


def test_cold_reconnect_and_latency_are_counted_once() -> None:
    normal = _plan(_observer())
    slow = _plan(replace(_observer(), cold=24, rtt=0.35))
    assert slow.seal_seconds > normal.seal_seconds
    assert slow.seal_seconds == pytest.approx(
        slow.timings["seal_reconnect"] + slow.timings["seal_latency"] + 7
    )
    with pytest.raises(SourceTimingError, match="launch"):
        _plan(_observer(), deadline=160)
    with pytest.raises(SourceTimingError, match="retained_seal"):
        _plan(replace(_observer(), seal_service_seconds=130))
    with pytest.raises(SourceTimingError, match="lease"):
        _plan(replace(_observer(), seal_ack_seconds=55))


@pytest.mark.parametrize("value", [False, 0, -1, float("nan"), float("inf")])
def test_invalid_reservation(value: float) -> None:
    observer = _observer()
    with pytest.raises(SourceTimingError, match="seal_ack"):
        _plan(replace(observer, seal_ack_seconds=value))
    with pytest.raises(SourceTimingError, match="seal_service"):
        _plan(replace(observer, seal_service_seconds=value))


def test_wrong_handoff_profile() -> None:
    observer = _observer()
    with pytest.raises(SourceTimingError, match="seal_policy"):
        _plan(replace(observer, seal_ack_seconds=None, seal_service_seconds=40))
    with pytest.raises(SourceTimingError, match="seal_policy"):
        _plan(replace(observer, strategy=True, reviews_only=True, cited_only=False))
