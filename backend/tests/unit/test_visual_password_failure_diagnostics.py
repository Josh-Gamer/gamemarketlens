"""Wrapped safety failures keep finite causes, never private exception details."""

from __future__ import annotations

import json

import pytest
from psycopg.errors import LockNotAvailable, QueryCanceled

from game_market_intel.authentication.password_revalidation import (
    PasswordRevalidationUnavailable,
)
from game_market_intel.publication.visual_diagnostics import (
    reset_visual_observer,
    set_visual_observer,
    visual_event,
)

PRIVATE = "PRIVATE_SQL_PROVIDER_CREDENTIAL"


@pytest.mark.parametrize(
    ("cause", "reason"),
    [
        (LockNotAvailable(PRIVATE), "lock_unavailable"),
        (QueryCanceled(PRIVATE), "query_cancelled"),
        (TimeoutError(PRIVATE), "deadline"),
        (RuntimeError(PRIVATE), "unknown"),
    ],
)
def test_password_wrapper_retains_only_allowlisted_cause(
    cause: Exception, reason: str
) -> None:
    rows: list[dict[str, object]] = []
    token = set_visual_observer(rows.append)
    try:
        try:
            try:
                raise cause
            except Exception:
                raise PasswordRevalidationUnavailable() from None
        except PasswordRevalidationUnavailable as error:
            visual_event("artwork_web_status", "failed", error=error)
    finally:
        reset_visual_observer(token)
    assert rows == [
        {
            "visual_stage": "artwork_web_status",
            "visual_outcome": "failed",
            "failure_kind": "password_revalidation",
            "database_reason": reason,
        }
    ]
    assert PRIVATE not in json.dumps(rows)


def test_direct_driver_error_and_cyclic_context_are_bounded() -> None:
    rows: list[dict[str, object]] = []
    error = PasswordRevalidationUnavailable()
    error.__context__ = error
    token = set_visual_observer(rows.append)
    try:
        visual_event("artwork_pdf_status", "failed", error=LockNotAvailable(PRIVATE))
        visual_event("artwork_status", "failed", error=error)
    finally:
        reset_visual_observer(token)
    assert rows[0]["failure_kind"] == "database"
    assert rows[0]["database_reason"] == "lock_unavailable"
    assert rows[1]["database_reason"] == "unknown"
    assert PRIVATE not in json.dumps(rows)
