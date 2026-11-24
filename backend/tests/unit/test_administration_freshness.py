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


@pytest.mark.parametrize(
    ("covers_reads", "remaining"),
    [
        (False, 1),
        (False, 299_999_999),
        (False, 300_000_000),
        (True, 300_000_001),
        (True, 86_399_999_999),
        (True, 86_400_000_000),
    ],
)
def test_database_bound_deadline_preserves_exact_utc_precision(
    covers_reads: bool, remaining: int
) -> None:
    expires = NOW + timedelta(microseconds=remaining)
    access = state(
        confirmation_covers_reads=covers_reads,
        observed_at=NOW,
        sensitive_expires_at=expires,
    )
    assert access.sensitive_expires_at == expires


@pytest.mark.parametrize(("covers_reads", "minutes"), [(False, 5), (True, 24 * 60)])
def test_confirmation_rejects_one_microsecond_over_its_own_limit(
    covers_reads: bool, minutes: int
) -> None:
    with pytest.raises(ValidationError):
        state(
            confirmation_covers_reads=covers_reads,
            observed_at=NOW,
            sensitive_expires_at=NOW + timedelta(minutes=minutes, microseconds=1),
        )


def test_management_reads_require_a_server_bound_confirmation_deadline() -> None:
    expires = NOW + timedelta(hours=24)
    access = state(
        confirmation_covers_reads=True, observed_at=NOW, sensitive_expires_at=expires
    )
    assert access.sensitive_expires_at == expires
    with pytest.raises(ValidationError):
        state(confirmation_covers_reads=True, observed_at=NOW)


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
            "sensitive_expires_at": NOW + timedelta(hours=24, microseconds=1),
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
