"""Notice projections reject private fields, bad chronology and unbound results."""

from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.allowance_notifications import (
    AllowanceNotice,
    AllowanceNoticePage,
)
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceOperationError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.allowance_notifications import (
    AllowanceNoticeAccessDenied,
    PostgresqlAllowanceNotifications,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
    OperatorPostgresqlSessionFactory,
)

if TYPE_CHECKING:
    from test_administration_allowance_projection import RECEIPT, STATE
    from test_postgresql_administration import PROOF
else:
    from tests.unit.test_administration_allowance_projection import RECEIPT, STATE
    from tests.unit.test_postgresql_administration import PROOF

NOTICE = AllowanceNotice(
    notification_id=RECEIPT.request_id,
    created_at=STATE.observed_at,
    acknowledged_at=None,
    day=RECEIPT.day,
    policy_version=RECEIPT.policy_version,
    previous=RECEIPT.previous,
    proposed=RECEIPT.proposed,
    expires_at=RECEIPT.expires_at,
    revision=RECEIPT.next_revision,
    reason=RECEIPT.reason,
)
PAGE = AllowanceNoticePage(
    observed_at=STATE.observed_at,
    unread_count=1,
    items=(NOTICE,),
    next_cursor=None,
)


def fixture(raw: Any) -> tuple[PostgresqlAllowanceNotifications, Mock, MagicMock]:
    session = MagicMock(spec=Session)
    session.__enter__.return_value = session
    session.scalar.return_value = raw
    factory = Mock(return_value=session)
    store = PostgresqlAllowanceNotifications(
        AuthenticatedPostgresqlSessionFactory(cast(sessionmaker[Session], factory))
    )
    return store, factory, session


def test_notices_do_not_inherit_operator_pool_or_allow_anonymous_read() -> None:
    store, factory, _ = fixture(PAGE.model_dump(mode="json"))
    with authorization_scope(), pytest.raises(SessionAuthorizationRequired):
        store.read()
    factory.assert_not_called()
    with pytest.raises(PersistenceValidationError):
        PostgresqlAllowanceNotifications(
            cast(
                AuthenticatedPostgresqlSessionFactory,
                OperatorPostgresqlSessionFactory(cast(sessionmaker[Session], factory)),
            )
        )


@pytest.mark.parametrize(
    "replacement",
    [
        {"notification_id": str(UUID(int=0))},
        {"created_at": (NOTICE.created_at + timedelta(days=1)).isoformat()},
        {"acknowledged_at": (NOTICE.created_at - timedelta(seconds=1)).isoformat()},
        {"expires_at": (NOTICE.expires_at + timedelta(seconds=1)).isoformat()},
        {"previous": NOTICE.proposed.model_dump(mode="json")},
        {"revision": True},
        {"reason": "free text"},
        {"actor_user_id": str(PROOF.owner)},
        {"owner_user_id": str(PROOF.owner)},
        {"private_body": "excluded"},
    ],
)
def test_notice_schema_rejects_wrong_chronology_and_private_data(
    replacement: dict[str, Any],
) -> None:
    import json

    with pytest.raises(ValueError):
        AllowanceNotice.model_validate_json(
            json.dumps({**NOTICE.model_dump(mode="json"), **replacement})
        )


@pytest.mark.parametrize("raw", [None, [], {}, "invalid", True])
def test_malformed_read_rolls_back(raw: Any) -> None:
    store, _, session = fixture(raw)
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.read()
    assert session.begin.return_value.__exit__.call_args.args[0] is (
        PersistenceOperationError
    )


def test_owner_is_current_server_proof_and_cursor_is_strictly_exclusive() -> None:
    store, _, session = fixture(PAGE.model_dump(mode="json"))
    with authorization_scope(PROOF):
        assert store.read() == PAGE
        assert session.scalar.call_args.args[1] == dict(
            owner=PROOF.owner, stamp=None, notice=None
        )
        with pytest.raises(PersistenceOperationError):
            store.read(NOTICE.cursor)
    assert session.scalar.call_count == 2


@pytest.mark.parametrize(
    "replacement",
    [
        {"items": [NOTICE.model_dump(mode="json")] * 2},
        {"unread_count": 0},
        {"unread_count": True},
        {"observed_at": (NOTICE.created_at - timedelta(seconds=1)).isoformat()},
        {"next_cursor": NOTICE.cursor.model_dump(mode="json")},
        {"owner_user_id": str(PROOF.owner)},
    ],
)
def test_page_consistency_is_required_before_commit(
    replacement: dict[str, Any],
) -> None:
    store, _, _ = fixture({**PAGE.model_dump(mode="json"), **replacement})
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.read()


def test_acknowledgement_is_only_a_bound_read_marker() -> None:
    raw = dict(
        notification_id=str(NOTICE.notification_id),
        acknowledged_at=NOTICE.created_at.isoformat(),
    )
    store, _, session = fixture(raw)
    with authorization_scope(PROOF):
        value = store.acknowledge(NOTICE.notification_id)
        assert value.notification_id == NOTICE.notification_id
        assert session.scalar.call_args.args[1] == dict(
            owner=PROOF.owner, notice=NOTICE.notification_id
        )
        session.scalar.return_value = {**raw, "notification_id": str(UUID(int=99))}
        with pytest.raises(PersistenceOperationError):
            store.acknowledge(NOTICE.notification_id)
    assert set(type(value).model_fields) == {"notification_id", "acknowledged_at"}


@pytest.mark.parametrize("bad", [UUID(int=0), None, str(UUID(int=1)), 1])
def test_invalid_notice_reference_never_opens_a_transaction(bad: Any) -> None:
    store, factory, _ = fixture(None)
    with authorization_scope(PROOF), pytest.raises(PersistenceValidationError):
        store.acknowledge(bad)
    factory.assert_not_called()


def test_denial_is_local_and_never_retried() -> None:
    class Denied(Exception):
        sqlstate = "42501"

    store, factory, session = fixture(None)
    session.scalar.side_effect = ProgrammingError("synthetic", {}, Denied())
    with authorization_scope(PROOF), pytest.raises(AllowanceNoticeAccessDenied):
        store.read()
    factory.assert_called_once()
    session.scalar.assert_called_once()
