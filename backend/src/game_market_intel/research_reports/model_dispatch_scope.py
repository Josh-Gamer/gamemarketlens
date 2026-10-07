"""Request-local evidence of paid dispatch; never permission or durable state."""

from __future__ import annotations

from contextvars import ContextVar, Token
from threading import Event

_current: ContextVar[Event | None] = ContextVar("gmi_paid_dispatch", default=None)


def begin_dispatch_scope() -> tuple[Event, Token[Event | None]]:
    dispatched = Event()
    return dispatched, _current.set(dispatched)


def end_dispatch_scope(token: Token[Event | None]) -> None:
    _current.reset(token)


def mark_model_dispatched() -> None:
    # Called only after durable admission and execution registration succeed.
    dispatched = _current.get()
    if dispatched is not None:
        dispatched.set()
