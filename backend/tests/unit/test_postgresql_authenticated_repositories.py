from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import Mock, create_autospec
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from game_market_intel.storage.account_records import (
    AuthenticatedApplicationSessionSummary,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceNotFoundError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.account_repositories import (
    PostgresqlAccountRepository,
    PostgresqlExternalIdentityRepository,
)
from game_market_intel.storage.postgresql.authenticated_repositories import (
    PostgresqlAuthenticatedAccountRepository,
    PostgresqlAuthenticatedApplicationSessionRepository,
    PostgresqlAuthenticatedExternalIdentityRepository,
)


def test_owner_mismatch_returns_absence_without_underlying_access() -> None:
    owner_user_id = uuid4()
    other_user_id = uuid4()
    users = create_autospec(PostgresqlAccountRepository, instance=True)
    identities = create_autospec(PostgresqlExternalIdentityRepository, instance=True)
    session = create_autospec(Session, instance=True)
    active_guard = Mock()
    user_facade = PostgresqlAuthenticatedAccountRepository(owner_user_id, users)
    identity_facade = PostgresqlAuthenticatedExternalIdentityRepository(
        owner_user_id,
        identities,
    )
    session_facade = PostgresqlAuthenticatedApplicationSessionRepository(
        owner_user_id,
        session,
        active_guard,
    )

    assert user_facade.get(other_user_id) is None
    assert identity_facade.list_for_user(other_user_id, limit=1) == ()
    assert (
        session_facade.list_active_summaries(
            other_user_id,
            observed_at=datetime.now(UTC),
        )
        == ()
    )
    users.get.assert_not_called()
    identities.list_for_user.assert_not_called()
    active_guard.assert_called_once_with()
    session.execute.assert_not_called()


def test_owner_mismatch_mutation_surface_is_absent() -> None:
    owner_user_id = uuid4()
    other_user_id = uuid4()
    now = datetime.now(UTC)
    identities = create_autospec(PostgresqlExternalIdentityRepository, instance=True)
    identity_facade = PostgresqlAuthenticatedExternalIdentityRepository(
        owner_user_id,
        identities,
    )

    with pytest.raises(PersistenceNotFoundError):
        identity_facade.update_observation(
            uuid4(),
            user_id=other_user_id,
            normalized_email=None,
            email_verified=False,
            last_seen_at=now,
        )
    identities.update_observation.assert_not_called()
    assert not hasattr(PostgresqlAuthenticatedApplicationSessionRepository, "rotate")
    assert not hasattr(PostgresqlAuthenticatedApplicationSessionRepository, "revoke")
    assert not hasattr(
        PostgresqlAuthenticatedApplicationSessionRepository,
        "list_for_user",
    )


def test_matching_owner_delegates_explicit_user_and_arguments() -> None:
    owner_user_id = uuid4()
    identity_id = uuid4()
    now = datetime.now(UTC)
    identities = create_autospec(PostgresqlExternalIdentityRepository, instance=True)
    facade = PostgresqlAuthenticatedExternalIdentityRepository(
        owner_user_id,
        identities,
    )

    facade.list_for_user(owner_user_id, limit=4)
    facade.update_observation(
        identity_id,
        user_id=owner_user_id,
        normalized_email="bounded@example.invalid",
        email_verified=True,
        last_seen_at=now,
    )

    identities.list_for_user.assert_called_once_with(owner_user_id, limit=4)
    identities.update_observation.assert_called_once_with(
        identity_id,
        user_id=owner_user_id,
        normalized_email="bounded@example.invalid",
        email_verified=True,
        last_seen_at=now,
    )


def test_facade_representation_exposes_no_adapter_or_owner_detail() -> None:
    owner_user_id = uuid4()
    users = create_autospec(PostgresqlAccountRepository, instance=True)
    rendered = repr(PostgresqlAuthenticatedAccountRepository(owner_user_id, users))

    assert str(owner_user_id) not in rendered
    assert repr(users) not in rendered


def _summary_row(
    now: datetime,
    *,
    session_id: object | None = None,
) -> dict[str, object]:
    return {
        "session_id": uuid4() if session_id is None else session_id,
        "created_at": now - timedelta(days=1),
        "last_seen_at": now - timedelta(minutes=1),
        "idle_expires_at": now + timedelta(hours=1),
        "absolute_expires_at": now + timedelta(days=20),
        "client_kind": "browser",
        "browser_family": "chrome",
        "operating_system_family": "windows",
    }


def test_matching_owner_uses_one_dedicated_bounded_projection() -> None:
    owner_user_id = uuid4()
    observed_at = datetime(2026, 9, 1, 20, tzinfo=UTC)
    session = create_autospec(Session, instance=True)
    active_guard = Mock()
    row = _summary_row(observed_at)
    session.execute.return_value.scalar_one.return_value = None
    session.execute.return_value.mappings.return_value.all.return_value = [row]
    facade = PostgresqlAuthenticatedApplicationSessionRepository(
        owner_user_id,
        session,
        active_guard,
    )

    result = facade.list_active_summaries(owner_user_id, observed_at=observed_at)

    active_guard.assert_called_once_with()
    assert len(result) == 1
    assert isinstance(result[0], AuthenticatedApplicationSessionSummary)
    assert session.execute.call_count == 2
    assert str(session.execute.call_args_list[0].args[0]) == (
        "SELECT to_regprocedure('gmi.password_business_guard(uuid)')"
    )
    statement = session.execute.call_args.args[0]
    compiled = str(statement.compile(compile_kwargs={"literal_binds": True}))
    for token in (
        "application_sessions.session_id",
        "users.status = 'active'",
        "application_sessions.revoked_at IS NULL",
        "application_sessions.idle_expires_at >",
        "application_sessions.absolute_expires_at >",
        "application_sessions.last_seen_at DESC",
        "application_sessions.created_at DESC",
        "application_sessions.session_id ASC",
        "LIMIT 11",
    ):
        assert token in compiled
    assert "FOR UPDATE" not in compiled


@pytest.mark.parametrize(
    "mutate",
    (
        lambda row, now: row.update(session_id="not-a-uuid"),
        lambda row, now: row.update(client_kind="native"),
        lambda row, now: row.update(browser_family="netscape"),
        lambda row, now: row.update(operating_system_family="beos"),
        lambda row, now: row.update(last_seen_at=now + timedelta(seconds=1)),
        lambda row, now: row.update(idle_expires_at=now),
        lambda row, now: row.update(absolute_expires_at=now),
    ),
)
def test_summary_projection_fails_closed_on_invalid_rows(mutate: object) -> None:
    observed_at = datetime(2026, 9, 1, 20, tzinfo=UTC)
    row = _summary_row(observed_at)
    mutate(row, observed_at)  # type: ignore[operator]
    session = create_autospec(Session, instance=True)
    session.execute.return_value.scalar_one.return_value = None
    session.execute.return_value.mappings.return_value.all.return_value = [row]
    facade = PostgresqlAuthenticatedApplicationSessionRepository(
        uuid4(),
        session,
        Mock(),
    )
    with pytest.raises(PersistenceValidationError):
        facade.list_active_summaries(facade._owner_user_id, observed_at=observed_at)


@pytest.mark.parametrize("failure_point", ["guard", "projection"])
def test_limit_eleven_and_sql_errors_fail_closed(failure_point: str) -> None:
    observed_at = datetime(2026, 9, 1, 20, tzinfo=UTC)
    owner_user_id = uuid4()
    session = create_autospec(Session, instance=True)
    facade = PostgresqlAuthenticatedApplicationSessionRepository(
        owner_user_id,
        session,
        Mock(),
    )
    session.execute.return_value.mappings.return_value.all.return_value = [
        _summary_row(observed_at) for _ in range(11)
    ]
    session.execute.return_value.scalar_one.return_value = None
    with pytest.raises(PersistenceValidationError):
        facade.list_active_summaries(owner_user_id, observed_at=observed_at)
    error = OperationalError("private", {}, RuntimeError())
    session.execute.side_effect = (
        [error] if failure_point == "guard" else [session.execute.return_value, error]
    )
    with pytest.raises(PersistenceUnavailableError) as caught:
        facade.list_active_summaries(owner_user_id, observed_at=observed_at)
    assert "private" not in str(caught.value)
