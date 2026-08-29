from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import create_autospec
from uuid import uuid4

import pytest

from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.postgresql.account_repositories import (
    PostgresqlAccountRepository,
    PostgresqlApplicationSessionRepository,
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
    sessions = create_autospec(PostgresqlApplicationSessionRepository, instance=True)
    user_facade = PostgresqlAuthenticatedAccountRepository(owner_user_id, users)
    identity_facade = PostgresqlAuthenticatedExternalIdentityRepository(
        owner_user_id,
        identities,
    )
    session_facade = PostgresqlAuthenticatedApplicationSessionRepository(
        owner_user_id,
        sessions,
    )

    assert user_facade.get(other_user_id) is None
    assert identity_facade.list_for_user(other_user_id, limit=1) == ()
    assert session_facade.list_for_user(other_user_id, limit=1) == ()
    users.get.assert_not_called()
    identities.list_for_user.assert_not_called()
    sessions.list_for_user.assert_not_called()


def test_owner_mismatch_mutations_raise_not_found_without_underlying_access() -> None:
    owner_user_id = uuid4()
    other_user_id = uuid4()
    now = datetime.now(UTC)
    identities = create_autospec(PostgresqlExternalIdentityRepository, instance=True)
    sessions = create_autospec(PostgresqlApplicationSessionRepository, instance=True)
    identity_facade = PostgresqlAuthenticatedExternalIdentityRepository(
        owner_user_id,
        identities,
    )
    session_facade = PostgresqlAuthenticatedApplicationSessionRepository(
        owner_user_id,
        sessions,
    )

    with pytest.raises(PersistenceNotFoundError):
        identity_facade.update_observation(
            uuid4(),
            user_id=other_user_id,
            normalized_email=None,
            email_verified=False,
            last_seen_at=now,
        )
    with pytest.raises(PersistenceNotFoundError):
        session_facade.rotate(
            uuid4(),
            user_id=other_user_id,
            expected_rotation_counter=0,
            new_session_token_hash=b"x" * 32,
            last_seen_at=now,
            idle_expires_at=now + timedelta(hours=1),
            safe_client_metadata={},
        )
    with pytest.raises(PersistenceNotFoundError):
        session_facade.revoke(
            uuid4(),
            user_id=other_user_id,
            revoked_at=now,
            revocation_reason=None,
        )
    identities.update_observation.assert_not_called()
    sessions.rotate.assert_not_called()
    sessions.revoke.assert_not_called()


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
