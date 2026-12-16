"""Administration adapter boundaries; native SQL acceptance is separate."""

from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceOperationError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.administration import (
    AdministrationAccessDenied,
    PostgresqlAdministration,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthPostgresqlSessionFactory,
    OperatorPostgresqlSessionFactory,
)

if TYPE_CHECKING:
    from test_administration_reauthentication import HANDOFF, NOW
else:
    from tests.unit.test_administration_reauthentication import HANDOFF, NOW

PROOF = BusinessSessionAuthorization(UUID(int=10), UUID(int=11), b"x" * 32, NOW)
REQUEST = UUID(int=12)


def fixture(
    value: Any = None,
    *,
    notifications: bool = False,
    web_accounting: bool = False,
    risk_inventory: bool = False,
    provider_health: bool = False,
    provider_disposition: bool = False,
) -> tuple[PostgresqlAdministration, Mock, MagicMock]:
    session = MagicMock(spec=Session)
    session.__enter__.return_value = session
    session.scalar.return_value = value
    factory = Mock(return_value=session)
    store = PostgresqlAdministration(
        OperatorPostgresqlSessionFactory(cast(sessionmaker[Session], factory)),
        notifications=notifications,
        web_accounting=web_accounting,
        risk_inventory=risk_inventory,
        provider_health=provider_health,
        provider_disposition=provider_disposition,
    )
    return store, factory, session


def test_no_session_proof_or_wrong_pool_never_opens_database() -> None:
    store, factory, _ = fixture()
    with authorization_scope(), pytest.raises(SessionAuthorizationRequired):
        store.read_access(REQUEST)
    factory.assert_not_called()
    with pytest.raises(PersistenceValidationError):
        PostgresqlAdministration(
            cast(
                OperatorPostgresqlSessionFactory,
                AuthPostgresqlSessionFactory(cast(sessionmaker[Session], factory)),
            )
        )
    factory.assert_not_called()


@pytest.mark.parametrize("request_id", [UUID(int=0), "not-an-id", 1, None])
def test_invalid_request_never_opens_database(request_id: Any) -> None:
    store, factory, _ = fixture()
    with authorization_scope(PROOF), pytest.raises(PersistenceValidationError):
        store.read_access(request_id)
    factory.assert_not_called()


@pytest.mark.parametrize(
    "value",
    [
        None,
        {"capabilities": [], "reauthenticated": True},
        {"capabilities": ["observe"], "reauthenticated": "true"},
        {"capabilities": ["observe", "observe"], "reauthenticated": True},
        {"capabilities": ["observe"], "reauthenticated": True, "private_body": "x"},
    ],
)
def test_invalid_database_projection_rolls_back_before_success(value: Any) -> None:
    store, _, session = fixture(value)
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.read_access(REQUEST)
    assert session.begin.return_value.__exit__.call_args.args[0] is (
        PersistenceOperationError
    )


def test_menu_projection_is_bound_to_current_owner_and_not_an_authorization() -> None:
    store, _, session = fixture({"capabilities": ["observe"], "reauthenticated": False})
    with authorization_scope(PROOF):
        result = store.read_access(REQUEST)
    assert result.capabilities == ("observe",)
    assert not result.reauthenticated
    assert session.scalar.call_args.args[1]["owner"] == PROOF.owner


@pytest.mark.parametrize("methods", [(), ("pwd",), ("pwd", "mfa")])
def test_verified_callback_uses_auth_time_without_requiring_mfa(
    methods: tuple[str, ...],
) -> None:
    handoff = replace(
        HANDOFF, identity=replace(HANDOFF.identity, authentication_methods=methods)
    )
    store, _, session = fixture(True)
    with authorization_scope(PROOF):
        assert store.complete_challenge(handoff, REQUEST)
    assert session.scalar.call_args.args[1] == dict(
        owner=PROOF.owner,
        attempt=handoff.authorization_attempt_id,
        request=REQUEST,
        auth_time=handoff.identity.auth_time,
    )


def test_ordinary_callback_cannot_be_used_to_complete_admin_challenge() -> None:
    store, factory, _ = fixture(True)
    with authorization_scope(PROOF), pytest.raises(PersistenceValidationError):
        store.complete_challenge(
            replace(HANDOFF, return_destination="research"), REQUEST
        )
    factory.assert_not_called()


@pytest.mark.parametrize(
    "code,expected",
    [
        ("42501", AdministrationAccessDenied),
        ("P0001", PersistenceConflictError),
        ("XX000", PersistenceOperationError),
    ],
)
def test_database_failures_are_local_bounded_and_not_retried(
    code: str, expected: type[Exception]
) -> None:
    class DatabaseError(Exception):
        sqlstate = code

    store, factory, session = fixture()
    session.scalar.side_effect = ProgrammingError(
        "private-statement", {"secret": "private-value"}, DatabaseError("private-body")
    )
    with authorization_scope(PROOF), pytest.raises(expected) as observed:
        store.read_access(REQUEST)
    assert "private" not in str(observed.value)
    assert not isinstance(observed.value, SessionAuthorizationRequired)
    assert factory.call_count == 1
