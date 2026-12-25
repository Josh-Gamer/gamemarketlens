"""Derive the shared input and control checkpoints from paid predecessors.

The pre-control inventory is independent. Only the unreviewed common input
and its evidence are available when preparing that inventory. A finished
control never supplies candidate replies.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid5

from pydantic import Field

from ..cost_policy import ResearchCostPolicy
from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash, fingerprint
from . import experiment_fresh as fresh
from . import experiment_sources as sources
from .claim_graph import Frozen, Link
from .core import Answer, encoded
from .experiment_accounting import Record
from .experiment_admission import Destination, Registration
from .experiment_batch import Batch, Selection
from .experiment_delivery import Matched, Rechecked, advance, inherited
from .experiment_freeze import Custody, Freeze, Rules
from .experiment_input import Prepared
from .experiment_intake import Declaration
from .experiment_journal import Entry, Journal, Reply, Request, Ticket
from .experiment_progress import Action, Checkpoint, control_answer, replay
from .experiment_rounds import Case
from .experiment_stream import Inputs
from .experiment_target import Intake, Lookup


class Root(Frozen):
    intake: Intake = Field(repr=False)
    trace: sources.Trace = Field(repr=False)
    selected: Selection
    collection: fresh.Collection = Field(repr=False)

    @property
    def key(self) -> Hash:
        return digest(
            [
                self.intake.key,
                self.trace.key,
                self.collection.key,
                self.selected.model_dump(mode="json"),
            ]
        )

    def check(
        self,
        registration: Registration,
        journal: Journal,
        prior: tuple[Selection, ...],
        at: datetime,
        *,
        synthetic: bool = False,
    ) -> Batch:
        ticket = journal.ticket
        order = registration.order
        if (
            not ticket.lane
            or ticket.lane != len(prior) + 1
            or ticket.lane > len(registration.targets)
        ):
            raise ValueError("Wrong number of completed samples.")
        target = registration.targets[ticket.lane - 1]
        lookup = self.intake.lookup
        if (
            self.intake.target != target
            or lookup.closes != ticket.deadline
            or lookup.opens != ticket.opens
            or lookup.order != registration.scope
        ):
            raise ValueError("Different active target.")
        batch = lookup.bind(
            order,
            target,
            prior,
            self.selected,
            expected=ticket.binding,
            owner=order.owner,
            at=at,
        )
        sources.check_root(
            batch,
            self.collection,
            self.trace,
            expected_batch=batch.key,
            expected_collection=self.collection.key,
            intake=self.intake,
            expected_intake=self.intake.key,
            at=at,
            synthetic=synthetic,
        )
        self.collection.resolve(
            expected=self.collection.key, deadline=order.closes, synthetic=synthetic
        )
        return batch


class Strategic(Frozen):
    data: fresh.StrategyCustody = Field(repr=False)
    trace: sources.Trace = Field(repr=False)

    @property
    def key(self) -> Hash:
        return digest([self.data.key, self.trace.key])

    def check(
        self,
        batch: Batch,
        root: Root,
        original: JointReportExport,
        at: datetime,
        deadline: datetime,
        *,
        synthetic: bool = False,
    ) -> None:
        sources.check_strategy(
            batch,
            root.collection,
            root.trace,
            self.data,
            self.trace,
            expected_batch=batch.key,
            expected_collection=root.collection.key,
            expected_strategy=self.data.key,
            intake=root.intake,
            expected_intake=root.intake.key,
            at=at,
            synthetic=synthetic,
        )
        self.data.validate_original(
            original, expected=self.data.key, deadline=deadline, synthetic=synthetic
        )


class Rubric(Frozen):
    prior: fresh.BeforeArms = Field(repr=False)
    links: tuple[Link, ...]
    criteria: tuple[str, ...] = Field(min_length=1, max_length=1024, repr=False)
    # Only linked inventories need a post-lease reconstruction of the
    # exclusion receipt. Never persist the excluded text or identifiers here.
    excluded_inventory: Hash | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    inherited: Hash | None = Field(default=None, exclude_if=lambda value: value is None)

    @property
    def key(self) -> Hash:
        legacy = digest(
            [
                self.prior.key,
                [link.model_dump(mode="json") for link in self.links],
                self.criteria,
            ]
        )
        if self.inherited is not None:
            if self.excluded_inventory is None:
                raise ValueError("Missing inherited evidence inventory.")
            return digest(
                [
                    "settled-inventory-v1",
                    legacy,
                    self.excluded_inventory,
                    self.inherited,
                ]
            )
        if self.excluded_inventory is None:
            return legacy
        return digest(["linked-inventory-v1", legacy, self.excluded_inventory])

    def pack(self) -> bytes:
        raw = self.model_dump(mode="json")
        for row in raw["prior"]["evidence"]:
            for arm in ("control", "candidate"):
                row[arm].sort()
        return encoded(raw).encode()

    def check(
        self,
        prepared: Prepared,
        *,
        batch: Hash,
        collection: Hash,
        strategy: Hash,
        at: datetime,
        deadline: datetime,
    ) -> None:
        if tuple(map(digest, self.criteria)) != tuple(
            u.criterion for u in self.prior.inventory
        ) or any(not text.strip() or len(text) > 12000 for text in self.criteria):
            raise ValueError("Wrong pre-control criteria.")
        if self.inherited is not None and digest(prepared.pins) != self.inherited:
            raise ValueError("Changed inherited upstream.")
        self.prior.check(
            prepared,
            self.links,
            expected=self.prior.key,
            batch=batch,
            collection=collection,
            strategy=strategy,
            at=at,
            deadline=deadline,
        )

    def match(
        self,
        initial: fresh.Collection,
        prepared: Prepared,
        controls: tuple[Answer, ...],
        inputs: Inputs,
        rules: Rules,
        at: datetime,
        *,
        destination: Destination | None = None,
    ) -> Matched:
        prior = self.prior
        study, sample = (
            (initial.study, initial.sample)
            if destination is None
            else destination.identity(initial, prior.batch, prior.deadline)
        )
        excluded = digest(prepared.excluded)
        if (
            inputs.spec.study != study
            or inputs.spec.sample != sample
            or prepared.original.descriptor != initial.descriptor
            or prepared.pins != inputs.spec.upstream
            or prepared.canonical != inputs.canonical
            or self.excluded_inventory not in (None, excluded)
        ):
            raise ValueError("Changed independent control.")
        return self.pair(initial.owner, excluded, controls, inputs, rules, at)

    def pair(
        self,
        owner: UUID,
        excluded: Hash,
        controls: tuple[Answer, ...],
        inputs: Inputs,
        rules: Rules,
        at: datetime,
        *,
        verified_controls: tuple[Hash, Hash, Hash, Hash] | None = None,
    ) -> Matched:
        """Reproduce the same freeze from validated original and control pins."""
        prior = self.prior
        spec = inputs.spec
        declaration = Declaration.for_execution(inputs)
        if (
            rules.study != spec.study
            or inputs.links != self.links
            or len(controls) != (0 if verified_controls else 4)
        ):
            raise ValueError("Changed independent control.")
        original = JointReportExport.model_validate_json(inputs.canonical)
        review, en, cn, tw = verified_controls or tuple(
            digest([i, a.request_hash, a.response_id, fingerprint(a.value)])
            for i, a in enumerate(controls, 4)
        )
        receipt = Custody(
            owner=owner,
            subject=declaration.subject_sha256,
            original=spec.original_sha256,
            report_id=spec.report_id,
            upstream=spec.upstream,
            first_control=spec.baseline,
            control_commit=rules.control,
            control_config=rules.control_config,
            control_receipts=(review, en, cn, tw),
            original_status="completed"
            if original.coverage == "complete"
            else "partial",
            original_scope=original.descriptor.scope.sha256,
            excluded_inventory=excluded,
            evidence=prior.evidence,
            reserved_for_evaluation=True,
            candidate_seen=False,
        )
        plan = Freeze(
            rules=rules,
            declaration=declaration,
            custody=receipt.key,
            at=at,
            deadline=prior.deadline,
            inventory=prior.inventory,
        )
        prior.match(plan, receipt, expected=prior.key)
        plan.verify(inputs, receipt, expected=plan.key, at=at)
        return Matched(plan, inputs, receipt, self.criteria)


@dataclass(frozen=True, repr=False)
class Need:
    kind: Literal["collection", "strategy", "inventory"]
    head: Hash
    source: Lookup | JointReportExport | Prepared


def _check(entry: Entry, proof: Hash) -> None:
    if entry.evidence != proof:
        raise ValueError("Changed checkpoint.")


def decide(
    registration: Registration,
    journal: Journal,
    prior: tuple[Selection, ...],
    policy: ResearchCostPolicy,
    *,
    synthetic: bool = False,
) -> Need | Action | Checkpoint | Case:
    """Pure historical reconstruction. The service verifies current authority anew."""
    ticket = journal.ticket
    order = registration.order
    n = ticket.lane
    if n != len(prior) + 1 or n > len(registration.targets):
        raise ValueError("Incomplete prior samples.")
    lookup = Lookup.start(
        order,
        registration.targets[n - 1],
        prior,
        expected=registration.scope,
        owner=order.owner,
        at=ticket.opens,
    )
    if lookup.key != ticket.binding or lookup.closes != ticket.deadline:
        raise ValueError("Ticket does not bind the approved lookup.")
    marks = journal.checkpoints
    if not marks:
        return Need("collection", journal.head, lookup)
    root = Root.model_validate_json(marks[0].content)
    _check(marks[0], root.key)
    batch = root.check(
        registration, journal, prior, marks[0].recorded, synthetic=synthetic
    )
    data = root.collection
    answers: list[Answer] = []
    original = replay(
        journal,
        data.sample,
        data.root(expected=data.key, deadline=order.closes, synthetic=synthetic),
        policy,
        1,
        2,
        answers,
    )
    if isinstance(original, Action):
        return original
    if len(marks) == 1:
        return Need("strategy", journal.head, original)
    strategy = Strategic.model_validate_json(marks[1].content)
    _check(marks[1], strategy.key)
    root_at = journal.steps[1].completed
    if root_at is None or strategy.data.captured.collected_at < root_at:
        raise ValueError("Strategic collection predates the shared report.")
    strategy.check(
        batch, root, original, marks[1].recorded, order.closes, synthetic=synthetic
    )
    return after_root(
        registration,
        journal,
        data,
        strategy.data,
        (answers[0], answers[1]),
        policy,
        synthetic=synthetic,
    )


def retained_marks(reg: Registration, binding: Hash) -> tuple[Hash, Hash]:
    """Link both old proofs without opening source bytes or creating a turn."""
    link = reg.continuation
    saved = link.draft if link else None
    if saved is None:
        raise PermissionError("No endorsed draft.")
    root = digest(["retained-root-v1", reg.seal, binding, saved.root, saved.head])
    return root, digest(["retained-strategy-v1", root, saved.strategy_proof])


def cited_root(destination: Destination, binding: Hash) -> Hash:
    packet = destination.successor
    if packet.continuation and packet.continuation.draft:
        return retained_marks(packet, binding)[0]
    return digest(
        ["cited-root-v1", destination.binding, binding, destination.collection]
    )


def reference_marks(
    destination: Destination,
    binding: Hash,
    strategy: Hash,
) -> tuple[
    tuple[Literal["collection"], int, Hash], tuple[Literal["strategy"], int, Hash]
]:
    """Persist links to originals and reviewed strategy, never duplicate them."""
    packet = destination.successor
    link = packet.continuation
    if link and link.draft:
        if not link.draft.binds(strategy):
            raise ValueError("Different inherited comparison.")
        root, proof = retained_marks(packet, binding)
    else:
        root = cited_root(destination, binding)
        proof = digest(["cited-strategy-v1", root, strategy])
    return ("collection", 0, root), ("strategy", 2, proof)


@dataclass(frozen=True, repr=False)
class RetainedDraft:
    """A single, withdrawn two-reference predecessor. Never a dispatch source."""

    registration: Registration
    ticket: Ticket
    entries: tuple[Entry, ...]
    record: Record

    def recover(
        self,
        destination: Destination,
        strategy: fresh.StrategyCustody,
        policy: ResearchCostPolicy,
    ) -> Answer:
        new = destination.successor
        previous = self.registration
        link, old = new.continuation, previous.continuation
        t = self.ticket
        row = self.record
        previous.pack()
        if (
            not link
            or not link.draft
            or not old
            or old.draft is not None
            or old.operations != link.operations
            or old.origin != link.origin
            or old.original_seal != link.original_seal
            or old.paths != link.paths
            or old.ticket != link.draft.previous
            or t.ticket != old.ticket
            or t.lane != 1
            or t.stopped is None
            or not link.draft.completed <= t.stopped <= new.order.opens
            or previous.seal != link.draft.seal
            or previous.trial != new.trial
            or previous.order.owner != new.order.owner
            or previous.order.rules.study == new.order.rules.study
            or previous.order.approval == new.order.approval
            or not set(previous.budget.samples).isdisjoint(new.budget.samples)
            or tuple((t.title, t.steam) for t in previous.targets)
            != tuple((t.title, t.steam) for t in new.targets)
        ):
            raise ValueError("Unrelated or unclosed prior lane.")
        saved = link.draft
        prior = Journal.read(
            previous.order,
            t,
            self.entries,
            (row,),
            expected=previous.scope,
            head=saved.head,
            policy=policy,
            registration=previous,
        )
        address = Destination(
            destination.original, previous, destination.collection, previous.seal
        )
        if (
            row.operation != saved.operation
            or row.response != saved.response_hash
            or row.consumed != saved.consumed
            or row.state != "answered"
            or digest(row.model_dump(mode="json")) != saved.ledger
            or prior.draft_completion(previous) != saved.completed
            or len(prior.checkpoints) != 2
            or saved.root != cited_root(address, t.binding)
            or not t.opens <= strategy.at <= prior.checkpoints[1].recorded
            or prior.checkpoints[0].recorded > strategy.at
            or not saved.binds(strategy.key)
        ):
            raise ValueError("Wrong retained answer, cost or strategy.")
        for entry, pin in zip(
            prior.checkpoints, (saved.root, saved.strategy_proof), strict=True
        ):
            if entry.evidence != pin or entry.content != pin.encode("ascii"):
                raise ValueError("Unrelated retained sources.")
        return control_answer(prior.steps[0])


def _settled_comparison(
    reg: Registration,
    journal: Journal,
    strategy: fresh.StrategyCustody,
    reply: Reply,
    policy: ResearchCostPolicy,
) -> Answer:
    """Replay only the pinned request and billed reply on the original clock."""
    pin = reg.third
    if (
        pin is None
        or journal.ticket.lane != 2
        or journal.ticket.ticket == pin.ticket
        or pin.operation != uuid5(pin.ticket, "control-v1/3")
        or not strategy.at == pin.checked <= journal.draft_completion(reg)
        or strategy.proof != pin.receipt
        or strategy.captured.collected_at != pin.checked
        or sha256(reply.model_dump_json().encode()).hexdigest() != pin.response
    ):
        raise ValueError("Different settled comparison or original clock.")
    packet = strategy.request()
    wire = Request.research(packet, pin.operation, 3)
    cost = wire.cost(policy, pin.operation, 3)
    remote = reply.remote
    if (
        sha256(wire.model_dump_json().encode()).hexdigest() != pin.request
        or remote.binding != wire.binding(pin.operation, 3)
        or not remote.terminal
        or remote.status != "completed"
        or sha256(remote.response_id.encode("ascii")).hexdigest() != pin.response_hash
        or reply.failure is not None
        or reply.review_seal is not None
        or reply.value is None
        or cost.usage_cost(remote.binding.stage, reply.bill) != pin.consumed
    ):
        raise ValueError("Unconfirmed comparison response or charge.")
    return Answer(packet.fingerprint, remote.response_id, reply.value)


def after_root(
    registration: Registration,
    journal: Journal,
    data: fresh.Collection,
    strategy: fresh.StrategyCustody,
    predecessors: tuple[Answer, Answer],
    policy: ResearchCostPolicy,
    *,
    synthetic: bool,
    destination: Destination | None = None,
    inventory: Hash | None = None,
    settled_draft: RetainedDraft | None = None,
    settled_comparison: Reply | None = None,
    reviewed: Journal | None = None,
    recovered: bytes | None = None,
    rechecked: Rechecked | None = None,
    frozen_inputs: Inputs | None = None,
) -> Need | Action | Checkpoint | Case:
    """Replay the draft, control and candidate after source and rights verification.

    The caller must verify both source checkpoints and the independent
    inventory approval. No network, authorization or settlement here.
    """
    marks = journal.checkpoints
    order = registration.order
    ticket = journal.ticket
    offset = len(journal.references)
    link = registration.continuation
    saved = link.draft if link and ticket.lane == 1 else None
    third = registration.third if ticket.lane == 2 else None
    frozen = registration.frozen if ticket.lane == 2 else None
    recovery = link.recovery if link and saved else None
    if (
        (saved is None) != (settled_draft is None)
        or (third is None) != (settled_comparison is None)
        or (frozen is None and (frozen_inputs is not None or journal.frozen_controls))
        or frozen is not None
        and (
            third is None
            or reviewed is not None
            or rechecked is not None
            or data.owner != order.owner
            or data.study != order.rules.study
        )
        or (data.paid_target_run is not None and third is None)
        or journal.recovery_key != (recovery.key if recovery else None)
        or recovered is not None
        and not recovery
        or not 1 <= ticket.lane <= len(order.selections)
        or len(marks) < 2
        or journal.references != ticket.references(registration)
        or (offset > 0 and ticket.lane == 1) != (destination is not None)
        or (ticket.lane == 2 and offset > 0 and registration.comparison is None)
        or (
            destination is not None
            and saved is None
            and not ticket.opens <= strategy.at <= marks[1].recorded
        )
    ):
        raise ValueError("Incomplete or unrelated strategic material.")
    if destination is not None:
        if destination.successor != registration:
            raise ValueError("Wrong continuation registration.")
        _, sample = destination.identity(data, order.key, order.closes)
        expected = reference_marks(destination, ticket.binding, strategy.key)
        for mark, (kind, position, proof) in zip(marks[:2], expected, strict=True):
            mark.check()
            if (
                mark.ticket != ticket.ticket
                or (mark.kind, mark.position) != (kind, position)
                or mark.evidence != proof
                or mark.content != proof.encode("ascii")
            ):
                raise ValueError("Unbound reference checkpoint.")
        if len(marks) > 2:
            from .experiment_inventory import LinkedInventory

            if inventory is None:
                raise ValueError("No independent inventory approval.")
            LinkedInventory(destination, data, strategy, ticket).verify(
                marks[2], expected=inventory
            )
        elif inventory is not None:
            raise ValueError("Premature inventory.")
    else:
        sample = data.sample
    if sample != order.selections[ticket.lane - 1].sample:
        raise ValueError("Wrong control sample.")
    answers = list(predecessors)
    flow = fresh.shared(
        data,
        strategy,
        (answers[0], answers[1]),
        expected_collection=data.key,
        expected_strategy=strategy.key,
        deadline=order.closes,
        synthetic=synthetic,
    )
    if settled_comparison is not None:
        answer = _settled_comparison(
            registration, journal, strategy, settled_comparison, policy
        )
        prepared, upstream = fresh._resume(flow, 3, (answer,))
        answers.append(answer)
    elif saved is None:
        settled = replay(journal, sample, flow, policy, 3, 3, answers)
        if isinstance(settled, Action):
            return settled
        prepared, upstream = settled
    else:
        if (
            not settled_draft
            or destination is None
            or not data.generated
            <= strategy.at
            <= journal.draft_completion(registration)
            or not ticket.opens <= marks[0].recorded <= marks[1].recorded
        ):
            raise ValueError("Different sealed comparison or settlement.")
        # Rebuild and validate the exact historical request. This branch
        # cannot return a request for position three, even on a bad reply.
        answer = settled_draft.recover(destination, strategy, policy)
        prepared, upstream = fresh._resume(flow, 3, (answer,))
        answers.append(answer)
    if len(marks) == 2:
        return Need("inventory", journal.head, prepared)
    rubric = Rubric.model_validate_json(marks[2].content)
    _check(marks[2], rubric.key)
    if (rubric.inherited is not None) != (offset == 3):
        raise ValueError("Different historical inventory scope.")
    if rubric.prior.at < journal.inventory_start(registration):
        raise ValueError("Inventory predates strategic draft.")
    rubric.check(
        prepared,
        batch=order.key,
        collection=frozen.collection if frozen else data.key,
        strategy=frozen.strategy if frozen else strategy.key,
        at=marks[2].recorded,
        deadline=order.closes,
    )
    if frozen is not None:
        from .experiment_frozen_match import match_frozen

        if (
            frozen_inputs is None
            or frozen_inputs.strategy is None
            or fingerprint(frozen_inputs.strategy.draft)
            != fingerprint(upstream[2].value)
            or prepared.original.descriptor != data.descriptor
        ):
            raise ValueError("Missing or changed original comparison draft.")
        matched = match_frozen(
            registration, journal, rubric, frozen_inputs, prepared=prepared
        )
        if len(marks) == 3:
            return matched.checkpoint(journal.head)
        return advance(journal, matched, policy, frozen=frozen)
    transfer = link.review if link and saved else None
    if (transfer is None) != (reviewed is None) or (
        reviewed is not None
        and (
            not transfer
            or reviewed.ticket.ticket != transfer.ticket
            or reviewed.head != transfer.head
            or reviewed.references != journal.references
            or len(reviewed.steps) != 9
        )
    ):
        raise ValueError("Wrong historical control reference.")
    inputs = replay(
        reviewed or journal,
        reviewed.steps[0].ledger.sample if reviewed else sample,
        fresh.control(
            data,
            strategy,
            rubric.links,
            upstream,
            expected_collection=data.key,
            expected_strategy=strategy.key,
            deadline=order.closes,
            synthetic=synthetic,
            prior=rubric.prior,
            expected_prior=rubric.prior.key,
            expected_batch=order.key,
            at=marks[2].recorded,
            destination=destination,
        ),
        policy,
        4,
        7,
        answers,
    )
    if isinstance(inputs, Action):
        if reviewed:
            raise ValueError("Cannot resume a missing control.")
        return inputs
    # For a transfer the new inventory records the reference, never a new charge.
    last = marks[2].recorded if reviewed else journal.steps[6 - offset].completed
    if last is None:
        raise ValueError("Missing control reply.")
    matched = rubric.match(
        data,
        prepared,
        tuple(answers[3:]),
        inputs,
        order.rules,
        last,
        destination=destination,
    )
    prefix = (
        inherited(
            reviewed,
            transfer,
            matched,
            policy,
            recovery=recovery,
            recovered=recovered,
        )
        if reviewed and transfer
        else None
    )
    extra = link.recheck if link and saved else None
    if extra:
        if (
            link is None
            or prefix is None
            or not rechecked
            or journal.recheck_key != extra.ledger
            or rechecked.history.prefix != link.execution_positions[:12]
        ):
            raise ValueError("Missing verified recheck references.")
        prefix = rechecked.extend(prefix, extra, matched, policy)
    elif rechecked is not None or journal.recheck_key is not None:
        raise ValueError("Unexpected recheck transfer.")
    if len(marks) == 3:
        return matched.checkpoint(journal.head)
    return advance(journal, matched, policy, prefix=prefix)
