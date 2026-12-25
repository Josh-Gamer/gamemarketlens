"""Independent cost evidence for the one corrected review.

A closed ledger is never a fresh reservation. The first invalid review at 12
remains a debit only. A separately verified settlement can advance the cursor
to 13 without changing either historical outcome or posting.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, Self
from uuid import UUID, uuid5

from pydantic import Field

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Amount,
    Record,
    checked_position,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    RecheckTransfer,
    Registration,
    ReviewTransfer,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_key_order import (
    Recovery,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import reconcile
from game_market_intel.research_reports.strategy_contract import Hash

if TYPE_CHECKING:
    from .experiment_sequence import Slice, Statement
    from .experiment_snapshot import Snapshot


def opening_operation(ticket_id: UUID, slot: int = 12) -> UUID:
    """Cost check only. The executable address requires the new input seal."""
    if type(slot) is not int or slot not in (8, 12, 13, 19):
        raise ValueError("Unexpected review opening position.")
    return uuid5(ticket_id, f"review-transfer-quote-v1/{slot}")


def _confirmed(
    registration: Registration, snapshot: Snapshot, statement: Statement
) -> Slice:
    (part,) = snapshot.slices
    if (
        snapshot.ordinary != statement.ordinary
        or reconcile(
            registration.order,
            registration.budget,
            part.ticket,
            part.records,
            part.checks,
            seal=statement.budget,
            day_receipt=statement.day,
            registration=registration,
        )
        != statement.ordinary
        or not part.entries
        or part.entries[-1].head != part.head
        or tuple(e.operation for e in snapshot.events if e.status == "completed")
        != tuple(r.operation for r in part.records if r.issued is not None)
        or any(e.received is None for e in snapshot.events)
    ):
        raise ValueError("Unconfirmed review history.")
    return part


def _transition(old: Registration, ticket: Ticket, new: Registration) -> None:
    source, link = old.continuation, new.continuation
    daily, proposed = old.budget.daily, new.budget.daily
    if (
        not source
        or not link
        or link.ticket == source.ticket
        or link.origin != source.origin
        or link.original_seal != source.original_seal
        or link.positions != source.positions
        or link.draft != source.draft
        or link.paths != source.paths
        or old.trial != new.trial
        or old.order.owner != new.order.owner
        or old.order.rules.study == new.order.rules.study
        or old.order.quote != new.order.quote
        or old.order.approval == new.order.approval
        or ticket.stopped is None
        or ticket.stopped > new.order.opens
        or set(old.budget.samples).intersection(new.budget.samples)
        or tuple((t.title, t.steam) for t in old.targets)
        != tuple((t.title, t.steam) for t in new.targets)
        or proposed is not None
        and (
            daily is None
            or proposed.nano > daily.nano
            or proposed.receipt in (old.order.approval, daily.receipt)
        )
    ):
        raise ValueError("Different predecessor or review authority.")


class _SettledBooks(Frozen):
    """Restricted metadata for the physical suffix of a closed research lane."""

    start: ClassVar[int]
    outcomes: ClassVar[tuple[str, ...]]
    registration: Registration = Field(repr=False)
    ticket: Ticket
    head: Hash
    records: tuple[Record, ...] = Field(repr=False)
    custody: tuple[Hash, ...]
    ordinary: tuple[Amount | None, ...]
    day: Hash | None

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))

    @property
    def consumed(self) -> int:
        return sum(row.consumed or 0 for row in self.records)

    # Use the same physical accounting checks for both closed histories.
    @classmethod
    def from_snapshot(
        cls,
        registration: Registration,
        snapshot: Snapshot,
        statement: Statement,
        policy: ResearchCostPolicy,
    ) -> Self:
        """Use the already checked snapshot and independent transaction only."""
        part = _confirmed(registration, snapshot, statement)
        return cls.from_ledger(
            registration, part.ticket, part.head, part.records, statement, policy
        )

    @classmethod
    def from_ledger(
        cls,
        registration: Registration,
        ticket: Ticket,
        head: Hash,
        records: tuple[Record, ...],
        statement: Statement,
        policy: ResearchCostPolicy,
    ) -> Self:
        """Bind the closed position readback to its independent posting pins."""
        if (
            registration.seal != statement.registration
            or registration.budget.key != statement.budget
            or set(statement.ordinary) != {r.operation for r in records if r.issued}
        ):
            raise ValueError("Different predecessor statement.")
        books = cls(
            registration=registration,
            ticket=ticket,
            head=head,
            records=records,
            custody=statement.receipts,
            ordinary=tuple(statement.ordinary.get(r.operation) for r in records),
            day=statement.day,
        )
        books.audit(policy)
        return books

    def audit(self, policy: ResearchCostPolicy) -> None:
        """Reconcile all three original accounts on their actual UTC days."""
        policy.check_execution()
        reg, ticket = self.registration, self.ticket
        reg.pack()
        link, budget = reg.continuation, reg.budget
        schedule = ticket.schedule(reg.order)
        if (
            not link
            or not link.draft
            or link.sealed is not None
            or (link.recheck is not None) != (self.start == 19)
            or len(link.execution_positions) + 1 != self.start
            or ticket.lane != 1
            or ticket.stopped is None
            or ticket.ticket != link.ticket
            or self.head in ("0" * 64, ticket.binding)
            or self.day != (budget.daily.receipt if budget.daily else None)
            or tuple(r.state for r in self.records) != self.outcomes
        ):
            raise ValueError("Wrong predecessor, period or review outcome.")
        latest = ticket.opens
        prior: list[tuple[UUID, int, int]] = []
        operations = set(link.execution_positions)
        responses = {link.draft.response_hash}
        requests: set[Hash] = set()
        if link.review:
            operations.add(link.review.failed)
        if link.recheck:
            operations.add(link.recheck.failed)
        if link.recovery:
            responses.add(link.recovery.response)
            requests.add(link.recovery.request)
        for index, (raw, pin, allowance) in enumerate(
            zip(self.records, self.custody, self.ordinary, strict=True), self.start - 1
        ):
            row = checked_position(reg.order, schedule[index], raw, pin, latest)
            held, spent = row.reconcile(policy)
            if (
                held
                or row.operation in operations
                or (row.issued is None) != (allowance is None)
                or index < 7
                and row.operation != uuid5(ticket.ticket, f"control-v1/{row.slot}")
            ):
                raise ValueError("Duplicate or unsettled predecessor.")
            if allowance is not None:
                if (
                    row.response is None
                    or row.response in responses
                    or row.request is None
                    or row.request in requests
                    or row.dispatched is None
                    or row.dispatched >= ticket.deadline
                    or row.dispatched > ticket.stopped
                ):
                    raise ValueError("Foreign or late predecessor dispatch.")
                budget.check(
                    tuple(prior),
                    sample=row.sample,
                    slot=row.slot,
                    day_used=sum(row.postings[0].prior[2]),
                    ordinary=allowance,
                    authorized_day=self.day,
                )
                responses.add(row.response)
                requests.add(row.request)
                latest = row.dispatched
            operations.add(row.operation)
            prior.append((row.sample, row.slot, spent))


class ReviewBooks(_SettledBooks):
    start = 4
    outcomes = ("answered",) * 5 + ("skipped",) * 2 + ("answered", "invalid")
    records: tuple[Record, ...] = Field(min_length=9, max_length=9, repr=False)
    custody: tuple[Hash, ...] = Field(min_length=9, max_length=9)
    ordinary: tuple[Amount | None, ...] = Field(min_length=9, max_length=9)

    def transfer(self) -> ReviewTransfer:
        from ..research_reports.quality_pair.experiment_field_review import PROTOCOL

        return ReviewTransfer(
            ticket=self.ticket.ticket,
            seal=self.registration.seal,
            head=self.head,
            protocol=PROTOCOL,
            ledger=self.key,
            operations=tuple(r.operation for r in self.records[:-1]),
            failed=self.records[-1].operation,
            consumed=self.consumed,
        )

    def verify(
        self,
        target: Registration,
        policy: ResearchCostPolicy,
        original: tuple[Record, ...],
    ) -> None:
        self.audit(policy)
        _transition(self.registration, self.ticket, target)
        link = target.continuation
        if (
            not link
            or link.review != self.transfer()
            or any(
                r.response and r.response == prior.response
                for r in self.records
                for prior in original
            )
        ):
            raise ValueError("Different predecessor or review authority.")


class RecoveryBooks(Frozen):
    """One paid, originally invalid twelfth position and its independent ruling."""

    registration: Registration = Field(repr=False)
    ticket: Ticket
    head: Hash
    record: Record = Field(repr=False)
    custody: Hash
    ordinary: Amount
    day: Hash | None
    recovery: Recovery

    @classmethod
    def from_snapshot(
        cls,
        registration: Registration,
        snapshot: Snapshot,
        statement: Statement,
        policy: ResearchCostPolicy,
        recovery: Recovery,
    ) -> Self:
        part = _confirmed(registration, snapshot, statement)
        if (
            not snapshot.events
            or snapshot.events[-1].status != "completed"
            or snapshot.events[-1].fingerprint != recovery.observation
            or any(e.operation != recovery.operation for e in snapshot.events)
        ):
            raise ValueError("Different terminal observation.")
        return cls.from_ledger(
            registration,
            part.ticket,
            part.head,
            part.records,
            statement,
            policy,
            recovery,
        )

    @classmethod
    def from_ledger(
        cls,
        registration: Registration,
        ticket: Ticket,
        head: Hash,
        records: tuple[Record, ...],
        statement: Statement,
        policy: ResearchCostPolicy,
        recovery: Recovery,
    ) -> Self:
        (record,) = records
        (pin,) = statement.receipts
        if (
            registration.seal != statement.registration
            or registration.budget.key != statement.budget
            or set(statement.ordinary) != {record.operation}
        ):
            raise ValueError("Different recovery statement.")
        result = cls(
            registration=registration,
            ticket=ticket,
            head=head,
            record=record,
            custody=pin,
            ordinary=statement.ordinary[record.operation],
            day=statement.day,
            recovery=recovery,
        )
        result.audit(policy)
        return result

    def audit(self, policy: ResearchCostPolicy) -> None:
        policy.check_execution()
        reg, ticket, pin = self.registration, self.ticket, self.recovery
        reg.pack()
        link, budget = reg.continuation, reg.budget
        schedule = ticket.schedule(reg.order)
        if (
            not link
            or not link.review
            or link.recovery is not None
            or ticket.lane != 1
            or ticket.stopped is None
            or ticket.ticket != link.ticket
            or self.head == ticket.binding
            or self.day != (budget.daily.receipt if budget.daily else None)
            or (pin.seal, pin.ticket, pin.head) != (reg.seal, ticket.ticket, self.head)
            or Recovery.model_validate_json(pin.model_dump_json()) != pin
        ):
            raise ValueError("Different recovery history or authority.")
        row = checked_position(
            reg.order, schedule[11], self.record, self.custody, ticket.opens
        )
        if (
            row.state != "invalid"
            or row.operation in (*link.execution_positions, link.review.failed)
            or row.dispatched is None
            or row.dispatched >= ticket.deadline
            or row.dispatched > ticket.stopped
            or (row.operation, row.request, row.response)
            != (pin.operation, pin.request, pin.response)
            or row.reconcile(policy) != (0, pin.consumed)
        ):
            raise ValueError("Missing or unsettled recovered review.")
        budget.check(
            (),
            sample=row.sample,
            slot=row.slot,
            day_used=sum(row.postings[0].prior[2]),
            ordinary=self.ordinary,
            authorized_day=self.day,
        )

    def verify(
        self,
        target: Registration,
        policy: ResearchCostPolicy,
        original: tuple[Record, ...],
        books: ReviewBooks,
    ) -> None:
        self.audit(policy)
        books.verify(self.registration, policy, original)
        _transition(self.registration, self.ticket, target)
        link = target.continuation
        row = self.record
        if (
            not link
            or link.recovery != self.recovery
            or link.review != books.transfer()
            or any(
                row.operation == prior.operation
                or row.response == prior.response
                or row.request == prior.request
                for prior in (*original, *books.records)
            )
        ):
            raise ValueError("Different predecessor or repeated recovery.")


class RecheckBooks(_SettledBooks):
    """Five validated answers and one skip carry forward. The failure costs only."""

    start = 13
    outcomes = ("answered",) * 4 + ("skipped", "answered", "invalid")
    records: tuple[Record, ...] = Field(min_length=7, max_length=7, repr=False)
    custody: tuple[Hash, ...] = Field(min_length=7, max_length=7)
    ordinary: tuple[Amount | None, ...] = Field(min_length=7, max_length=7)

    def transfer(self) -> RecheckTransfer:
        from ..research_reports.quality_pair.experiment_field_review import (
            SCOPED_REVIEW,
        )

        return RecheckTransfer(
            ticket=self.ticket.ticket,
            seal=self.registration.seal,
            head=self.head,
            protocol=SCOPED_REVIEW,
            ledger=self.key,
            operations=tuple(r.operation for r in self.records[:-1]),
            failed=self.records[-1].operation,
            consumed=self.consumed,
        )

    def verify(
        self,
        target: Registration,
        policy: ResearchCostPolicy,
        original: tuple[Record, ...],
        books: ReviewBooks,
        recovered: RecoveryBooks,
    ) -> None:
        self.audit(policy)
        recovered.verify(self.registration, policy, original, books)
        _transition(self.registration, self.ticket, target)
        link = target.continuation
        if (
            not link
            or link.recheck != self.transfer()
            or link.recovery != recovered.recovery
            or link.review != books.transfer()
            or any(
                row.operation == prior.operation
                or row.response is not None
                and row.response == prior.response
                or row.request is not None
                and row.request == prior.request
                for row in self.records
                for prior in (*original, *books.records, recovered.record)
            )
        ):
            raise ValueError("Different predecessor or repeated recheck.")
