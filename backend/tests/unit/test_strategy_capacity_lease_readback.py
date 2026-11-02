"""A terminal heartbeat rejection must not hide a genuine lease failure."""

from copy import deepcopy
from typing import Any

import pytest

from tools.verification.strategy_capacity_readback import verify_completed_lease


def evidence() -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    def stamp(second: int) -> str:
        return f"2026-10-29T12:00:{second:02d}+00:00"

    job = dict(
        request_id="one",
        state="completed",
        fence=2,
        worker_id=None,
        lease_expires_at=None,
        reservation_pending=False,
        closed_at=stamp(20),
    )
    events = [
        dict(request_id="one", action=action, occurred_at=stamp(at))
        for action, at in (("accepted", 0), ("claimed", 1), ("completed", 20))
    ]
    fields = dict(
        request_id="one",
        worker_id="worker",
        fence=1,
        forced=False,
        initial_expires_at=stamp(30),
    )
    rows = [
        dict(fields, event="begin", at=stamp(5)),
        dict(
            fields, event="returned", at=stamp(6), accepted=True, expires_at=stamp(36)
        ),
        dict(fields, event="begin", at=stamp(21)),
        dict(fields, event="returned", at=stamp(22), accepted=False, expires_at=None),
    ]
    return job, events, rows


@pytest.mark.parametrize("after_close", [False, True])
def test_completed_lease_accepts_only_proven_terminal_race(after_close: bool) -> None:
    job, events, rows = evidence()
    result = verify_completed_lease(job, events, rows if after_close else rows[:2])
    assert result["accepted_renewals"] == 1
    assert result["post_close_denials"] == int(after_close)
    assert result["completion_margin_seconds"] == 16


@pytest.mark.parametrize(
    "fault",
    [
        "early_denial",
        "expiry_gap",
        "expired_before_close",
        "renewed_after_close",
        "changed_worker",
        "changed_fence",
        "timeout",
        "missing_receipt",
        "second_claim",
        "partial",
        "retained_worker",
        "retained_risk",
        "missing_expiry",
        "wrong_terminal_time",
        "forced",
        "invalid_final_fence",
    ],
)
def test_completed_lease_rejects_unsafe_or_incomplete_evidence(fault: str) -> None:
    job, events, rows = deepcopy(evidence())
    if fault == "early_denial":
        rows[2]["at"] = rows[1]["at"]
    elif fault == "expiry_gap":
        rows[1]["at"] = rows[1]["expires_at"]
    elif fault == "expired_before_close":
        job["closed_at"] = rows[1]["expires_at"]
        events[-1]["occurred_at"] = job["closed_at"]
        rows = rows[:2]
    elif fault == "renewed_after_close":
        rows[-1].update(accepted=True, expires_at="2026-10-29T12:00:50+00:00")
    elif fault == "changed_worker":
        rows[-1]["worker_id"] = "another-worker"
    elif fault == "changed_fence":
        rows[-1]["fence"] = 2
    elif fault == "timeout":
        rows[-1]["event"] = "unavailable"
    elif fault == "missing_receipt":
        rows.pop()
    elif fault == "second_claim":
        events.insert(2, dict(events[1]))
    elif fault == "partial":
        job["state"] = "partial"
    elif fault == "retained_worker":
        job["worker_id"] = "worker"
    elif fault == "retained_risk":
        job["reservation_pending"] = True
    elif fault == "missing_expiry":
        del rows[0]["initial_expires_at"]
    elif fault == "wrong_terminal_time":
        events[-1]["occurred_at"] = rows[-1]["at"]
    elif fault == "forced":
        rows[0]["forced"] = True
    elif fault == "invalid_final_fence":
        job["fence"] = 3
    with pytest.raises((AssertionError, KeyError)):
        verify_completed_lease(job, events, rows)


def recovery_evidence() -> tuple[
    dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]
]:
    job, events, rows = evidence()
    job["closed_at"] = events[-1]["occurred_at"] = "2026-10-29T12:00:40+00:00"
    fields = {
        key: rows[0][key]
        for key in ("request_id", "worker_id", "fence", "forced", "initial_expires_at")
    }
    rows = rows[:2] + [
        dict(fields, event="begin", at="2026-10-29T12:00:31+00:00"),
        dict(
            fields,
            event="unavailable",
            at="2026-10-29T12:00:32+00:00",
            category="PersistenceUnavailableError",
        ),
        dict(fields, event="begin", at="2026-10-29T12:00:34+00:00"),
        dict(
            fields,
            event="returned",
            at="2026-10-29T12:00:35+00:00",
            accepted=True,
            expires_at="2026-10-29T12:00:55+00:00",
        ),
    ]
    return job, events, rows


def test_explicit_recovery_uses_last_confirmed_expiry_not_initial_claim() -> None:
    job, events, rows = recovery_evidence()
    with pytest.raises(AssertionError):
        verify_completed_lease(job, events, rows)
    result = verify_completed_lease(job, events, rows, allow_one_unavailable=True)
    assert result["accepted_renewals"] == 2
    assert result["unavailable_renewals"] == 1
    assert result["minimum_confirmed_margin_seconds"] == 1
    assert result["completion_margin_seconds"] == 15


@pytest.mark.parametrize(
    "fault", ["expired", "wrong_worker", "reclaimed", "second_failure", "wrong_error"]
)
def test_explicit_recovery_never_grants_unconfirmed_authority(fault: str) -> None:
    job, events, rows = recovery_evidence()
    if fault == "expired":
        rows[-1]["at"] = "2026-10-29T12:00:37+00:00"
    elif fault == "wrong_worker":
        rows[-1]["worker_id"] = "other-worker"
    elif fault == "reclaimed":
        events.insert(2, dict(events[1]))
    elif fault == "second_failure":
        rows[-1].update(event="unavailable", category="PersistenceUnavailableError")
    elif fault == "wrong_error":
        rows[3]["category"] = "PersistenceValidationError"
    with pytest.raises(AssertionError):
        verify_completed_lease(job, events, rows, allow_one_unavailable=True)
