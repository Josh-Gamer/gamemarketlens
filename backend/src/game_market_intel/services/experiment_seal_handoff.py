"""Seal one endorsed retained comparison without advancing a model position."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from time import monotonic, sleep

from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.sources.database_failure_diagnostics import (
    database_failure_state,
)

from .experiment_bridge import Worker
from .experiment_fresh_run import Run
from .experiment_source_review import Witness
from .experiment_successor import Successor
from .experiment_timing import Timing, margin

# Whole request elapsed before the refusal in 5274. A floor for scheduling,
# never evidence that a previous seal committed or that its failure was a timeout.
LAST_SEAL_SECONDS = 46.065
SAFETY = 7.0


def require_time(
    now: datetime,
    end: datetime,
    *,
    observation: float,
    preparation: float = 0,
) -> None:
    # Charge preparation once. Keep time for final readback even on a fast run.
    work = max(LAST_SEAL_SECONDS - preparation, 20.0, preparation)
    left = (end - now).total_seconds()
    missing = left <= work + max(1.0, observation) + SAFETY
    margin("source_parent", left, insufficient=missing)
    if missing:
        raise TimeoutError("Insufficient comparison seal margin.")


def _ready(run: Run, proposal: Witness) -> tuple[Witness, float]:
    """Read immutable proposal metadata only. No transaction spans the wait."""
    worker = run.worker
    bridge = worker.bridge
    pin = run.sources.evidence.observed
    head = worker.lease.head
    pending = proposal.model_copy(update={"approved": None})
    refresh_by = min(
        worker.lease.until,
        worker.ticket.deadline,
        pin.expires,
        proposal.checked
        + timedelta(seconds=bridge.registration.comparison_seal_seconds),
    )
    # Bound the wait independently of wall-clock corrections.
    last = bridge.clock()
    cutoff = monotonic() + (refresh_by - last).total_seconds()
    conflicts = 0
    # At most one poll per two seconds plus three lock retries and the
    # final boundary check. The original readback deadline remains binding.
    for _ in range(bridge.registration.acquisition_seconds // 2 + 4):
        started = monotonic()
        if started + SAFETY >= cutoff or last + timedelta(seconds=SAFETY) >= refresh_by:
            break
        try:
            current = Witness.read(worker, pin, "strategy", head)
        except Exception as failure:
            # A metadata read can compete with the Operator's final row lock.
            # The unit of work has exited. Never retry a write or a denial.
            if (
                isinstance(failure, PermissionError)
                or database_failure_state(failure) != "55P03"
                or conflicts >= 3
            ):
                raise
            now = bridge.clock()
            if now < last or now + timedelta(seconds=SAFETY + 1) >= refresh_by:
                raise
            last = now
            conflicts += 1
            sleep(0.25 * conflicts)
            continue
        now = bridge.clock()
        elapsed = monotonic() - started
        if (
            current is None
            or current.model_copy(update={"approved": None}) != pending
            or now < last
            or now >= refresh_by
            or monotonic() >= cutoff
        ):
            raise PermissionError("Retained proposal or authority changed.")
        # SQL withholds this approval until the Operator has explicitly
        # acknowledged the separate Owner readback for the exact endorsement.
        if current.approved is not None:
            return current, elapsed
        if now >= proposal.checked + timedelta(
            seconds=bridge.registration.acquisition_seconds
        ):
            break
        last = now
        sleep(min(4.0, max(2.0, elapsed)))
    raise TimeoutError("Comparison readback not confirmed in time.")


def finish(
    lane: Successor,
    run: Run,
    proposal: Witness,
    *,
    remember: Callable[[Worker], None] | None = None,
) -> Run:
    """The caller holds the authenticated advance lock. No recursive advance."""
    worker = run.worker
    b = worker.bridge
    journal = run.sources.journal
    pin = run.sources.evidence.observed
    reg = b.registration
    if (
        not isinstance(reg.seal_retry, str)
        or reg.effective_path(2)
        or b.reference_gate is None
        or b.reference_gate.expected != pin
        or replace(b, reference_gate=None) != lane.study.bridge
        or worker.window is not None
        or journal.ticket != worker.ticket
        or worker.ticket.lane != 2
        or worker.ticket.ticket != lane.plan.ticket
        or journal.head != worker.lease.head
        or journal.head != proposal.prior
        or len(journal.checkpoints) != 1
        or journal.steps
        or journal.position != 2
    ):
        raise PermissionError("Wrong comparison handoff.")
    if remember is not None:
        remember(worker)
    waiting = Timing(HISTORY)
    with waiting.turn(), waiting.measure("seal_wait"):
        signed, latency = _ready(run, proposal)
    timing = Timing(HISTORY)
    with timing.turn():
        began = monotonic()
        end = min(
            signed.checked + timedelta(seconds=reg.comparison_seal_seconds),
            worker.ticket.deadline,
            pin.expires,
            reg.order.closes,
        )
        require_time(b.clock(), end, observation=latency)
        with timing.measure("seal_refresh"):
            # No reuse of a pre-signature snapshot or its old authority.
            state = lane.position()
            if (
                state.journal != journal
                or state.snapshot != run.snapshot
                or state.gate is None
                or state.gate.expected != pin
                or state.trace is None
                or state.trace.receipts
                or state.vote is not None
                or state.second is not None
            ):
                raise PermissionError("Different journal before sealing.")
            held = (
                replace(worker, bridge=lane.study.bridge)
                if b.clock() < worker.lease.until
                else None
            )
            fresh = lane.claim(state, held, run.resources, run.client)
            if remember is not None:
                remember(fresh.worker)
            fresh.check()
            fresh.sources.admit(fresh.worker)
            if (
                fresh.sources.journal != journal
                or fresh.sources.evidence.observed != pin
                or fresh.sources.approved(fresh.worker, "strategy") != signed
            ):
                raise PermissionError("Unconfirmed comparison handoff.")
        require_time(
            b.clock(),
            min(end, fresh.sources.until, fresh.worker.lease.until),
            observation=latency,
            preparation=monotonic() - began,
        )
        if fresh.seal_comparison(signed) != "wait":
            raise PermissionError("Unexpected comparison continuation.")
        return fresh
