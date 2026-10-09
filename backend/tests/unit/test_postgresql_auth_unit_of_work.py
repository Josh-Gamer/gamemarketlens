from __future__ import annotations

from datetime import UTC, datetime
from typing import cast
from unittest.mock import MagicMock, Mock, create_autospec

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

import game_market_intel.storage.postgresql.unit_of_work as module
from game_market_intel.storage.auth import (
    AuthPersistenceUnitOfWork,
    ExistingBindingSignInSessionRequest,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceUnavailableError,
    PersistenceUnitOfWorkStateError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.auth_gateway import (
    PostgresqlAuthPersistenceGateway,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthPostgresqlSessionFactory,
    PreAuthPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthPersistenceUnitOfWork,
)


def _dependencies() -> tuple[MagicMock, Mock, AuthPostgresqlSessionFactory]:
    session = create_autospec(Session, instance=True)
    maker = Mock(return_value=session)
    factory = AuthPostgresqlSessionFactory(cast(sessionmaker[Session], maker))
    return session, maker, factory


def _as_protocol(value: AuthPersistenceUnitOfWork) -> AuthPersistenceUnitOfWork:
    return value


def test_construction_is_lazy_protocol_typed_and_wrong_family_is_rejected() -> None:
    _session, maker, factory = _dependencies()
    unit = PostgresqlAuthPersistenceUnitOfWork(factory)
    assert _as_protocol(unit) is unit
    maker.assert_not_called()
    wrong = PreAuthPostgresqlSessionFactory(factory._session_factory)
    with pytest.raises(PersistenceValidationError):
        PostgresqlAuthPersistenceUnitOfWork(cast(AuthPostgresqlSessionFactory, wrong))


def test_entry_orders_session_begin_then_gateway(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, maker, factory = _dependencies()
    events: list[str] = []
    session.begin.side_effect = lambda: events.append("begin")
    session.execute.side_effect = lambda statement: events.append(str(statement))

    class GatewayProbe:
        def __init__(
            self,
            gateway_session: Session,
            guard: object,
            *,
            password_candidate: bool,
            research_session_policy: str,
            revalidate: object,
        ) -> None:
            assert gateway_session is session
            assert password_candidate is False
            assert research_session_policy == "r5-fresh-auth-300-v1"
            assert revalidate is None
            assert callable(guard)
            events.append("gateway")

    monkeypatch.setattr(module, "PostgresqlAuthPersistenceGateway", GatewayProbe)
    unit = PostgresqlAuthPersistenceUnitOfWork(factory)
    with unit:
        events.append("exposed")
    assert events == [
        "begin",
        "SET LOCAL statement_timeout = '5s'",
        "SET LOCAL lock_timeout = '1s'",
        "gateway",
        "exposed",
    ]
    maker.assert_called_once_with()
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_gateway_is_active_only_until_terminal_operation_or_exit() -> None:
    session, _maker, factory = _dependencies()
    unit = PostgresqlAuthPersistenceUnitOfWork(factory)
    with pytest.raises(PersistenceUnitOfWorkStateError):
        _ = unit.gateway
    with unit:
        gateway = cast(PostgresqlAuthPersistenceGateway, unit.gateway)
        unit.commit()
        session.commit.assert_called_once_with()
        with pytest.raises(PersistenceUnitOfWorkStateError):
            _ = unit.gateway
        with pytest.raises(PersistenceUnitOfWorkStateError):
            gateway.cleanup_oidc_authorization_attempts(
                observed_at=datetime.now(UTC),
                max_rows=1,
            )
        with pytest.raises(PersistenceUnitOfWorkStateError):
            gateway.sign_in_existing_binding_and_issue_application_session(
                cast(ExistingBindingSignInSessionRequest, object())
            )
    with pytest.raises(PersistenceUnitOfWorkStateError):
        _ = unit.gateway


def test_rollback_is_terminal_and_uncommitted_exit_rolls_back() -> None:
    session, _maker, factory = _dependencies()
    unit = PostgresqlAuthPersistenceUnitOfWork(factory)
    with unit:
        unit.rollback()
        with pytest.raises(PersistenceUnitOfWorkStateError):
            unit.commit()
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_body_exception_is_unsuppressed_and_cleanup_runs() -> None:
    session, _maker, factory = _dependencies()
    marker = RuntimeError("synthetic")
    with pytest.raises(RuntimeError) as raised:
        with PostgresqlAuthPersistenceUnitOfWork(factory):
            raise marker
    assert raised.value is marker
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_entry_and_commit_failures_are_translated_and_terminal() -> None:
    private_error = OperationalError("private", {}, RuntimeError("private"))
    session, _maker, factory = _dependencies()
    session.begin.side_effect = private_error
    unit = PostgresqlAuthPersistenceUnitOfWork(factory)
    with pytest.raises(PersistenceUnavailableError):
        unit.__enter__()
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()

    session2, _maker2, factory2 = _dependencies()
    session2.commit.side_effect = private_error
    unit2 = PostgresqlAuthPersistenceUnitOfWork(factory2)
    with unit2:
        with pytest.raises(PersistenceUnavailableError):
            unit2.commit()
    session2.rollback.assert_called_once_with()
    session2.close.assert_called_once_with()


def test_uow_surface_accepts_the_neutral_terminal_event_request_contract() -> None:
    assert (
        "terminal_event_id" in ExistingBindingSignInSessionRequest.__dataclass_fields__
    )
    assert (
        "login_failed_event_id"
        not in ExistingBindingSignInSessionRequest.__dataclass_fields__
    )
