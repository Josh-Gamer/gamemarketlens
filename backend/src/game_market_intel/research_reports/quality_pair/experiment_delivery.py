"""Reconstruct candidate publication from the serial ticket and verified controls."""

from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
from uuid import UUID, uuid5

from ..cost_policy import ResearchCostPolicy
from ..model_recovery import canonical_sha256 as digest
from ..quality_review_manifest import POSTREVIEW_POLICY
from .experiment_accounting import Record
from .experiment_admission import RecheckTransfer, ReviewTransfer
from .experiment_candidate import Candidate, candidate
from .experiment_field_review import KEY_ORDER, PROTOCOL
from .experiment_freeze import Custody, Freeze
from .experiment_frozen_prefix import FrozenTransfer
from .experiment_journal import Entry, Journal, Request, Step, Ticket
from .experiment_key_order import Recovery
from .experiment_progress import Action, Checkpoint, Proposal, answered, compare
from .experiment_protocol import (
    MAXIMUM,
    PLAN,
    SLOTS,
    Grant,
    Operation,
    Receipt,
    Run,
    Slot,
    _operation,
    skip_input,
)
from .experiment_replay import Result
from .experiment_review_prefix import Extension, Pins, Prefix
from .experiment_rounds import Case
from .experiment_segments import SEGMENT_REVIEW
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


def _propose(
    run: Run, stream: Stream, slot: Slot, protocol: str | None
) -> tuple[Operation, Candidate | None, Proposal]:
    req = stream.request()
    if (req is not None) != run.required():
        raise ValueError("Unverified repair or skip.")
    pin = req.pin if req else skip_input(run.head, slot)
    op = _operation(run.grant, slot, run.head, pin)
    task = candidate(stream, protocol=protocol) if req else None
    pos = slot.ordinal + 7
    request = Request.research(task.packet, op.operation_id, pos) if task else None
    return (
        op,
        task,
        Proposal(op.operation_id, run.spec.sample, pos, pos, op.key, request, task),
    )


def _accept(stream: Stream, op: Operation, body: str | None) -> Result:
    pin = op.input_sha256
    if body is None:
        stream.skip()
        return Result(pin, digest([pin, "no-call"]), "skipped")
    result = stream.accept(Observation(ordinal=op.slot.ordinal, pin=pin, body=body))
    if result.decision == "invalid":
        raise ValueError("Unusable candidate result.")
    return result


def _decode(task: Candidate | None, step: Step) -> str | None:
    if task is None:
        return None
    data = answered(step).value
    if data is None:
        raise ValueError("No candidate output.")
    return task.decode(data)


def _recover_review(stream: Stream, op: Operation, prefix: Prefix) -> Result:
    """Rebuild the paid SC145 request, then rerun the ordinary graph checks."""
    link, body = prefix.recovery, prefix.recovered
    if not link or body is None or op.slot != SLOTS[4]:
        raise ValueError("Missing recovered language review.")
    task = candidate(stream, protocol=PROTOCOL)
    request = Request.research(task.packet, link.operation, 12)
    if (
        task.request.pin != op.input_sha256
        or sha256(request.model_dump_json().encode()).hexdigest() != link.request
    ):
        raise ValueError("The paid review input changed.")
    result = _accept(stream, op, body.decode("utf-8"))
    if result.output_sha256 != link.output or result.decision != link.decision:
        raise ValueError("Recovered review differs from the independent decision.")
    return result


def inherited(
    prior: Journal,
    link: ReviewTransfer,
    matched: Matched,
    policy: ResearchCostPolicy,
    *,
    recovery: Recovery | None = None,
    recovered: bytes | None = None,
) -> Prefix:
    """Replay SC144 through its failed request, never the failed answer."""
    if (
        prior.ticket.stopped is None
        or prior.ticket.ticket != link.ticket
        or prior.head != link.head
        or prior.review_protocol is not None
        or len(prior.checkpoints) != 4
        or tuple(s.ledger.operation for s in prior.steps)
        != (*link.operations, link.failed)
        or tuple(s.ledger.state for s in prior.steps)
        != ("answered",) * 5 + ("skipped",) * 2 + ("answered", "invalid")
        or sum(s.ledger.consumed or 0 for s in prior.steps) != link.consumed
    ):
        raise ValueError("Different predecessor for final review.")
    entry = prior.checkpoints[3]
    entry.check()
    old = Inputs.model_validate_json(entry.content)
    Inputs.restore(entry.content, entry.checksum, old.spec)
    fresh = matched.inputs
    spec = fresh.spec.model_copy(
        update={"study": old.spec.study, "sample": old.spec.sample}
    )
    if (
        fresh.model_copy(update={"spec": spec, "lineage": old.lineage}) != old
        or old.spec.study == fresh.spec.study
        or old.spec.sample == fresh.spec.sample
    ):
        raise ValueError("Different common input or control.")
    stream = Stream(old)
    grant = candidate_grant(prior.ticket, entry, matched.receipt.owner, old.spec.root)
    run = Run(spec=old.spec, grant=grant, history=())
    for slot in SLOTS[:4]:
        op, task, proposal = _propose(run, stream, slot, None)
        step = compare(prior, proposal, policy)
        if isinstance(step, Action):
            raise ValueError("Unfinished review prefix.")
        result = _accept(stream, op, _decode(task, step))
        receipt = _settled(step, op, result)
        run = Run(spec=old.spec, grant=grant, history=(*run.history, receipt))
    review_op, task, proposal = _propose(run, stream, SLOTS[4], None)
    failed = compare(prior, proposal, policy)
    last = prior.steps[-1].reply
    first, _, _, fourth = run.history
    if (
        task is None
        or not isinstance(failed, Action)
        or failed.kind != "failed"
        or last is None
        or last.remote.status != "completed"
        or last.value is not None
        or not first.observation_sha256
        or not fourth.observation_sha256
        or not first.output_sha256
        or not fourth.output_sha256
    ):
        raise ValueError("No unique, settled and unusable final review.")
    a, b = stream.records
    prefix = Prefix(
        Pins(
            ledger=link.ledger,
            controls=matched.receipt.control_receipts,
            observations=(first.observation_sha256, fourth.observation_sha256),
            outputs=(first.output_sha256, fourth.output_sha256),
            review=task.packet.fingerprint,
            recovery=recovery.key if recovery else None,
        ),
        (a.body, b.body),
        recovery,
        recovered,
    )
    if recovery:
        if any(s.ledger.response == recovery.response for s in prior.steps):
            raise ValueError("Reused original response.")
        _recover_review(stream, review_op, prefix)
    return prefix


@dataclass(frozen=True, repr=False)
class Rechecked:
    history: Journal
    failed: Record

    def extend(
        self,
        prefix: Prefix,
        transfer: RecheckTransfer,
        matched: Matched,
        policy: ResearchCostPolicy,
    ) -> Prefix:
        """Recreate SC146 up to the rejected request, without its response."""
        history = self.history
        row = self.failed
        if (
            history.ticket.ticket != transfer.ticket
            or history.ticket.stopped is None
            or history.review_protocol != KEY_ORDER
            or len(history.checkpoints) != 4
            or len(history.prefix) != 12
            or tuple(s.ledger.operation for s in history.steps) != transfer.operations
            or row.operation != transfer.failed
            or row.state != "invalid"
            or row.slot != 19
            or not row.consumed
            or sum(s.ledger.consumed or 0 for s in history.steps) + row.consumed
            != transfer.consumed
        ):
            raise ValueError("Unverified language recheck predecessor.")
        entry = history.checkpoints[3]
        entry.check()
        old = Inputs.model_validate_json(entry.content)
        Inputs.restore(entry.content, entry.checksum, old.spec)
        fresh = matched.inputs
        spec = fresh.spec.model_copy(
            update={"study": old.spec.study, "sample": old.spec.sample}
        )
        if (
            fresh.model_copy(update={"spec": spec, "lineage": old.lineage}) != old
            or old.spec.study == fresh.spec.study
            or old.spec.sample == fresh.spec.sample
        ):
            raise ValueError("Different original input for recheck.")
        grant = candidate_grant(
            history.ticket, entry, matched.receipt.owner, old.spec.root
        )
        run = Run(spec=old.spec, grant=grant, history=())
        stream = Stream(old)
        bodies: list[str | None] = []
        outputs: list[str] = []
        observations: list[str] = []
        for slot in SLOTS[:11]:
            op, task, proposed = _propose(run, stream, slot, KEY_ORDER)
            if slot.ordinal <= 4:
                body = {1: prefix.bodies[0], 4: prefix.bodies[1]}.get(slot.ordinal)
                receipt = prefix.project(history, op, _accept(stream, op, body))
            elif slot.ordinal == 5:
                receipt = prefix.project(
                    history, op, _recover_review(stream, op, prefix)
                )
            else:
                step = compare(history, proposed, policy)
                if isinstance(step, Action):
                    raise ValueError("Missing settled language receipt.")
                body = _decode(task, step)
                result = _accept(stream, op, body)
                receipt = _settled(step, op, result)
                bodies.append(body)
                if receipt.observation_sha256:
                    outputs.append(result.output_sha256)
                    observations.append(receipt.observation_sha256)
            run = Run(spec=old.spec, grant=grant, history=(*run.history, receipt))
        _, _, failed = _propose(run, stream, SLOTS[11], KEY_ORDER)
        failed.check(policy)
        if (
            failed.request is None
            or failed.operation != row.operation
            or failed.sample != row.sample
            or failed.checksum != row.request
            or failed.proof != row.pin
        ):
            raise ValueError("Original paid recheck subject changed.")
        extra = Extension.model_validate(
            {
                "ledger": transfer.ledger,
                "observations": tuple(observations),
                "outputs": tuple(outputs),
            }
        )
        return replace(
            prefix,
            pins=prefix.pins.model_copy(update={"extension": extra}),
            additional=tuple(bodies),
        )


def advance(
    journal: Journal,
    matched: Matched,
    policy: ResearchCostPolicy,
    *,
    prefix: Prefix | None = None,
    frozen: FrozenTransfer | None = None,
) -> Case | Action | Checkpoint:
    """Require the approved control receipts before skipping any paid positions."""
    if (
        len(journal.checkpoints) not in (4, 5)
        or bool(journal.frozen_controls) != (frozen is not None)
        or (journal.review_protocol == SEGMENT_REVIEW) != (frozen is not None)
        or frozen is not None
        and (
            journal.ticket.lane != 2
            or len(journal.references) != 3
            or prefix is not None
            or journal.review_protocol != frozen.protocol
            or journal.frozen_controls != frozen.operations
            or matched.receipt.control_receipts != frozen.controls
        )
        or bool(journal.carried) != (prefix is not None)
        or prefix
        and prefix.pins.controls != matched.receipt.control_receipts
    ):
        raise ValueError("Verified fixed inputs required.")
    grant = matched.grant(journal, journal.checkpoints[3])
    stream = Stream(matched.inputs)
    run = Run(spec=matched.inputs.spec, grant=grant, history=())
    for slot in SLOTS:
        protocol = (
            KEY_ORDER
            if prefix and prefix.additional and slot.ordinal <= 11
            else journal.review_protocol
        )
        op, task, expected = _propose(run, stream, slot, protocol)
        if prefix and slot.ordinal == 5:
            original = candidate(stream).packet
            if (
                original.fingerprint != prefix.pins.review
                or task is None
                or task.packet.wire["input"] != original.wire["input"]
            ):
                raise ValueError("The failed review subject changed.")
        if prefix and slot.ordinal <= 4:
            body = {1: prefix.bodies[0], 4: prefix.bodies[1]}.get(slot.ordinal)
            completed = prefix.project(journal, op, _accept(stream, op, body))
        elif prefix and slot.ordinal == 5 and prefix.recovery:
            completed = prefix.project(journal, op, _recover_review(stream, op, prefix))
        elif prefix and prefix.additional and slot.ordinal <= 11:
            body = prefix.additional[slot.ordinal - 6]
            completed = prefix.project(journal, op, _accept(stream, op, body))
        else:
            step = compare(journal, expected, policy)
            if isinstance(step, Action):
                return step
            result = _accept(stream, op, _decode(task, step))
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
    payload = prefix.pack(result_bytes) if prefix else result_bytes
    if len(journal.checkpoints) == 4:
        if journal.ticket.stopped is not None:
            raise ValueError("Unpublished stopped ticket.")
        return Checkpoint("pair", journal.head, case.key, payload)
    marker = journal.checkpoints[4]
    if (
        marker.kind != "pair"
        or marker.content != payload
        or marker.evidence != case.key
        or journal.ticket.stopped is None
    ):
        raise ValueError("Changed or unsealed first delivery.")
    return case
