"""One leased research transition after the two protected citations.

The host resolves the owner, release, decision and inventory channel outside
the worker. Every invocation reconstructs the prefix and the actual journal.
An interrupted call never supplies a new action to the next invocation.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from hashlib import sha256
from time import monotonic
from typing import Protocol

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_inventory as scoring,
)
from game_market_intel.research_reports.quality_pair.experiment_field_review import (
    SCOPED_REVIEW,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    after_root,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case
from game_market_intel.research_reports.quality_pair.experiment_scoped_review import (
    NoReviewChange,
)
from game_market_intel.research_reports.quality_pair.experiment_segments import (
    SEGMENT_REVIEW,
)
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_bridge import Worker
from .experiment_confirmation import Confirmations
from .experiment_origin import Origin
from .experiment_prefix_decision import Decision
from .experiment_snapshot import Snapshot
from .experiment_statement import independent
from .experiment_supervisor import Client, Status, attempt, dispatch
from .experiment_timing import Timing, expiry_cause, margin, stop_cause, transaction
from .experiment_witness import Receipt


class Inventory(Protocol):
    """Separate approval channel. The browser cannot supply either value."""

    def proposal(self, decision: Decision, need: Need) -> scoring.Approval: ...
    def approved(self, decision: Decision, head: Hash) -> Hash: ...


def reviewed(worker: Worker, journal: Journal, head: Hash, expected: Hash) -> Receipt:
    """Match the current review with the immutable SC135 Operator receipt."""
    bridge = worker.bridge
    reg, ticket = bridge.registration, worker.ticket
    result = Receipt.read(
        *Confirmations(bridge).receipt(reg.seal, ticket.ticket, ticket.binding, head)
    )
    review = result.review
    marks = journal.checkpoints
    ready = journal.inventory_start(reg)
    if (
        result.approval != expected
        or result.root != marks[0].evidence
        or review.policy != scoring.POLICY
        or review.batch != reg.scope
        or review.sample != reg.targets[ticket.lane - 1].key
        or review.upstream
        != digest(["cited-draft-v1", reg.seal, result.root, marks[1].evidence, head])
        or not ready <= result.frozen <= bridge.clock() < ticket.deadline
    ):
        raise ValueError("Unconfirmed inventory or draft timing.")
    return result


def confirmed(worker: Worker, head: Hash, *, terminal: bool = False) -> Journal:
    bridge = worker.bridge
    snapshot = bridge.snapshot()  # Independent readback.
    independent(bridge, snapshot)
    if (
        not 1
        <= worker.ticket.lane
        == len(snapshot.slices)
        <= len(bridge.registration.targets)
    ):
        raise PermissionError("Unexpected continuation lane.")
    lane = snapshot.slices[-1]
    if (
        lane.head != head
        or (lane.ticket.stopped is not None) != terminal
        or lane.ticket.model_copy(update={"stopped": None}) != worker.ticket
    ):
        raise PermissionError("Unconfirmed continuation transition.")
    reg = bridge.registration
    return Journal.read(
        reg.order,
        lane.ticket,
        lane.entries,
        lane.records,
        head=head,
        expected=reg.scope,
        policy=bridge.policy,
        registration=reg,
    )


def advance(worker: Worker, inventory: Inventory, client: Client) -> Status:
    """Use an already claimed first lane, after both source checkpoints."""
    rebuilding = monotonic()
    bridge = worker.bridge
    head = worker.lease.head
    custody = bridge.custody
    if (
        not bridge.registration.continuation
        or bridge.reference_gate is None
        or custody is None
        or bridge.permit is None
        or worker.ticket.lane != 1
        or worker.ticket.stopped is not None
    ):
        raise PermissionError("Missing active first-lane review.")
    bridge.current()
    worker.args(head)
    state = Origin.read(worker, custody, head, resume=True)
    journal = state.journal
    marks = journal.checkpoints
    snapshot = state.snapshot
    if (
        snapshot is None
        or journal.head != head
        or journal.ticket != worker.ticket
        or len(marks) < 2
        or not journal.references
        or marks[1].kind != "strategy"
    ):
        raise PermissionError("Missing reviewed source marks.")
    gate = bridge.reference_gate
    pin = state.evidence.observed
    reconstructed = monotonic()
    since, horizon = state.evidence.current.prior.now, state.until

    def handoff() -> datetime:
        nonlocal since, horizon
        with Timing(journal.position).turn():
            margin("model_rebuild", reconstructed - rebuilding)
            margin("model_inventory", monotonic() - reconstructed)
            with transaction("model_handoff"):
                since, horizon = gate.dispatch_review(
                    worker, state.evidence, snapshot, journal, state.until
                )
        return horizon

    def current() -> None:
        bridge.current()
        worker.args(head)
        if not since <= bridge.clock() < horizon:
            raise PermissionError("Expired continuation review.")

    current()
    retained = None
    if bridge.registration.continuation.draft is None:
        strategy = state.compare(worker, custody)
    else:
        reviewed_data, _ = state.materials(worker, custody)
        strategy = reviewed_data.strategy
        retained = reviewed_data.retained
        if retained is None:
            raise PermissionError("Unconfirmed paid draft.")
    current()
    data = state.paid.root.collection

    def decide(endorsement: Hash | None) -> Action | Need | Checkpoint | Case:
        from .experiment_retained_sources import review_history

        history = None
        recovered = None
        rechecked = None
        if endorsement is not None and journal.review_protocol is not None:
            history, recovered, rechecked = review_history(worker, state)
            current()
        return after_root(
            bridge.registration,
            journal,
            data,
            strategy,
            state.paid.answers,
            bridge.policy,
            synthetic=False,
            destination=state.destination,
            inventory=endorsement,
            settled_draft=retained,
            reviewed=history,
            recovered=recovered,
            rechecked=rechecked,
        )

    def freeze(
        need: Need, proposal: scoring.Approval, expected: Hash, at: datetime
    ) -> Checkpoint:
        return scoring.LinkedInventory(
            state.destination, data, strategy, worker.ticket
        ).freeze(need, proposal, expected=expected, at=at)

    return perform(
        worker,
        inventory,
        client,
        snapshot,
        journal,
        pin,
        state.until,
        current,
        decide,
        freeze,
        handoff=handoff if retained is not None else None,
    )


def perform(
    worker: Worker,
    inventory: Inventory,
    client: Client,
    snapshot: Snapshot,
    journal: Journal,
    pin: Decision,
    until: datetime,
    current: Callable[[], None],
    decide: Callable[[Hash | None], Action | Need | Checkpoint | Case],
    freeze: Callable[[Need, scoring.Approval, Hash, datetime], Checkpoint],
    *,
    handoff: Callable[[], datetime] | None = None,
) -> Status:
    """Share reservation, confirmation and marking after each lane's own replay."""
    bridge, ticket = worker.bridge, worker.ticket
    marks, head = journal.checkpoints, journal.head
    if (
        not 1 <= ticket.lane == len(snapshot.slices) <= len(bridge.registration.targets)
        or journal.ticket != ticket
        or worker.lease.head != head
        or ticket.stopped is not None
        or journal.references != ticket.references(bridge.registration)
        or (ticket.lane == 1 and not journal.references)
    ):
        raise PermissionError("Wrong continuation lane.")
    approved: tuple[Hash, Hash] | None = None

    def check() -> None:
        if approved is not None:
            prior, expected = approved
            if inventory.approved(pin, prior) != expected:
                raise PermissionError("Inventory approval changed during execution.")
        current()
        if bridge.clock() >= until:
            stop_cause(expiry_cause(until, worker.lease.until, ticket.deadline))
            raise PermissionError("Expired continuation review.")

    check()
    endorsement = None
    if len(marks) > 2:
        prior = marks[2].prior
        endorsement = inventory.approved(pin, prior)
        approved = (prior, endorsement)
        receipt = reviewed(worker, journal, prior, endorsement)
        if (
            marks[2].evidence != receipt.proof
            or sha256(marks[2].content).hexdigest() != receipt.checksum
        ):
            raise PermissionError("Different signed inventory.")
        check()
    try:
        step = decide(endorsement)
    except NoReviewChange as stop:
        # Only a fresh, required slot may stop this way. Rebuild the same
        # decision on restart from the frozen votes and settled proposal.
        check()
        position = stop.slot.ordinal + 7
        if (
            journal.review_protocol
            != (
                SEGMENT_REVIEW
                if ticket.lane == 2 and bridge.registration.frozen
                else SCOPED_REVIEW
            )
            or len(marks) != 4
            or journal.position + 1 != position
            or any(s.state != "done" for s in journal.steps)
            or confirmed(worker, head) != journal
        ):
            raise PermissionError("Unconfirmed language repair stop.") from None
        check()
        logging.getLogger(__name__).warning(
            "study_review_blocked position=%d reason=%s", position, stop.reason
        )
        # Leave the required review unfilled for independent closeout. Never
        # synthesize a skip, a replacement vote or a zero-cost settlement.
        return "failed"
    check()
    if isinstance(step, Case):
        raise PermissionError("A sealed pair needs separate admission.")
    if step.head != head:
        raise PermissionError("Stale continuation action.")
    if isinstance(step, Action):
        p = step.proposal
        if (
            p.operation in journal.prefix
            or p.sample != bridge.registration.targets[ticket.lane - 1].sample
            or not len(journal.prefix) < p.position == p.slot <= 23
        ):
            raise PermissionError("Wrong successor position.")
        if step.kind in ("failed", "unknown"):
            return "unknown" if step.kind == "unknown" else "failed"
        if step.kind in ("prepare", "skip"):
            recorded = worker.prepare(step)
            saved = confirmed(worker, recorded)
            if (
                saved.position != p.position
                or not saved.steps
                or saved.steps[-1].ledger.operation != p.operation
                or saved.steps[-1].prepared.content != p.content
                or saved.steps[-1].state
                != ("done" if step.kind == "skip" else "reserved")
            ):
                raise PermissionError("Unconfirmed reservation.")
            return "recorded"
        index = attempt(snapshot, step, bridge.clock())
        if index is None:
            return "wait"
        if handoff is not None:
            if ticket.lane != 1 or approved is None:
                raise PermissionError("Missing signed draft.")
            until = handoff()

        def authorize() -> None:
            # Includes the last check after the committed confirmation. A
            # session alone is not permission to send a request.
            check()
            # Re-check the live task after decoding the signed inventory. A
            # valid login alone cannot rule out withdrawal during that work.
            Confirmations(bridge).active(bridge.registration.seal, worker.ticket)
            now = bridge.clock()
            end = min(until, worker.lease.until, ticket.deadline)
            if now >= end:
                stop_cause(expiry_cause(until, worker.lease.until, ticket.deadline))
                raise PermissionError("Expired final continuation authorization.")

        return dispatch(
            worker,
            client,
            step,
            index,
            panel=None,
            check=authorize,
            isolated=bridge.policy.synthetic,
            observed_until=until,
            dispatched=journal.steps[-1].ledger.dispatched,
        )

    mark: Checkpoint
    if isinstance(step, Need):
        if step.kind != "inventory" or len(marks) != 2:
            raise PermissionError("Unexpected input requirement.")
        approval = inventory.proposal(pin, step)
        check()
        expected = inventory.approved(pin, head)
        approved = (head, expected)
        check()
        receipt = reviewed(worker, journal, head, expected)
        mark = freeze(step, approval, expected, receipt.frozen)
        if (
            approval.links != receipt.review.links
            or mark.proof != receipt.proof
            or sha256(mark.payload).hexdigest() != receipt.checksum
            or reviewed(worker, journal, head, expected) != receipt
        ):
            raise PermissionError("Different signed inventory.")
    else:
        mark = step
    if mark.kind not in ("inventory", "inputs", "pair") or mark.head != head:
        raise PermissionError("Unexpected continuation mark.")
    check()
    recorded = worker.checkpoint(mark, until=until)
    # A terminal checkpoint closes the ticket. Use an independent statement
    # rather than trying to renew or enter another lane here.
    saved = confirmed(worker, recorded, terminal=mark.kind == "pair")
    if (
        saved.head != recorded
        or len(saved.checkpoints) != len(marks) + 1
        or saved.checkpoints[:-1] != marks
        or saved.checkpoints[-1].kind != mark.kind
        or saved.checkpoints[-1].evidence != mark.proof
        or saved.checkpoints[-1].content != mark.payload
    ):
        raise PermissionError("Unconfirmed continuation checkpoint.")
    return "closed" if mark.kind == "pair" else "recorded"
