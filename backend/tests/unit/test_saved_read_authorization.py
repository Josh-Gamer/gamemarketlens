"""Saved reads fail closed and retain old-schema and mutation authorization."""

from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_capabilities import application_capabilities
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)
from game_market_intel.storage.postgresql.saved_read_authorization import (
    require_saved_read_authorization,
)

OWNER = UUID(int=931)
MODULE = "game_market_intel.storage.postgresql.saved_read_authorization"


def test_old_schema_uses_existing_guard_only_when_shared_entry_is_absent() -> None:
    session = MagicMock(spec=Session)
    session.execute.return_value.scalar_one.return_value = None
    with patch(MODULE + ".require_transaction_authorization") as exclusive:
        require_saved_read_authorization(session, OWNER)
    exclusive.assert_called_once_with(session, OWNER)
    session.execute.assert_called_once()


@pytest.mark.parametrize("accepted", [True, False, None, 1, "true"])
def test_shared_guard_requires_boolean_true_without_fallback(accepted: object) -> None:
    session = MagicMock(spec=Session)
    session.execute.return_value.scalar_one.side_effect = ["present", accepted]
    with patch(MODULE + ".require_transaction_authorization") as exclusive:
        if accepted is True:
            require_saved_read_authorization(session, OWNER)
        else:
            with pytest.raises(SessionAuthorizationRequired):
                require_saved_read_authorization(session, OWNER)
    exclusive.assert_not_called()
    assert str(session.execute.call_args.args[0]) == (
        "SELECT gmi.password_saved_read_guard(:owner)"
    )
    assert session.execute.call_args.args[1] == {"owner": OWNER}
    session.commit.assert_not_called()


def test_database_error_never_downgrades_to_old_or_cached_authority() -> None:
    session = MagicMock(spec=Session)
    session.execute.side_effect = RuntimeError("synthetic database unavailable")
    with patch(MODULE + ".require_transaction_authorization") as exclusive:
        with pytest.raises(RuntimeError, match="synthetic database unavailable"):
            require_saved_read_authorization(session, OWNER)
    exclusive.assert_not_called()
    session.execute.assert_called_once()


def test_mutation_authorization_keeps_exclusive_entry() -> None:
    session = MagicMock(spec=Session)
    session.execute.return_value.scalar_one.side_effect = ["present", True]
    require_transaction_authorization(session, OWNER)
    assert str(session.execute.call_args.args[0]) == (
        "SELECT gmi.password_business_guard(:owner)"
    )


def test_saved_read_revision_does_not_grant_new_product_capabilities() -> None:
    assert application_capabilities(
        "gml-security-v57-saved-read-locks"
    ) == application_capabilities("gml-security-v56-password-probe")
