"""A failed heartbeat cannot extend authority; a proven owned end can close it."""

from copy import deepcopy
from datetime import datetime
from typing import Any

import pytest

from tools.verification.lease_receipt_interval import verify_interval


def stamp(second: int) -> str:
    return f"2026-11-12T12:00:{second:02d}+00:00"


def receipts() -> list[dict[str, Any]]:
    common = dict(
        worker_id="worker", request_id="request", fence=3, initial_expires_at=stamp(30)
    )
    return [
        dict(common, event="begin", at=stamp(5)),
        dict(
            common, event="returned", at=stamp(6), accepted=True, expires_at=stamp(36)
        ),
        dict(common, event="begin", at=stamp(16)),
        dict(
            common,
            event="unavailable",
            at=stamp(17),
            category="PersistenceUnavailableError",
        ),
    ]


def test_owned_end_does_not_require_a_redundant_post_terminal_renewal() -> None:
    result = verify_interval(receipts(), datetime.fromisoformat(stamp(20)))
    assert result == dict(
        accepted=1,
        recovered_failures=0,
        failures_followed_by_owned_end=1,
        end_margin_seconds=16,
    )


def test_later_confirmed_renewal_is_reported_separately() -> None:
    rows = receipts()
    begin, reply = deepcopy(rows[:2])
    begin["at"] = stamp(22)
    reply.update(at=stamp(23), expires_at=stamp(53))
    result = verify_interval(rows + [begin, reply], datetime.fromisoformat(stamp(40)))
    assert result["recovered_failures"] == 1
    assert result["failures_followed_by_owned_end"] == 0
    assert result["end_margin_seconds"] == 13


@pytest.mark.parametrize(
    "fault",
    [
        "expired_end",
        "late_failure",
        "end_before_failure",
        "wrong_worker",
        "wrong_fence",
        "wrong_request",
        "wrong_error",
        "missing_reply",
        "early_null",
        "late_renewal",
        "missing_expiry",
    ],
)
def test_uncertain_or_expired_authority_still_fails(fault: str) -> None:
    rows = receipts()
    end = stamp(20)
    if fault == "expired_end":
        end = stamp(36)
    elif fault == "late_failure":
        rows[-1]["at"] = stamp(36)
    elif fault == "end_before_failure":
        end = stamp(16)
    elif fault in {"wrong_worker", "wrong_fence", "wrong_request"}:
        field = {
            "wrong_worker": "worker_id",
            "wrong_fence": "fence",
            "wrong_request": "request_id",
        }[fault]
        rows[-1][field] = "different"
    elif fault == "wrong_error":
        rows[-1]["category"] = "PersistenceValidationError"
    elif fault == "missing_reply":
        rows.pop()
    elif fault == "early_null":
        rows[-1].update(event="returned", accepted=False, expires_at=None)
    elif fault == "late_renewal":
        rows[-2]["at"] = stamp(37)
        rows[-1].update(
            event="returned", at=stamp(38), accepted=True, expires_at=stamp(59)
        )
        end = stamp(40)
    elif fault == "missing_expiry":
        del rows[1]["expires_at"]
    with pytest.raises((AssertionError, KeyError)):
        verify_interval(rows, datetime.fromisoformat(end))
