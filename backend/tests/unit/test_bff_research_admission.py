"""Fixed local rolling windows, independent slots and fail-closed clock behavior."""

from __future__ import annotations

import math
from uuid import UUID

import pytest

from game_market_intel.api.bff_research_admission import (
    BffResearchAdmission,
    ResearchAdmissionRejected,
    ResearchFlow,
)


@pytest.mark.parametrize(("flow", "limit"), [("search", 30), ("generation", 10)])
def test_rolling_limit_counts_failed_admissions_and_expires_exactly(
    flow: ResearchFlow, limit: int
) -> None:
    now = [100.0]
    admission = BffResearchAdmission(lambda: now[0])
    for index in range(limit):
        with (
            pytest.raises(ValueError),
            admission.admit(flow, owner=UUID(int=index + 1)),
        ):
            raise ValueError("synthetic operation failure")
    with pytest.raises(ResearchAdmissionRejected) as rejected:
        with admission.admit(flow, owner=UUID(int=100)):
            pytest.fail("must reject without queuing")
    assert rejected.value.status == 429
    now[0] = 159.999
    with pytest.raises(ResearchAdmissionRejected):
        with admission.admit(flow, owner=UUID(int=100)):
            pytest.fail("window has not expired")
    now[0] = 160.0
    with admission.admit(flow, owner=UUID(int=100)):
        pass
    assert len(admission._buckets[flow]) == 1


def test_slots_are_separate_release_on_failure_and_bound_transient_identity() -> None:
    admission = BffResearchAdmission(lambda: 10.0)
    with admission.admit("search"):
        with admission.admit("generation", owner=UUID(int=1)):
            for flow in ("search", "generation"):
                with pytest.raises(ResearchAdmissionRejected) as rejected:
                    with admission.admit(flow, owner=UUID(int=2)):
                        pytest.fail("active slot must reject")
                assert rejected.value.status == 429
    assert admission._active == {"search": 0, "generation": 0, "control": 0}
    assert all(
        type(item) is float for bucket in admission._buckets.values() for item in bucket
    )
    assert not hasattr(admission, "__dict__")
    assert not admission._generation_owners
    assert list(admission._generation_recent) == [(10.0, UUID(int=1))]


@pytest.mark.parametrize("bad", [math.nan, math.inf, -1.0, 9.0, True, None, "10"])
def test_invalid_monotonic_is_permanently_closed(bad: object) -> None:
    values = iter((10.0, bad, 1000.0))
    admission = BffResearchAdmission(lambda: next(values))  # type: ignore[arg-type, return-value]
    with admission.admit("search"):
        pass
    for _ in range(2):
        with pytest.raises(ResearchAdmissionRejected) as rejected:
            with admission.admit("search"):
                pytest.fail("clock fault must latch")
        assert rejected.value.status == 503
