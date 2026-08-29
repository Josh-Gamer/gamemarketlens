"""Transaction-local authenticated owner context for PostgreSQL."""

from __future__ import annotations

from typing import Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)

OWNER_CONTEXT_SETTING_NAME: Final = "app.current_user_id"
_SET_OWNER_CONTEXT_STATEMENT: Final = text(
    "SELECT pg_catalog.set_config("
    "'app.current_user_id', CAST(:owner_user_id AS text), true)"
)


def set_transaction_local_owner_context(
    session: Session,
    owner_user_id: UUID,
) -> None:
    """Set one UUID owner value for the current transaction only."""

    if not isinstance(owner_user_id, UUID):
        raise PersistenceValidationError()
    try:
        session.execute(
            _SET_OWNER_CONTEXT_STATEMENT,
            {"owner_user_id": str(owner_user_id)},
        )
    except SQLAlchemyError as error:
        raise translate_postgresql_error(error) from None
