"""Finite, content-free image diagnostics; observation cannot change delivery."""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar, Token

import httpx
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceError,
    PersistenceNotFoundError,
    PersistenceOperationError,
    PersistenceUnavailableError,
    PersistenceUnitOfWorkStateError,
    PersistenceValidationError,
)

_DATABASE_REASONS: dict[type[Exception], str] = {
    PersistenceConflictError: "conflict",
    PersistenceNotFoundError: "not_found",
    PersistenceOperationError: "operation",
    PersistenceUnavailableError: "unavailable",
    PersistenceUnitOfWorkStateError: "transaction_state",
    PersistenceValidationError: "validation",
}
_DATABASE_STATES = {
    "55P03": "lock_unavailable",
    "57014": "query_cancelled",
    "40001": "serialization",
    "40P01": "deadlock",
    "42501": "permission_denied",
}

_sink: ContextVar[Callable[[dict[str, object]], None] | None] = ContextVar(
    "gmi_visual_diagnostics", default=None
)
_STAGES = frozenset(
    {
        "configuration",
        "artwork_status",
        "artwork_web_status",
        "artwork_pdf_status",
        "acquisition",
        "preparation",
        "cache_load",
        "cache_decode",
        "cache_store",
        "claim",
        "release",
        "credentials",
        "twitch_token",
        "twitch_validate",
        "token_validation",
        "metadata",
        "metadata_validation",
        "cdn",
        "image_validation",
        "twitch_revoke",
    }
)
_OUTCOMES = frozenset(
    {
        "started",
        "completed",
        "failed",
        "http_response",
        "body_received",
        "hit",
        "miss",
        "allowed",
        "denied",
        "inactive",
        "already_attempted",
        "pending",
        "identity_unbound",
        "presentation_absent",
        "original_changed",
        "cancelled",
        "release_denied",
        "no_image",
        "not_saved",
        "expired",
        "changed",
        "image_ready",
        "encoding_rejected",
        "length_rejected",
        "body_limit",
        "deadline",
        "dispatch_denied",
    }
)


def set_visual_observer(
    sink: Callable[[dict[str, object]], None],
) -> Token[Callable[[dict[str, object]], None] | None]:
    return _sink.set(sink)


def reset_visual_observer(
    token: Token[Callable[[dict[str, object]], None] | None],
) -> None:
    _sink.reset(token)


def _loaded_error(error: BaseException | None, module: str, name: str) -> bool:
    """Recognize existing exception types without loading optional resources."""
    error_type = getattr(sys.modules.get(module), name, None)
    return isinstance(error_type, type) and isinstance(error, error_type)


def _database_reason(error: Exception) -> str:
    """Inspect bounded existing types/codes, never messages, SQL or parameters."""
    fallback = _DATABASE_REASONS.get(type(error), "unknown")
    current: BaseException | None = error
    seen: set[int] = set()
    try:
        for _ in range(8):
            if current is None or id(current) in seen:
                break
            seen.add(id(current))
            database = current.orig if isinstance(current, DBAPIError) else current
            if isinstance(current, DBAPIError) or _loaded_error(
                database, "psycopg", "Error"
            ):
                state = getattr(database, "sqlstate", None)
                if state is None:
                    state = getattr(database, "pgcode", None)
                if type(state) is str and state in _DATABASE_STATES:
                    return _DATABASE_STATES[state]
            if isinstance(current, TimeoutError):
                return "deadline"
            current = current.__cause__ or current.__context__
    except Exception:
        # Diagnosis is observational even if an exception has hostile attributes.
        pass
    return fallback


def visual_event(
    stage: str,
    outcome: str,
    *,
    error: Exception | None = None,
    http_status: int | None = None,
    byte_count: int | None = None,
    image_count: int | None = None,
    duration_ms: int | None = None,
) -> None:
    sink = _sink.get()
    if sink is None or stage not in _STAGES or outcome not in _OUTCOMES:
        return
    fields: dict[str, object] = {"visual_stage": stage, "visual_outcome": outcome}
    if error is not None:
        password_failure = _loaded_error(
            error,
            "game_market_intel.authentication.password_revalidation",
            "PasswordRevalidationUnavailable",
        )
        database_failure = isinstance(
            error, (SQLAlchemyError, PersistenceError)
        ) or _loaded_error(error, "psycopg", "Error")
        fields["failure_kind"] = (
            "timeout"
            if isinstance(error, httpx.TimeoutException)
            else "transport"
            if isinstance(error, httpx.TransportError)
            else "invalid_json"
            if isinstance(error, json.JSONDecodeError)
            else "password_revalidation"
            if password_failure
            else "database"
            if database_failure
            else "validation"
            if isinstance(error, ValueError)
            else "internal"
        )
        if database_failure or password_failure:
            fields["database_reason"] = _database_reason(error)
    for name, value, limit in (
        ("http_status", http_status, 599),
        ("byte_count", byte_count, 8 * 1024 * 1024),
        ("image_count", image_count, 3),
        ("duration_ms", duration_ms, 3_600_000),
    ):
        if type(value) is int and 0 <= value <= limit:
            fields[name] = value
    try:
        sink(fields)
    except Exception:
        pass


@contextmanager
def visual_step(stage: str) -> Iterator[None]:
    started = time.monotonic()
    visual_event(stage, "started")
    try:
        yield
    except Exception as error:
        visual_event(
            stage,
            "failed",
            error=error,
            duration_ms=max(0, round((time.monotonic() - started) * 1000)),
        )
        raise
    else:
        visual_event(
            stage,
            "completed",
            duration_ms=max(0, round((time.monotonic() - started) * 1000)),
        )
