"""Finite, content-free image diagnostics; observation cannot change delivery."""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar, Token

import httpx
from sqlalchemy.exc import SQLAlchemyError

_sink: ContextVar[Callable[[dict[str, object]], None] | None] = ContextVar(
    "gmi_visual_diagnostics", default=None
)
_STAGES = frozenset(
    {
        "configuration",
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
        fields["failure_kind"] = (
            "timeout"
            if isinstance(error, httpx.TimeoutException)
            else "transport"
            if isinstance(error, httpx.TransportError)
            else "invalid_json"
            if isinstance(error, json.JSONDecodeError)
            else "database"
            if isinstance(error, SQLAlchemyError)
            else "validation"
            if isinstance(error, ValueError)
            else "internal"
        )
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
