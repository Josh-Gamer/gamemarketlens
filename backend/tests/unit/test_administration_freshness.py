"""A timed menu projection does not replace the existing business guard."""

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from game_market_intel.administration_access import AdministrationAccessState

NOW = datetime(2026, 10, 27, tzinfo=UTC)


def state(**changes: object) -> AdministrationAccessState:
    return AdministrationAccessState.model_validate(
        dict(capabilities=("observe",), reauthenticated=True, **changes)
    )


def test_legacy_projection_does_not_invent_a_sensitive_lifetime() -> None:
    access = state()
    assert access.reauthenticated is True
    assert access.observed_at is None
    assert access.sensitive_expires_at is None


@pytest.mark.parametrize("remaining", [1, 299_999_999, 300_000_000])
def test_database_bound_deadline_preserves_exact_utc_precision(remaining: int) -> None:
    expires = NOW + timedelta(microseconds=remaining)
    access = state(observed_at=NOW, sensitive_expires_at=expires)
    assert access.sensitive_expires_at == expires


def test_expired_sensitive_access_still_allows_observation_projection() -> None:
    access = state(observed_at=NOW, sensitive_expires_at=None)
    assert access.reauthenticated is True


@pytest.mark.parametrize(
    "changes",
    [
        {"observed_at": None, "sensitive_expires_at": NOW},
        {"observed_at": NOW, "sensitive_expires_at": NOW},
        {"observed_at": NOW, "sensitive_expires_at": NOW - timedelta(seconds=1)},
        {
            "observed_at": NOW,
            "sensitive_expires_at": NOW + timedelta(minutes=5, microseconds=1),
        },
        {"observed_at": NOW.replace(tzinfo=None)},
        {
            "observed_at": NOW,
            "sensitive_expires_at": (NOW + timedelta(seconds=1)).replace(tzinfo=None),
        },
    ],
)
def test_invalid_deadline_is_not_silently_accepted(changes: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        state(**changes)


def test_unverified_identity_cannot_carry_a_sensitive_deadline() -> None:
    with pytest.raises(ValidationError):
        AdministrationAccessState(
            capabilities=("observe",),
            reauthenticated=False,
            observed_at=NOW,
            sensitive_expires_at=NOW + timedelta(seconds=1),
        )
