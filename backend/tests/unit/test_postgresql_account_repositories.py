from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, cast
from unittest.mock import MagicMock, Mock, create_autospec
from uuid import UUID, uuid4

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import (
    IntegrityError,
    InterfaceError,
    OperationalError,
    SQLAlchemyError,
)
from sqlalchemy.orm import Session

from game_market_intel.storage.account_records import (
    ApplicationSessionRecord,
    ExternalIdentityRecord,
    UserRecord,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceNotFoundError,
    PersistenceOperationError,
    PersistenceUnavailableError,
    PersistenceUnitOfWorkStateError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.account_models import (
    ApplicationSessionRow,
    ExternalIdentityRow,
    InvitationRow,
    UserRow,
)
from game_market_intel.storage.postgresql.account_repositories import (
    PostgresqlAccountRepository,
    PostgresqlApplicationSessionRepository,
    PostgresqlExternalIdentityRepository,
    PostgresqlInvitationRepository,
)
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)


class _SqlstateOrigin(Exception):
    def __init__(self, sqlstate: str) -> None:
        self.sqlstate = sqlstate
        super().__init__("private database detail")


def _session() -> MagicMock:
    return cast(MagicMock, create_autospec(Session, instance=True))


def _now() -> datetime:
    return datetime(2026, 8, 28, 12, tzinfo=UTC)


def _user_row() -> UserRow:
    now = _now()
    return UserRow(
        user_id=uuid4(),
        role="user",
        status="active",
        created_at=now,
        updated_at=now,
        deleted_at=None,
    )


def _identity_row(user_id: UUID) -> ExternalIdentityRow:
    now = _now()
    return ExternalIdentityRow(
        external_identity_id=uuid4(),
        user_id=user_id,
        issuer="synthetic-issuer",
        subject="synthetic-subject",
        normalized_email="synthetic@example.invalid",
        email_verified=True,
        created_at=now,
        last_seen_at=now,
    )


def _invitation_row() -> InvitationRow:
    now = _now()
    return InvitationRow(
        invitation_id=uuid4(),
        invited_email="synthetic@example.invalid",
        token_hash=b"i" * 32,
        created_at=now,
        expires_at=now + timedelta(days=1),
        consumed_at=None,
        consumed_by_user_id=None,
        revoked_at=None,
    )


def _application_session_row(user_id: UUID) -> ApplicationSessionRow:
    now = _now()
    return ApplicationSessionRow(
        session_id=uuid4(),
        user_id=user_id,
        session_token_hash=b"s" * 32,
        created_at=now,
        last_seen_at=now,
        idle_expires_at=now + timedelta(hours=1),
        absolute_expires_at=now + timedelta(hours=8),
        revoked_at=None,
        revocation_reason=None,
        rotation_counter=0,
        safe_client_metadata={"family": "synthetic"},
    )


def _compiled(statement: Any) -> str:
    return str(
        statement.compile(
            dialect=postgresql.dialect(),  # type: ignore[no-untyped-call]
            compile_kwargs={"literal_binds": False},
        )
    )


def test_add_stages_and_flushes_without_commit_or_rollback() -> None:
    session = _session()
    guard = Mock()
    now = _now()
    repository = PostgresqlAccountRepository(session, guard)
    record = UserRecord(uuid4(), "user", "active", now, now, None)

    repository.add(record)

    guard.assert_called_once_with()
    added = session.add.call_args.args[0]
    assert isinstance(added, UserRow)
    assert added.user_id == record.user_id
    session.flush.assert_called_once_with()
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


def test_active_guard_runs_before_any_session_access() -> None:
    session = _session()
    guard = Mock(side_effect=PersistenceUnitOfWorkStateError())
    repository = PostgresqlAccountRepository(session, guard)

    with pytest.raises(PersistenceUnitOfWorkStateError):
        repository.get(uuid4())

    assert session.mock_calls == []


@pytest.mark.parametrize("limit", (0, -1, 17, True))
def test_identity_limit_validation_precedes_database_access(limit: int) -> None:
    session = _session()
    repository = PostgresqlExternalIdentityRepository(session, Mock())
    with pytest.raises(PersistenceValidationError):
        repository.list_for_user(uuid4(), limit=limit)
    session.scalars.assert_not_called()


@pytest.mark.parametrize("limit", (0, -1, 101, True))
def test_session_limit_validation_precedes_database_access(limit: int) -> None:
    session = _session()
    repository = PostgresqlApplicationSessionRepository(session, Mock())
    with pytest.raises(PersistenceValidationError):
        repository.list_for_user(uuid4(), limit=limit)
    session.scalars.assert_not_called()


def test_list_queries_use_exact_limit_and_deterministic_order() -> None:
    session = _session()
    result = MagicMock()
    result.all.return_value = []
    session.scalars.return_value = result
    identity_repository = PostgresqlExternalIdentityRepository(session, Mock())
    session_repository = PostgresqlApplicationSessionRepository(session, Mock())

    assert identity_repository.list_for_user(uuid4(), limit=7) == ()
    identity_statement = session.scalars.call_args.args[0]
    identity_sql = _compiled(identity_statement)
    assert "created_at ASC" in identity_sql
    assert "external_identity_id ASC" in identity_sql
    assert identity_statement._limit_clause.value == 7

    assert session_repository.list_for_user(uuid4(), limit=9) == ()
    session_statement = session.scalars.call_args.args[0]
    session_sql = _compiled(session_statement)
    assert "created_at DESC" in session_sql
    assert "session_id ASC" in session_sql
    assert session_statement._limit_clause.value == 9


def test_pre_auth_lookups_do_not_lock_and_return_fresh_records() -> None:
    session = _session()
    user = _user_row()
    identity = _identity_row(user.user_id)
    session.scalar.return_value = identity
    repository = PostgresqlExternalIdentityRepository(session, Mock())

    first = repository.get_by_issuer_subject(identity.issuer, identity.subject)
    statement = session.scalar.call_args.args[0]
    second = repository.get_by_issuer_subject(identity.issuer, identity.subject)

    assert isinstance(first, ExternalIdentityRecord)
    assert isinstance(second, ExternalIdentityRecord)
    assert first is not second
    assert statement._for_update_arg is None
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


def test_session_projection_copies_json_and_never_returns_orm_row() -> None:
    session = _session()
    user = _user_row()
    row = _application_session_row(user.user_id)
    session.scalar.return_value = row
    repository = PostgresqlApplicationSessionRepository(session, Mock())

    record = repository.get_by_token_hash(row.session_token_hash)
    assert isinstance(record, ApplicationSessionRecord)
    assert not isinstance(record, ApplicationSessionRow)
    row.safe_client_metadata["family"] = "changed"
    assert record.safe_client_metadata["family"] == "synthetic"


def test_user_lifecycle_locks_and_preserves_identity_and_creation() -> None:
    session = _session()
    row = _user_row()
    session.scalar.return_value = row
    repository = PostgresqlAccountRepository(session, Mock())
    changed_at = row.created_at + timedelta(minutes=1)

    record = repository.update_lifecycle(
        row.user_id,
        role="operator_admin",
        status="disabled",
        updated_at=changed_at,
        deleted_at=None,
    )
    statement = session.scalar.call_args.args[0]

    assert record.user_id == row.user_id
    assert record.created_at == _now()
    assert record.updated_at == changed_at
    assert statement._for_update_arg is not None
    session.flush.assert_called_once_with()


def test_identity_update_is_owner_scoped_and_rejects_backward_time() -> None:
    session = _session()
    user = _user_row()
    row = _identity_row(user.user_id)
    session.scalar.return_value = row
    repository = PostgresqlExternalIdentityRepository(session, Mock())
    observed_at = row.last_seen_at + timedelta(minutes=1)

    record = repository.update_observation(
        row.external_identity_id,
        user_id=row.user_id,
        normalized_email=None,
        email_verified=False,
        last_seen_at=observed_at,
    )
    statement = session.scalar.call_args.args[0]
    assert record.issuer == "synthetic-issuer"
    assert record.subject == "synthetic-subject"
    assert "external_identity_id" in _compiled(statement)
    assert "user_id" in _compiled(statement)
    assert statement._for_update_arg is not None

    with pytest.raises(PersistenceConflictError):
        repository.update_observation(
            row.external_identity_id,
            user_id=row.user_id,
            normalized_email=None,
            email_verified=False,
            last_seen_at=observed_at - timedelta(minutes=1),
        )


def test_owner_mismatch_projects_as_not_found() -> None:
    session = _session()
    session.scalar.return_value = None
    identity_repository = PostgresqlExternalIdentityRepository(session, Mock())
    session_repository = PostgresqlApplicationSessionRepository(session, Mock())

    with pytest.raises(PersistenceNotFoundError):
        identity_repository.update_observation(
            uuid4(),
            user_id=uuid4(),
            normalized_email=None,
            email_verified=False,
            last_seen_at=_now(),
        )
    with pytest.raises(PersistenceNotFoundError):
        session_repository.revoke(
            uuid4(),
            user_id=uuid4(),
            revoked_at=_now(),
            revocation_reason=None,
        )


def test_invitation_terminal_transitions_are_idempotent_and_conflict_safe() -> None:
    session = _session()
    row = _invitation_row()
    session.scalar.return_value = row
    repository = PostgresqlInvitationRepository(session, Mock())
    user_id = uuid4()
    consumed_at = row.created_at + timedelta(minutes=1)

    first = repository.consume(
        row.invitation_id,
        consumed_by_user_id=user_id,
        consumed_at=consumed_at,
    )
    replay = repository.consume(
        row.invitation_id,
        consumed_by_user_id=user_id,
        consumed_at=consumed_at,
    )
    assert first == replay
    with pytest.raises(PersistenceConflictError):
        repository.consume(
            row.invitation_id,
            consumed_by_user_id=uuid4(),
            consumed_at=consumed_at,
        )
    with pytest.raises(PersistenceConflictError):
        repository.revoke(row.invitation_id, revoked_at=consumed_at)

    revoked_row = _invitation_row()
    session.scalar.return_value = revoked_row
    revoked_at = revoked_row.created_at + timedelta(minutes=1)
    revoked = repository.revoke(revoked_row.invitation_id, revoked_at=revoked_at)
    assert (
        repository.revoke(revoked_row.invitation_id, revoked_at=revoked_at) == revoked
    )
    with pytest.raises(PersistenceConflictError):
        repository.consume(
            revoked_row.invitation_id,
            consumed_by_user_id=user_id,
            consumed_at=revoked_at,
        )


def test_session_rotation_and_revocation_are_owner_scoped_and_idempotent() -> None:
    session = _session()
    user = _user_row()
    row = _application_session_row(user.user_id)
    session.scalar.return_value = row
    repository = PostgresqlApplicationSessionRepository(session, Mock())
    token_hash = b"n" * 32
    last_seen_at = row.created_at + timedelta(minutes=1)
    idle_expires_at = row.created_at + timedelta(hours=2)

    rotated = repository.rotate(
        row.session_id,
        user_id=row.user_id,
        expected_rotation_counter=0,
        new_session_token_hash=token_hash,
        last_seen_at=last_seen_at,
        idle_expires_at=idle_expires_at,
        safe_client_metadata={"family": "rotated"},
    )
    assert rotated.rotation_counter == 1
    assert rotated.absolute_expires_at == row.absolute_expires_at
    assert (
        repository.rotate(
            row.session_id,
            user_id=row.user_id,
            expected_rotation_counter=0,
            new_session_token_hash=token_hash,
            last_seen_at=last_seen_at,
            idle_expires_at=idle_expires_at,
            safe_client_metadata={"family": "rotated"},
        )
        == rotated
    )
    with pytest.raises(PersistenceConflictError):
        repository.rotate(
            row.session_id,
            user_id=row.user_id,
            expected_rotation_counter=0,
            new_session_token_hash=b"d" * 32,
            last_seen_at=last_seen_at,
            idle_expires_at=idle_expires_at,
            safe_client_metadata={"family": "rotated"},
        )

    revoked_at = row.created_at + timedelta(minutes=2)
    revoked = repository.revoke(
        row.session_id,
        user_id=row.user_id,
        revoked_at=revoked_at,
        revocation_reason="synthetic",
    )
    assert (
        repository.revoke(
            row.session_id,
            user_id=row.user_id,
            revoked_at=revoked_at,
            revocation_reason="synthetic",
        )
        == revoked
    )
    with pytest.raises(PersistenceConflictError):
        repository.rotate(
            row.session_id,
            user_id=row.user_id,
            expected_rotation_counter=1,
            new_session_token_hash=b"x" * 32,
            last_seen_at=last_seen_at,
            idle_expires_at=idle_expires_at,
            safe_client_metadata={},
        )


def test_sqlalchemy_failures_translate_without_private_detail() -> None:
    session = _session()
    session.scalar.side_effect = IntegrityError(
        "private SQL marker",
        {"private": "parameter marker"},
        _SqlstateOrigin("23505"),
    )
    repository = PostgresqlAccountRepository(session, Mock())

    with pytest.raises(PersistenceConflictError) as raised:
        repository.get(uuid4())
    assert "private" not in str(raised.value).lower()
    assert raised.value.__cause__ is None


@pytest.mark.parametrize(
    ("sqlstate", "expected"),
    (
        ("23505", PersistenceConflictError),
        ("23503", PersistenceValidationError),
        ("23514", PersistenceValidationError),
        ("23502", PersistenceValidationError),
        ("22001", PersistenceValidationError),
        ("22P02", PersistenceValidationError),
        ("22003", PersistenceValidationError),
        ("99999", PersistenceOperationError),
    ),
)
def test_sqlstate_translation_is_closed(
    sqlstate: str,
    expected: type[Exception],
) -> None:
    error = IntegrityError(None, None, _SqlstateOrigin(sqlstate))
    translated = translate_postgresql_error(error)
    assert isinstance(translated, expected)
    assert sqlstate not in str(translated)


def test_transport_failures_translate_to_unavailable() -> None:
    origin = _SqlstateOrigin("08006")
    errors: tuple[SQLAlchemyError, ...] = (
        OperationalError(None, None, origin),
        InterfaceError(None, None, origin),
    )
    assert all(
        isinstance(translate_postgresql_error(error), PersistenceUnavailableError)
        for error in errors
    )
