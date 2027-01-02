"""Closed, numeric timing for one deployment observation. No messages or keys."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from math import isfinite
from time import monotonic
from typing import NamedTuple

from game_market_intel.api.bff_tenth_wait import CONTINUATION_CYCLES

from .standing_read_budget import PROTECTION


class Budget(NamedTuple):
    send: int
    response: int
    sample: int

    @classmethod
    def paired(
        cls, *, connect: int, approval: int, receive: int, journal: int
    ) -> Budget:
        # Each GET has one clock from dial through the last byte. The pair
        # also pays for entry, final independent approval and local records.
        send = connect + approval
        response = send + receive
        return cls(send, response, 2 * (response + approval) + journal)


LEGACY = Budget(8, 14, 30)
CONTINUATION = Budget(16, 20, 60)
# The first continuation used the old clock. Its first dial took 5.83 s
# and the following paired check took 20.79 s. These are engineering caps,
# never extra time on a task, lease, read permit or supplier request.
PAIRED = Budget.paired(connect=12, approval=26, receive=8, journal=6)


def budget(cycle: int) -> Budget:
    if type(cycle) is not int:
        raise ValueError("invalid_cycle")
    if cycle not in CONTINUATION_CYCLES:
        return LEGACY
    return CONTINUATION if cycle == CONTINUATION_CYCLES.start else PAIRED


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
LIMITS = ("sample", "send", "response", "turn", "target", "ticket")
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
INSTANCE_VERIFY = (
    "payload",
    "unsafe_json",
    "shape",
    "empty",
    "multiple",
    "item",
    "created_missing",
    "created_format",
    "startup_early",
    "startup_late",
    "created_mismatch",
    "id_missing",
    "id_mismatch",
    "deploy_early",
    "deploy_late",
    "status_missing",
    "status_mismatch",
    "ready_missing",
    "not_ready",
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
        and (
            value.reason in REASONS
            or (
                value.operation == "instance"
                and value.stage == "verify"
                and value.reason in INSTANCE_VERIFY
            )
        )
    ):
        return value
    return None


_active: ContextVar[Timer | None] = ContextVar("render_pair", default=None)


def restrict_read(seconds: float) -> None:
    """Tighten an active observation only. A permit is never minted here."""
    timer = _active.get()
    if timer is not None:
        if type(seconds) not in (float, int) or not isfinite(seconds):
            raise ValueError("invalid_read_clock")
        timer.restrict("ticket", monotonic() + seconds - PROTECTION)
        timer.remaining()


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

    group: tuple[str, float] | None = None

    def restrict(self, limit: str, end: float) -> None:
        # Keep ticket, lease and task limits even when the shorter send
        # clock is active and will later give way to the response clock.
        if self.group is not None and end < self.group[1]:
            self.group = limit, end
        if end < self.end:
            self.limit, self.end = limit, end

    def request(self, limit: str, end: float) -> None:
        if self.group is None:
            self.group = self.limit, self.end
        self.limit, self.end = self.group
        if end < self.end:
            self.limit, self.end = limit, end
        self.remaining()

    def complete(self) -> None:
        if self.group is None:
            raise ValueError("missing_request")
        self.limit, self.end = self.group
        self.group = None
        self.remaining()

    @contextmanager
    def scope(self) -> Iterator[None]:
        token = _active.set(self)
        try:
            yield
        finally:
            _active.reset(token)

    @contextmanager
    def part(self, label: str) -> Iterator[None]:
        """Emit nested measurements without resetting the outer phase."""
        start = monotonic()
        failed = True
        try:
            yield
            failed = False
        finally:
            self._publish(monotonic(), failed, label, start)

    def remaining(self) -> float:
        left = self.end - monotonic()
        if left <= 0:
            raise TimeoutError()
        return left

    def sending(self) -> None:
        self.attempted = True

    def _publish(
        self,
        at: float,
        failed: bool,
        label: str | None = None,
        start: float | None = None,
    ) -> None:
        sink = _sink.get()
        if sink is not None:
            try:
                sink(
                    Mark(
                        self.operation,
                        label or self.stage,
                        self.limit,
                        int((at - (self.since if start is None else start)) * 1e6),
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
