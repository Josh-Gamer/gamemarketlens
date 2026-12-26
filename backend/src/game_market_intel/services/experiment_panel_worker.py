"""Drive one explicitly accepted, two-game panel without an HTTP lifecycle.

The only admissible start is a server-side receipt for the original panel
checkpoint and session. Queue creation, a browser cursor and a new login
are not substitutes. No provider retrieval, release, new ticket or vote output.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal
from uuid import UUID

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
    current_authorization,
)
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Checkpoint,
)
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_bridge import Worker
from .experiment_panel_recovery import Finding, inspect
from .experiment_snapshot import Snapshot
from .experiment_statement import independent
from .experiment_successor import Position, Successor
from .experiment_supervisor import Client, Status


@dataclass(frozen=True, repr=False)
class Start:
    """Restricted queue projection. Never constructed from an HTTP payload."""

    proof: BusinessSessionAuthorization
    release: str
    registration: Hash
    ticket: UUID
    checkpoint: Hash
    accepted: datetime
    until: datetime

    def require(self, at: datetime) -> None:
        require_utc(self.accepted)
        require_utc(self.until)
        require_utc(at)
        if not self.accepted <= at < self.until <= self.proof.admission_deadline:
            raise PermissionError("Inactive panel acceptance.")


@dataclass(frozen=True)
class Result:
    status: Literal["complete", "blocked", "reconcile"]
    finding: Finding | None = None


def _verified(
    start: Start,
    snap: Snapshot,
    journal: Journal,
    policy: ResearchCostPolicy,
    now: datetime,
) -> Finding | None:
    start.require(now)
    ticket = journal.ticket
    if (
        len(snap.slices) != 3
        or tuple(s.ticket.lane for s in snap.slices) != (1, 2, 0)
        or any(s.ticket.stopped is None for s in snap.slices[:2])
        or snap.slices[-1].ticket != ticket
        or journal.head != snap.slices[-1].head
        or ticket.ticket != start.ticket
        or not journal.checkpoints
        or not snap.slices[-1].entries
        or journal.checkpoints[0] != snap.slices[-1].entries[0]
        or journal.checkpoints[0].kind != "panel"
        or journal.checkpoints[0].head != start.checkpoint
        or journal.checkpoints[0].evidence != ticket.binding
        or not ticket.opens <= journal.checkpoints[0].recorded <= start.accepted
        or (journal.steps and journal.steps[0].prepared.recorded < start.accepted)
        or start.until > ticket.deadline
        or not 0 <= journal.position <= 36
    ):
        raise PermissionError("Different panel or acceptance.")
    if not journal.steps:
        if (
            ticket.stopped is not None
            or len(journal.checkpoints) != 1
            or journal.head != start.checkpoint
            or snap.slices[-1].records
        ):
            raise PermissionError("Unverified initial panel.")
        return None
    return inspect(
        snap,
        journal,
        journal.steps[-1].ledger.operation,
        policy,
        at=now,
        withdrawn=False,
    )


def drive(
    start: Start,
    policy: ResearchCostPolicy,
    clock: Callable[[], datetime],
    current: Callable[[], None],
    read: Callable[[], Position],
    advance: Callable[[Position], Status],
) -> Result:
    """Only a confirmed transition allows another business step.

    A lost write acknowledgement can be reconciled on a fresh connection.
    No second attempt is made on an unchanged head, even for a reservation.
    The claim and the contact fence still decide between concurrent workers.
    """
    before: Journal | None = None
    status: Status | None = None
    # At most 36 prepare/skip steps, 36 replies, one seal and a final read.
    for _ in range(74):
        start.require(clock())
        current()
        frame = read()
        j, snap, vote = frame.journal, frame.snapshot, frame.vote
        if j is None or vote is None or vote.journal != j:
            raise PermissionError("No verified panel.")
        finding = _verified(start, snap, j, policy, clock())
        if finding is not None and finding.stage not in (
            "answered",
            "skipped",
            "reserved",
        ):
            return Result("reconcile", finding)
        if before is not None:
            if j.head == before.head:
                return Result("reconcile", finding)
            sent = bool(before.steps and before.steps[-1].state == "reserved")
            seal = before.position == 36 and not sent
            if (
                not any(e.prior == before.head for e in snap.slices[-1].entries)
                or j.position != before.position + int(not sent and not seal)
                or not finding
                or (sent and finding.stage != "answered")
                or (
                    not sent
                    and not seal
                    and finding.stage not in ("skipped", "reserved")
                )
                or (seal != (j.ticket.stopped is not None))
            ):
                return Result("reconcile", finding)
            if status not in ("recorded", "answered", "closed", "unknown"):
                return Result("blocked", finding)
        phase = vote.phase(snap)
        if phase == "complete":
            if (
                j.position != 36
                or j.ticket.stopped is None
                or len(j.checkpoints) != 2
                or j.checkpoints[-1].kind != "review"
            ):
                raise PermissionError("Unverified panel seal.")
            return Result("complete")
        if (
            phase != "advance"
            or j.ticket.stopped is not None
            or frame.voting_gate is None
            or any(c.received is None for c in snap.events)
        ):
            return Result("blocked", finding)
        current()
        start.require(clock())
        before = j
        status = advance(frame)
        if status == "wait":
            return Result("blocked", finding)
    return Result("reconcile")


def _sealed(before: Position, after: Position) -> None:
    """Only the expected terminal entry may have changed since the last vote."""
    vote, final = before.vote, after.vote
    if (
        vote is None
        or final is None
        or not isinstance(vote.step, Checkpoint)
        or vote.step.kind != "review"
        or vote.journal.position != 36
        or vote.journal.ticket.stopped is not None
        or vote.panel.key != final.panel.key
        or final.phase(after.snapshot) != "complete"
        or final.journal != after.journal
        or len(final.journal.checkpoints) != 2
        or final.journal.ticket.stopped is None
        or final.journal.ticket.model_copy(update={"stopped": None})
        != vote.journal.ticket
        or before.snapshot.slices[:2] != after.snapshot.slices[:2]
        or before.snapshot.events != after.snapshot.events
    ):
        raise PermissionError("Unverified panel closure.")
    previous, latest = before.snapshot.slices[-1], after.snapshot.slices[-1]
    mark = final.journal.checkpoints[-1]
    if (
        mark.kind != "review"
        or mark.prior != vote.step.head
        or mark.evidence != vote.step.proof
        or mark.content != vote.step.payload
        or previous.head != mark.prior
        or latest.head != mark.head
        or latest.entries != (*previous.entries, mark)
        or latest.records != previous.records
        or latest.checks != previous.checks
    ):
        raise PermissionError("Changed terminal evidence.")


def resume(
    lane: Successor,
    start: Start,
    active: Callable[[], Start],
    client: Client,
    *,
    sealed: Callable[[], bool] | None = None,
    previous: Worker | None = None,
    occupied_until: datetime | None = None,
) -> Result:
    """Run on a dedicated service thread with a fresh server-side grant.

    The queue owner must supply an independently authenticated, still-active
    start reader. A disconnected browser contributes no authorization here.
    """
    original = lane.study.bridge
    reg = original.registration
    proof = start.proof
    admission = current_authorization()
    if (
        original.permit is None
        or original.repair is not None
        or original.policy.synthetic
        or proof.owner != reg.order.owner
        or start.registration != reg.seal
        or start.release != reg.deployment
        or start.release != original.release()
        or admission is None
        or admission != proof
        or admission.admission_deadline < start.until
    ):
        raise PermissionError("Foreign panel worker.")
    permit = original.permit
    if previous is not None and (
        previous.bridge is not original
        or previous.ticket.ticket != start.ticket
        or previous.ticket.lane != 0
        or previous.window is not None
        or occupied_until != previous.lease.until
    ):
        raise PermissionError("Unrelated panel handoff.")
    if occupied_until is not None:
        require_utc(occupied_until)

    def current() -> None:
        start.require(original.clock())
        observed = current_authorization()
        if (
            original.release() != start.release
            or observed is None
            or observed != proof
            or observed.admission_deadline < start.until
        ):
            raise PermissionError("Stale service or session.")

    def ready() -> None:
        current()
        permit()
        fresh = active()
        if fresh != start or fresh.proof.admission_deadline < start.until:
            raise PermissionError("Changed start or earlier cutoff.")
        current()

    bridge = replace(original, permit=ready)
    bound = replace(lane, study=replace(lane.study, bridge=bridge))
    worker = replace(previous, bridge=bridge) if previous is not None else None

    closing: Position | None = None

    def read() -> Position:
        if closing is None:
            return bound.position()
        # A committed seal stops the queue, so it cannot authorize wake().
        # Read only with the original session and independent custody proof.
        current()
        if sealed is None or sealed() is not True:
            raise PermissionError("No durable panel seal.")
        terminal = lane.position()
        _sealed(closing, terminal)
        if sealed() is not True:
            raise PermissionError("Changed seal authority.")
        current()
        return terminal

    def advance(frame: Position) -> Status:
        nonlocal worker, closing
        if frame.vote is None or frame.voting_gate is None:
            raise PermissionError("Missing independent gate.")
        if worker is not None and bridge.clock() >= worker.lease.until:
            worker = None
        ready()
        if worker is None and occupied_until is not None:
            if bridge.clock() < occupied_until:
                return "wait"
        step = frame.vote.step
        if isinstance(step, Checkpoint):
            if step.kind != "review" or sealed is None:
                raise PermissionError("Independent seal readback required.")
            closing = frame
        try:
            result, held = frame.vote.execute(
                bridge, frame.voting_gate, frame.snapshot, worker, client
            )
        except Exception:
            if closing is None:
                raise
            # Includes a lost commit reply and loss of wake authority after
            # the write. The next iteration can only read the exact seal.
            return "unknown"
        worker = replace(held, bridge=bridge)
        return result

    # Clamp a renewed session to the original acceptance. A writer still
    # validates the database lease and revocations on every dispatch.
    start.require(bridge.clock())
    with authorization_scope(replace(proof, idle_deadline=start.until)):
        try:
            return drive(start, bridge.policy, bridge.clock, current, read, advance)
        except Exception:
            if closing is not None:
                return Result("reconcile")
            # A business rejection or transport failure must never issue another
            # vote here. Seek a fresh independent statement even if restoring
            # an invalid vote through the normal progress path failed.
            try:
                ready()
                snap = bridge.snapshot()
                independent(bridge, snap)
                last = snap.slices[-1]
                journal = Journal.read(
                    reg.order,
                    last.ticket,
                    last.entries,
                    last.records,
                    expected=reg.scope,
                    head=last.head,
                    policy=bridge.policy,
                    registration=reg,
                )
                item = _verified(start, snap, journal, bridge.policy, bridge.clock())
                return Result("reconcile", item)
            except Exception:
                return Result("reconcile")
