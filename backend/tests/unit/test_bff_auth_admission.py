from __future__ import annotations

from contextlib import ExitStack
from typing import Any, cast

import pytest

from game_market_intel.api.bff_auth_admission import (
    AuthAdmissionRejected,
    BffAuthAdmission,
)


@pytest.mark.parametrize("flow,limit", [("initiation", 10), ("callback", 60)])
def test_rolling_window_inclusive_expiry_and_consumed_failures(
    flow: str, limit: int
) -> None:
    now = [0.0]
    admission = BffAuthAdmission(lambda: now[0])
    for _ in range(limit):
        with admission.admit(cast(Any, flow)):
            pass
    with pytest.raises(AuthAdmissionRejected) as error:
        with admission.admit(cast(Any, flow)):
            raise AssertionError("Exceeded admission ran.")
    assert error.value.status == 429
    now[0] = 59.999
    with pytest.raises(AuthAdmissionRejected):
        with admission.admit(cast(Any, flow)):
            pass
    now[0] = 60.0
    with admission.admit(cast(Any, flow)):
        pass
    assert len(admission._buckets[cast(Any, flow)]) == 1


def test_four_shared_slots_no_queue_and_failure_release() -> None:
    admission = BffAuthAdmission(lambda: 0.0)
    with ExitStack() as stack:
        for flow in ("initiation", "callback", "initiation", "callback"):
            stack.enter_context(admission.admit(cast(Any, flow)))
        with pytest.raises(AuthAdmissionRejected) as error:
            with admission.admit("callback"):
                pass
        assert error.value.status == 429 and admission._active == 4
    assert admission._active == 0
    with pytest.raises(ValueError):
        with admission.admit("callback"):
            raise ValueError("synthetic failure")
    assert admission._active == 0 and len(admission._buckets["callback"]) == 3
    assert len(admission._buckets["initiation"]) == 2
    assert repr(admission) == "BffAuthAdmission()"


@pytest.mark.parametrize(
    "value", [float("nan"), float("inf"), -1.0, True, "1", None], ids=lambda _: "clock"
)
def test_clock_anomaly_latches_failure(value: object) -> None:
    admission = BffAuthAdmission(lambda: cast(float, value))
    with pytest.raises(AuthAdmissionRejected) as error:
        with admission.admit("initiation"):
            pass
    assert error.value.status == 503 and admission._active == 0
    assert not admission._buckets["initiation"] and admission._failed


def test_clock_backward_exception_and_unknown_flow_fail_closed() -> None:
    now = [1.0]
    admission = BffAuthAdmission(lambda: now[0])
    with admission.admit("callback"):
        pass
    now[0] = 0.0
    with pytest.raises(AuthAdmissionRejected):
        with admission.admit("callback"):
            pass
    now[0] = 61.0
    with pytest.raises(AuthAdmissionRejected):
        with admission.admit("initiation"):
            pass
    with pytest.raises(AuthAdmissionRejected):
        with BffAuthAdmission(lambda: 1.0).admit(cast(Any, "unknown")):
            pass


def test_buckets_are_independent_and_bounded() -> None:
    now = [0.0]
    admission = BffAuthAdmission(lambda: now[0])
    for _ in range(10):
        with admission.admit("initiation"):
            pass
    for _ in range(60):
        with admission.admit("callback"):
            pass
    for _ in range(100):
        with pytest.raises(AuthAdmissionRejected):
            with admission.admit("callback"):
                pass
    assert len(admission._buckets["callback"]) == 60
    assert len(admission._buckets["initiation"]) == 10
