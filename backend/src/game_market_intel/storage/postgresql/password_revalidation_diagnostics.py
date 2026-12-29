"""One safe failure record per independent password revalidation."""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from time import monotonic
from typing import Literal

from game_market_intel.authentication.password_revalidation import (
    PasswordEvidenceUnavailable,
)

_LOG = logging.getLogger(__name__)
_CURRENT: ContextVar[Check | None] = ContextVar("password_check_trace", default=None)
type Operation = Literal[
    "entry", "probe", "claim", "permit", "observe", "complete", "confirm"
]
type Stage = Literal[
    "prepare", "connect", "execute", "fetch", "result", "wait", "cleanup"
]


def _driver_name(error: BaseException) -> str:
    from psycopg import DatabaseError, Error, InterfaceError, OperationalError, errors

    # Never interpolate arbitrary exception class names from wrappers or subclasses.
    for allowed in (
        Error,
        DatabaseError,
        InterfaceError,
        OperationalError,
        errors.ConnectionTimeout,
        errors.ConnectionFailure,
        errors.LockNotAvailable,
        errors.QueryCanceled,
        errors.DeadlockDetected,
        errors.InvalidPassword,
        errors.InsufficientPrivilege,
    ):
        if type(error) is allowed:
            return allowed.__name__
    return "other"


def _cause(error: BaseException, stage: Stage) -> tuple[str, str, str]:
    from psycopg import Error, OperationalError
    from psycopg.errors import ConnectionTimeout

    from game_market_intel.authentication.business_session import (
        SessionAuthorizationRequired,
    )

    if isinstance(error, SessionAuthorizationRequired):
        return "invalid_session", "-", "-"
    if isinstance(error, PasswordEvidenceUnavailable):
        return "evidence_unavailable", "-", "-"
    if isinstance(error, asyncio.CancelledError):
        return "cancelled", "-", "-"
    driver = "-"
    current: BaseException | None = error
    seen: set[int] = set()
    for _ in range(8):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        if isinstance(current, Error):
            driver = _driver_name(current)
            code = current.sqlstate
            if type(code) is str and re.fullmatch("[A-Z0-9]{5}", code):
                if code == "55P03":
                    message = current.diag.message_primary
                    if message == "canceling statement due to lock timeout":
                        return "lock_timeout", code, driver
                    return "lock_unavailable", code, driver
                if code == "57014":
                    message = current.diag.message_primary
                    if message == "canceling statement due to statement timeout":
                        return "statement_timeout", code, driver
                    return "query_cancelled", code, driver
                if code.startswith("08"):
                    return "connection_failed", code, driver
                if code.startswith("28"):
                    return "database_authentication", code, driver
                reason = {
                    "42501": "permission_denied",
                    "GM401": "account_denied",
                    "GM412": "observation_conflict",
                    "40P01": "deadlock",
                }.get(code, "unknown")
                return reason, code, driver
            if stage == "connect" and isinstance(current, ConnectionTimeout):
                return "connection_timeout", "-", driver
        origin = getattr(current, "orig", None)
        if isinstance(origin, BaseException):
            current = origin
        elif current.__cause__ is not None or current.__suppress_context__:
            current = current.__cause__
        else:
            current = current.__context__
    if stage == "connect":
        if isinstance(error, (ConnectionTimeout, TimeoutError)):
            return "connection_timeout", "-", driver
        if isinstance(error, (OperationalError, OSError)):
            return "connection_failed", "-", driver
    return "unknown", "-", driver


@dataclass(slots=True, repr=False)
class Check:
    operation: Operation = "entry"
    stage: Stage = "prepare"
    began: float = field(default_factory=monotonic)
    started: float = field(default_factory=monotonic)
    outer: float | None = None
    timer: asyncio.Timeout | None = None
    expired: bool = False
    failed: bool = False

    def enter(self, operation: Operation) -> None:
        self.operation = operation
        self.step("prepare")

    def step(self, stage: Stage) -> None:
        self.stage = stage
        self.started = monotonic()

    def evidence(self, bound: object) -> None:
        # A false receipt alone cannot distinguish expiry from a policy change.
        if type(bound) is str:
            try:
                self.expired = datetime.fromisoformat(bound) <= datetime.now(UTC)
            except (ValueError, TypeError, OverflowError):
                pass

    def failure(self, error: BaseException) -> None:
        if self.failed:
            return
        self.failed = True
        try:
            now = monotonic()
            reason, code, driver = _cause(error, self.stage)
            if (
                self.timer
                and self.timer.expired()
                and isinstance(error, (asyncio.CancelledError, TimeoutError))
            ):
                reason = "outer_timeout"
            elif self.operation == "entry":
                if reason == "invalid_session":
                    reason = "owner_mismatch"
                elif self.outer is not None and self.timer is None:
                    reason = "insufficient_budget"
            remaining = (
                -1 if self.outer is None else max(0, int((self.outer - now) * 1000))
            )
            _LOG.warning(
                "password_revalidation_gateway_failed operation=%s stage=%s "
                "reason=%s sqlstate=%s elapsed_ms=%d stage_ms=%d remaining_ms=%d "
                "evidence=%s driver=%s",
                self.operation,
                self.stage,
                reason,
                code,
                max(0, int((now - self.began) * 1000)),
                max(0, int((now - self.started) * 1000)),
                remaining,
                "expired" if self.expired else "unconfirmed",
                driver,
            )
        except (Exception, asyncio.CancelledError):
            # A broken diagnostic or sink can neither grant nor revoke access.
            pass


def current() -> Check:
    return _CURRENT.get() or Check()


@contextmanager
def monitoring() -> Iterator[Check]:
    check = Check()
    token = _CURRENT.set(check)
    try:
        yield check
    except BaseException as error:
        check.failure(error)
        raise
    finally:
        _CURRENT.reset(token)
