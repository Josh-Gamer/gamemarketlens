"""Offline provider and fee boundaries for ended, exhaustively checked jobs."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.research_reports.exhausted_model_recovery import (
    FollowupLease,
    FollowupResult,
    cancel_after_claim,
    inspect_followup,
    next_disposition,
)

if TYPE_CHECKING:
    import test_automatic_model_recovery as base
else:
    from tests.unit import test_automatic_model_recovery as base


def claim(action: str = "inspect", **changes: object) -> FollowupLease:
    original = base.lease()
    return FollowupLease.model_validate(
        {
            **original.model_dump(),
            "attempt": 4,
            "action": action,
            "owner_user_id": UUID(int=4),
            "product_request_id": UUID(int=5),
            "original_units": original.policy.reserve("extraction"),
            "previously_matched": False,
            "financial_conflict": False,
            **changes,
        }
    )


class Provider(base.Lookup):
    def __init__(self, value: object) -> None:
        super().__init__(value)
        self.cancels = 0

    def cancel_once(self, response_id: str, request_id: str, timeout: float) -> object:
        self.cancels += 1
        raise TimeoutError("synthetic dropped acknowledgement")


@pytest.mark.parametrize("issued", [0, 1, 2, 3])
def test_incomplete_schedule_never_requests_a_cancel_intent(issued: int) -> None:
    selected = claim(attempt=issued)
    provider = Provider(
        base.response() | {"status": "queued", "usage": None, "background": True}
    )
    result = inspect_followup(selected, provider, clock=lambda: base.NOW)

    def forbidden(*_: object) -> bool:
        pytest.fail("An incomplete schedule cannot reserve a cancellation.")

    assert not cancel_after_claim(
        selected, result, provider, forbidden, clock=lambda: base.NOW
    )
    assert provider.cancels == 0


@pytest.mark.parametrize(
    "status,background,should_send",
    [
        ("queued", True, True),
        ("queued", False, False),
        ("in_progress", True, False),
        ("completed", True, False),
        ("cancelled", True, False),
    ],
)
def test_cancellation_requires_latest_bound_queued_background_and_one_committed_intent(
    status: str, background: bool, should_send: bool
) -> None:
    selected = claim()
    raw = base.response() | {"status": status, "background": background, "usage": None}
    provider = Provider(raw)
    result = inspect_followup(selected, provider, clock=lambda: base.NOW)
    seen: set[UUID] = set()

    def grant(lease: FollowupLease, _: FollowupResult) -> bool:
        if lease.lease_id in seen:
            return False
        seen.add(lease.lease_id)
        return True

    for _ in range(2):
        cancel_after_claim(selected, result, provider, grant, clock=lambda: base.NOW)
    assert len(provider.calls) == 1
    assert provider.cancels == int(should_send)
    assert next_disposition(selected, result) == "manual"


def test_cancel_outcome_does_not_replace_independent_actual_usage() -> None:
    selected = claim("confirm")
    raw = base.response() | {"status": "cancelled"}
    result = inspect_followup(selected, Provider(raw), clock=lambda: base.NOW)
    assert next_disposition(selected, result) == "settle"
    assert (
        result.check.evidence is not None and result.check.evidence.amount_usd_nano > 0
    )


@pytest.mark.parametrize(
    "change,decision",
    [
        ({"usage": None}, "assess"),
        ({"usage": None, "service_tier": "priority"}, "financial_exception"),
        ({"usage": None, "model": "different"}, "financial_exception"),
        ({"usage": {"output_tokens": 10**9}}, "financial_exception"),
    ],
)
def test_final_read_keeps_unsupported_risk_separate(
    change: dict[str, object], decision: str
) -> None:
    selected = claim("final_read")
    raw = base.response() | {"status": "cancelled"} | change
    provider = Provider(raw)
    result = inspect_followup(selected, provider, clock=lambda: base.NOW)
    assert next_disposition(selected, result) == decision
    assert not cancel_after_claim(
        selected, result, provider, lambda *_: True, clock=lambda: base.NOW
    )
    assert len(provider.calls) == 1 and provider.cancels == 0


def test_prior_verified_binding_needed_if_final_read_has_no_new_evidence() -> None:
    for matched in (False, True):
        selected = claim("final_read", previously_matched=matched)
        result = inspect_followup(
            selected, Provider(TimeoutError()), clock=lambda: base.NOW
        )
        assert next_disposition(selected, result) == (
            "assess" if matched else "financial_exception"
        )
        assert result.check.evidence is None


def test_ended_lease_and_ambiguous_intent_commit_cannot_send_cancel() -> None:
    selected = claim()
    provider = Provider(
        base.response() | {"status": "queued", "usage": None, "background": True}
    )
    result = inspect_followup(selected, provider, clock=lambda: base.NOW)

    def unknown(_: FollowupLease, __: FollowupResult) -> bool:
        raise RuntimeError("commit unknown")

    with pytest.raises(RuntimeError, match="commit unknown"):
        cancel_after_claim(selected, result, provider, unknown, clock=lambda: base.NOW)
    assert not cancel_after_claim(
        selected, result, provider, unknown, clock=lambda: selected.expires_at
    )
    assert provider.cancels == 0
