"""Rebind an independently reviewed inventory without a second human vote.

Inputs are authenticated metadata, never original answers or source content.
The independent reader checks the withdrawn chain and the released operation
via experiment_transfer. The worker must still reproduce the complete draft
and scoring bytes under current permissions before attempting position four.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from hashlib import sha256
from uuid import UUID, uuid5

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Rubric,
    retained_marks,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_reference_inventory import Schedule
from game_market_intel.services.experiment_review_books import (
    RecheckBooks,
    RecoveryBooks,
    ReviewBooks,
)
from game_market_intel.services.experiment_witness import Receipt
from tools.experiment_draft_review import Endorsement
from tools.experiment_reference_operator import Evidence


def _upstream(packet: Registration, binding: Hash, head: Hash) -> tuple[Hash, Hash]:
    root, strategy = retained_marks(packet, binding)
    return root, digest(["cited-draft-v1", packet.seal, root, strategy, head])


@dataclass(frozen=True, repr=False)
class BoundUses:
    """Internal result of independent renewal. Do not accept submitted grants."""

    signed: Hash
    seal: Hash
    decision: Hash
    ticket: UUID
    items: tuple[EvidenceUse, ...]


@dataclass(frozen=True, repr=False)
class Signed:
    packet: Registration
    authority: Evidence
    ticket: Ticket
    pin: Hash
    document: bytes
    inventory: Entry
    operation: UUID
    released: datetime | None
    review_books: ReviewBooks | None = None
    inherited_pin: Hash | None = None
    recovery_books: RecoveryBooks | None = None
    ancestor: Signed | None = None
    recheck_books: RecheckBooks | None = None

    @property
    def closed(self) -> datetime:
        """A settled failure closes at withdrawal. It is never a release."""
        if self.review_books is None:
            if self.released is None or self.inherited_pin is not None:
                raise PermissionError("Missing reservation release.")
            return self.released
        if self.released is not None or self.ticket.stopped is None:
            raise PermissionError("Review settlement cannot be released.")
        return self.ticket.stopped

    def successor(self, packet: Registration, authority: Evidence) -> None:
        """Bind exactly one further endorsement to the last closed decision."""
        source = self.authority.transfer
        transfer = authority.transfer
        link = packet.continuation
        if not source or not transfer or not link or source.history == transfer.history:
            raise PermissionError("Missing independent predecessor.")
        if self.review_books is None:
            predecessor = replace(
                transfer, history=source.history, rebound_of=None, signed_approval=None
            )
            ticket, approval = transfer.rebound_of, transfer.signed_approval
        elif link.review != self.review_books.transfer():
            raise PermissionError("Different settled history.")
        elif self.recheck_books is not None:
            if (
                not self.recovery_books
                or link.recovery != self.recovery_books.recovery
                or link.recheck != self.recheck_books.transfer()
            ):
                raise PermissionError("Different recheck predecessor.")
            predecessor = replace(
                transfer, history=source.history, scoped_of=None, recovery_approval=None
            )
            ticket, approval = transfer.scoped_of, transfer.recovery_approval
        elif self.recovery_books is not None:
            if link.recovery != self.recovery_books.recovery:
                raise PermissionError("Different recovered review.")
            predecessor = replace(
                transfer, history=source.history, recovery_of=None, review_approval=None
            )
            ticket, approval = transfer.recovery_of, transfer.review_approval
        else:
            predecessor = replace(
                transfer, history=source.history, review_of=None, rebound_approval=None
            )
            ticket, approval = transfer.review_of, transfer.rebound_approval
        if (
            predecessor != source
            or ticket != self.ticket.ticket
            or approval != self.authority.approval
        ):
            raise PermissionError("Wrong signed predecessor or destination.")

    def verify(self) -> tuple[Receipt, Rubric, inv.Approval]:
        """Validate the prior approval at its own time, without granting new use."""
        packet, event = self.packet, self.inventory
        self.authority.check(packet)
        self.authority.fields()
        link = packet.continuation
        grant = self.authority.expected
        t = self.ticket
        t.schedule(packet.order)
        require_utc(self.closed)
        event.check()
        old = Receipt.read(self.document, self.pin)
        schedule = old.schedule
        root, upstream = _upstream(packet, t.binding, event.prior)
        chain = self.authority.transfer
        if (
            chain is None
            or chain.revisit_of is None
            or chain.scoped_of is not None
            or (chain.recovery_of is None) != (self.recheck_books is None)
            or (chain.review_of is None) != (self.recovery_books is None)
            or (self.ancestor is None) != (self.recovery_books is None)
            or (chain.rebound_of is None) != (self.review_books is None)
            or self.review_books is not None
            and (
                self.inherited_pin in (None, self.pin, "0" * 64)
                or schedule is None
                or len(schedule.items) != 39
                or self.recovery_books is None
                and (
                    self.review_books.registration != packet
                    or self.review_books.ticket != t
                    or self.review_books.records[0].operation != self.operation
                )
            )
            or link is None
            or link.draft is None
            or t.lane != 1
            or t.stopped is None
            or t.ticket != grant.ticket
            or t.binding != grant.head
            or self.recovery_books is None
            and self.operation != uuid5(t.ticket, "control-v1/4")
            or old.inherited_from != self.inherited_pin
            or old.registration != packet.seal
            or old.ticket != t.ticket
            or event.ticket != t.ticket
            or event.seq != 3
            or event.checksum != old.checksum
            or event.evidence != old.proof
            or old.review.head != event.prior
            or old.review.policy != inv.POLICY
            or old.review.sample != packet.targets[0].key
            or old.review.batch != packet.scope
            or (old.root, old.review.upstream) != (root, upstream)
            or not t.opens <= old.frozen <= event.recorded < t.deadline
            or not event.recorded <= t.stopped <= self.closed
            or schedule is None
            or schedule.sources != link.draft.trace
            or not link.draft.binds(schedule.strategy)
        ):
            raise PermissionError("Unrelated inventory or unreconciled predecessor.")
        approval = inv.sealed_approval(
            event,
            expected=old.approval,
            batch=packet.scope,
            rights=packet.order.selections[0].evidence_rights,
            collection=schedule.collection,
            strategy=schedule.strategy,
        )
        rubric = Rubric.model_validate_json(event.content)
        if (
            rubric.inherited is None
            or rubric.excluded_inventory is None
            or rubric.prior.at != old.frozen
            or rubric.prior.deadline != grant.expires
            or old.review.links != approval.links
            or Schedule.capture(
                grant, approval, grant.expires, sources=schedule.sources
            )
            != schedule
        ):
            raise PermissionError("Non-equivalent signed evidence.")
        if self.recovery_books is not None:
            paid, source = self.recovery_books, self.ancestor
            if (
                source is None
                or source.recheck_books is not None
                or source.review_books is None
                or source.review_books != self.review_books
                or source.pin != self.inherited_pin
                or source.closed > packet.order.opens
            ):
                raise PermissionError("Unrelated replacement ticket or approval.")
            if recheck := self.recheck_books:
                if (
                    source.recovery_books != paid
                    or source.ancestor is None
                    or recheck.registration != packet
                    or recheck.ticket != t
                    or recheck.records[0].operation != self.operation
                ):
                    raise PermissionError("Different closed recheck or recovery.")
            elif (
                source.recovery_books is not None
                or source.ancestor is not None
                or paid.registration != packet
                or paid.ticket != t
                or paid.record.operation != self.operation
                or paid.recovery.operation != self.operation
                or paid.head != paid.recovery.head
            ):
                raise PermissionError("Unrelated replacement ticket or approval.")
            source.successor(packet, self.authority)
            # Reconstruct the signed metadata only, using its original timestamp
            # and grants. Do not authorize a new use or repeat the human vote.
            expected = source._carried(
                packet,
                self.authority,
                t,
                event.prior,
                old.frozen,
                approval.evidence,
                source.verify(),
            )
            if old != expected:
                raise PermissionError("Changed inherited review or scoring schedule.")
        return old, rubric, approval

    def rebind(
        self,
        packet: Registration,
        authority: Evidence,
        ticket: Ticket,
        marks: tuple[Entry, Entry],
        renewed: BoundUses,
        *,
        request: UUID,
        observed: datetime,
        until: datetime,
    ) -> Endorsement:
        """Carry decisions exactly. The caller must supply new, checked rights."""
        old, rubric, approval = self.verify()
        authority.check(packet)
        authority.fields()
        ticket.schedule(packet.order)
        require_utc(observed)
        require_utc(until)
        previous, current = self.packet.continuation, packet.continuation
        prior = self.authority.expected
        issued = authority.expected
        self.successor(packet, authority)
        old_order, order = self.packet.order, packet.order
        changed = {"study", "control", "candidate"}
        grants = renewed.items
        if (
            renewed.signed != self.pin
            or renewed.seal != packet.seal
            or renewed.decision != authority.approval
            or renewed.ticket != ticket.ticket
            or prior.owner != issued.owner
            or self.packet.trial != packet.trial
            or previous is None
            or current is None
            or current.draft is None
            or previous.draft != current.draft
            or previous.paths != current.paths
            or previous.original_seal != current.original_seal
            or previous.origin != current.origin
            or previous.operations != current.operations
            or old_order.rules.model_dump(exclude=changed)
            != order.rules.model_dump(exclude=changed)
            or old_order.quote != order.quote
            or old_order.rules.study == order.rules.study
            or old_order.approval == order.approval
            or prior.request == issued.request
            or prior.ticket == issued.ticket
            or ticket.ticket != issued.ticket
            or ticket.lane != 1
            or ticket.binding != issued.head
            or ticket.stopped is not None
            or not self.closed <= order.opens <= ticket.opens
            or not ticket.opens <= observed < until <= ticket.deadline
            or tuple((t.title, t.steam) for t in self.packet.targets)
            != tuple((t.title, t.steam) for t in packet.targets)
            or {t.sample for t in self.packet.targets}
            & {t.sample for t in packet.targets}
        ):
            raise PermissionError("Wrong signed predecessor or destination.")
        root, strategy = retained_marks(packet, ticket.binding)
        tip = ticket.binding
        for event, tag, pos, expected in (
            (marks[0], "collection", 0, root),
            (marks[1], "strategy", 2, strategy),
        ):
            event.check()
            if (
                event.ticket != ticket.ticket
                or event.seq != (1 if pos == 0 else 2)
                or event.prior != tip
                or event.kind != tag
                or event.position != pos
                or event.evidence != expected
                or event.content != expected.encode("ascii")
                or not ticket.opens <= event.recorded <= observed
            ):
                raise PermissionError("Different common draft reference.")
            tip = event.head
        if marks[1].recorded < marks[0].recorded:
            raise PermissionError("Out-of-order evidence decisions.")
        receipt = self._carried(
            packet, authority, ticket, tip, observed, grants, (old, rubric, approval)
        )
        record = Endorsement(authority, ticket, request, receipt, until)
        record.parameters(packet, record.key)
        return record

    def _carried(
        self,
        packet: Registration,
        authority: Evidence,
        ticket: Ticket,
        tip: Hash,
        observed: datetime,
        grants: tuple[EvidenceUse, ...],
        verified: tuple[Receipt, Rubric, inv.Approval],
    ) -> Receipt:
        old, rubric, approval = verified
        current, order, issued = packet.continuation, packet.order, authority.expected
        if (
            current is None
            or current.draft is None
            or len(grants) != len(approval.evidence)
            or len({g.license_sha256 for g in grants}) != len(grants)
        ):
            raise PermissionError("Incomplete evidence decisions.")
        previous_pins = {e.license_sha256 for e in approval.evidence}
        for before, after in zip(approval.evidence, grants, strict=True):
            after.check(issued.expires)
            if (
                before.key != after.key
                or before.record != after.record
                or after.control != before.control
                or after.candidate != before.candidate
                or after.license_sha256 in previous_pins
            ):
                raise PermissionError("Different evidence or stale grant.")
        carried = approval.model_copy(
            update=dict(
                rights=order.selections[0].evidence_rights,
                batch=packet.scope,
                head=tip,
                evidence=grants,
            )
        )
        rebased = rubric.model_copy(
            update={
                "prior": rubric.prior.model_copy(
                    update=dict(
                        batch=packet.scope,
                        at=observed,
                        deadline=issued.expires,
                        evidence=grants,
                    )
                )
            }
        )
        root, upstream = _upstream(packet, ticket.binding, tip)
        review = old.review.model_copy(
            update=dict(
                batch=packet.scope,
                sample=packet.targets[0].key,
                head=tip,
                upstream=upstream,
            )
        )
        return Receipt(
            version=old.version,
            registration=packet.seal,
            ticket=ticket.ticket,
            inherited_from=self.pin,
            root=root,
            review=review,
            approval=carried.key,
            frozen=observed,
            proof=rebased.key,
            checksum=sha256(rebased.pack()).hexdigest(),
            schedule=Schedule.capture(
                issued, carried, issued.expires, sources=current.draft.trace
            ),
        )
