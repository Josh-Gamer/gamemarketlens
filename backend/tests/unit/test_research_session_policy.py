"""Controlled clocks cover finite policy boundaries, activity and fixed identity."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.research_session_policy import (
    V1,
    V2,
    V3,
    V4,
    admitted_idle,
    issuance_deadlines,
    recently_authenticated,
)

NOW = datetime(2030, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize("clock_offset", [-60, 0, 60])
def test_remembered_device_expires_at_fixed_authentication_deadline(
    clock_offset: int,
) -> None:
    authenticated = NOW + timedelta(seconds=clock_offset)
    idle, end = issuance_deadlines(V4, NOW, int(authenticated.timestamp()))
    assert idle == end == min(NOW, authenticated) + timedelta(days=7)
    last_activity = end - timedelta(microseconds=1)
    assert (
        admitted_idle(idle=idle, deadline=end, activity_at=last_activity, policy=V4)
        == end
    )
    with pytest.raises(ValueError, match="authentication required"):
        admitted_idle(idle=idle, deadline=end, activity_at=end, policy=V4)
    assert issuance_deadlines(V3, NOW, int(NOW.timestamp())) == (
        NOW + timedelta(hours=1),
        NOW + timedelta(hours=4),
    )


@pytest.mark.parametrize("delay", [0, 1, 299, 300, 1799, 1800, 14399])
def test_issuance_uses_signed_auth_time_without_callback_restarting_absolute(
    delay: int,
) -> None:
    auth = int(NOW.timestamp()) - delay
    idle, deadline = issuance_deadlines(V2, NOW, auth)
    assert deadline == NOW + timedelta(seconds=14400 - delay)
    assert idle == min(NOW + timedelta(seconds=1800), deadline)


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_idle_boundary_precedes_extension(offset: int) -> None:
    idle, deadline = NOW + timedelta(minutes=30), NOW + timedelta(hours=4)
    activity = idle + timedelta(microseconds=offset)
    if offset < 0:
        assert admitted_idle(
            idle=idle, deadline=deadline, activity_at=activity
        ) == activity + timedelta(minutes=30)
    else:
        with pytest.raises(ValueError, match="authentication required"):
            admitted_idle(idle=idle, deadline=deadline, activity_at=activity)


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_absolute_boundary_never_moves(offset: int) -> None:
    deadline = NOW + timedelta(hours=4)
    activity = deadline + timedelta(microseconds=offset)
    if offset < 0:
        assert (
            admitted_idle(idle=deadline, deadline=deadline, activity_at=activity)
            == deadline
        )
    else:
        with pytest.raises(ValueError):
            admitted_idle(idle=deadline, deadline=deadline, activity_at=activity)


def test_activity_is_exact_despite_audit_coalescing_and_never_moves_back() -> None:
    idle, deadline = issuance_deadlines(V2, NOW, int(NOW.timestamp()))
    for seconds in (1, 61, 119, 241, 299, 301):
        idle = admitted_idle(
            idle=idle, deadline=deadline, activity_at=NOW + timedelta(seconds=seconds)
        )
        assert idle == NOW + timedelta(seconds=seconds + 1800)
    assert (
        admitted_idle(
            idle=idle, deadline=deadline, activity_at=NOW + timedelta(seconds=10)
        )
        == idle
    )


def test_v1_remains_300_seconds_and_expired_issuance_does_not_revive() -> None:
    assert issuance_deadlines(V1, NOW, int(NOW.timestamp()) - 10) == (
        NOW + timedelta(seconds=290),
        NOW + timedelta(seconds=290),
    )
    for policy, seconds in ((V1, 300), (V2, 14400)):
        with pytest.raises(ValueError):
            issuance_deadlines(policy, NOW, int(NOW.timestamp()) - seconds)


@pytest.mark.parametrize("bad", [True, False, "1893456000", 1.5, -1, 253402300800])
def test_authentication_time_is_an_exact_bounded_integer(bad: object) -> None:
    with pytest.raises(ValueError):
        issuance_deadlines(V2, NOW, bad)  # type: ignore[arg-type]
    assert not recently_authenticated(bad, NOW)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "age,expected", [(-1, False), (0, True), (299, True), (300, False), (301, False)]
)
def test_recent_auth_is_not_issuance_time(age: int, expected: bool) -> None:
    assert recently_authenticated(int(NOW.timestamp()) - age, NOW) is expected


def test_mutable_idle_preserves_identity_but_credentials_and_policy_do_not() -> None:
    original = BusinessSessionAuthorization(
        uuid4(),
        uuid4(),
        b"A" * 32,
        NOW + timedelta(hours=4),
        V2,
        NOW + timedelta(minutes=30),
    )
    advanced = replace(original, idle_deadline=NOW + timedelta(minutes=31))
    assert advanced == original
    assert advanced.admission_deadline > original.admission_deadline
    for changed in (
        replace(original, owner=uuid4()),
        replace(original, session=uuid4()),
        replace(original, credential_digest=b"B" * 32),
        replace(original, policy_version=V1),
        replace(original, deadline=NOW + timedelta(hours=3)),
    ):
        assert changed != original
    with pytest.raises(SessionAuthorizationRequired):
        _ = replace(original, idle_deadline=None).admission_deadline
