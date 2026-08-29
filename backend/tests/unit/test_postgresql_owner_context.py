from __future__ import annotations

from typing import cast
from unittest.mock import create_autospec
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from game_market_intel.storage.persistence_errors import (
    PersistenceUnavailableError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.owner_context import (
    OWNER_CONTEXT_SETTING_NAME,
    set_transaction_local_owner_context,
)


def test_context_helper_executes_one_exact_bound_transaction_local_statement() -> None:
    session = create_autospec(Session, instance=True)
    owner_user_id = uuid4()

    set_transaction_local_owner_context(session, owner_user_id)

    session.execute.assert_called_once()
    statement, parameters = session.execute.call_args.args
    normalized_sql = " ".join(str(statement).split())
    assert normalized_sql == (
        "SELECT pg_catalog.set_config("
        "'app.current_user_id', CAST(:owner_user_id AS text), true)"
    )
    assert parameters == {"owner_user_id": str(owner_user_id)}
    session.commit.assert_not_called()
    session.rollback.assert_not_called()
    session.close.assert_not_called()
    assert OWNER_CONTEXT_SETTING_NAME == "app.current_user_id"


def test_invalid_owner_fails_before_session_access() -> None:
    session = create_autospec(Session, instance=True)

    with pytest.raises(PersistenceValidationError):
        set_transaction_local_owner_context(session, cast(UUID, "not-a-uuid"))

    session.mock_calls.clear()
    session.execute.assert_not_called()


def test_sqlalchemy_failure_is_translated_without_private_detail() -> None:
    session = create_autospec(Session, instance=True)
    session.execute.side_effect = OperationalError(
        "private SQL marker",
        {"private": "parameter marker"},
        RuntimeError("private driver marker"),
    )

    with pytest.raises(PersistenceUnavailableError) as raised:
        set_transaction_local_owner_context(session, uuid4())

    assert "private" not in str(raised.value).lower()
    assert raised.value.__cause__ is None
    session.commit.assert_not_called()
    session.rollback.assert_not_called()
    session.close.assert_not_called()
