"""Finite database failure labels; never expose SQL, parameters or server messages."""

from __future__ import annotations

from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError, TimeoutError

_STATES = {
    "57014": "statement_timeout",
    "55P03": "lock_unavailable",
    "40P01": "deadlock",
    "40001": "serialization_failure",
    "42501": "permission_denied",
    "23505": "unique_conflict",
    "23503": "foreign_key_conflict",
    "23514": "constraint_rejected",
    "P0001": "contract_rejected",
    "P0002": "required_record_unavailable",
}
_CONTRACTS = {
    "Trial discovery unavailable.": "discovery_unavailable",
    "Password safety verification unavailable.": "password_revalidation_unavailable",
    "Trial discovery permission unavailable.": "discovery_permission",
    "Trial discovery proof unavailable.": "discovery_proof",
    "Trial discovery completion unavailable.": "discovery_completion",
    "Trial discovery observation unavailable.": "discovery_observation",
    "Trial discovery cleanup unavailable.": "discovery_cleanup",
    "Trial discovery window unavailable.": "discovery_window",
    "Trial discovery already admitted.": "discovery_duplicate",
    "Trial discovery dispatch unavailable.": "discovery_dispatch",
}


def _driver_failure(error: BaseException) -> DBAPIError | TimeoutError | None:
    current: BaseException | None = error
    seen: set[int] = set()
    for _ in range(8):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        if isinstance(current, (TimeoutError, DBAPIError)):
            return current
        current = current.__cause__ or current.__context__
    return None


def database_failure_state(error: BaseException) -> str | None:
    """A fixed codebook only. Unrecognized driver values are never logged."""
    current = _driver_failure(error)
    if isinstance(current, DBAPIError):
        state = getattr(current.orig, "sqlstate", None)
        if type(state) is str and (
            state in _STATES or state in {"08003", "08006", "25P04"}
        ):
            return state
    return None


def database_failure_label(error: BaseException) -> str | None:
    current = _driver_failure(error)
    if isinstance(current, TimeoutError):
        return "connection_pool_timeout"
    if current is None:
        return None
    state = getattr(current.orig, "sqlstate", None)
    if type(state) is not str:
        if current.connection_invalidated:
            return "connection_invalidated"
        if isinstance(current, OperationalError):
            return "operational_unclassified"
        if isinstance(current, InterfaceError):
            return "driver_interface"
        return "database_unclassified"
    if state in {"P0001", "P0002"}:
        diagnostic = getattr(current.orig, "diag", None)
        message = getattr(diagnostic, "message_primary", None)
        if type(message) is str and message in _CONTRACTS:
            return _CONTRACTS[message]
    return _STATES.get(
        state,
        "connection_failure" if state.startswith("08") else "database_unclassified",
    )
