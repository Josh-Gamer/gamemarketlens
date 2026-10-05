"""Request-local observation of finite discovery projections; never provider data."""

from __future__ import annotations

from collections.abc import Callable
from contextvars import ContextVar, Token

Observer = Callable[[dict[str, object]], None]
_sink: ContextVar[Observer | None] = ContextVar("gmi_discovery_observer", default=None)


def set_discovery_observer(sink: Observer) -> Token[Observer | None]:
    return _sink.set(sink)


def reset_discovery_observer(token: Token[Observer | None]) -> None:
    _sink.reset(token)


def emit_discovery(fields: dict[str, object]) -> None:
    """Only the service's fixed, content-free projection reaches this observer."""
    sink = _sink.get()
    if sink is not None:
        try:
            sink(fields)
        except Exception:
            # Diagnostics cannot affect admission, results, cleanup or retries.
            pass
