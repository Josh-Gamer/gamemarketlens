"""Versioned idle windows preserve predecessor deadlines and security bindings."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.current_session import (
    _classify_projection,
    _validate_projection,
    _validate_touch_result,
)
from game_market_intel.authentication.research_session_policy import (
    V1,
    V2,
    V3,
    admitted_idle,
    issuance_deadlines,
    recently_authenticated,
)
from game_market_intel.storage.auth import (
    CurrentApplicationSessionTouchResult,
    ExistingBindingSignInSessionResult,
)
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.auth_gateway import (
    PostgresqlAuthPersistenceGateway,
)
from game_market_intel.storage.postgresql.research_session_gateway import (
    issued_research_session,
)
from game_market_intel.storage.pre_auth import PreAuthApplicationSessionProjection

NOW = datetime(2030, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize("policy,minutes", [(V2, 30), (V3, 60)])
@pytest.mark.parametrize("delay", [0, 299, 1800, 3600, 14399, 14400])
def test_signed_authentication_still_caps_absolute_lifetime(
    policy: str, minutes: int, delay: int
) -> None:
    auth_time = int(NOW.timestamp()) - delay
    if delay == 14400:
        with pytest.raises(ValueError, match="authentication required"):
            issuance_deadlines(policy, NOW, auth_time)
        return
    idle, absolute = issuance_deadlines(policy, NOW, auth_time)
    assert absolute == NOW + timedelta(seconds=14400 - delay)
    assert idle == min(NOW + timedelta(minutes=minutes), absolute)
    assert recently_authenticated(auth_time, NOW) is (delay < 300)


@pytest.mark.parametrize("policy,minutes", [(V2, 30), (V3, 60)])
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_idle_expiration_precedes_activity_and_cannot_revive(
    policy: str, minutes: int, offset: int
) -> None:
    idle = NOW + timedelta(minutes=minutes)
    absolute = NOW + timedelta(hours=4)
    activity = idle + timedelta(microseconds=offset)
    if offset < 0:
        assert admitted_idle(
            idle=idle, deadline=absolute, activity_at=activity, policy=policy
        ) == activity + timedelta(minutes=minutes)
        assert (
            admitted_idle(
                idle=absolute,
                deadline=absolute,
                activity_at=absolute - timedelta(microseconds=1),
                policy=policy,
            )
            == absolute
        )
    else:
        with pytest.raises(ValueError, match="authentication required"):
            admitted_idle(
                idle=idle, deadline=absolute, activity_at=activity, policy=policy
            )


@pytest.mark.parametrize("policy,minutes", [(V2, 30), (V3, 60)])
def test_passive_projection_after_thirty_minutes_uses_stored_idle(
    policy: str, minutes: int
) -> None:
    idle, absolute = issuance_deadlines(policy, NOW, int(NOW.timestamp()))
    projection = _validate_projection(
        PreAuthApplicationSessionProjection(
            uuid4(),
            uuid4(),
            NOW,
            NOW,
            idle,
            absolute,
            None,
            "user",
            "active",
            NOW,
            None,
        ),
        NOW + timedelta(minutes=30),
    )
    assert _classify_projection(projection, NOW + timedelta(minutes=30)) == (
        None if minutes == 60 else "invalid_session"
    )
    assert _classify_projection(projection, idle) == "invalid_session"
    assert (
        _classify_projection(replace(projection, revoked_at=NOW), NOW)
        == "invalid_session"
    )
    result = CurrentApplicationSessionTouchResult(
        "available",
        projection.user_id,
        projection.session_id,
        NOW,
        idle,
        False,
        policy,
        NOW + timedelta(seconds=1),
    )
    assert _validate_touch_result(result, projection, NOW + timedelta(seconds=1)) == (
        NOW,
        idle,
    )
    # A response cannot add a longer window than its stored version permits.
    with pytest.raises(ValueError):
        _validate_touch_result(
            replace(result, idle_expires_at=idle + timedelta(seconds=2)),
            projection,
            NOW + timedelta(seconds=1),
        )
    authorization = BusinessSessionAuthorization(
        projection.user_id,
        projection.session_id,
        b"a" * 32,
        absolute,
        policy,
        idle,
    )
    assert authorization.admission_deadline == idle
    with pytest.raises(SessionAuthorizationRequired):
        _ = replace(authorization, idle_deadline=None).admission_deadline
    assert authorization != replace(authorization, policy_version=V1)


@pytest.mark.parametrize("policy", [V2, V3])
def test_issuance_checks_exact_selected_version_before_rebinding(policy: str) -> None:
    session = MagicMock(spec=Session)
    idle, absolute = issuance_deadlines(policy, NOW, int(NOW.timestamp()))
    result = ExistingBindingSignInSessionResult(
        "issued",
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
        NOW,
        NOW,
        idle,
        absolute,
        False,
    )
    basis = {
        "created_at": NOW.isoformat(),
        "idle_expires_at": idle.isoformat(),
        "absolute_expires_at": absolute.isoformat(),
        "policy_version": policy,
    }
    session.execute.return_value.scalar_one.side_effect = [basis, True]
    issued = issued_research_session(session, result, b"a" * 32, expected_policy=policy)
    assert issued.password_policy_applied
    assert issued.session_policy_version == policy
    assert issued.idle_expires_at == idle
    assert session.execute.call_count == 2

    session.reset_mock()
    session.execute.return_value.scalar_one.side_effect = [basis]
    other = V3 if policy == V2 else V2
    with pytest.raises(PersistenceValidationError):
        issued_research_session(session, result, b"a" * 32, expected_policy=other)
    assert session.execute.call_count == 1
    with pytest.raises(PersistenceValidationError):
        PostgresqlAuthPersistenceGateway(
            session, lambda: None, research_session_policy=policy
        )
