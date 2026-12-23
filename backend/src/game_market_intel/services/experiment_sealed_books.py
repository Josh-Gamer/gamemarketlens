"""Body-free custody of the settled tail of a completed first lane."""

from datetime import datetime

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Amount,
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
    SealedTransfer,
)
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_review_books import (
    RecheckBooks,
    RecoveryBooks,
    ReviewBooks,
    _SettledBooks,
    _transition,
)


class SealedBooks(_SettledBooks):
    """Only the fulfilled suffix under the single closed recheck protocol."""

    start = 19
    outcomes = ("answered",) * 5
    records: tuple[Record, ...] = Field(min_length=5, max_length=5, repr=False)
    custody: tuple[Hash, ...] = Field(min_length=5, max_length=5)
    ordinary: tuple[Amount | None, ...] = Field(min_length=5, max_length=5)
    case: Hash
    withdrawn: datetime
    usage: Hash
    collection: Hash
    approval: Hash
    decision: Hash
    receipt: Hash

    def transfer(self) -> SealedTransfer:
        return SealedTransfer(
            ticket=self.ticket.ticket,
            seal=self.registration.seal,
            head=self.head,
            ledger=self.key,
            operations=tuple(r.operation for r in self.records),
            consumed=self.consumed,
            case=self.case,
            receipt=self.receipt,
            withdrawn=self.withdrawn,
            usage=self.usage,
        )

    def audit(self, policy: ResearchCostPolicy) -> None:
        super().audit(policy)
        require_utc(self.withdrawn)
        pins = {self.collection, self.approval, self.decision, self.receipt}
        if (
            not self.ticket.stopped
            or not self.ticket.stopped < self.ticket.deadline
            or self.ticket.stopped > self.withdrawn
            or len(pins) != 4
            or "0" * 64 in pins
        ):
            raise ValueError("Missing closure or custody evidence.")

    def verify(
        self,
        target: Registration,
        policy: ResearchCostPolicy,
        original: tuple[Record, ...],
        books: ReviewBooks,
        recovered: RecoveryBooks,
        recheck: RecheckBooks,
    ) -> None:
        self.audit(policy)
        recheck.verify(self.registration, policy, original, books, recovered)
        _transition(self.registration, self.ticket, target)
        link = target.continuation
        prior = (*original, *books.records, recovered.record, *recheck.records)
        if (
            not link
            or link.sealed != self.transfer()
            or link.recheck != recheck.transfer()
            or link.recovery != recovered.recovery
            or link.review != books.transfer()
            or self.registration.order.rules.model_copy(
                update={"study": target.order.rules.study}
            )
            != target.order.rules
            or any(
                row.operation == earlier.operation
                or row.response == earlier.response
                or row.request == earlier.request
                for row in self.records
                for earlier in prior
            )
        ):
            raise ValueError("Unrelated, changed or duplicated sealed ledger.")
