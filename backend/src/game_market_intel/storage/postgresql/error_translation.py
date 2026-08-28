"""Closed SQLAlchemy/PostgreSQL error translation without value disclosure."""

from __future__ import annotations

from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError

from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceError,
    PersistenceOperationError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)

_CONFLICT_SQLSTATES = frozenset({"23505"})
_VALIDATION_SQLSTATES = frozenset(
    {"23503", "23514", "23502", "22001", "22P02", "22003"}
)


def _sqlstate(error: SQLAlchemyError) -> str | None:
    origin = getattr(error, "orig", None)
    candidates = (
        getattr(origin, "sqlstate", None),
        getattr(origin, "pgcode", None),
        getattr(getattr(origin, "diag", None), "sqlstate", None),
    )
    return next((value for value in candidates if isinstance(value, str)), None)


def translate_postgresql_error(error: SQLAlchemyError) -> PersistenceError:
    """Map one database exception to a bounded persistence category."""

    sqlstate = _sqlstate(error)
    if sqlstate in _CONFLICT_SQLSTATES:
        return PersistenceConflictError()
    if sqlstate in _VALIDATION_SQLSTATES:
        return PersistenceValidationError()
    if isinstance(error, (OperationalError, InterfaceError)):
        return PersistenceUnavailableError()
    return PersistenceOperationError()
