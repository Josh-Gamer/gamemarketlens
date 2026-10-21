"""Reject unsafe job state and keep public polling free of execution authority."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.product_jobs import (
    ProductJobLease,
    ProductJobSnapshot,
    ProductQueueControl,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext

NOW = datetime(2026, 10, 18, 18, 0, tzinfo=UTC)
OWNER = UUID(int=1)
REQUEST = UUID(int=2)
WORKER = UUID(int=3)
DIGEST = "a" * 64
CONTEXT = ProductExecutionContext(OWNER, REQUEST, DIGEST)


def snapshot(**changes: object) -> ProductJobSnapshot:
    value: dict[str, object] = {
        "owner_user_id": OWNER,
        "request_id": REQUEST,
        "request_sha256": DIGEST,
        "command_sha256": "b" * 64,
        "quote_sha256": "c" * 64,
        "kind": "report",
        "state": "queued",
        "revision": 1,
        "fence": 0,
        "accepted_at": NOW,
        "wait_deadline": NOW + timedelta(minutes=30),
        "execution_seconds": 2580,
    }
    value.update(changes)
    return ProductJobSnapshot.model_validate(value)


def lease(**changes: object) -> ProductJobLease:
    value: dict[str, object] = {
        "owner_user_id": OWNER,
        "request_id": REQUEST,
        "request_sha256": DIGEST,
        "worker_id": WORKER,
        "fence": 1,
        "claimed_at": NOW,
        "expires_at": NOW + timedelta(seconds=30),
    }
    value.update(changes)
    return ProductJobLease.model_validate(value)


def test_waiting_does_not_consume_execution_clock_or_claim_success() -> None:
    waiting = snapshot()
    assert waiting.execution_started_at is None
    assert waiting.execution_deadline is None
    assert not waiting.terminal
    assert waiting.public_status()["state"] == "queued"
    started = NOW + timedelta(minutes=29)
    processing = snapshot(
        state="processing",
        fence=1,
        lease=lease(claimed_at=started, expires_at=started + timedelta(seconds=30)),
        execution_started_at=started,
        execution_deadline=started + timedelta(seconds=2580),
        phase="sources",
    )
    assert processing.execution_deadline is not None
    assert processing.execution_deadline > waiting.wait_deadline


@pytest.mark.parametrize(
    "changes",
    [
        {"state": "processing"},
        {"lease": lease()},
        {"state": "processing", "fence": 2, "lease": lease()},
        {"state": "processing", "fence": 1, "lease": lease(request_id=UUID(int=4))},
        {"state": "processing", "fence": 1, "lease": lease(owner_user_id=UUID(int=4))},
        {"state": "completed", "closed_at": NOW},
        {"state": "partial", "closed_at": NOW, "report_id": "report-123456abcdef"},
        {"state": "cancelled"},
        {"state": "recovering", "closed_at": NOW},
        {"closed_at": NOW},
        {"phase": "extraction"},
        {"execution_started_at": NOW},
        {"state": "failed", "closed_at": NOW - timedelta(seconds=1)},
        {"wait_deadline": NOW},
        {"cancellation_requested_at": NOW - timedelta(seconds=1)},
    ],
)
def test_invalid_rows_cannot_be_presented_as_valid_jobs(
    changes: dict[str, object],
) -> None:
    with pytest.raises((ValidationError, RuntimeError)):
        snapshot(**changes)


def test_requested_cancellation_does_not_pretend_remote_work_stopped() -> None:
    running = snapshot(
        state="processing", fence=1, lease=lease(), cancellation_requested_at=NOW
    )
    assert not running.terminal
    assert running.public_status()["state"] == "processing"
    recovering = snapshot(state="recovering", fence=2, cancellation_requested_at=NOW)
    assert not recovering.terminal
    assert recovering.lease is None
    assert recovering.public_status()["state"] == "recovering"


def test_reauthentication_preserves_wait_and_execution_intervals() -> None:
    started = NOW + timedelta(minutes=5)
    paused = snapshot(
        state="awaiting_auth",
        fence=2,
        execution_started_at=started,
        execution_deadline=started + timedelta(seconds=2580),
        phase="translation",
    )
    assert paused.wait_deadline == NOW + timedelta(minutes=30)
    changed = paused.model_dump()
    changed["execution_deadline"] = started + timedelta(seconds=2581)
    with pytest.raises(ValidationError):
        ProductJobSnapshot.model_validate(changed)
    changed = paused.model_dump()
    changed["state"] = "queued"
    with pytest.raises(ValidationError):
        ProductJobSnapshot.model_validate(changed)


def test_lease_requires_exact_owner_request_worker_and_finite_time() -> None:
    claim = lease()
    claim.require_current(CONTEXT, WORKER, NOW)
    for context, worker, observed in (
        (ProductExecutionContext(UUID(int=4), REQUEST, DIGEST), WORKER, NOW),
        (ProductExecutionContext(OWNER, UUID(int=4), DIGEST), WORKER, NOW),
        (ProductExecutionContext(OWNER, REQUEST, "d" * 64), WORKER, NOW),
        (CONTEXT, UUID(int=4), NOW),
        (CONTEXT, WORKER, NOW - timedelta(microseconds=1)),
        (CONTEXT, WORKER, claim.expires_at),
    ):
        with pytest.raises(ValueError):
            claim.require_current(context, worker, observed)


def test_public_status_is_not_an_execution_or_authorization_envelope() -> None:
    status = snapshot(state="processing", fence=1, lease=lease()).public_status()
    assert status["request_id"] == str(REQUEST)
    assert status["state"] == "processing"
    assert not {
        "owner_user_id",
        "request_sha256",
        "command_sha256",
        "quote_sha256",
        "fence",
        "lease",
        "worker_id",
        "session",
        "credential_digest",
    }.intersection(status)
    assert DIGEST not in repr(snapshot())
    assert str(OWNER) not in repr(lease())


def test_control_has_no_implicit_activation_or_model_slot_setting() -> None:
    with pytest.raises(ValidationError):
        ProductQueueControl.model_validate({})
    fields: dict[str, object] = {
        "revision": 1,
        "accepting": False,
        "claiming": False,
        "maximum_nonterminal": 50,
        "maximum_progress": 6,
        "accepted_per_minute": 20,
        "accepted_per_owner_minute": 3,
        "wait_seconds": 1800,
        "lease_seconds": 30,
        "recovery_batch": 10,
    }
    control = ProductQueueControl.model_validate(fields)
    assert not control.accepting and not control.claiming
    assert control.maximum_progress == 6
    assert "model_slots" not in ProductQueueControl.model_fields
    for extra in (
        {"maximum_progress": 51},
        {"accepted_per_owner_minute": 21},
        {"accepting": "false"},
        {"wait_seconds": 0},
        {"model_slots": 6},
    ):
        with pytest.raises(ValidationError):
            ProductQueueControl.model_validate(fields | extra)
