"""Session lock errors retain the safe persistence boundary without retries."""

from datetime import UTC, datetime
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from game_market_intel.authentication.session_revocation_intent import (
    RevocationIntentCommand,
)
from game_market_intel.storage.auth import CurrentApplicationSessionTouchRequest
from game_market_intel.storage.persistence_errors import PersistenceUnavailableError
from game_market_intel.storage.postgresql.auth_gateway import (
    PostgresqlAuthPersistenceGateway,
)


@pytest.mark.parametrize(
    ("operation", "failure_at"), (("touch", 1), ("touch", 2), ("intent", 1))
)
def test_successor_lock_failure_is_safe_and_never_retried(
    operation: str, failure_at: int
) -> None:
    session = MagicMock(spec=Session)
    present = MagicMock()
    present.scalar_one.return_value = "synthetic-function-present"
    error = OperationalError("private statement", {"private": "value"}, RuntimeError())
    session.execute.side_effect = [present] * (failure_at - 1) + [error]
    guard = Mock()
    gateway = PostgresqlAuthPersistenceGateway(
        session,
        guard,
        password_candidate=True,
        research_session_policy="r5-research-idle1800-absolute14400-v2",
    )
    owner, selected = uuid4(), uuid4()
    with pytest.raises(PersistenceUnavailableError) as raised:
        if operation == "touch":
            gateway.touch_current_application_session(
                CurrentApplicationSessionTouchRequest(
                    owner, selected, b"s" * 32, 890, datetime.now(UTC), uuid4(), uuid4()
                )
            )
        else:
            gateway.session_revocation_intent(
                RevocationIntentCommand("read", owner, selected, b"s" * 32)
            )
    assert "private" not in str(raised.value)
    assert raised.value.__suppress_context__
    assert session.execute.call_count == failure_at
    guard.assert_called_once_with()
