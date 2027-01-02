"""Closed, numeric timing for one deployment observation. No messages or keys."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from time import monotonic
from typing import NamedTuple

from game_market_intel.api.bff_tenth_wait import CONTINUATION_CYCLES


class Budget(NamedTuple):
    send: int
    response: int
    sample: int


# The complete response includes the send. Both GETs and all their checks
# share one sample deadline, always subject to the earlier task/lease limits.
LEGACY = Budget(8, 14, 30)
CONTINUATION = Budget(16, 20, 60)


def budget(cycle: int) -> Budget:
    if type(cycle) is not int:
        raise ValueError("invalid_cycle")
    return CONTINUATION if cycle in CONTINUATION_CYCLES else LEGACY


OPERATIONS = ("pair", "deploy", "instance")
STAGES = (
    "entry",
    "claim",
    "context",
    "connect",
    "authority",
    "send",
    "head",
    "body",
    "verify",
    "confirm",
    "record",
    "readback",
    "close",
)
LIMITS = ("sample", "send", "response", "turn", "target")
REASONS = (
    "blocked",
    "timeout",
    "io",
    "invalid",
    "closed",
    "binding",
    "approval",
    "activity",
    "recheck",
    "turn_clock",
    "revoked",
    *LIMITS,
)


class Failure(NamedTuple):
    operation: str
    stage: str
    reason: str


class Mark(NamedTuple):
    operation: str
    stage: str
    limit: str
    elapsed_us: int
    total_us: int
    left_us: int
    attempted: bool
    failed: bool


_sink: ContextVar[Callable[[Mark], None] | None] = ContextVar(
    "standing_observation", default=None
)


@contextmanager
def reporting(sink: Callable[[Mark], None]) -> Iterator[None]:
    """Only the executing observer publishes. Reporting never grants access."""
    token = _sink.set(sink)
    try:
        yield
    finally:
        _sink.reset(token)


def validated(value: object) -> Failure | None:
    if (
        type(value) is Failure
        and all(type(part) is str for part in value)
        and value.operation in OPERATIONS
        and value.stage in STAGES
        and value.reason in REASONS
    ):
        return value
    return None


@dataclass(slots=True)
class Timer:
    start: float
    end: float
    since: float
    stage: str = "entry"
    operation: str = "pair"
    limit: str = "sample"
    attempted: bool = False
    failure: Failure | None = None

    def restrict(self, limit: str, end: float) -> None:
        if end < self.end:
            self.limit, self.end = limit, end

    def remaining(self) -> float:
        left = self.end - monotonic()
        if left <= 0:
            raise TimeoutError()
        return left

    def sending(self) -> None:
        self.attempted = True

    def _publish(self, at: float, failed: bool) -> None:
        sink = _sink.get()
        if sink is not None:
            try:
                sink(
                    Mark(
                        self.operation,
                        self.stage,
                        self.limit,
                        int((at - self.since) * 1e6),
                        int((at - self.start) * 1e6),
                        int((self.end - at) * 1e6),
                        self.attempted,
                        failed,
                    )
                )
            except Exception:
                pass

    def step(self, stage: str, operation: str | None = None) -> None:
        at = monotonic()
        self._publish(at, False)
        self.stage, self.since = stage, at
        if operation is not None:
            self.operation, self.attempted = operation, False

    def finish(self, error: Exception | None = None) -> None:
        if self.failure is not None:
            return
        at = monotonic()
        if error is not None:
            reason = "blocked"
            failure = validated(vars(error).get("observation"))
            if failure is not None:
                reason = failure.reason
            elif isinstance(error, TimeoutError):
                reason = self.limit if at >= self.end else "timeout"
            elif isinstance(error, OSError):
                reason = "io"
            elif isinstance(error, (ValueError, TypeError)):
                reason = "invalid"
            self.failure = failure or Failure(self.operation, self.stage, reason)
        self._publish(at, error is not None)
