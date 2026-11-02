"""Application quota values; no assumptions about live supplier billing/reset."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.gamalytic_allowance import (
    GamalyticAllowancePolicy,
    GamalyticAllowanceReservation,
)

NOW = datetime(2026, 10, 26, tzinfo=UTC)


def policy(**changes: Any) -> GamalyticAllowancePolicy:
    return GamalyticAllowancePolicy.model_validate(
        {
            "revision": 1,
            "enabled": False,
            "request_limit": 3,
            "authorization_reference": "synthetic-allowance",
            **changes,
        }
    )


def reservation(**changes: Any) -> GamalyticAllowanceReservation:
    return GamalyticAllowanceReservation.model_validate(
        {
            "operation_id": UUID(int=1),
            "owner_user_id": UUID(int=2),
            "attempt_id": UUID(int=3),
            "binding_sha256": "a" * 64,
            "allowance_sha256": "b" * 64,
            "state": "reserved",
            "revision": 1,
            "created_at": NOW,
            "updated_at": NOW,
            "dispatched_at": None,
            "closed_at": None,
            **changes,
        }
    )


def test_policy_has_no_arbitrary_expiry_or_implicit_activation() -> None:
    value = policy()
    assert not value.enabled
    assert value.window_seconds == 86400
    assert "expires_at" not in value.model_dump()
    restored = GamalyticAllowancePolicy.model_validate_json(value.model_dump_json())
    assert restored == value
    assert policy(revision=2).sha256 != value.sha256
    assert policy(enabled=True).sha256 != value.sha256


@pytest.mark.parametrize(
    "changes",
    [
        {"request_limit": 0},
        {"request_limit": 2501},
        {"request_limit": True},
        {"request_limit": 3.5},
        {"revision": 0},
        {"revision": 2147483648},
        {"revision": "1"},
        {"enabled": "true"},
        {"window_seconds": 3600},
        {"expires_at": NOW},
        {"supplier_billing_remaining": 2500},
    ],
)
def test_policy_rejects_invalid_or_invented_supplier_state(
    changes: dict[str, Any],
) -> None:
    with pytest.raises(ValidationError):
        policy(**changes)


@pytest.mark.parametrize(
    "field", ["revision", "enabled", "request_limit", "authorization_reference"]
)
def test_required_policy_fields_are_not_defaulted(field: str) -> None:
    data = policy().model_dump()
    del data[field]
    with pytest.raises(ValidationError):
        GamalyticAllowancePolicy.model_validate(data)


@pytest.mark.parametrize("days", [0, 1, 30])
def test_unresolved_reservation_never_ages_out(days: int) -> None:
    assert reservation().occupies(NOW + timedelta(days=days))
    dispatched = reservation(state="dispatched", revision=2, dispatched_at=NOW)
    assert dispatched.occupies(NOW + timedelta(days=days))


@pytest.mark.parametrize("state,revision", [("denied", 1), ("released", 2)])
def test_unstarted_terminal_calls_do_not_occupy_allowance(
    state: str,
    revision: int,
) -> None:
    value = reservation(state=state, revision=revision, closed_at=NOW)
    assert not value.occupies(NOW)
    assert not value.occupies(NOW + timedelta(days=2))


def test_finished_usage_ages_from_completion_and_retains_audit() -> None:
    finished = NOW + timedelta(minutes=2)
    value = reservation(
        state="finished",
        revision=3,
        dispatched_at=NOW,
        updated_at=finished,
        closed_at=finished,
    )
    assert value.occupies(finished + timedelta(days=1, microseconds=-1))
    assert not value.occupies(finished + timedelta(days=1))
    encoded = value.model_dump_json()
    restored = GamalyticAllowanceReservation.model_validate_json(encoded)
    assert restored == value
    assert not restored.occupies(finished + timedelta(days=2))
    assert "occupies" not in value.model_dump()


@pytest.mark.parametrize(
    "changes",
    [
        {"operation_id": UUID(int=0)},
        {"owner_user_id": UUID(int=0)},
        {"attempt_id": UUID(int=0)},
        {"binding_sha256": "missing"},
        {"allowance_sha256": "missing"},
        {"state": "unknown"},
        {"state": "dispatched"},
        {"state": "finished", "revision": 3},
        {"state": "released", "revision": 2},
        {"revision": 2},
        {"dispatched_at": NOW},
        {"closed_at": NOW},
        {"updated_at": NOW + timedelta(seconds=1)},
        {
            "state": "denied",
            "updated_at": NOW + timedelta(seconds=1),
            "closed_at": NOW + timedelta(seconds=1),
        },
        {
            "state": "dispatched",
            "revision": 2,
            "dispatched_at": NOW,
            "updated_at": NOW + timedelta(seconds=1),
        },
        {"created_at": NOW + timedelta(seconds=1)},
        {"updated_at": NOW.replace(tzinfo=None)},
        {"spent_usd_nano": 0},
    ],
)
def test_inconsistent_or_fabricated_receipt_is_rejected(
    changes: dict[str, Any],
) -> None:
    with pytest.raises(ValidationError):
        reservation(**changes)


@pytest.mark.parametrize("field", ["state", "revision", "dispatched_at", "closed_at"])
def test_missing_stored_fields_are_not_treated_as_zero_usage(field: str) -> None:
    data = reservation().model_dump()
    del data[field]
    with pytest.raises(ValidationError):
        GamalyticAllowanceReservation.model_validate(data)


def test_readback_time_cannot_precede_stored_receipt() -> None:
    with pytest.raises(ValueError):
        reservation().occupies(NOW - timedelta(microseconds=1))
