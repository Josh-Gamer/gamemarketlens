"""Replay immutable observations to the first missing step.

A proposal is data for the lease-fenced database commands. It carries
no confirmation ticket. An already-dispatched operation can only block
progress until an independently verified observation has been settled.
"""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass
from hashlib import sha256
from typing import Literal, cast
from uuid import UUID, uuid5

from ..cost_policy import ResearchCostPolicy
from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .core import Answer, Packet
from .experiment_batch import charges
from .experiment_candidate import Candidate
from .experiment_journal import Journal, Reply, Request, Step
from .workflow import Awaiting


@dataclass(frozen=True, repr=False)
class Proposal:
    operation: UUID
    sample: UUID
    position: int
    slot: int
    proof: Hash
    request: Request | None
    parser: Packet | Candidate | None = None

    @property
    def content(self) -> bytes:
        if self.request is not None:
            return self.request.model_dump_json().encode()
        return self.proof.encode("ascii")

    @property
    def checksum(self) -> str | None:
        return sha256(self.content).hexdigest() if self.request else None

    def check(self, policy: ResearchCostPolicy) -> None:
        if (
            not self.operation.int
            or not self.sample.int
            or not 1 <= self.slot <= 41
            or not 1 <= self.position <= 1152
            or len(self.content) > 4194304
            or len(self.proof) != 64
            or set(self.proof) - set("0123456789abcdef")
        ):
            raise ValueError("Invalid proposed operation.")
        if self.request is not None:
            self.request.cost(policy, self.operation, self.slot)


@dataclass(frozen=True, repr=False)
class Action:
    kind: Literal["prepare", "skip", "reserved", "unknown", "bound", "failed"]
    head: Hash
    proposal: Proposal


@dataclass(frozen=True, repr=False)
class Checkpoint:
    kind: Literal[
        "collection", "strategy", "inventory", "inputs", "pair", "panel", "review"
    ]
    head: Hash
    proof: Hash
    payload: bytes


def compare(
    journal: Journal, proposal: Proposal, policy: ResearchCostPolicy
) -> Step | Action:
    """Require the rebuilt request, including all metadata and any review nonce."""
    proposal.check(policy)
    pos = proposal.position - len(journal.references)
    if pos <= 0 or proposal.operation in journal.references:
        raise ValueError("A referenced operation is never a new proposal.")
    if journal.references and (
        proposal.position != proposal.slot or len(journal.checkpoints) < 2
    ):
        raise ValueError("Unprepared continuation strategy.")
    if pos == 1 + len(journal.steps):
        if journal.ticket.stopped is not None:
            raise ValueError("Closed ticket.")
        return Action("prepare" if proposal.request else "skip", journal.head, proposal)
    if pos > len(journal.steps):
        raise ValueError("Unverified prior position.")
    step = journal.steps[pos - 1]
    row = step.ledger
    if (row.operation, row.sample, row.slot, row.pin, row.request) != (
        proposal.operation,
        proposal.sample,
        proposal.slot,
        proposal.proof,
        proposal.checksum,
    ) or step.prepared.content != proposal.content:
        raise ValueError("Executed request differs from computed next step.")
    state = step.state
    if state == "done":
        return step
    if state == "reserved" and journal.ticket.stopped is not None:
        return Action("failed", journal.head, proposal)
    return Action(state, journal.head, proposal)


def answered(step: Step) -> Reply:
    if (
        step.ledger.state != "answered"
        or step.reply is None
        or step.reply.value is None
    ):
        raise ValueError("Missing settled model output.")
    return step.reply


def control_answer(step: Step) -> Answer:
    row = step.ledger
    reply = answered(step)
    if step.request is None or reply.value is None or step.completed is None:
        raise ValueError("No settled observation.")
    binding = step.request.binding(row.operation, row.slot)
    request = binding.request_sha256
    parent = step.prepared.ticket
    if row.operation != uuid5(parent, f"control-v1/{row.slot}") or row.pin != digest(
        [
            "control-v1",
            str(parent),
            str(row.sample),
            row.slot,
            request,
            charges()[row.slot - 1],
        ]
    ):
        raise ValueError("Different shared or control observation.")
    return Answer(request, reply.remote.response_id, reply.value)


def packet(journal: Journal, sample: UUID, pending: Awaiting) -> Proposal:
    ordinal = pending.ordinal
    if not 1 <= ordinal <= 7:
        raise ValueError("Unexpected control stage.")
    parent = journal.ticket.ticket
    op = uuid5(parent, f"control-v1/{ordinal}")
    pin = digest(
        [
            "control-v1",
            str(parent),
            str(sample),
            ordinal,
            pending.packet.fingerprint,
            charges()[ordinal - 1],
        ]
    )
    return Proposal(
        op,
        sample,
        ordinal,
        ordinal,
        pin,
        Request.research(pending.packet, op, ordinal),
        pending.packet,
    )


def replay[T](
    journal: Journal,
    sample: UUID,
    flow: Generator[Awaiting, Answer, T],
    policy: ResearchCostPolicy,
    start: int,
    end: int,
    answers: list[Answer],
) -> T | Action:
    """Reconstruct the real generator. A pending reply never becomes input."""
    if len(answers) != start - 1 or (start, end) not in ((1, 2), (3, 3), (4, 7)):
        raise ValueError("Invalid control prefix.")
    try:
        current = next(flow)
        for n in range(start, end + 1):
            if current.ordinal != n:
                raise ValueError("Unexpected predecessor.")
            result = compare(journal, packet(journal, sample, current), policy)
            if isinstance(result, Action):
                return result
            response = answered(result)
            if response.value is None:
                raise ValueError("Missing parsed output.")
            answer = Answer(
                current.packet.fingerprint, response.remote.response_id, response.value
            )
            answers.append(answer)
            try:
                current = flow.send(answer)
            except StopIteration as done:
                if n != end:
                    raise ValueError("Premature control termination.") from None
                return cast(T, done.value)
        raise ValueError("Excess model stage.")
    finally:
        flow.close()
