from __future__ import annotations

from typing import cast
from unittest.mock import MagicMock, Mock, create_autospec

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

import game_market_intel.storage.postgresql.unit_of_work as unit_of_work_module
from game_market_intel.storage.persistence_errors import (
    PersistenceUnavailableError,
    PersistenceUnitOfWorkStateError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.pre_auth_resolver import (
    PostgresqlPreAuthResolver,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
    PreAuthPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlPreAuthPersistenceUnitOfWork,
)
from game_market_intel.storage.pre_auth import PreAuthPersistenceUnitOfWork


def _dependencies() -> tuple[MagicMock, Mock, PreAuthPostgresqlSessionFactory]:
    session = create_autospec(Session, instance=True)
    maker = Mock(return_value=session)
    factory = PreAuthPostgresqlSessionFactory(cast(sessionmaker[Session], maker))
    return session, maker, factory


def _as_protocol(
    unit_of_work: PreAuthPersistenceUnitOfWork,
) -> PreAuthPersistenceUnitOfWork:
    return unit_of_work


def test_implementation_satisfies_protocol_and_construction_is_lazy() -> None:
    _session, maker, factory = _dependencies()
    unit_of_work = PostgresqlPreAuthPersistenceUnitOfWork(factory)

    assert _as_protocol(unit_of_work) is unit_of_work
    maker.assert_not_called()


def test_wrong_factory_family_is_rejected_before_session_creation() -> None:
    _session, maker, factory = _dependencies()
    authenticated = AuthenticatedPostgresqlSessionFactory(factory._session_factory)

    with pytest.raises(PersistenceValidationError):
        PostgresqlPreAuthPersistenceUnitOfWork(
            cast(PreAuthPostgresqlSessionFactory, authenticated)
        )

    maker.assert_not_called()


def test_entry_orders_one_session_begin_read_only_then_resolver(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, maker, factory = _dependencies()
    events: list[str] = []
    session.begin.side_effect = lambda: events.append("begin")
    session.execute.side_effect = lambda statement: events.append(str(statement))

    class ResolverProbe:
        def __init__(self, resolver_session: Session, guard: object) -> None:
            assert resolver_session is session
            assert callable(guard)
            events.append("resolver")

    monkeypatch.setattr(
        unit_of_work_module,
        "PostgresqlPreAuthResolver",
        ResolverProbe,
    )
    unit_of_work = PostgresqlPreAuthPersistenceUnitOfWork(factory)

    with unit_of_work:
        events.append("exposed")
        assert isinstance(unit_of_work._resolver, ResolverProbe)

    assert events == [
        "begin",
        "SET TRANSACTION READ ONLY",
        "SET LOCAL statement_timeout = '5s'",
        "SET LOCAL lock_timeout = '1s'",
        "resolver",
        "exposed",
    ]
    maker.assert_called_once_with()
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_surface_is_resolver_only_and_sets_no_owner_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _maker, factory = _dependencies()
    set_context = Mock()
    monkeypatch.setattr(
        unit_of_work_module,
        "set_transaction_local_owner_context",
        set_context,
    )
    unit_of_work = PostgresqlPreAuthPersistenceUnitOfWork(factory)

    with unit_of_work:
        assert isinstance(unit_of_work.resolver, PostgresqlPreAuthResolver)
        for forbidden in (
            "users",
            "external_identities",
            "invitations",
            "application_sessions",
            "commit",
            "rollback",
            "execute",
            "owner_user_id",
            "engine",
            "url",
        ):
            assert not hasattr(unit_of_work, forbidden)

    set_context.assert_not_called()
    rendered_statements = " ".join(
        str(call.args[0]) for call in session.execute.call_args_list
    )
    assert "app.current_user_id" not in rendered_statements
    assert "SET ROLE" not in rendered_statements.upper()


def test_resolver_is_unavailable_before_entry_and_after_exit() -> None:
    _session, _maker, factory = _dependencies()
    unit_of_work = PostgresqlPreAuthPersistenceUnitOfWork(factory)

    with pytest.raises(PersistenceUnitOfWorkStateError):
        _ = unit_of_work.resolver
    with unit_of_work:
        resolver = cast(PostgresqlPreAuthResolver, unit_of_work.resolver)
    with pytest.raises(PersistenceUnitOfWorkStateError):
        _ = unit_of_work.resolver
    with pytest.raises(PersistenceUnitOfWorkStateError):
        resolver.resolve_application_session(b"s" * 32)


def test_clean_exit_always_rolls_back_and_closes_once() -> None:
    session, _maker, factory = _dependencies()

    with PostgresqlPreAuthPersistenceUnitOfWork(factory):
        pass

    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()
    assert not hasattr(PostgresqlPreAuthPersistenceUnitOfWork, "commit")


def test_body_exception_is_unsuppressed_after_rollback_and_close() -> None:
    session, _maker, factory = _dependencies()
    marker = RuntimeError("synthetic body marker")

    with pytest.raises(RuntimeError) as raised:
        with PostgresqlPreAuthPersistenceUnitOfWork(factory):
            raise marker

    assert raised.value is marker
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


@pytest.mark.parametrize("failure_point", ("begin", "read_only"))
def test_entry_failure_exposes_no_resolver_and_cleans_once(
    failure_point: str,
) -> None:
    session, _maker, factory = _dependencies()
    private_error = OperationalError(
        "private SQL marker",
        {"private": "parameter marker"},
        RuntimeError("private driver marker"),
    )
    if failure_point == "begin":
        session.begin.side_effect = private_error
    else:
        session.execute.side_effect = private_error
    unit_of_work = PostgresqlPreAuthPersistenceUnitOfWork(factory)

    with pytest.raises(PersistenceUnavailableError) as raised:
        unit_of_work.__enter__()

    assert "private" not in str(raised.value).lower()
    assert unit_of_work._resolver is None
    assert unit_of_work._session is None
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()
    with pytest.raises(PersistenceUnitOfWorkStateError):
        _ = unit_of_work.resolver


def test_session_creation_failure_is_safe_terminal_and_lazy_until_entry() -> None:
    maker = Mock(
        side_effect=OperationalError(
            "private SQL marker",
            {"private": "parameter marker"},
            RuntimeError("private driver marker"),
        )
    )
    factory = PreAuthPostgresqlSessionFactory(cast(sessionmaker[Session], maker))
    unit_of_work = PostgresqlPreAuthPersistenceUnitOfWork(factory)
    maker.assert_not_called()

    with pytest.raises(PersistenceUnavailableError):
        unit_of_work.__enter__()
    with pytest.raises(PersistenceUnitOfWorkStateError):
        unit_of_work.__enter__()
    maker.assert_called_once_with()


def test_reentry_and_reuse_after_exit_fail_before_session_access() -> None:
    _session, maker, factory = _dependencies()
    unit_of_work = PostgresqlPreAuthPersistenceUnitOfWork(factory)

    with unit_of_work:
        with pytest.raises(PersistenceUnitOfWorkStateError):
            unit_of_work.__enter__()
    with pytest.raises(PersistenceUnitOfWorkStateError):
        unit_of_work.__enter__()

    maker.assert_called_once_with()


def test_references_are_cleared_after_exit() -> None:
    _session, _maker, factory = _dependencies()
    unit_of_work = PostgresqlPreAuthPersistenceUnitOfWork(factory)

    with unit_of_work:
        assert unit_of_work._session is not None
        assert unit_of_work._resolver is not None

    assert unit_of_work._session is None
    assert unit_of_work._resolver is None


def test_cleanup_error_is_translated_only_without_body_exception() -> None:
    session, _maker, factory = _dependencies()
    session.rollback.side_effect = OperationalError(
        "private SQL marker",
        {"private": "parameter marker"},
        RuntimeError("private driver marker"),
    )

    with pytest.raises(PersistenceUnavailableError) as raised:
        with PostgresqlPreAuthPersistenceUnitOfWork(factory):
            pass

    assert "private" not in str(raised.value).lower()
    session.close.assert_called_once_with()
