"""Verify settled shared predecessors inside restricted custody.

Historical inspection and eligibility for a new association are separate.
Neither issues commands, copies answers to another study or books money.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import ACQUISITION_SECONDS
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_preparation as prep,
)
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.experiment_freeze import Triple
from game_market_intel.research_reports.quality_pair.experiment_journal import Step
from game_market_intel.research_reports.quality_pair.experiment_progress import answered
from game_market_intel.research_reports.quality_pair.experiment_recovery import lineage
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_custody import Attestation
from .experiment_incident import Incident, Readback, check_history
from .experiment_sequence import Blocked, Statement
from .experiment_snapshot import Frame, Snapshot
from .experiment_transfer import Window


@dataclass(frozen=True, repr=False)
class Material:
    """Host-provided original frames and independently read grants and books."""

    source: Window
    frames: tuple[Frame, ...]
    reviewers: Triple


class Prefix(Frozen):
    incident: Hash
    ticket: UUID
    operations: tuple[UUID, UUID]
    collection: Hash
    journal: Hash
    output: Hash
    contacts: Hash
    postings: Hash
    rights: Hash
    evaluation: Hash
    fresh_until: datetime

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Association(Frozen):
    """A candidate reference pair. Slots retain their original order and charges."""

    prefix: Prefix
    study: UUID
    registration: Hash
    grant: Hash
    ticket: UUID
    binding: Hash
    expires: datetime

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class CompletedPrefix(Prefix):
    """The original collection time also participates in the continuation pin."""

    generated: datetime


def inspect(
    event: Incident, view: Readback, original: Material, *, synthetic: bool = False
) -> Prefix:
    """Preserve the original short-lived association and its historical key."""
    completed = inspect_completed(event, view, original, synthetic=synthetic)
    return Prefix.model_validate(completed.model_dump(exclude={"generated"}))


def inspect_completed(
    event: Incident, view: Readback, original: Material, *, synthetic: bool = False
) -> CompletedPrefix:
    """Recompute paid requests. Expose only the historical receipt."""
    return _recover(event, view, original, synthetic=synthetic).prefix


@dataclass(frozen=True, repr=False)
class Recovered:
    """Restricted in-memory predecessors. No new grants or current journal rows."""

    prefix: CompletedPrefix
    root: prep.Root
    report: JointReportExport
    answers: tuple[Answer, Answer]


def _settled(step: Step) -> Answer:
    remote = answered(step).remote
    if step.request is None or step.reply is None or step.reply.value is None:
        raise ValueError("No verified request or settlement.")
    binding = step.request.binding(step.ledger.operation, step.ledger.slot)
    if remote.binding != binding or not remote.response_id:
        raise ValueError("Unrelated historical reply.")
    return Answer(binding.request_sha256, remote.response_id, step.reply.value)


def _recover(
    event: Incident, view: Readback, original: Material, *, synthetic: bool
) -> Recovered:
    """Rebuild only from the original ledger, ticket, period and inputs."""
    check_history(event, view)
    reg = view.registration
    window = original.source
    ticket = window.ticket
    if (
        window.batch != event.batch
        or window.registration != reg
        or ticket.lane != 1
        or ticket.stopped is None
        or not event.failed <= ticket.stopped <= event.closure.stopped
        or window.rights.synthetic is not synthetic
        or len(set(original.reviewers)) != 3
        or "0" * 64 in original.reviewers
        or event.closure.completed_inputs
        or len(view.records) != 2
    ):
        raise PermissionError("Expected the stopped shared research prefix.")
    window.require(ticket.opens, closed=True)
    snapshot = Snapshot.read(
        reg,
        original.frames,
        view.policy,
        seal=event.closure.seal,
        budget=reg.budget.key,
        day=view.day,
    )
    statement = Statement(
        reg.seal, reg.budget.key, view.day, view.ordinary, view.custody
    )
    state = snapshot.reconstruct(
        reg,
        statement,
        view.policy,
        original.reviewers,
        withdrawn=True,
        synthetic=synthetic,
    )
    (part,) = snapshot.slices
    (journal,) = state.journals
    if (
        part.records != view.records
        or part.ticket != ticket
        or not isinstance(state.next_step, Blocked)
        or state.cases
        or state.totals.receipt != event.ledger
        or len(journal.checkpoints) != 1
        or tuple(r.slot for r in part.records) != (1, 2)
        or len(journal.steps) != 2
        or any(
            s.state != "done" or s.completed is None or s.completed > event.issued
            for s in journal.steps
        )
    ):
        raise ValueError("Different settled history.")
    result = prep.decide(reg, journal, (), view.policy, synthetic=synthetic)
    root = prep.Root.model_validate_json(journal.checkpoints[0].content)
    if (
        not isinstance(result, prep.Need)
        or result.kind != "strategy"
        or not isinstance(result.source, JointReportExport)
        or root.trace
        != view.trace.model_copy(update={"receipts": view.trace.receipts[:16]})
    ):
        raise ValueError("The original collection or its derivation changed.")
    permissions = window.terms.bind(
        window.rights,
        reg.targets[0],
        reg.order,
        trial=reg.trial,
        expected_order=reg.scope,
        synthetic=synthetic,
    )
    Attestation(reg.targets[0], root.intake.lookup, permissions).restore(root)
    fresh = min(r.issued for r in root.trace.receipts) + timedelta(
        seconds=ACQUISITION_SECONDS
    )
    receipt = CompletedPrefix(
        generated=root.collection.generated,
        incident=event.key,
        ticket=ticket.ticket,
        operations=(part.records[0].operation, part.records[1].operation),
        collection=root.key,
        journal=journal.head,
        output=digest(result.source.model_dump(mode="json")),
        contacts=digest([r.model_dump(mode="json") for r in snapshot.events]),
        postings=digest([r.model_dump(mode="json") for r in view.records]),
        rights=window.rights.key,
        evaluation=digest([reg.scope, original.reviewers]),
        fresh_until=min(fresh, window.rights.valid_until, ticket.deadline),
    )
    first, second = journal.steps
    return Recovered(receipt, root, result.source, (_settled(first), _settled(second)))


def associate(
    event: Incident,
    view: Readback,
    original: Material,
    target: Window,
    reviewers: Triple,
    expires: datetime,
    *,
    synthetic: bool = False,
) -> Association:
    """Check an independently approved destination. No transfer or execution."""
    require_utc(expires)
    prior = inspect(event, view, original, synthetic=synthetic)
    source = original.source
    a, b = source.registration, target.registration
    old, new = a.order, b.order
    source.require(view.now, closed=True)
    target.require(view.now, closed=False)
    if (
        not event.closure.stopped <= new.opens <= view.now < expires
        or expires
        > min(
            prior.fresh_until,
            view.until,
            target.ticket.deadline,
            target.rights.valid_until,
        )
        or target.batch != event.batch
        or target.ticket.lane != 1
        or prior.ticket == target.ticket.ticket
        or old.approval == new.approval
        or old.rules.study == new.rules.study
        # Registration.seal validates each notice against its own study.
        # The underlying evidence, including its issue and expiry, must match.
        or any(
            x.model_dump(exclude={"notice": {"subject"}})
            != y.model_dump(exclude={"notice": {"subject"}})
            for x, y in zip(a.targets, b.targets, strict=True)
        )
        or lineage(a) != lineage(b)
        or a.deployment != b.deployment
        or old.rules.control != new.rules.control
        or old.rules.candidate != new.rules.candidate
        or new.rules.max_seconds > old.rules.max_seconds
        or target.terms.key != source.terms.key
        or target.rights.synthetic is not synthetic
        or reviewers != original.reviewers
        or any(
            getattr(source.rights, k) != getattr(target.rights, k)
            for k in (
                "holder",
                "unseen",
                "main_game",
                "source_terms",
                "purposes",
                "profile_and_history",
            )
        )
        or set(source.rights.references).intersection(target.rights.references)
    ):
        raise PermissionError(
            "Unrelated destination, expired evidence or changed rights."
        )
    return Association(
        prefix=prior,
        study=new.rules.study,
        registration=b.seal,
        grant=target.rights.key,
        ticket=target.ticket.ticket,
        binding=target.ticket.binding,
        expires=expires,
    )
