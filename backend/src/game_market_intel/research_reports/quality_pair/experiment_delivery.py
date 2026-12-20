"""Reconstruct candidate publication from the serial ticket and verified controls."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID, uuid5

from ..cost_policy import ResearchCostPolicy
from ..model_recovery import canonical_sha256 as digest
from ..quality_review_manifest import POSTREVIEW_POLICY
from .experiment_candidate import candidate
from .experiment_freeze import Custody, Freeze
from .experiment_journal import Entry, Journal, Request, Step, Ticket
from .experiment_progress import Action, Checkpoint, Proposal, answered, compare
from .experiment_protocol import (
    MAXIMUM,
    PLAN,
    SLOTS,
    Grant,
    Operation,
    Receipt,
    Run,
    _operation,
    skip_input,
)
from .experiment_replay import Result
from .experiment_rounds import Case
from .experiment_stream import Inputs, Observation, Stream


@dataclass(frozen=True, repr=False)
class Matched:
    plan: Freeze
    inputs: Inputs
    receipt: Custody
    criteria: tuple[str, ...]

    def checkpoint(self, head: str) -> Checkpoint:
        self.plan.verify(
            self.inputs, self.receipt, expected=self.plan.key, at=self.plan.at
        )
        if tuple(digest(c) for c in self.criteria) != tuple(
            u.criterion for u in self.plan.inventory
        ):
            raise ValueError("Unrelated criteria.")
        packet = self.inputs.model_dump_json().encode()
        Inputs.restore(packet, sha256(packet).hexdigest(), self.inputs.spec)
        return Checkpoint("inputs", head, self.plan.key, packet)

    def grant(self, journal: Journal, entry: Entry) -> Grant:
        """Project this arm of the already authorized ticket for protocol replay."""
        ticket = journal.ticket
        mark = self.checkpoint(entry.prior)
        if (
            not ticket.lane
            or entry.ticket != ticket.ticket
            or entry.kind != "inputs"
            or entry.position != 7
            or entry.evidence != mark.proof
            or entry.content != mark.payload
        ):
            raise ValueError("Unmatched candidate checkpoint.")
        grant = candidate_grant(
            ticket, entry, self.receipt.owner, self.inputs.spec.root
        )
        self.plan.check_grant(self.receipt, grant, entry.recorded)
        return grant


def candidate_grant(ticket: Ticket, entry: Entry, owner: UUID, spec: str) -> Grant:
    """Derive the same operation address for the worker and accounting reader."""
    if (
        not ticket.lane
        or entry.ticket != ticket.ticket
        or entry.kind != "inputs"
        or entry.position != 7
    ):
        raise ValueError("Unmatched candidate address.")
    return Grant(
        grant_id=uuid5(ticket.ticket, entry.evidence),
        owner=owner,
        spec_sha256=spec,
        plan_sha256=PLAN,
        policy_revision=39,
        pricing_sha256=POSTREVIEW_POLICY,
        budget=MAXIMUM,
        opened=entry.recorded,
        deadline=ticket.deadline,
        revoked=None,
        closed=None,
    )


def _settled(step: Step, op: Operation, result: Result) -> Receipt:
    row = step.ledger
    agent = step.sent or step.prepared
    if (
        agent.worker is None
        or agent.generation is None
        or result.input_sha256 != op.input_sha256
        or (step.sent is None) != (result.decision == "skipped")
        or (row.state == "skipped") != (result.decision == "skipped")
        or row.state not in ("answered", "skipped")
    ):
        raise ValueError("Unconfirmed execution or skip.")
    when = row.dispatched or agent.recorded
    return Receipt(
        operation=op,
        worker=agent.worker,
        fence=agent.generation,
        at=when,
        day=when.date(),
        state="settled",
        held=0,
        actual=row.consumed,
        observation_sha256=row.evidence if step.sent else None,
        output_sha256=result.output_sha256,
        decision=result.decision,
    )


def advance(
    journal: Journal, matched: Matched, policy: ResearchCostPolicy
) -> Case | Action | Checkpoint:
    """The claim graph and replies decide which language actually needs repair."""
    if len(journal.checkpoints) not in (4, 5):
        raise ValueError("Verified fixed inputs required.")
    grant = matched.grant(journal, journal.checkpoints[3])
    stream = Stream(matched.inputs)
    run = Run(spec=matched.inputs.spec, grant=grant, history=())
    for slot in SLOTS:
        req = stream.request()
        if (req is not None) != run.required():
            raise ValueError("Unverified repair or skip.")
        pin = req.pin if req else skip_input(run.head, slot)
        op = _operation(grant, slot, run.head, pin)
        task = candidate(stream) if req else None
        request = (
            Request.research(task.packet, op.operation_id, 7 + slot.ordinal)
            if task
            else None
        )
        expected = Proposal(
            op.operation_id,
            run.spec.sample,
            slot.ordinal + 7,
            slot.ordinal + 7,
            op.key,
            request,
            task,
        )
        step = compare(journal, expected, policy)
        if isinstance(step, Action):
            return step
        if task:
            data = answered(step).value
            if data is None:
                raise ValueError("No candidate output.")
            observation = Observation(
                ordinal=slot.ordinal, pin=pin, body=task.decode(data)
            )
            result = stream.accept(observation)
            if result.decision == "invalid":
                raise ValueError("Unusable candidate result.")
        else:
            stream.skip()
            result = Result(pin, digest([pin, "no-call"]), "skipped")
        completed = _settled(step, op, result)
        run = Run(spec=run.spec, grant=grant, history=(*run.history, completed))
    result_bytes = stream.seal(run).model_dump_json().encode()
    checksum = sha256(result_bytes).hexdigest()
    case = Case(
        matched.plan,
        matched.inputs,
        matched.receipt,
        matched.criteria,
        result_bytes,
        checksum,
    )
    case.restore(matched.plan.at)
    if len(journal.checkpoints) == 4:
        if journal.ticket.stopped is not None:
            raise ValueError("Unpublished stopped ticket.")
        return Checkpoint("pair", journal.head, case.key, result_bytes)
    marker = journal.checkpoints[4]
    if (
        marker.kind != "pair"
        or marker.content != result_bytes
        or marker.evidence != case.key
        or journal.ticket.stopped is None
    ):
        raise ValueError("Changed or unsealed first delivery.")
    return case
