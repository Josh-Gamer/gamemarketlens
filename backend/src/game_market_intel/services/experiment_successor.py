"""Open the second study only from the sealed, closed first delivery.

A plan supplies neither the session nor a permission. Obtain those anew from
the authenticated study and its independent Operator. Never resume an old
lease with another position, reuse a first-lane source grant or infer success
from a stopped ticket.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Destination,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_bridge import Bridge, Worker
from .experiment_carry import Suffix
from .experiment_cited_round import Round, roster
from .experiment_cited_sources import comparisons
from .experiment_closed_pair import restore, restore_fresh
from .experiment_confirmation import Confirmations
from .experiment_deployment import CitedPlan, Study
from .experiment_fresh_plan import FreshPlan
from .experiment_fresh_run import Run
from .experiment_fresh_sources import Sources
from .experiment_native import REQUIRED
from .experiment_native_capacity import Report
from .experiment_native_replay import bind
from .experiment_permissions import Terms
from .experiment_prefix_decision import Decision, SourceReview, interrupted_inventory
from .experiment_reference_gate import REFERENCE_TTL, Gate, resumable
from .experiment_reference_inventory import Schedule, source_key, verify_mark
from .experiment_reference_reader import Reader
from .experiment_sealed_restore import restore as restore_sealed
from .experiment_sequence import Slice, Statement
from .experiment_snapshot import Snapshot
from .experiment_source_review import Witness
from .experiment_statement import independent
from .experiment_supervisor import Client
from .experiment_witness import Receipt
from .joint_game_evidence import JointCollectorResources
from .research_report_execution import InlineResearchReportExecutor

if TYPE_CHECKING:
    from .experiment_panel_gate import PanelGate


@dataclass(frozen=True, repr=False)
class Prior:
    head: Hash
    report: Report
    decision: Hash
    case: Case

    def binding(self, bridge: Bridge, sources: SourceReview, at: datetime) -> Hash:
        return bind(bridge.registration, (self.head,), (self.report,), sources, at)


def recorded(
    bridge: Bridge, part: Slice, sources: SourceReview | None = None
) -> tuple[Journal, Receipt, Schedule, Trace]:
    reg = bridge.registration
    t = part.ticket
    if t.lane not in (1, 2) or t.stopped is None:
        raise PermissionError("No closed research lane.")
    audit = Journal.read(
        reg.order,
        t,
        part.entries,
        part.records,
        expected=reg.scope,
        head=part.head,
        policy=bridge.policy,
        registration=reg,
    )
    if len(audit.checkpoints) != 5 or audit.position != 23:
        raise PermissionError("Research delivery incomplete.")
    root, strategy, inventory = audit.checkpoints[:3]
    ready = audit.inventory_start(reg)
    raw, pin = Confirmations(bridge).receipt(
        reg.seal, t.ticket, t.binding, inventory.prior
    )
    receipt = Receipt.read(raw, pin)
    schedule = receipt.schedule
    if (
        schedule is None
        or receipt.review.batch != reg.scope
        or receipt.review.sample != reg.targets[t.lane - 1].key
        or not ready <= receipt.frozen <= inventory.recorded
        or root.evidence != receipt.root
        or receipt.proof != inventory.evidence
        or receipt.checksum != inventory.checksum
        or receipt.review.upstream
        != digest(
            [
                "cited-draft-v1",
                reg.seal,
                root.evidence,
                strategy.evidence,
                inventory.prior,
            ]
        )
    ):
        raise PermissionError("Different prior scoring inventory.")
    verify_mark(bridge, audit, receipt, schedule)
    trace = bridge.source_trace(t, None)
    # A signed schedule can refer to earlier evidence. The physical ledger
    # returned for second-lane accounting still belongs to this window.
    if schedule.sources != source_key(bridge, t, trace, sources):
        raise PermissionError("Different approved source ledger.")
    link = reg.continuation
    if t.lane == 1 and link and link.draft:
        if trace.receipts or sources is None:
            raise PermissionError("Missing or mixed inherited source records.")
        sources.bind(reg)
        retained = sources.order.lanes[0].retained
        if retained is None or retained.report.trace.key != link.draft.trace:
            raise PermissionError("Different inherited source records.")
        trace = retained.report.trace
    return audit, receipt, schedule, trace


def closed(
    bridge: Bridge,
    data: CitedPlan,
    sources: SourceReview,
    snapshot: Snapshot,
    statement: Statement | None = None,
) -> Prior:
    reg = bridge.registration
    route = data.route(reg, sources)
    first = snapshot.slices[0]
    t = first.ticket
    operations = {r.operation for r in first.records}
    if (
        t.stopped is None
        or t.lane != 1
        or t.ticket != route.ticket
        or any(c.received is None for c in snapshot.events if c.operation in operations)
    ):
        raise PermissionError("No independently closed first lane.")
    if data.sealed_use is not None:
        if statement is None:
            raise PermissionError("No independent statement.")
        return _inherited(bridge, data, sources, snapshot, statement)
    audit, receipt, schedule, trace = recorded(bridge, first, sources)
    dest = Destination(
        data.archive.original.source.registration, reg, schedule.collection, reg.seal
    )
    case = restore(
        dest,
        first,
        bridge.policy,
        head=first.head,
        approval=receipt.approval,
        at=bridge.clock(),
    )
    # The committed mark is a durable upper bound for the complete source
    # ledger. Keep the same cutoff across entry, dispatch and a cold restart.
    materials = comparisons(data, route)
    report = materials.inspect((), trace, audit.checkpoints[1].recorded).reports[0]
    return Prior(first.head, report, schedule.decision, case)


def _inherited(
    bridge: Bridge,
    data: CitedPlan,
    sources: SourceReview,
    snapshot: Snapshot,
    statement: Statement,
) -> Prior:
    """Read only the authorized original lane under a new Operator decision."""
    reg = bridge.registration
    scope = bridge.approval.scope
    first = snapshot.slices[0]
    books, use = data.archive.sealed_books, data.sealed_use
    retained = sources.order.lanes[0].retained
    closed_at = first.ticket.stopped
    if (
        books is None
        or use is None
        or retained is None
        or closed_at is None
        or closed_at > bridge.clock()
        or bridge.permit is None
        or first.entries
        or first.records
        or first.checks
    ):
        raise PermissionError("Invalid inheritance scope.")
    bridge.current()
    observed = bridge.clock()
    use.check(reg, books, observed)
    archive = data.archive
    link = reg.continuation
    if link is None or link.sealed is None:
        raise PermissionError("Missing sealed pair.")
    source_pin = interrupted_inventory(sources, link.lookup_retry)
    current = snapshot.slices[-1].ticket
    deadline = min(observed + REFERENCE_TTL, use.closes)
    if current.stopped is None:
        deadline = min(deadline, current.deadline)
        Confirmations(bridge).active(reg.seal, current)
    mandate = (archive.request, archive.rights, archive.carry, source_pin)
    with bridge.factory(scope.owner) as tx:
        if Terms.read(*tx.evaluation.terms(reg.trial)) != archive.citation.active:
            raise PermissionError("Changed use permissions.")
        (reference,) = tx.evaluation.sealed_frames(scope, mandate, material=False)
    bridge.current()
    _, lane, idx, metadata, body = reference
    pin = Decision.model_validate_json(json.dumps(metadata, allow_nan=False))
    if (
        (reference[0], lane, idx, body) != ("reference", 1, 0, None)
        or pin.head != first.head
        or pin.key == books.decision
    ):
        raise PermissionError("Missing distinct, confirmed transfer.")
    suffix = Suffix(
        reg,
        tuple(r for part in snapshot.slices for r in part.records),
        statement.receipts,
        statement.ordinary,
        statement.day,
    )
    reader = Reader(bridge, archive, archive.key, sources)
    reader.verify_use(pin, observed, deadline, suffix)
    bridge.current()
    with bridge.factory(scope.owner) as tx:
        if (
            Terms.read(*tx.evaluation.terms(reg.trial)) != archive.citation.active
            or not observed <= bridge.clock() < deadline
        ):
            raise PermissionError("Expired or changed material permission.")
        rows = tx.evaluation.sealed_frames(scope, mandate, material=True)
    bridge.current()
    if not observed <= bridge.clock() < deadline or tuple(
        r for r in rows if r[0] == "reference"
    ) != (reference,):
        raise PermissionError("Different or expired transfer during read.")
    frames = tuple(row for row in rows if row[0] != "reference")
    case = restore_sealed(data, reg, frames, bridge.policy, bridge.clock())
    materials = comparisons(data, data.route(reg, sources))
    report = materials.inspect((), retained.report.trace, closed_at).reports[0]
    bridge.current()
    if not observed <= bridge.clock() < deadline:
        raise PermissionError("Expired sealed readback.")
    return Prior(first.head, report, pin.key, case)


def next_worker(worker: Worker, journal: Journal, pin: Decision) -> Worker:
    """Hold the current fence on a repeated advance while a citation is unsigned."""
    link = worker.bridge.registration.continuation
    if (
        not journal.checkpoints
        and journal.ticket.lane == 2
        and link is not None
        and link.lookup_retry is not None
        and link.lookup_retry.citation_retry is not None
    ):
        # The same gate and fence must attest to an actual pending proposal.
        # The independent books and Run.step still check it before sealing.
        proof = Witness.read(worker, pin, "collection", journal.head)
        if proof is not None and proof.approved is None:
            return worker
    if (
        journal.ticket.lane == 2
        and len(journal.checkpoints) == 1
        and journal.position == 2
        and not journal.steps
        and worker.lease.head == journal.head
        and isinstance(worker.bridge.registration.seal_retry, str)
    ):
        # The two independent checks and acknowledgement bind one generation.
        proof = Witness.read(worker, pin, "strategy", journal.head)
        if proof is not None and proof.approved is None:
            return worker
    return worker.renew(journal.head)


def claim_worker(
    base: Bridge,
    gate: Gate,
    j: Journal,
    current: Worker | None,
    trace: Trace,
    *,
    resume: Hash | None = None,
) -> Worker:
    """Attach only this observation to the verified base worker."""
    b = replace(base, reference_gate=gate)
    if resume is not None:
        if (
            current is not None
            or b.registration.comparison is None
            or j.ticket.lane != 2
            or j.steps
            or j.position != 2
            or len(j.checkpoints) != 1
            or len(trace.receipts) not in (0, 4)
        ):
            raise PermissionError("Unconfirmed comparison recovery.")
        worker = b.claim(j.ticket, j.head, resume=resume)
    elif current is not None:
        if current.bridge is not base or current.ticket != j.ticket:
            raise PermissionError("Foreign lease.")
        worker = next_worker(replace(current, bridge=b), j, gate.expected)
    else:
        worker = b.claim(j.ticket, j.head)
    return worker


@dataclass(frozen=True, repr=False)
class Position:
    snapshot: Snapshot
    prior: Prior
    journal: Journal | None = None
    trace: Trace | None = None
    gate: Gate | None = None
    second: Case | None = None
    vote: Round | None = None
    panel_gate: PanelGate | None = None

    @property
    def voting_gate(self) -> Gate | PanelGate | None:
        if self.panel_gate is not None and self.gate is not None:
            raise PermissionError("Mixed panel authority.")
        return self.panel_gate or self.gate


@dataclass(frozen=True, repr=False)
class Successor:
    study: Study
    data: CitedPlan
    plan: FreshPlan
    review: SourceReview

    def position(self) -> Position:
        b = self.study.bridge
        b.current()
        reg = b.registration
        if self.study.panel is not None:
            from .experiment_panel_admission import position

            return position(self, self.study.panel)
        if (
            b.policy.synthetic
            or self.study.roster.synthetic
            or self.study.roster.registration != reg.seal
            or b.permit is None
            or b.reference_gate is not None
            or b.custody is not None
            or self.data.following != self.plan
            or not self.plan.ticket.int
            or reg.continuation is not None
            and reg.continuation.lookup_retry is not None
            and self.plan.ticket in reg.continuation.lookup_retry.identities
            or len(reg.targets) != 2
            or reg.targets[1].sample != self.plan.sample
        ):
            raise PermissionError("Different fresh study.")
        snap = b.snapshot()
        statement = independent(b, snap)
        if len(snap.slices) not in (1, 2, 3):
            raise PermissionError("Unexpected study lane.")
        prior = closed(b, self.data, self.review, snap, statement)
        if len(snap.slices) == 1:
            prior.binding(b, self.review, b.clock())
            return Position(snap, prior)
        last = snap.slices[1]
        ticket = last.ticket
        case: Case | None = None
        vote: Round | None = None
        if (
            ticket.ticket != self.plan.ticket
            or ticket.lane != 2
            or ticket.binding != prior.binding(b, self.review, ticket.opens)
        ):
            raise PermissionError("Different prior pair, timing or allocation.")
        if ticket.stopped is not None:
            audit, _, schedule, settled = recorded(b, last, self.review)
            link = reg.continuation
            operations = {r.operation for r in last.records}
            if (
                link is None
                or schedule.decision != prior.decision
                or any(
                    c.received is None for c in snap.events if c.operation in operations
                )
                or len(settled.receipts) != len(reg.effective_path(2))
                or any(not item.confirmed for item in settled.receipts)
            ):
                raise PermissionError("Incomplete second-lane evidence.")
            case = restore_fresh(
                reg, audit, b.policy, at=b.clock(), history=self.plan.history
            )
            b.current()
            if len(snap.slices) == 2:
                return Position(snap, prior, audit, settled, second=case)
            ticket = snap.slices[2].ticket
            panel = roster(b, snap, (prior.case, case), ticket.opens)
            vote = Round.read(panel, snap, b)
            if ticket.stopped is not None:
                b.current()
                return Position(snap, prior, vote.journal, second=case, vote=vote)
        elif len(snap.slices) != 2:
            raise PermissionError("Unfinished research lane.")
        Confirmations(b).active(reg.seal, ticket)
        archive = self.data.archive
        reader = Reader(b, archive, archive.key, self.review)
        evidence = reader.read()
        pin = evidence.observed
        if pin.key != prior.decision:
            raise PermissionError("Different decision behind the prior inventory.")
        gate = Gate(reader, pin, pin.key)
        journal = gate._books(snap, statement, evidence, b.clock())
        if vote is not None:
            if vote.journal != journal:
                raise PermissionError("Different panel position.")
            return Position(snap, prior, journal, gate=gate, second=case, vote=vote)
        return Position(snap, prior, journal, b.source_trace(ticket, None), gate)

    def enter(self, before: Position, permission: UUID) -> None:
        b, plan = self.study.bridge, self.plan
        if (
            self.study.panel is not None
            or len(before.snapshot.slices) != 1
            or not permission.int
            or permission == plan.ticket
            or before.journal is not None
        ):
            raise PermissionError("Wrong second permission.")
        b.current()
        started = b.clock()
        bound = before.prior.binding(b, self.review, started)
        end = b.apply("enter", plan.ticket, bound, permission, started)
        if not isinstance(end, datetime):
            raise PermissionError("Missing fresh deadline.")
        expected = Ticket(
            ticket=plan.ticket,
            lane=2,
            binding=bound,
            opens=started,
            deadline=end,
            stopped=None,
        )
        expected.schedule(b.registration.order)
        after = self.position()
        if (
            after.prior != before.prior
            or after.journal is None
            or after.journal.ticket != expected
            or after.journal.head != bound
            or after.journal.steps
            or after.journal.checkpoints
            or after.trace is None
            or after.trace.receipts
        ):
            raise PermissionError("Fresh ticket not independently confirmed.")

    def open_panel(self, before: Position, permission: UUID, ticket: UUID) -> None:
        b = self.study.bridge
        snap = before.snapshot
        prior = {item.ticket.ticket for item in snap.slices}
        if (
            len(snap.slices) != 2
            or (self.study.panel is not None and ticket != self.study.panel.ticket)
            or before.second is None
            or before.vote is not None
            or not ticket.int
            or not permission.int
            or ticket == permission
            or prior.intersection({ticket, permission})
            or any(event.received is None for event in snap.events)
        ):
            raise PermissionError("No separate review admission.")
        b.current()
        opened = b.clock()
        grant = self.study.panel
        panel = roster(
            b,
            snap,
            (before.prior.case, before.second),
            opened,
            execution=grant.execution if grant is not None else None,
            inline=grant.inline if grant is not None else False,
            blocks=grant.blocks if grant is not None else False,
        )
        end = b.apply("enter", ticket, panel.key, permission, opened)
        if not isinstance(end, datetime):
            raise PermissionError("Missing review deadline.")
        expected = Ticket(
            ticket=ticket,
            lane=0,
            binding=panel.key,
            opens=opened,
            deadline=end,
            stopped=None,
        )
        expected.schedule(b.registration.order)
        after = self.position()
        if (
            after.snapshot.slices[:2] != snap.slices
            or after.snapshot.events != snap.events
            or after.vote is None
            or after.vote.panel.key != panel.key
            or after.vote.journal.ticket != expected
            or after.vote.journal.head != panel.key
            or after.vote.journal.steps
            or after.vote.journal.checkpoints
            or after.vote.phase(after.snapshot) != "advance"
        ):
            raise PermissionError("Unconfirmed review admission.")

    def claim(
        self,
        state: Position,
        current: Worker | None,
        resources: JointCollectorResources,
        client: Client,
        *,
        resume: Hash | None = None,
    ) -> Run:
        j, trace, gate = state.journal, state.trace, state.gate
        if (
            j is None
            or trace is None
            or self.study.panel is not None
            or state.panel_gate is not None
            or gate is None
            or not resumable(state.snapshot, j, trace)
            or resources.synthetic
            or resources.transport_factory is not None
            or resources.igdb_credentials is not None
            or not resources.itad_key
            or set(resources.configured_streams) != set(REQUIRED)
        ):
            raise PermissionError("Unconfirmed fresh authority or contact.")
        worker = claim_worker(self.study.bridge, gate, j, current, trace, resume=resume)
        b = worker.bridge
        Confirmations(b).active(b.registration.seal, j.ticket)
        after = b.snapshot()
        statement = independent(b, after)
        evidence = gate.auditor.read()
        observed = gate._books(after, statement, evidence, b.clock())
        expected = state.snapshot
        if b.registration.third is not None and not j.checkpoints:
            # Only the two reference marks may change on initial admission.
            if (
                current is not None
                or resume is not None
                or j.head != j.ticket.binding
                or j.steps
                or trace.receipts
                or worker.lease.fence != 1
                or len(observed.checkpoints) != 2
                or observed.head
                != j.ticket.comparison_head(b.registration, worker.agent)
                or observed.head != worker.lease.head
            ):
                raise PermissionError("Unconfirmed comparison reference claim.")
            j = replace(j, head=observed.head, checkpoints=observed.checkpoints)
            part = replace(expected.slices[-1], head=j.head, entries=j.checkpoints)
            expected = replace(expected, slices=(*expected.slices[:-1], part))
        elif b.registration.third is not None and (
            len(j.checkpoints) < 2
            or worker.lease.fence < 2
            or worker.agent == j.checkpoints[1].worker
        ):
            raise PermissionError("A separate review lease is required.")
        if (
            after != expected
            or observed != j
            or b.source_trace(j.ticket, None) != trace
            or evidence.sources != self.review
        ):
            raise PermissionError("Fresh study changed during claim.")
        sources = Sources(
            self.plan,
            evidence,
            j,
            (state.prior.head,),
            (state.prior.report,),
            min(
                evidence.current.prior.until,
                worker.lease.until,
                j.ticket.deadline,
                gate.expected.expires,
            ),
        )
        return Run(
            sources, worker, after, InlineResearchReportExecutor(), resources, client
        )
