from __future__ import annotations

from typing import cast
from unittest.mock import MagicMock, Mock, create_autospec

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.storage.persistence_errors import (
    PersistenceUnavailableError,
    PersistenceUnitOfWorkStateError,
)
from game_market_intel.storage.postgresql.account_repositories import (
    PostgresqlAccountRepository,
    PostgresqlApplicationSessionRepository,
    PostgresqlExternalIdentityRepository,
    PostgresqlInvitationRepository,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlPersistenceUnitOfWork,
)
from game_market_intel.storage.unit_of_work import PersistenceUnitOfWork


def _dependencies() -> tuple[MagicMock, Mock, sessionmaker[Session]]:
    session = create_autospec(Session, instance=True)
    factory = Mock(return_value=session)
    return session, factory, cast(sessionmaker[Session], factory)


def _as_persistence_unit_of_work(
    unit_of_work: PersistenceUnitOfWork,
) -> PersistenceUnitOfWork:
    return unit_of_work


def test_implementation_satisfies_typed_unit_of_work_protocol() -> None:
    _session, _factory, typed_factory = _dependencies()
    unit_of_work = PostgresqlPersistenceUnitOfWork(typed_factory)

    assert _as_persistence_unit_of_work(unit_of_work) is unit_of_work


def test_construction_is_session_and_connection_lazy() -> None:
    _session, factory, typed_factory = _dependencies()
    PostgresqlPersistenceUnitOfWork(typed_factory)
    factory.assert_not_called()


def test_enter_creates_one_session_shared_by_four_repositories() -> None:
    session, factory, typed_factory = _dependencies()
    unit_of_work = PostgresqlPersistenceUnitOfWork(typed_factory)

    with unit_of_work:
        repositories = (
            cast(PostgresqlAccountRepository, unit_of_work.users),
            cast(
                PostgresqlExternalIdentityRepository,
                unit_of_work.external_identities,
            ),
            cast(PostgresqlInvitationRepository, unit_of_work.invitations),
            cast(
                PostgresqlApplicationSessionRepository,
                unit_of_work.application_sessions,
            ),
        )
        assert all(repository._session is session for repository in repositories)

    factory.assert_called_once_with()
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_explicit_commit_is_terminal_and_closes_once() -> None:
    session, _factory, typed_factory = _dependencies()
    unit_of_work = PostgresqlPersistenceUnitOfWork(typed_factory)

    with unit_of_work:
        unit_of_work.commit()
        with pytest.raises(PersistenceUnitOfWorkStateError):
            unit_of_work.commit()
        with pytest.raises(PersistenceUnitOfWorkStateError):
            unit_of_work.rollback()
        with pytest.raises(PersistenceUnitOfWorkStateError):
            _ = unit_of_work.users

    session.commit.assert_called_once_with()
    session.rollback.assert_not_called()
    session.close.assert_called_once_with()


def test_explicit_rollback_is_terminal_and_not_repeated_on_exit() -> None:
    session, _factory, typed_factory = _dependencies()
    unit_of_work = PostgresqlPersistenceUnitOfWork(typed_factory)

    with unit_of_work:
        unit_of_work.rollback()

    session.rollback.assert_called_once_with()
    session.commit.assert_not_called()
    session.close.assert_called_once_with()


def test_clean_exit_without_commit_rolls_back() -> None:
    session, _factory, typed_factory = _dependencies()
    with PostgresqlPersistenceUnitOfWork(typed_factory):
        pass
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_body_exception_propagates_after_rollback_and_close() -> None:
    session, _factory, typed_factory = _dependencies()
    marker = RuntimeError("synthetic body marker")

    with pytest.raises(RuntimeError) as raised:
        with PostgresqlPersistenceUnitOfWork(typed_factory):
            raise marker

    assert raised.value is marker
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_reentry_and_use_after_exit_are_rejected() -> None:
    _session, _factory, typed_factory = _dependencies()
    unit_of_work = PostgresqlPersistenceUnitOfWork(typed_factory)
    with unit_of_work:
        with pytest.raises(PersistenceUnitOfWorkStateError):
            unit_of_work.__enter__()
    with pytest.raises(PersistenceUnitOfWorkStateError):
        unit_of_work.__enter__()
    with pytest.raises(PersistenceUnitOfWorkStateError):
        _ = unit_of_work.users


def test_commit_failure_is_translated_and_attempts_one_rollback() -> None:
    session, _factory, typed_factory = _dependencies()
    session.commit.side_effect = OperationalError(
        "private SQL marker",
        {"private": "parameter marker"},
        RuntimeError("private driver marker"),
    )
    unit_of_work = PostgresqlPersistenceUnitOfWork(typed_factory)

    with pytest.raises(PersistenceUnavailableError) as raised:
        with unit_of_work:
            unit_of_work.commit()

    assert "private" not in str(raised.value).lower()
    assert raised.value.__cause__ is None
    session.commit.assert_called_once_with()
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_references_are_cleared_after_exit() -> None:
    _session, _factory, typed_factory = _dependencies()
    unit_of_work = PostgresqlPersistenceUnitOfWork(typed_factory)
    with unit_of_work:
        assert unit_of_work._session is not None
    assert unit_of_work._session is None
    assert unit_of_work._users is None
    assert unit_of_work._external_identities is None
    assert unit_of_work._invitations is None
    assert unit_of_work._application_sessions is None
