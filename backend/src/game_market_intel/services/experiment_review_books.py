"""Independent cost evidence for the one corrected review.

A closed ledger is never a fresh reservation. Only slots 4 through 11 advance
the cursor. The invalid review at 12 remains a debit, with no output imported.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Self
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
    Registration,
    ReviewTransfer,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_risk import reconcile
from game_market_intel.research_reports.strategy_contract import Hash

if TYPE_CHECKING:
    from .experiment_sequence import Statement
    from .experiment_snapshot import Snapshot


def opening_operation(ticket_id: UUID) -> UUID:
    """Cost check only. The executable address requires the new input seal."""
    return uuid5(ticket_id, "review-transfer-quote-v1/12")


class ReviewBooks(Frozen):
    """Restricted reviewed metadata, without prompts, replies or contact bodies."""

    registration: Registration = Field(repr=False)
    ticket: Ticket
    head: Hash
    records: tuple[Record, ...] = Field(min_length=9, max_length=9, repr=False)
    custody: tuple[Hash, ...] = Field(min_length=9, max_length=9)
    ordinary: tuple[Amount | None, ...] = Field(min_length=9, max_length=9)
    day: Hash | None

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))

    @property
    def consumed(self) -> int:
        return sum(row.consumed or 0 for row in self.records)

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

    @classmethod
    def from_snapshot(
        cls,
        registration: Registration,
        snapshot: Snapshot,
        statement: Statement,
        policy: ResearchCostPolicy,
    ) -> Self:
        """Use the already checked snapshot and independent transaction only."""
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
            or link.review is not None
            or not link.draft
            or ticket.lane != 1
            or ticket.stopped is None
            or ticket.ticket != link.ticket
            or self.head in ("0" * 64, ticket.binding)
            or self.day != (budget.daily.receipt if budget.daily else None)
            or tuple(r.state for r in self.records)
            != ("answered",) * 5 + ("skipped",) * 2 + ("answered", "invalid")
        ):
            raise ValueError("Wrong predecessor, period or review outcome.")
        latest = ticket.opens
        prior: list[tuple[UUID, int, int]] = []
        operations = set(link.positions)
        responses = {link.draft.response_hash}
        for index, (raw, pin, allowance) in enumerate(
            zip(self.records, self.custody, self.ordinary, strict=True), 3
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
                latest = row.dispatched
            operations.add(row.operation)
            prior.append((row.sample, row.slot, spent))

    def verify(
        self,
        target: Registration,
        policy: ResearchCostPolicy,
        original: tuple[Record, ...],
    ) -> None:
        self.audit(policy)
        old, new = self.registration, target
        source, link = old.continuation, new.continuation
        daily, proposed = old.budget.daily, new.budget.daily
        if (
            not source
            or not link
            or link.review != self.transfer()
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
            or self.ticket.stopped is None
            or self.ticket.stopped > new.order.opens
            or set(old.budget.samples).intersection(new.budget.samples)
            or tuple((t.title, t.steam) for t in old.targets)
            != tuple((t.title, t.steam) for t in new.targets)
            or any(
                r.response and r.response == prior.response
                for r in self.records
                for prior in original
            )
            or proposed is not None
            and (
                daily is None
                or proposed.nano > daily.nano
                or proposed.receipt in (old.order.approval, daily.receipt)
            )
        ):
            raise ValueError("Different predecessor or review authority.")
