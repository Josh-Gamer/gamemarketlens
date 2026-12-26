"""Verify one private lane against its separately read ticket and statement.

A verified prefix can also be inspected after revocation. It grants neither
access to documents nor permission to invoke a provider. The caller must
check current authority, semantic replay and the whole batch budget separately.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc

from ..cost_policy import ResearchCostPolicy
from ..model_execution import ModelExecutionObservation, ModelRequestBinding
from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .content import Row
from .core import MODEL, Packet
from .experiment_accounting import Record
from .experiment_batch import Order, charges, output_caps
from .experiment_diagnostic import Failure
from .experiment_panel_compact import INHERITING

if TYPE_CHECKING:
    from .experiment_admission import Registration

CITATION_INHERITED = 3


def inherited_position(protocol: Hash | None, lane: int, position: int) -> bool:
    """Only admitted R5/R6 positions 1..3 refer to the closed English cell."""
    return protocol in INHERITING and lane == 0 and 1 <= position <= CITATION_INHERITED


type Kind = Literal[
    "collection",
    "strategy",
    "inventory",
    "inputs",
    "pair",
    "panel",
    "review",
    "request",
    "skip",
    "dispatch",
    "response",
]


class Ticket(Frozen):
    ticket: UUID
    binding: Hash
    lane: int = Field(strict=True, ge=0, le=64)
    opens: datetime
    deadline: datetime
    stopped: datetime | None

    def references(self, registration: Registration) -> tuple[UUID, ...]:
        """Describe physical row addresses only. This does not confer rights."""
        prior = registration.continuation
        if prior is None:
            return ()
        if self.ticket == prior.origin or (self.ticket == prior.ticket) != (
            self.lane == 1
        ):
            raise ValueError("Wrong continuation lane.")
        if prior.draft and self.ticket == prior.draft.previous:
            raise ValueError("Reused the closed draft ticket.")
        if prior.sealed and self.ticket == prior.sealed.ticket:
            raise ValueError("Reused the sealed ticket.")
        if prior.lookup_retry and self.ticket in prior.lookup_retry.identities:
            raise ValueError("Reused an interrupted lookup identity.")
        if registration.frozen and self.ticket in registration.frozen.identities:
            raise ValueError("Reused the frozen comparison identity.")
        if prior.recheck and self.ticket == prior.recheck.ticket:
            raise ValueError("Reused the failed recheck ticket.")
        if prior.review and self.ticket == prior.review.ticket:
            raise ValueError("Reused the failed review ticket.")
        if prior.recovery and self.ticket == prior.recovery.ticket:
            raise ValueError("Reused the closed review ticket.")
        if self.lane == 2:
            return registration.second_prefix
        return prior.positions if self.lane == 1 else tuple()

    def comparison_head(self, reg: Registration, agent: UUID) -> Hash:
        """Predict the two immutable source references on the first claim."""
        third, citation = reg.third, reg.citation
        if (
            self.lane != 2
            or not agent.int
            or third is None
            or citation is None
            or citation.proof != third.root
            or len(self.references(reg)) != 3
            or reg.effective_path(2)
        ):
            raise ValueError("No settled comparison authority.")
        root = _checkpoint_head(self, agent, self.binding, third.root, root=True)
        return _checkpoint_head(self, agent, root, third.strategy_proof, root=False)

    def execution_references(self, registration: Registration) -> tuple[UUID, ...]:
        """Never dispatch these operations, even before sealing the input."""
        refs = self.references(registration)
        link = registration.continuation
        if self.lane == 2 and registration.frozen:
            return registration.second_execution
        return link.execution_positions if self.lane == 1 and link else refs

    def schedule(self, order: Order) -> tuple[tuple[UUID, int], ...]:
        """Compute the logical schedule including referenced positions."""
        require_utc(self.opens)
        require_utc(self.deadline)
        if self.stopped is not None:
            require_utc(self.stopped)
        if (
            not self.ticket.int
            or self.lane > len(order.selections)
            or not order.opens <= self.opens < self.deadline <= order.closes
            or self.deadline - self.opens > timedelta(seconds=order.rules.max_seconds)
            or (self.stopped is not None and self.stopped < self.opens)
        ):
            raise ValueError("Invalid ticket bounds.")
        if self.lane:
            subject = order.selections[self.lane - 1].sample
            return tuple((subject, i) for i in range(1, 24))
        return tuple(
            (s.sample, i)
            for start in (24, 33)
            for s in order.selections
            for i in range(start, start + 9)
        )


class Entry(Frozen):
    ticket: UUID
    seq: int = Field(strict=True, ge=1, le=3458)
    kind: Kind
    position: int = Field(strict=True, ge=0, le=1152)
    prior: Hash
    evidence: Hash
    checksum: Hash
    head: Hash
    recorded: datetime
    worker: UUID | None
    generation: int | None = Field(strict=True, ge=1)
    content: bytes = Field(strict=True, repr=False, min_length=1, max_length=16777216)

    def computed_head(self) -> Hash:
        stamp = (
            f"paired-entry-v1/{self.ticket}/{self.seq}/{self.prior}/{self.kind}/"
            f"{self.position}/{self.evidence}/{self.checksum}/"
            f"{self.worker or '-'}/{self.generation or '-'}"
        )
        return sha256(stamp.encode("ascii")).hexdigest()

    def check(self) -> None:
        require_utc(self.recorded)
        if (
            sha256(self.content).hexdigest() != self.checksum
            or self.computed_head() != self.head
            or (
                self.kind in ("response", "request", "skip")
                and len(self.content) > 4194304
            )
            or (self.worker is None) != (self.kind == "response")
            or (self.generation is None) != (self.kind == "response")
            or (self.worker is not None and not self.worker.int)
        ):
            raise ValueError("Changed journal entry.")


def _checkpoint_head(
    ticket: Ticket, agent: UUID, prior: Hash, proof: Hash, *, root: bool
) -> Hash:
    content = proof.encode("ascii")
    return Entry(
        ticket=ticket.ticket,
        seq=1 if root else 2,
        kind="collection" if root else "strategy",
        position=0 if root else 2,
        prior=prior,
        evidence=proof,
        checksum=sha256(content).hexdigest(),
        head=prior,
        recorded=ticket.opens,
        worker=agent,
        generation=1,
        content=content,
    ).computed_head()


def _stage(slot: int) -> str:
    if slot in (1, 3):
        return "extraction"
    if 5 <= slot <= 7:
        return "translation"
    return "synthesis"


class Request(Frozen):
    """Store the isolated review nonce outside the actual request envelope."""

    nonce: Hash | None
    envelope: Row = Field(repr=False)

    @classmethod
    def research(cls, packet: Packet, operation: UUID, slot: int) -> Request:
        if not 1 <= slot <= 23 or "metadata" in packet.wire:
            raise ValueError("Unexpected research packet.")
        meta = dict(
            gml_operation_id=str(operation),
            gml_stage=_stage(slot),
            gml_request_sha256=packet.fingerprint,
        )
        item = cls(nonce=None, envelope={**packet.wire, "metadata": meta})
        item.binding(operation, slot)
        return item

    def cost(
        self, policy: ResearchCostPolicy, operation: UUID, slot: int
    ) -> ResearchCostPolicy:
        stage = self.binding(operation, slot).stage
        config = {**policy.model_dump(), stage + "_output": output_caps()[slot - 1]}
        checked = ResearchCostPolicy.model_validate(config)
        if slot >= 24:
            checked.check_blind_request(self.envelope)
        else:
            checked.check_request(stage, self.envelope)
        if checked.reserve(stage) != charges()[slot - 1]:
            raise ValueError("Wrong maximum exposure.")
        return checked

    def binding(self, operation: UUID, slot: int) -> ModelRequestBinding:
        wire = dict(self.envelope)
        meta = wire.pop("metadata", None)
        stage = _stage(slot)
        pin = digest(wire)
        if (
            not operation.int
            or not 1 <= slot <= 41
            or meta
            != {
                "gml_operation_id": str(operation),
                "gml_stage": stage,
                "gml_request_sha256": pin,
            }
            or (self.nonce is not None) != (slot >= 24)
            or wire.get("model") != MODEL
            or wire.get("max_output_tokens") != output_caps()[slot - 1]
            or wire.get("store") is not (slot < 24)
            or wire.get("background") is not (slot < 24)
        ):
            raise ValueError("Changed or unrelated envelope.")
        return ModelRequestBinding.model_validate(
            dict(operation_id=operation, stage=stage, model=MODEL, request_sha256=pin)
        )


class Reply(Frozen):
    """Minimal terminal observation and parsed output, never the raw transport."""

    remote: ModelExecutionObservation = Field(repr=False)
    bill: Row = Field(repr=False)
    value: Row | None = Field(repr=False)
    review_seal: Hash | None = Field(default=None, exclude_if=lambda v: v is None)
    # Pre-diagnostic replies must still reproduce their original journal bytes.
    failure: Failure | None = Field(default=None, exclude_if=lambda v: v is None)

    def check(self, row: Record, binding: ModelRequestBinding) -> None:
        obs = self.remote
        if self.failure is not None:
            code = self.failure.code
            if (
                row.state != "invalid"
                or self.value is not None
                or (code == "provider_terminal") != (obs.status != "completed")
                or code.startswith("panel_")
                != (row.slot >= 24 and obs.status == "completed")
            ):
                raise ValueError("Unbound failure receipt.")
        if (
            not obs.terminal
            or (self.review_seal is not None)
            != (row.slot >= 24 and row.state == "answered")
            or obs.binding != binding
            or sha256(obs.response_id.encode("ascii")).hexdigest() != row.response
            or self.bill != row.bill
            or digest(self.bill) != digest(row.bill)
            or (
                row.state == "answered"
                and (obs.status != "completed" or self.value is None)
            )
        ):
            raise ValueError("Unbound terminal output.")


@dataclass(frozen=True, repr=False)
class Step:
    ledger: Record
    prepared: Entry
    request: Request | None
    sent: Entry | None
    reply: Reply | None
    completed: datetime | None

    @property
    def state(self) -> Literal["reserved", "unknown", "bound", "failed", "done"]:
        if self.ledger.state in ("answered", "skipped"):
            return "done"
        if self.ledger.state is not None:
            return "failed"
        if self.sent is None:
            return "reserved"
        return "bound" if self.ledger.response else "unknown"


class _Cursor:
    def __init__(self, ticket: Ticket, entries: tuple[Entry, ...]) -> None:
        self.ticket = ticket
        self.rows = entries
        self.index = 0
        self.tip = ticket.binding
        self.latest = ticket.opens
        self.generation = 0
        self.agents: dict[UUID, int] = {}

    def take(self, kind: Kind, pos: int) -> Entry:
        if self.index >= len(self.rows):
            raise ValueError("Missing custody record.")
        entry = Entry.model_validate(self.rows[self.index].model_dump())
        entry.check()
        if (
            entry.ticket != self.ticket.ticket
            or entry.seq != self.index + 1
            or (entry.kind, entry.position) != (kind, pos)
            or entry.prior != self.tip
            or entry.recorded < self.latest
        ):
            raise ValueError("Foreign or incomplete journal.")
        if entry.worker is not None and entry.generation is not None:
            stop = self.ticket.stopped or self.ticket.deadline
            if (
                entry.recorded >= self.ticket.deadline
                or entry.recorded > stop
                or entry.generation < self.generation
                or (
                    entry.worker not in self.agents
                    and entry.generation == self.generation
                )
                or self.agents.setdefault(entry.worker, entry.generation)
                != entry.generation
            ):
                raise ValueError("Stale worker or closed ticket.")
            self.generation = entry.generation
        self.index += 1
        self.tip, self.latest = entry.head, entry.recorded
        return entry

    def consume(self, pos: int, r: Record) -> Step:
        if r.state == "skipped":
            skip = self.take("skip", pos)
            if skip.content != r.pin.encode("ascii") or skip.evidence != r.pin:
                raise ValueError("Unrelated no-call.")
            return Step(r, skip, None, None, None, skip.recorded)
        before = self.take("request", pos)
        request = Request.model_validate_json(before.content)
        if (
            before.checksum != r.request
            or before.evidence != r.pin
            or r.issued is None
            or r.issued < before.recorded
            or request.model_dump_json().encode() != before.content
        ):
            raise ValueError("Request differs from reservation.")
        binding = request.binding(r.operation, r.slot)
        sent = None
        if r.dispatched is not None:
            sent = self.take("dispatch", pos)
            if (
                sent.content != r.operation.bytes + bytes.fromhex(before.checksum)
                or sent.evidence != r.pin
                or sent.recorded < r.dispatched
            ):
                raise ValueError("Wrong dispatch.")
        reply = None
        completed = None
        if r.state in ("answered", "invalid"):
            document = self.take("response", pos)
            reply = Reply.model_validate_json(document.content)
            if (
                document.checksum != r.evidence
                or document.evidence != r.evidence
                or reply.model_dump_json().encode() != document.content
            ):
                raise ValueError("Changed response.")
            reply.check(r, binding)
            completed = document.recorded
        return Step(r, before, request, sent, reply, completed)


@dataclass(frozen=True, repr=False)
class Journal:
    ticket: Ticket
    checkpoints: tuple[Entry, ...]
    steps: tuple[Step, ...]
    head: Hash
    references: tuple[UUID, ...] = ()

    carried: tuple[UUID, ...] = ()
    review_protocol: Hash | None = None
    recovery_key: Hash | None = None
    recheck_key: Hash | None = None
    frozen_controls: tuple[UUID, ...] = ()

    @property
    def prefix(self) -> tuple[UUID, ...]:
        """Already executed positions after the independent input checkpoint."""
        return (*self.references, *self.carried, *self.frozen_controls)

    @property
    def position(self) -> int:
        """The extra prefix is not eligible until its inputs are verified."""
        return len(self.steps) + len(self.prefix)

    def draft_completion(self, reg: Registration) -> datetime:
        """Actual settlement time, including an endorsed prior third answer."""
        ticket = self.ticket
        if (
            not ticket.lane
            or self.references != ticket.references(reg)
            or len(self.checkpoints) < 2
            or self.position < 3
        ):
            raise ValueError("Missing settlement for the shared draft.")
        offset = len(self.references)
        if ticket.lane == 2 and offset == 3:
            third = reg.third
            if (
                third is None
                or not third.completed < reg.order.opens <= ticket.opens
                or self.checkpoints[0].evidence != third.root
                or self.checkpoints[1].evidence != third.strategy_proof
            ):
                raise ValueError("Unbound comparison draft.")
            return third.completed
        if offset == 3 and ticket.lane == 1:
            link = reg.continuation
            if (
                not link
                or not link.draft
                or link.draft.completed >= reg.order.opens
                or reg.order.opens > ticket.opens
            ):
                raise ValueError("Unbound historical draft.")
            return link.draft.completed
        step = self.steps[2 - offset]
        at = step.completed
        if (
            step.ledger.state != "answered"
            or step.ledger.slot != 3
            or at is None
            or not ticket.opens <= at < ticket.deadline
        ):
            raise ValueError("Unconfirmed strategic answer.")
        return at

    def inventory_start(self, reg: Registration) -> datetime:
        """The last prerequisite on this ticket may post after the old reply."""
        settled = self.draft_completion(reg)
        return max(settled, self.ticket.opens, self.checkpoints[1].recorded)

    @classmethod
    def read(
        cls,
        order: Order,
        ticket: Ticket,
        entries: tuple[Entry, ...],
        rows: tuple[Record, ...],
        *,
        expected: Hash,
        head: Hash,
        policy: ResearchCostPolicy,
        registration: Registration | None = None,
    ) -> Journal:
        order = order.validate_caps()
        ticket = Ticket.model_validate(ticket.model_dump())
        positions = ticket.schedule(order)
        n = len(positions)
        if registration is not None and registration.order != order:
            raise ValueError("Different active registration.")
        refs = ticket.references(registration) if registration is not None else ()
        link = registration.continuation if registration else None
        review = link.review if link else None
        history = review if ticket.lane == 1 else None
        recovered = link.recovery if link else None
        recheck = link.recheck if link else None
        reserved = ticket.execution_references(registration) if registration else ()
        carried: tuple[UUID, ...] = ()
        controls: tuple[UUID, ...] = ()
        frozen = registration.frozen if registration and ticket.lane == 2 else None
        if (
            order.key != expected
            or len(rows) + len(reserved) > n
            or len(entries) > 3 * n + 5
        ):
            raise ValueError("Foreign study or excess operations.")
        policy.check_execution()
        cursor = _Cursor(ticket, entries)
        milestones: dict[int, Kind] = (
            {0: "collection", 2: "strategy", 3: "inventory", 7: "inputs", 23: "pair"}
            if ticket.lane
            else {0: "panel", n: "review"}
        )
        checkpoints: list[Entry] = []
        steps: list[Step] = []
        ids = set(reserved)
        responses: set[str] = set()
        if recheck:
            ids.update((recheck.failed, *recheck.operations))
        if recovered:
            ids.add(recovered.operation)
            responses.add(recovered.response)
        if registration and registration.frozen:
            ids.update(registration.frozen.identities)
            responses.update(registration.frozen.responses)
        if refs and (entries or rows):
            # SC135 collection remains at zero even with a cited strategy prefix.
            checkpoints.append(cursor.take("collection", 0))
            if ticket.lane == 2 and len(refs) == 3:
                # Both references are written atomically on generation one.
                mark = cursor.take("strategy", 2)
                if (
                    registration is None
                    or registration.third is None
                    or mark.worker is None
                    or mark.head != ticket.comparison_head(registration, mark.worker)
                ):
                    raise ValueError("Different signed comparison references.")
                checkpoints.append(mark)
                responses.add(registration.third.response_hash)
            elif len(refs) == 3 and (cursor.index < len(entries) or rows):
                checkpoints.append(cursor.take("strategy", 2))
        if history is not None:
            # The reviewed prefix (through 11, 12 or 18) becomes effective only
            # after independent endorsement and the linked inputs checkpoint.
            if cursor.index < len(entries) or rows:
                checkpoints.append(cursor.take("inventory", 3))
            if cursor.index < len(entries) or rows:
                checkpoints.append(cursor.take("inputs", 7))
            if len(checkpoints) == 4:
                carried = reserved[len(refs) :]
            ids.add(history.failed)
        if frozen:
            if cursor.index < len(entries) or rows:
                checkpoints.append(cursor.take("inventory", 3))
            if cursor.index < len(entries) or rows:
                checkpoints.append(cursor.take("inputs", 7))
                controls = frozen.operations
        offset = len(refs) + len(carried) + len(controls)
        for idx in range(offset, offset + len(rows) + 1):
            if steps and steps[-1].state != "done":
                break
            physical = idx - offset
            if idx in milestones and not (
                checkpoints and checkpoints[-1].position == idx
            ):
                if physical == len(rows) and cursor.index == len(entries):
                    break
                checkpoints.append(cursor.take(milestones[idx], idx))
            if physical == len(rows):
                break
            row = Record.model_validate_json(rows[physical].model_dump_json())
            if (
                (row.sample, row.slot) != positions[idx]
                or row.owner != order.owner
                or row.approval != order.approval
                or row.study != order.rules.study
                or not row.operation.int
                or row.operation in ids
                or (frozen and idx == 7 and row.state == "skipped")
                or (row.response is not None and row.response in responses)
                or (row.issued is not None and row.issued >= ticket.deadline)
            ):
                raise ValueError("Wrong study, position or reused observation.")
            ids.add(row.operation)
            if row.response:
                responses.add(row.response)
            row.reconcile(
                policy,
                inherited=inherited_position(
                    order.rules.review_protocol, ticket.lane, idx + 1
                ),
            )
            step = cursor.consume(idx + 1, row)
            if step.request is not None:
                step.request.cost(policy, row.operation, row.slot)
            steps.append(step)
        if (
            cursor.index != len(entries)
            or len(rows) != len(steps)
            or head != cursor.tip
            or (len(checkpoints) == len(milestones) and ticket.stopped is None)
        ):
            raise ValueError("Extra, truncated or still open journal.")
        return cls(
            ticket,
            tuple(checkpoints),
            tuple(steps),
            cursor.tip,
            refs,
            carried,
            order.rules.review_protocol
            if not ticket.lane and order.rules.review_protocol in INHERITING
            else frozen.protocol
            if frozen
            else recheck.protocol
            if recheck
            else recovered.protocol
            if recovered
            else review.protocol
            if review
            else None,
            recovered.key if recovered and history else None,
            recheck.ledger if recheck and history else None,
            controls,
        )
