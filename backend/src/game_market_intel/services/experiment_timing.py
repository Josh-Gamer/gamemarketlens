"""Bounded turn measurements. No payloads, URLs, credentials, identities or errors."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from datetime import datetime
from math import isfinite
from time import monotonic
from types import TracebackType
from typing import Literal, Protocol, get_args
from uuid import UUID

import httpx

SAMPLES_PER_RECEIPT = 48
_TURN_LIMIT = 2 * SAMPLES_PER_RECEIPT

type Phase = Literal[
    "schedule",
    "source_preflight",
    "source_check",
    "source_budget",
    "source_group",
    "source_turn",
    "source_parent",
    "source_lease",
    "source_ticket",
    "source_authority",
    "source_recheck",
    "seal_wait",
    "seal_refresh",
    "seal_write",
    "seal_readback",
    "response",
    "http_5xx",
    "http_error",
    "timing_overflow",
    "connect",
    "tls",
    "headers",
    "body",
    "permit",
    "permit_sql",
    "permit_commit",
    "network",
    "history_span",
    "record",
    "result_sql",
    "result_commit",
    "cleanup",
    "release",
    "withheld",
    "claim_turn",
    "claim_sql",
    "claim_commit",
    "launch_snapshot",
    "launch_intent",
    "launch_wake",
    "launch_session",
    "launch_replay",
    "launch_books",
    "launch_claim",
    "launch_checkpoint",
    "launch_readback",
    "launch_accept",
    "model_turn",
    "model_eligibility",
    "model_auth",
    "model_read",
    "model_reservation",
    "model_prior_binding",
    "model_request",
    "model_issue_auth",
    "model_issue",
    "model_issue_readback",
    "model_issue_check",
    "model_confirm_auth",
    "model_confirm_check",
    "model_fence_auth",
    "model_settle_prepare",
    "model_gate",
    "model_unit",
    "model_commit_check",
    "model_handoff",
    "model_rebuild",
    "model_inventory",
    "model_elapsed",
    "remaining_fence",
    "remaining_origin",
    "remaining_review",
    "remaining_lease",
    "remaining_lane",
    "remaining_day",
    "remaining_reply",
    "required_slack",
    "before_sql",
    "model_sql",
    "precommit",
    "model_commit",
    "model_confirm",
    "model_fence",
    "model_wire",
    "model_wire_budget",
    "model_write_headers",
    "model_write_body",
    "model_settle_margin",
    "model_result",
    "model_seen",
    "model_seen_readback",
    "model_settle",
    "model_settle_readback",
]
type Outcome = Literal["ok", "timeout", "cancelled", "transport", "failed"]
type Sample = tuple[int, Phase, int, Outcome]
type Sink = Callable[[tuple[Sample, ...]], None]
type StopCause = Literal[
    "session",
    "permission",
    "unavailable",
    "revoked",
    "ticket_stopped",
    "lease_expired",
    "lease_margin",
    "review_expired",
    "deadline_margin",
    "clock_reversal",
    "binding_mismatch",
]
type _Monitor = tuple[Sink, str | None]
_SINK: ContextVar[_Monitor | None] = ContextVar("study_timing", default=None)
_ACTIVE: ContextVar[Timing | None] = ContextVar("study_turn", default=None)
_TRACE: dict[str, Phase] = {
    "connection.connect_tcp": "connect",
    "connection.start_tls": "tls",
    "http11.send_request_headers": "model_write_headers",
    "http11.send_request_body": "model_write_body",
    "http11.receive_response_headers": "headers",
    "http11.receive_response_body": "body",
    "http2.send_request_headers": "model_write_headers",
    "http2.send_request_body": "model_write_body",
    "http2.receive_response_headers": "headers",
    "http2.receive_response_body": "body",
}


def wire_phase(prefix: str) -> Phase | None:
    """Allow only the fixed HTTP transport stages, never event payloads."""
    return _TRACE.get(prefix)


@dataclass(frozen=True)
class Budget:
    """A host can tighten a stage but never increase the adapter's limits."""

    overall: float
    cleanup: float
    stages: tuple[tuple[str, float], ...]
    minimum_network: float = 0.5
    minimum_record: float = 0.1

    def __post_init__(self) -> None:
        if (
            not self.stages
            or len(dict(self.stages)) != len(self.stages)
            or not all(name for name, _ in self.stages)
            or not all(
                isfinite(n) and n > 0
                for n in (
                    self.overall,
                    self.cleanup,
                    self.minimum_network,
                    self.minimum_record,
                    *(s for _, s in self.stages),
                )
            )
            or self.cleanup >= self.overall
        ):
            raise ValueError("Invalid source stage limits.")


@dataclass
class Wire:
    """Consume only fixed event names. Never inspect HTTP trace payloads."""

    timer: Timing
    pending: dict[Phase, float] = field(default_factory=dict, init=False)

    async def trace(
        self, name: str, info: object, *, failure: Outcome = "failed"
    ) -> None:
        prefix, _, event = name.rpartition(".")
        phase = wire_phase(prefix)
        if phase is None or (
            phase.startswith("model_write_") and self.timer.model is None
        ):
            return
        if event == "started":
            self.pending[phase] = self.timer.clock()
        elif phase in self.pending:
            if event == "complete":
                self.timer.append(phase, self.pending.pop(phase), "ok")
            elif event == "failed" and self.timer.model is not None:
                # A later response can succeed within this same model attempt.
                # Source requests still classify mapped HTTPX errors in finish().
                self.timer.append(phase, self.pending.pop(phase), failure)

    def finish(self, error: BaseException | None) -> None:
        # HTTPX maps lower-level exceptions at the transport boundary.
        for phase, start in self.pending.items():
            self.timer.append(phase, start, outcome(error) if error else "failed")
        self.pending.clear()


def blind_trace() -> Wire | None:
    """A request-scoped timer, independent of customer-visible transport status."""
    timer = _ACTIVE.get()
    return Wire(timer) if timer is not None and timer.model is not None else None


def outcome(error: BaseException | None) -> Outcome:
    if error is None:
        return "ok"
    if isinstance(error, asyncio.CancelledError):
        return "cancelled"
    if isinstance(error, (TimeoutError, httpx.TimeoutException)):
        return "timeout"
    if isinstance(error, httpx.TransportError):
        return "transport"
    return "failed"


@dataclass
class _Scope[T]:
    """Explicit exits preserve frozen source exceptions, including tracebacks."""

    key: ContextVar[T | None]
    value: T
    token: Token[T | None] = field(init=False)

    def __enter__(self) -> None:
        self.token = self.key.set(self.value)

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.key.reset(self.token)


def monitor(
    sink: Sink, *, request_id: str | None = None
) -> AbstractContextManager[None]:
    """Accept a non-secret reference from HTTP or an independent worker turn."""
    reference = None
    if type(request_id) is str and len(request_id) == 36:
        try:
            parsed = UUID(request_id)
            if parsed.version == 4 and str(parsed) == request_id:
                reference = request_id
        except ValueError:
            pass
    return _Scope(_SINK, (sink, reference))


def request_reference() -> str | None:
    observer = _SINK.get()
    return observer[1] if observer is not None else None


class ModelObserver(Protocol):
    cause: StopCause | None
    first: int | None

    def finish(self, phase: Phase, error: BaseException | None) -> None: ...


def expiry_cause(review: datetime, lease: datetime, deadline: datetime) -> StopCause:
    """Classify the binding deadline consistently when the review inherits a lease."""
    end = min(review, lease, deadline)
    if end == lease:
        return "lease_expired"
    return "deadline_margin" if end == deadline else "review_expired"


def stop_cause(cause: StopCause) -> None:
    """Mark an explicit decision only. Never infer revocation from an exception."""
    timer = _ACTIVE.get()
    if (
        timer is not None
        and timer.model is not None
        and timer.model.first is None
        and timer.model.cause is None
        and type(cause) is str
        and cause in get_args(StopCause.__value__)
    ):
        timer.model.cause = cause


@dataclass
class _Measure:
    timer: Timing
    phase: Phase
    start: float = field(init=False)

    def __enter__(self) -> None:
        self.start = self.timer.clock()

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self.timer.model is not None:
            try:
                self.timer.model.finish(self.phase, error)
            except Exception:
                # Preserve the operation even if the ancillary observer fails.
                pass
        try:
            self.timer.append(self.phase, self.start, outcome(error))
        except Exception:
            if self.timer.model is None:
                raise
            # Contact stop evidence is independent of the timing buffer.


class _Turn(_Scope["Timing"]):
    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        super().__exit__(kind, error, tb)
        observer = _SINK.get()
        if observer is not None:
            sink, _ = observer
            samples = tuple(self.value.samples)
            for start in range(0, len(samples), SAMPLES_PER_RECEIPT):
                try:
                    sink(samples[start : start + SAMPLES_PER_RECEIPT])
                except Exception:
                    # A failed receipt cannot suppress the next or change the turn.
                    pass


def quote_remaining(deadline: float, now: float, required: float) -> float:
    """Treat an exact clock deadline as equality even if subtraction rounds up."""
    if isfinite(deadline) and deadline == now + required:
        return required
    return deadline - now


def _milliseconds(seconds: float) -> int:
    # Restore nanosecond precision before truncating diagnostic milliseconds.
    # Never use this projection to decide whether work fits.
    return max(0, round(seconds * 1_000_000_000) // 1_000_000)


@dataclass
class Timing:
    slot: int
    clock: Callable[[], float] = monotonic
    samples: list[Sample] = field(default_factory=list, init=False)
    started: float | None = None
    model: ModelObserver | None = field(default=None, init=False, repr=False)

    def append(self, phase: Phase, start: float, outcome: Outcome) -> None:
        self.record(phase, _milliseconds(self.clock() - start), outcome)

    def record(self, phase: Phase, ms: int, result: Outcome) -> None:
        sample: Sample = (self.slot, phase, ms, result)
        if len(self.samples) < _TURN_LIMIT:
            self.samples.append(sample)
            return
        # At most two receipts. Preserve the initial timeline and make
        # diagnostic loss explicit even when the final operation succeeds.
        if not any(p == "timing_overflow" for _, p, _, _ in self.samples):
            self._retain((self.slot, "timing_overflow", 0, "failed"))
        # Preserve the aggregate handoff duration too, without dropping a
        # failure when all the available slots already describe errors.
        if result != "ok" or (
            phase == "seal_wait" and any(s[3] == "ok" for s in self.samples)
        ):
            self._retain(sample)

    def _retain(self, sample: Sample) -> None:
        # Prefer dropping a success. If all failed, keep the earliest
        # failures, the overflow marker and the newest failure.
        for i in reversed(range(len(self.samples))):
            if self.samples[i][3] == "ok":
                break
        else:
            i = -2 if self.samples[-1][1] == "timing_overflow" else -1
        self.samples.pop(i)
        self.samples.append(sample)

    def measure(self, phase: Phase) -> AbstractContextManager[None]:
        return _Measure(self, phase)

    def turn(self) -> AbstractContextManager[None]:
        return _Turn(_ACTIVE, self)

    def quote_budget(
        self,
        *,
        required: float,
        turn: float,
        group: float,
        parent: float,
        lease: float,
        ticket: float,
        authority: float,
    ) -> None:
        """Record the binding deadline and demand before permit and before send."""
        now = self.clock()
        budgets: tuple[tuple[Phase, float], ...] = (
            ("source_group", quote_remaining(group, now, required)),
            ("source_turn", quote_remaining(turn, now, required)),
            ("source_parent", quote_remaining(parent, now, required)),
            ("source_lease", lease),
            ("source_ticket", ticket),
            ("source_authority", authority),
        )
        if not all(isfinite(value) for _, value in budgets):
            raise ValueError("Invalid quote deadline.")
        phase, remaining = min(budgets, key=lambda row: row[1])
        insufficient = remaining <= required
        margin(phase, remaining, insufficient=insufficient)
        margin("source_budget", required, insufficient=insufficient)
        if insufficient:
            raise TimeoutError("Insufficient quote budget.")

    def remaining(
        self,
        limits: Budget,
        stage: str,
        start: float,
        deadline: float,
        *,
        issued: bool,
        valid_until: float | None = None,
    ) -> float:
        """Additional inner limit for profile work. Outer caps remain authoritative.

        Reserve the full revocation stage. Budget at least one more local
        round trip for the receipt using elapsed permit time as a proxy.
        This is a refusal bound, never a guarantee of a provider response.
        """
        now = self.clock()
        if (
            stage not in dict(limits.stages)
            or (valid_until is not None and not isfinite(valid_until))
            or self.started is None
            or not self.started <= start <= now
            or not isfinite(deadline)
        ):
            raise ValueError("Invalid profile timing scope.")
        end = min(
            deadline - limits.cleanup,
            self.started + limits.overall - limits.cleanup,
            start + dict(limits.stages)[stage],
            deadline if valid_until is None else valid_until,
        )
        reserve = (
            max(limits.minimum_record, now - start)
            if issued
            else 2 * limits.minimum_record
        )
        remaining = end - now - reserve
        if remaining < limits.minimum_network:
            self.append("withheld", now, "timeout")
            raise TimeoutError("Insufficient profile time before dispatch.")
        return remaining


def margin(phase: Phase, seconds: float, *, insufficient: bool = False) -> None:
    """Only elapsed and remaining durations, never absolute times or identifiers."""
    active = _ACTIVE.get()
    if active is not None:
        # A long lane or the UTC boundary must not suppress the turn in the
        # one-hour diagnostic envelope. This cap never affects a deadline.
        value = min(3_600_000, _milliseconds(seconds))
        result: Outcome = "timeout" if insufficient else "ok"
        try:
            active.record(phase, value, result)
        except Exception:
            if active.model is None:
                raise
            # The caller's original deadlines still decide the model turn.


def transaction(phase: Phase) -> AbstractContextManager[None]:
    """Measure only work performed inside this block."""
    timer = _ACTIVE.get()
    if timer is None or (
        timer.model is None and phase in ("model_unit", "model_commit_check")
    ):
        return nullcontext()
    return timer.measure(phase)
