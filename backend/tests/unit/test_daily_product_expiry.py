"""Lease expiry preserves unknown risk and refuses stale worker progression."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.daily_product_usage import PRODUCT_LEASE

if TYPE_CHECKING:
    from test_daily_product_invocation import binding
    from test_daily_product_usage import NOW, attempt, result_for, run_stages, usage
else:
    from tests.unit.test_daily_product_invocation import binding
    from tests.unit.test_daily_product_usage import (
        NOW,
        attempt,
        result_for,
        run_stages,
        usage,
    )


def test_unstarted_expiry_releases_only_daily_reservations() -> None:
    planned = attempt()
    expired = planned.expire_after_fencing(NOW + PRODUCT_LEASE)
    assert expired.closed_at == NOW + PRODUCT_LEASE and expired.result is None
    assert all(s.state == "cancelled" for s in expired.stages)
    totals = usage(expired)
    assert (
        totals.reserved_reports,
        totals.reserved_attempts,
        totals.paid_attempts,
        totals.spent_units,
        totals.held_units,
    ) == (0, 0, 0, 0, 0)
    assert expired.expire_after_fencing(NOW + PRODUCT_LEASE * 2) == expired


@pytest.mark.parametrize("invoked", [False, True])
def test_expiry_keeps_exact_claim_and_known_invocation_distinction(
    invoked: bool,
) -> None:
    claimed = attempt().claim_bound(binding(), NOW)
    if invoked:
        claimed = claimed.confirm_invocation(binding(), NOW + timedelta(seconds=1))
    closed = claimed.expire_after_fencing(NOW + PRODUCT_LEASE)
    selected = closed.stages[0]
    assert selected.state == ("uncertain" if invoked else "unconfirmed")
    assert selected.execution == binding() and selected.actual_units is None
    assert selected.dispatched_at == (NOW + timedelta(seconds=1) if invoked else None)
    assert usage(closed).paid_attempts == int(invoked)
    assert usage(closed).reserved_reports == usage(closed).reserved_attempts == 0
    assert closed.held_units == 10
    assert usage(closed, now=NOW + timedelta(days=1)).held_units == 0
    assert closed.held_units == 10


def test_stale_worker_cannot_claim_dispatch_or_publish_before_sweep() -> None:
    planned = attempt()
    with pytest.raises(ValueError, match="not ended"):
        planned.expire_after_fencing(NOW + PRODUCT_LEASE - timedelta(microseconds=1))
    for when in (NOW + PRODUCT_LEASE, NOW + PRODUCT_LEASE * 2):
        with pytest.raises(ValueError, match="lease"):
            planned.claim_bound(binding(), when)
        with pytest.raises(ValueError, match="lease"):
            planned.dispatch("extraction", when)
        complete = run_stages(planned)
        with pytest.raises(ValueError, match="lease"):
            complete.complete(result_for(complete), when)


def test_replay_keeps_a_previously_verified_success_after_lease() -> None:
    complete = run_stages(attempt())
    receipt = result_for(complete)
    complete = complete.bind_original(
        receipt.report_id, receipt.content_sha256, receipt.verified_at
    )
    saved = complete.complete(receipt, receipt.verified_at)
    assert saved.complete(receipt, NOW + PRODUCT_LEASE * 2) == saved
    with pytest.raises(ValueError, match="Successful"):
        saved.expire_after_fencing(NOW + PRODUCT_LEASE)
