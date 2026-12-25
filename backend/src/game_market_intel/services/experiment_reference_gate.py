"""Independent prefix, current statements and model position interlock.

The trusted host obtains the observed decision from a separate read-only
audit. Neither a study packet nor a browser command supplies that decision.
Authorizing a new contact does not authorize its replay or settle a fee.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Literal, Protocol
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_freeze import Triple
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    compare,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_carry import Suffix, check_next
from .experiment_continuation import Current
from .experiment_incident import Incident
from .experiment_paid import Material, Recovered, _recover
from .experiment_prefix_decision import (
    Decision,
    InFlight,
    SourceReview,
    confirm,
    evaluate,
)
from .experiment_reference_rights import Citation
from .experiment_sequence import Statement
from .experiment_snapshot import Snapshot
from .experiment_transfer import Window

if TYPE_CHECKING:
    from .experiment_bridge import Bridge, Worker

# Measured from the independent read, never from receipt or handoff.
REFERENCE_TTL = timedelta(seconds=90)

type Phase = Literal["prepare", "contact", "confirm"]


@dataclass(frozen=True, repr=False)
class Evidence:
    event: Incident
    citation: Citation
    current: Current
    sources: SourceReview
    observed: Decision


@dataclass(frozen=True, repr=False)
class Original:
    """Archive authorization metadata only. No bytes supplied by the caller."""

    source: Window
    reviewers: Triple

    def material(
        self,
        worker: Worker,
        head: Hash,
        pin: Decision,
        evidence: Evidence,
        until: datetime,
    ) -> Material:
        bridge = worker.bridge
        scope = bridge.approval.scope
        view = evidence.current.prior
        source = self.source
        if (
            bridge.reference_gate is None
            or until
            > min(view.until, pin.expires, worker.ticket.deadline, worker.lease.until)
            or worker.ticket.lane != 1
            or worker.ticket.stopped is not None
            or bridge.reference_gate.expected != pin
            or bridge.reference_gate.approval != pin.key
            or (scope.seal, scope.owner, scope.release)
            != (pin.seal, pin.owner, pin.release)
            or (worker.ticket.ticket, worker.ticket.binding) != (pin.ticket, pin.head)
            or source.ticket.ticket != pin.origin
            or source.ticket.stopped is None
            or source.registration != view.registration
            or source.registration.seal != pin.old
            or source.batch != evidence.event.batch
            or source.terms != evidence.citation.archived
            or source.rights != evidence.citation.original
            or len(set(self.reviewers)) != 3
            or digest([view.registration.scope, self.reviewers])
            != evidence.current.prefix.evaluation
            or evidence.observed != pin
        ):
            raise PermissionError("Different historical scope or reviewer binding.")
        source.require(source.ticket.opens, closed=True)
        bridge.current()
        with bridge.factory(scope.owner) as tx:
            # Acquiring a connection may have blocked across a withdrawal.
            bridge.current()
            if not view.now <= bridge.clock() < until:
                raise PermissionError("Expired before the historical query.")
            frames = tx.evaluation.cited(
                scope,
                (
                    *worker.args(head),
                    pin.request,
                    pin.origin,
                    *pin.operations,
                    pin.old,
                    pin.basis,
                    pin.rights,
                    pin.carry,
                    pin.expires,
                    until,
                ),
            )
        bridge.current()
        if not view.now <= bridge.clock() < until:
            raise PermissionError("Historical access finished too late.")
        return Material(source, frames, self.reviewers)


class Auditor(Protocol):
    def read(
        self,
    ) -> Evidence:
        """Read the unique committed link, archived prefix and current rights."""
        ...


@dataclass(frozen=True, repr=False)
class Gate:
    auditor: Auditor
    expected: Decision
    approval: Hash

    def _inspect(
        self, bridge: Bridge, snapshot: Snapshot
    ) -> tuple[Statement, Evidence]:
        from .experiment_reference_reader import Reader
        from .experiment_statement import independent

        if type(self.auditor) is Reader:
            # The supervisor attaches the gate and custody after enrollment.
            if self.auditor.bridge != replace(
                bridge, reference_gate=None, custody=None
            ):
                raise PermissionError("Different independent reader binding.")
            return self.auditor.inspect(snapshot)
        return independent(bridge, snapshot), self.auditor.read()

    def _books(
        self,
        snapshot: Snapshot,
        statement: Statement,
        evidence: Evidence,
        at: datetime,
    ) -> Journal:
        """Match both reads against the independently confirmed prefix."""
        require_utc(at)
        current = evidence.current
        target = current.suffix.target
        view = current.prior
        pin = self.expected
        slices = snapshot.slices
        if (
            target.continuation is None
            or not slices
            or slices[0].ticket.ticket != pin.ticket
            or slices[0].ticket.binding != pin.head
            or pin != evidence.observed
            or statement.registration != target.seal
            or statement.budget != target.budget.key
            or statement.ordinary != snapshot.ordinary
            or not view.now <= at < view.until
        ):
            raise PermissionError("Missing independent continuation read.")
        records = tuple(r for s in slices for r in s.records)
        checked = Suffix(
            target, records, statement.receipts, statement.ordinary, statement.day
        )
        if checked != current.suffix:
            raise PermissionError("The independent suffix does not match.")
        last = slices[-1]
        if last.ticket.stopped or not last.ticket.opens <= at < last.ticket.deadline:
            raise PermissionError("No active ticket.")
        journal = Journal.read(
            target.order,
            last.ticket,
            last.entries,
            last.records,
            head=last.head,
            expected=target.scope,
            policy=view.policy,
            registration=target,
        )
        return journal

    def restore(
        self,
        worker: Worker,
        head: Hash,
        read: Callable[[Decision], Original],
        *,
        outstanding: InFlight | None = None,
        resume: bool = False,
    ) -> tuple[Snapshot, Journal, Recovered, Evidence]:
        """Join a closed origin to its independently approved first successor."""
        bridge = worker.bridge

        def fresh() -> tuple[Snapshot, Journal, Evidence]:
            bridge.current()
            snapshot = bridge.snapshot()
            statement, evidence = self._inspect(bridge, snapshot)
            current = evidence.current
            if (
                bridge.reference_gate is not self
                or bridge.registration != current.suffix.target
                or bridge.policy != current.prior.policy
                or len(snapshot.slices) != 1
                or snapshot.slices[0].ticket.lane != 1
            ):
                raise PermissionError("Not the approved first continuation lane.")
            return (
                snapshot,
                self._books(snapshot, statement, evidence, bridge.clock()),
                evidence,
            )

        snapshot, journal, evidence = fresh()
        if (journal.ticket, journal.head) != (worker.ticket, head):
            raise PermissionError("Changed worker head before opening custody.")
        if resume is not False:
            if resume is not True or outstanding is not None:
                raise PermissionError("Missing or ambiguous resumption authority.")
            outstanding = _pending(snapshot, journal, evidence.current.suffix.head)
        active = journal.steps[-1] if journal.steps else None
        if outstanding is None and active is not None and active.state != "done":
            raise PermissionError("Resolve the outstanding position first.")

        observed = evidence.current.prior.now
        limit = min(
            evidence.current.prior.until,
            journal.ticket.deadline,
            self.expected.expires,
            worker.lease.until,
        )

        def verified_read(pin: Decision) -> Material:
            from .experiment_confirmation import Confirmations

            nonlocal observed, limit
            Confirmations(bridge).active(pin.seal, journal.ticket)
            if not evidence.current.prior.now <= bridge.clock() < limit:
                raise PermissionError("Access expired before opening the originals.")
            archive = read(pin)
            if type(archive) is not Original:
                raise PermissionError("Invalid historical grant.")
            # Metadata lookup is a distinct custody boundary. A fresh check
            # may shorten this read, never extend the earlier decision.
            active = self.auditor.read()
            if (
                active.observed != pin
                or active.current.prefix != evidence.current.prefix
                or active.current.suffix != evidence.current.suffix
                or active.sources != evidence.sources
                or active.current.prior.policy != bridge.policy
                or active.current.prior.now < evidence.current.prior.now
            ):
                raise PermissionError("Custody changed before opening originals.")
            self._permission(active, bridge.clock(), outstanding, synthetic=False)
            observed = active.current.prior.now
            limit = min(limit, active.current.prior.until)
            return archive.material(worker, head, pin, active, limit)

        payload = self._recover_paid(
            evidence, verified_read, bridge.clock, outstanding=outstanding
        )
        if not observed <= bridge.clock() < limit:
            raise PermissionError("Audit expired during reconstruction.")
        latest, checked, again = fresh()
        if (
            latest != snapshot
            or journal != checked
            or again.current.prefix != payload.prefix
            or again.observed != self.expected
            or again.current.suffix != evidence.current.suffix
            or again.sources != evidence.sources
            or again.current.prior.now < observed
        ):
            raise PermissionError("Changed custody or concurrent advancement.")
        self._permission(again, bridge.clock(), outstanding, synthetic=False)
        bridge.current()
        prior = again.current.prior
        limit = min(limit, prior.until, worker.lease.until, checked.ticket.deadline)
        if not prior.now <= bridge.clock() < limit:
            raise PermissionError("Audit expired during reconstruction.")
        if limit < prior.until:
            current = replace(again.current, prior=replace(prior, until=limit))
            again = replace(again, current=current)
        return snapshot, journal, payload, again

    def dispatch_review(
        self,
        worker: Worker,
        original: Evidence,
        snapshot: Snapshot,
        journal: Journal,
        until: datetime,
    ) -> tuple[datetime, datetime]:
        """Hand off from reconstruction to one new, independently checked contact.

        The original read must still be valid at both ends of the handoff.
        No originals, new approvals, reservations or leases are acquired here.
        """
        bridge = worker.bridge
        old = original.current
        bridge.current()
        worker.args(journal.head)
        before = bridge.clock()
        limit = min(
            until,
            old.prior.until,
            worker.lease.until,
            worker.ticket.deadline,
            self.expected.expires,
        )
        if (
            bridge.reference_gate is not self
            or bridge.policy.synthetic
            or worker.lease.head != journal.head
            or worker.ticket != journal.ticket
            or worker.ticket.lane != 1
            or len(snapshot.slices) != 1
            or not old.prior.now <= before < limit
        ):
            raise PermissionError("Inactive material review.")
        pending = _pending(snapshot, journal, old.suffix.head)
        if pending is None:
            raise PermissionError("No reserved contact.")
        fresh = bridge.snapshot()
        if fresh != snapshot:
            raise PermissionError("Changed journal before contact review.")
        statement, evidence = self._inspect(bridge, fresh)
        view = evidence.current.prior
        same = replace(old.prior, now=view.now, until=view.until)
        if (
            evidence != replace(original, current=replace(old, prior=same))
            or self._books(fresh, statement, evidence, bridge.clock()) != journal
            or view.now <= old.prior.now
            or view.now.date() != old.prior.now.date()
            or view.until > view.now + REFERENCE_TTL
        ):
            raise PermissionError("Changed independent review.")
        self._permission(evidence, bridge.clock(), pending, synthetic=False)
        bridge.current()
        worker.args(journal.head)
        now = bridge.clock()
        end = min(
            view.until,
            worker.lease.until,
            worker.ticket.deadline,
            self.expected.expires,
        )
        if not max(view.now, before) <= now < min(limit, end):
            raise PermissionError("Expired contact handoff.")
        return view.now, end

    def _recover_paid(
        self,
        evidence: Evidence,
        read: Callable[[Decision], Material],
        clock: Callable[[], datetime],
        *,
        outstanding: InFlight | None = None,
        synthetic: bool = False,
    ) -> Recovered:
        """Read the historical first lane only after an independent decision.

        Never normalize an old capture time to the new window. The old
        registration proves derivation, the current citation limits use.
        """
        pin = self.expected
        current = evidence.current
        view = current.prior
        at = clock()
        checked = self._permission(evidence, at, outstanding, synthetic=synthetic)
        packet = read(pin)
        if (
            packet.source.rights != evidence.citation.original
            or packet.source.terms != evidence.citation.archived
            or packet.source.ticket.ticket != pin.origin
        ):
            raise PermissionError("Wrong original custody.")
        restored = _recover(evidence.event, view, packet, synthetic=synthetic)
        if (
            restored.prefix != current.prefix
            or restored.prefix.generated != current.cutoff
        ):
            raise PermissionError("The original receipt or price cutoff differs.")
        finished = clock()
        if finished < at:
            raise PermissionError("Clock moved backwards.")
        confirm(
            pin,
            checked,
            approved=self.approval,
            observed=finished,
            audit_until=view.until,
        )
        return restored

    def _permission(
        self,
        evidence: Evidence,
        at: datetime,
        outstanding: InFlight | None,
        *,
        synthetic: bool,
    ) -> Decision:
        pin = self.expected
        current = evidence.current
        view = current.prior
        if evidence.observed != pin:
            raise PermissionError("Unconfirmed historical reference.")
        require_utc(at)
        if not view.now <= at < view.until:
            raise PermissionError("Stale historical review.")
        checked = evaluate(
            evidence.event,
            evidence.citation,
            current,
            request=pin.request,
            binding=pin.head,
            basis=pin.basis,
            sources=evidence.sources,
            outstanding=outstanding,
            synthetic=synthetic,
        )
        confirm(
            pin, checked, approved=self.approval, observed=at, audit_until=view.until
        )
        return checked

    def check(
        self,
        bridge: Bridge,
        phase: Phase,
        action: Action,
        args: tuple[object, ...],
    ) -> datetime:
        """Return the absolute independent deadline for this command only."""
        # Only the pure verifier accepts fixtures. No execution policy can
        # opt the authenticated command path into synthetic source authority.
        if bridge.policy.synthetic:
            raise PermissionError("No synthetic dispatch authority.")
        snapshot = bridge.snapshot()
        if not snapshot.slices or len(args) < 6:
            raise PermissionError("No ticket or missing command.")
        ticket = snapshot.slices[-1].ticket
        p = action.proposal
        if args[:2] != (ticket.ticket, ticket.binding) or args[5] != action.head:
            raise PermissionError("Different ticket or command head.")
        attempt: int | None = None
        contact: UUID | None = None
        if phase == "prepare":
            if args[6:] != (
                p.operation,
                p.sample,
                p.position,
                p.slot,
                p.proof,
                p.checksum,
                p.content,
            ):
                raise PermissionError("Different reservation.")
        else:
            if (
                len(args) != 9
                or args[6] != p.operation
                or type(args[7]) is not int
                or not isinstance(args[8], UUID)
            ):
                raise PermissionError("Different contact.")
            attempt, contact = args[7], args[8]
        statement, evidence = self._inspect(bridge, snapshot)
        current = evidence.current
        if (
            bridge.registration != current.suffix.target
            or bridge.policy != current.prior.policy
        ):
            raise PermissionError("Unexpected deployment, study or model policy.")
        self.verify(
            snapshot,
            statement,
            evidence,
            phase,
            action,
            attempt,
            contact,
            at=bridge.clock(),
            synthetic=False,
        )
        bridge.current()
        until = min(
            current.prior.until,
            snapshot.slices[-1].ticket.deadline,
            self.expected.expires,
        )
        if not current.prior.now <= bridge.clock() < until:
            raise PermissionError("Expired before the transaction.")
        return until

    def verify(
        self,
        snapshot: Snapshot,
        statement: Statement,
        evidence: Evidence,
        phase: Phase,
        action: Action,
        attempt: int | None,
        contact: UUID | None,
        *,
        at: datetime,
        synthetic: bool = False,
    ) -> None:
        """Check the two independent books before the normal DB fence."""
        journal = self._books(snapshot, statement, evidence, at)
        current = evidence.current
        checked = current.suffix
        target = checked.target
        view = current.prior
        pin = self.expected
        last = snapshot.slices[-1]
        proposal = action.proposal
        delta = int(phase == "prepare")
        schedule = last.ticket.schedule(target.order)
        if (
            proposal.position != journal.position + delta
            or not 1 <= proposal.position <= len(schedule)
            or schedule[proposal.position - 1] != (proposal.sample, proposal.slot)
            or action.head != journal.head
            or compare(journal, proposal, view.policy) != action
        ):
            raise PermissionError("Not the current position.")
        pending: InFlight | None = None
        if phase == "prepare":
            link = target.continuation
            must_recheck = (
                link is not None
                and link.recheck is not None
                and last.ticket.lane == 1
                and proposal.slot == 19
            ) or (
                target.frozen is not None
                and last.ticket.lane == 2
                and proposal.slot == 8
            )
            if (
                attempt is not None
                or contact is not None
                or action.kind not in ("prepare", "skip")
                or (proposal.operation, proposal.sample, proposal.slot)
                != (current.operation, current.sample, current.slot)
                or (
                    action.kind != "prepare"
                    and (
                        must_recheck
                        or proposal.slot <= 7
                        or proposal.slot in (12, 14, 16)
                    )
                )
            ):
                raise PermissionError("Missing or mismatched reservation review.")
            check_next(
                evidence.event,
                view,
                checked,
                batch=evidence.event.batch,
                reviewed=pin.carry,
                head=checked.head,
                operation=proposal.operation,
                sample=proposal.sample,
                slot=proposal.slot,
                day_used=current.used,
                ordinary=current.ordinary,
            )
        else:
            pending = _contact(snapshot, phase, action, attempt, contact, checked.head)
        decision = evaluate(
            evidence.event,
            evidence.citation,
            current,
            request=pin.request,
            binding=pin.head,
            basis=evidence.observed.basis,
            sources=evidence.sources,
            outstanding=pending,
            synthetic=synthetic,
        )
        confirm(
            pin, decision, approved=self.approval, observed=at, audit_until=view.until
        )


def resumable(snapshot: Snapshot, journal: Journal, sources: Trace) -> bool:
    """Classify a cursor without issuing an in-flight audit or reserving work."""
    if (
        journal.ticket.stopped is not None
        or any(contact.received is None for contact in snapshot.events)
        or any(not item.confirmed for item in sources.receipts)
        or (journal.ticket.lane == 1 and sources.receipts and not journal.checkpoints)
    ):
        return False
    try:
        _pending(snapshot, journal, journal.head)
    except PermissionError:
        return False
    return True


def _pending(snapshot: Snapshot, journal: Journal, ledger: Hash) -> InFlight | None:
    """Only an unsent reservation or a confirmed pending reply may proceed."""
    last = journal.steps[-1] if journal.steps else None
    if last is None or last.state == "done":
        return None
    row = last.ledger
    state = last.state
    events = tuple(e for e in snapshot.events if e.operation == row.operation)
    if (
        state not in ("reserved", "bound")
        or not row.request
        or row.operation in journal.prefix
        or row.slot != journal.position
        or not len(journal.prefix) < row.slot <= 23
        or (state == "reserved" and events)
        or (
            state == "bound"
            and (
                not events
                or not events[-1].pending
                or events[-1].head != journal.head
                or len(events) > 30
            )
        )
    ):
        raise PermissionError("Unconfirmed or exhausted prior contact.")
    return InFlight(
        row.operation, row.sample, row.slot, row.pin, row.request, state, ledger
    )


def _contact(
    snapshot: Snapshot,
    phase: Phase,
    action: Action,
    attempt: int | None,
    identifier: UUID | None,
    head: Hash,
) -> InFlight:
    p = action.proposal
    checksum = p.checksum
    if (
        phase not in ("contact", "confirm")
        or type(attempt) is not int
        or not 0 <= attempt <= 30
        or identifier is None
        or not identifier.int
        or not checksum
        or (attempt and p.slot > 23)
    ):
        raise PermissionError("Missing the contact identity.")
    state: Literal["reserved", "unknown", "bound"] = (
        "bound" if attempt else "reserved" if phase == "contact" else "unknown"
    )
    visits = tuple(c for c in snapshot.events if c.operation == p.operation)
    if (
        state != action.kind
        or len(visits) != attempt + int(phase == "confirm")
        or attempt > 0
        and not visits[attempt - 1].pending
        or phase == "contact"
        and any(c.contact == identifier for c in snapshot.events)
        or phase == "confirm"
        and (
            visits[-1].contact != identifier
            or visits[-1].checked is not None
            or visits[-1].received is not None
            or visits[-1].head != action.head
        )
    ):
        raise PermissionError("Duplicate or unrelated contact.")
    return InFlight(p.operation, p.sample, p.slot, p.proof, checksum, state, head)
