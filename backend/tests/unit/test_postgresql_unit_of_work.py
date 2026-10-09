from __future__ import annotations

from typing import cast
from unittest.mock import MagicMock, Mock, create_autospec
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

import game_market_intel.storage.postgresql.unit_of_work as unit_of_work_module
from game_market_intel.storage.persistence_errors import (
    PersistenceUnavailableError,
    PersistenceUnitOfWorkStateError,
    PersistenceValidationError,
)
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
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
    PreAuthPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlPersistenceUnitOfWork,
)
from game_market_intel.storage.unit_of_work import (
    AuthenticatedPersistenceUnitOfWork,
    PersistenceUnitOfWork,
)


def _dependencies() -> tuple[MagicMock, Mock, sessionmaker[Session]]:
    session = create_autospec(Session, instance=True)
    factory = Mock(return_value=session)
    return session, factory, cast(sessionmaker[Session], factory)


def _as_persistence_unit_of_work(
    unit_of_work: PersistenceUnitOfWork,
) -> PersistenceUnitOfWork:
    return unit_of_work


def _authenticated_dependencies() -> tuple[
    MagicMock,
    Mock,
    AuthenticatedPostgresqlSessionFactory,
]:
    session, factory, typed_factory = _dependencies()
    return (
        session,
        factory,
        AuthenticatedPostgresqlSessionFactory(typed_factory),
    )


def _as_authenticated_unit_of_work(
    unit_of_work: AuthenticatedPersistenceUnitOfWork,
) -> AuthenticatedPersistenceUnitOfWork:
    return unit_of_work


def test_implementation_satisfies_typed_unit_of_work_protocol() -> None:
    _session, _factory, typed_factory = _dependencies()
    unit_of_work = PostgresqlPersistenceUnitOfWork(typed_factory)

    assert _as_persistence_unit_of_work(unit_of_work) is unit_of_work


def test_construction_is_session_and_connection_lazy() -> None:
    _session, factory, typed_factory = _dependencies()
    PostgresqlPersistenceUnitOfWork(typed_factory)
    factory.assert_not_called()


def test_enter_creates_one_session_shared_by_three_repositories() -> None:
    session, factory, typed_factory = _dependencies()
    unit_of_work = PostgresqlPersistenceUnitOfWork(typed_factory)

    with unit_of_work:
        repositories = (
            cast(PostgresqlAccountRepository, unit_of_work.users),
            cast(
                PostgresqlExternalIdentityRepository,
                unit_of_work.external_identities,
            ),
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
    assert unit_of_work._application_sessions is None
    assert not hasattr(type(unit_of_work), "invitations")


def test_authenticated_implementation_satisfies_restricted_protocol() -> None:
    _session, _factory, authenticated_factory = _authenticated_dependencies()
    unit_of_work = PostgresqlAuthenticatedPersistenceUnitOfWork(
        authenticated_factory,
        owner_user_id=uuid4(),
    )

    assert _as_authenticated_unit_of_work(unit_of_work) is unit_of_work
    assert not hasattr(type(unit_of_work), "invitations")


def test_authenticated_construction_is_lazy_and_rejects_wrong_inputs() -> None:
    _session, factory, typed_factory = _dependencies()
    authenticated_factory = AuthenticatedPostgresqlSessionFactory(typed_factory)
    PostgresqlAuthenticatedPersistenceUnitOfWork(
        authenticated_factory,
        owner_user_id=uuid4(),
    )
    factory.assert_not_called()

    wrong_family = PreAuthPostgresqlSessionFactory(typed_factory)
    with pytest.raises(PersistenceValidationError):
        PostgresqlAuthenticatedPersistenceUnitOfWork(
            cast(AuthenticatedPostgresqlSessionFactory, wrong_family),
            owner_user_id=uuid4(),
        )
    with pytest.raises(PersistenceValidationError):
        PostgresqlAuthenticatedPersistenceUnitOfWork(
            authenticated_factory,
            owner_user_id=cast(UUID, "not-a-uuid"),
        )
    factory.assert_not_called()


def test_authenticated_enter_orders_begin_context_then_facades(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner_user_id = uuid4()
    session, factory, authenticated_factory = _authenticated_dependencies()
    events: list[str] = []
    session.begin.side_effect = lambda: events.append("begin")
    session.execute.side_effect = lambda statement, *args: (
        events.append(str(statement))
        if str(statement).startswith("SET LOCAL")
        else None
    )

    def set_context(context_session: Session, context_owner: UUID) -> None:
        assert context_session is session
        assert context_owner == owner_user_id
        events.append("context")

    monkeypatch.setattr(
        unit_of_work_module,
        "set_transaction_local_owner_context",
        set_context,
    )
    unit_of_work = PostgresqlAuthenticatedPersistenceUnitOfWork(
        authenticated_factory,
        owner_user_id=owner_user_id,
    )

    with unit_of_work:
        events.append("facades_accessible")
        users = cast(PostgresqlAuthenticatedAccountRepository, unit_of_work.users)
        identities = cast(
            PostgresqlAuthenticatedExternalIdentityRepository,
            unit_of_work.external_identities,
        )
        sessions = cast(
            PostgresqlAuthenticatedApplicationSessionRepository,
            unit_of_work.application_sessions,
        )
        assert users._repository._session is session
        assert identities._repository._session is session
        assert sessions._session is session
        assert sessions._active_guard == unit_of_work._assert_repository_active
        assert not hasattr(sessions, "_repository")

    assert events == [
        "begin",
        "SET LOCAL statement_timeout = '5s'",
        "SET LOCAL lock_timeout = '1s'",
        "context",
        "facades_accessible",
    ]
    factory.assert_called_once_with()
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_authenticated_context_failure_exposes_no_facade_and_closes_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _factory, authenticated_factory = _authenticated_dependencies()
    unit_of_work = PostgresqlAuthenticatedPersistenceUnitOfWork(
        authenticated_factory,
        owner_user_id=uuid4(),
    )

    def reject_context(_session: Session, _owner: UUID) -> None:
        raise PersistenceUnavailableError()

    monkeypatch.setattr(
        unit_of_work_module,
        "set_transaction_local_owner_context",
        reject_context,
    )

    with pytest.raises(PersistenceUnavailableError):
        unit_of_work.__enter__()
    with pytest.raises(PersistenceUnitOfWorkStateError):
        _ = unit_of_work.users
    assert unit_of_work._users is None
    assert unit_of_work._external_identities is None
    assert unit_of_work._application_sessions is None
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_authenticated_terminal_semantics_match_generic_uow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _factory, authenticated_factory = _authenticated_dependencies()
    monkeypatch.setattr(
        unit_of_work_module,
        "set_transaction_local_owner_context",
        lambda _session, _owner: None,
    )
    unit_of_work = PostgresqlAuthenticatedPersistenceUnitOfWork(
        authenticated_factory,
        owner_user_id=uuid4(),
    )

    with unit_of_work:
        unit_of_work.commit()
        with pytest.raises(PersistenceUnitOfWorkStateError):
            _ = unit_of_work.users

    session.begin.assert_called_once_with()
    session.commit.assert_called_once_with()
    session.rollback.assert_not_called()
    session.close.assert_called_once_with()
    assert unit_of_work._session is None


def test_authenticated_explicit_rollback_is_terminal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _factory, authenticated_factory = _authenticated_dependencies()
    monkeypatch.setattr(
        unit_of_work_module,
        "set_transaction_local_owner_context",
        lambda _session, _owner: None,
    )
    unit_of_work = PostgresqlAuthenticatedPersistenceUnitOfWork(
        authenticated_factory,
        owner_user_id=uuid4(),
    )

    with unit_of_work:
        unit_of_work.rollback()
        with pytest.raises(PersistenceUnitOfWorkStateError):
            unit_of_work.rollback()

    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_authenticated_clean_exit_rolls_back_uncommitted_work(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _factory, authenticated_factory = _authenticated_dependencies()
    monkeypatch.setattr(
        unit_of_work_module,
        "set_transaction_local_owner_context",
        lambda _session, _owner: None,
    )

    with PostgresqlAuthenticatedPersistenceUnitOfWork(
        authenticated_factory,
        owner_user_id=uuid4(),
    ):
        pass

    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_authenticated_body_exception_propagates_after_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _factory, authenticated_factory = _authenticated_dependencies()
    monkeypatch.setattr(
        unit_of_work_module,
        "set_transaction_local_owner_context",
        lambda _session, _owner: None,
    )
    marker = RuntimeError("synthetic body marker")

    with pytest.raises(RuntimeError) as raised:
        with PostgresqlAuthenticatedPersistenceUnitOfWork(
            authenticated_factory,
            owner_user_id=uuid4(),
        ):
            raise marker

    assert raised.value is marker
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_authenticated_session_creation_failure_is_safe_and_terminal() -> None:
    factory = Mock(
        side_effect=OperationalError(
            "private SQL marker",
            {"private": "parameter marker"},
            RuntimeError("private driver marker"),
        )
    )
    authenticated_factory = AuthenticatedPostgresqlSessionFactory(
        cast(sessionmaker[Session], factory)
    )
    unit_of_work = PostgresqlAuthenticatedPersistenceUnitOfWork(
        authenticated_factory,
        owner_user_id=uuid4(),
    )

    with pytest.raises(PersistenceUnavailableError) as raised:
        unit_of_work.__enter__()

    assert "private" not in str(raised.value).lower()
    assert raised.value.__cause__ is None
    with pytest.raises(PersistenceUnitOfWorkStateError):
        unit_of_work.__enter__()
