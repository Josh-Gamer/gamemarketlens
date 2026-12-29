"""Provider-independent completion paths confer no new SQL business authority."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from time import monotonic
from uuid import UUID

_SESSION: ContextVar[tuple[UUID, UUID, bytes] | None] = ContextVar(
    "gmi_password_check_session", default=None
)
_FIRST_BINDING: ContextVar[UUID | None] = ContextVar(
    "gmi_password_first_binding", default=None
)


def checking_session() -> tuple[UUID, UUID, bytes] | None:
    return _SESSION.get()


def first_binding_owner() -> UUID | None:
    return _FIRST_BINDING.get()


@contextmanager
def completing_first_binding(owner: UUID) -> Iterator[None]:
    """Only the committed trusted handoff installs this process-local context."""
    token = _FIRST_BINDING.set(owner)
    try:
        yield
    finally:
        _FIRST_BINDING.reset(token)


@contextmanager
def protected_session(owner: UUID, session: UUID, digest: bytes) -> Iterator[None]:
    token = _SESSION.set((owner, session, digest))
    try:
        yield
    finally:
        _SESSION.reset(token)


_DEADLINE: ContextVar[float | None] = ContextVar(
    "gmi_security_check_deadline", default=None
)


@contextmanager
def execution_budget(seconds: float) -> Iterator[None]:
    with execution_deadline(monotonic() + max(0.0, seconds)):
        yield


@contextmanager
def execution_deadline(proposed: float) -> Iterator[None]:
    """Narrow the monotonic deadline without restarting a handoff clock."""
    previous = _DEADLINE.get()
    token = _DEADLINE.set(min(previous, proposed) if previous is not None else proposed)
    try:
        yield
    finally:
        _DEADLINE.reset(token)


def check_deadline(maximum: float) -> float:
    proposed = monotonic() + maximum
    current = _DEADLINE.get()
    return min(proposed, current) if current is not None else proposed


_COMPLETION: ContextVar[bool] = ContextVar("password_safety_completion", default=False)


def completing_only() -> bool:
    return _COMPLETION.get()


@contextmanager
def completion_scope(enabled: bool = True) -> Iterator[None]:
    token = _COMPLETION.set(enabled)
    try:
        yield
    finally:
        _COMPLETION.reset(token)
