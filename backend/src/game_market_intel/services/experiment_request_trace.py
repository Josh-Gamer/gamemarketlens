"""One content-free timeline for a controlled request, never a retry signal."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from time import monotonic_ns
from types import TracebackType
from typing import Literal, get_args

type Stage = Literal[
    "identity",
    "binding",
    "operation",
    "authorization",
    "transaction",
    "query",
    "parse",
    "history_read",
    "reconstruction",
    "projection",
    "candidates",
    "comparison_encode",
    "comparison_query",
    "comparison_read",
    "inheritance",
    "books",
    "readback",
    "worker",
    "claim",
    "checkpoint",
    "acceptance",
    "dispatch",
    "settlement",
    "commit",
    "final_authorization",
    "reply",
]
_STAGES = frozenset(get_args(Stage.__value__))
_ACTIONS = {
    "worker",
    "locate",
    "stage",
    "register",
    "read",
    "advance",
    "enter",
    "resume",
    "inventory",
    "release",
    "progress",
    "selection",
}
_MS = timedelta(milliseconds=1)
_CURRENT: ContextVar[Trace | None] = ContextVar("study_http_trace", default=None)


def _now() -> int | None:
    try:
        value = monotonic_ns()
        return value if type(value) is int and value >= 0 else None
    except Exception:
        return None


def _duration(start: int | None, end: int | None) -> int | None:
    return None if start is None or end is None or end < start else end - start


def _ms(ns: int | None) -> int | None:
    return None if ns is None else ns // 1_000_000


@dataclass
class Trace:
    report: Callable[[Exception], None]
    last_ok: Stage | None = None
    first_stop: Stage | None = None
    first_ms: int | None = None
    known_remaining_ms: int | None = None
    deadline: datetime | None = None
    preview_bound: str | None = None
    # Exclusive phase durations. Nested calls pause their parent. The
    # transaction phase includes setup and cleanup outside query and commit.
    elapsed_ns: dict[Stage, int | None] = field(default_factory=dict)
    calls: dict[Stage, int] = field(default_factory=dict)
    active: _Step | None = None
    found: bool | None = None
    started: int | None = field(default_factory=_now)

    def reject(
        self, phase: Stage, error: BaseException | None, now: int | None
    ) -> None:
        if self.first_stop is not None:
            return
        self.first_stop = phase
        if self.active is not None:
            self.active.pause(now)
            if self.active.phase == phase:
                self.first_ms = _ms(self.active.spent)
        if self.deadline is not None:
            try:
                self.known_remaining_ms = (self.deadline - datetime.now(UTC)) // _MS
            except Exception:
                pass
        if isinstance(error, Exception):
            try:
                self.report(error)
            except Exception:
                pass


@dataclass
class _Step:
    trace: Trace
    phase: Stage
    start: int | None
    parent: _Step | None
    spent: int | None = 0

    def pause(self, now: int | None) -> None:
        delta = _duration(self.start, now)
        self.spent = None if delta is None or self.spent is None else self.spent + delta
        self.start = None

    def __enter__(self) -> None:
        if self.parent is not None:
            self.parent.pause(self.start)
        self.trace.active = self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        now = _now()
        try:
            if self.trace.first_stop is None:
                if error is not None:
                    self.trace.reject(self.phase, error, now)
                else:
                    self.pause(now)
                    if self.phase != "operation":
                        self.trace.last_ok = self.phase
            # Stop charging all active frames at the first failure. Cleanup
            # still runs and is included in wall elapsed, never the failed step.
            elapsed = self.trace.elapsed_ns
            previous = elapsed.get(self.phase, 0)
            elapsed[self.phase] = (
                None
                if previous is None or self.spent is None
                else previous + self.spent
            )
            calls = self.trace.calls
            calls[self.phase] = calls.get(self.phase, 0) + 1
        except Exception:
            # Even a failed sink must leave the exception and cleanup intact.
            pass
        finally:
            self.trace.active = self.parent
            if self.parent is not None and self.trace.first_stop is None:
                self.parent.start = now


def step(phase: Stage) -> AbstractContextManager[None]:
    trace = _CURRENT.get()
    if (
        trace is None
        or trace.first_stop
        or type(phase) is not str
        or phase not in _STAGES
    ):
        return nullcontext()
    parent = trace.active
    if (
        parent is not None
        and phase == "authorization"
        and parent.phase == "final_authorization"
    ):
        return nullcontext()
    return _Step(trace, phase, _now(), parent)


def final_authorization(check: Callable[[], None]) -> None:
    with step("final_authorization"):
        check()


def limit(*deadlines: datetime) -> None:
    """Observe the earliest known binding. Never impose or refresh a limit."""
    trace = _CURRENT.get()
    if trace is not None:
        try:
            for end in deadlines:
                if type(end) is datetime and end.utcoffset() is not None:
                    trace.deadline = min(trace.deadline or end, end)
        except Exception:
            pass


def preview_limit(source: str, until: datetime) -> None:
    limit(until)
    try:
        observed = _CURRENT.get()
        if observed is not None and type(source) is str:
            if source in {"observation", "ticket", "order", "session"}:
                observed.preview_bound = (
                    source if observed.deadline == until else "prior"
                )
    except Exception:
        pass


def preview_remaining(now: datetime) -> None:
    """Report rounded-down milliseconds only. Admission uses the exact clock."""
    try:
        observed = _CURRENT.get()
        if observed is not None and observed.deadline is not None:
            observed.known_remaining_ms = (observed.deadline - now) // _MS
    except Exception:
        pass


def fail(phase: Stage, error: Exception | None = None) -> None:
    """Also record denials returned as HTTP responses, without their content."""
    trace = _CURRENT.get()
    if trace is not None and type(phase) is str and phase in _STAGES:
        try:
            trace.reject(phase, error, _now())
        except Exception:
            pass


def capture(error: Exception) -> bool:
    """Fold an in-scope failure into the deferred publication, at most once."""
    trace = _CURRENT.get()
    if trace is None:
        return False
    fail(trace.active.phase if trace.active is not None else "operation", error)
    return True


def located(found: object) -> None:
    trace = _CURRENT.get()
    if trace is not None and type(found) is bool:
        trace.found = found


def observe[T](
    action: str,
    execute: Callable[[], T],
    report: Callable[[Exception], None],
    emit: Callable[[dict[str, object]], None],
) -> T:
    try:
        trace = Trace(report)
        token = _CURRENT.set(trace)
    except Exception:
        return execute()
    try:
        with step("operation"):
            return execute()
    finally:
        _CURRENT.reset(token)
        try:
            emit(
                {
                    "action": (
                        action
                        if type(action) is str and action in _ACTIONS
                        else "unknown"
                    ),
                    "last_ok": trace.last_ok,
                    "first_stop": trace.first_stop,
                    "failed_step_ms": trace.first_ms,
                    "known_remaining_ms": trace.known_remaining_ms,
                    **(
                        {"preview_bound": trace.preview_bound}
                        if trace.preview_bound is not None
                        else {}
                    ),
                    "phase_ms": {k: _ms(ns) for k, ns in trace.elapsed_ns.items()},
                    "phase_calls": trace.calls,
                    "elapsed_ms": _ms(_duration(trace.started, _now())),
                    "found": trace.found if trace.first_stop is None else None,
                }
            )
        except Exception:
            pass
