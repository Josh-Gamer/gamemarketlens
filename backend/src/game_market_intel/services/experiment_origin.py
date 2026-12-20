"""First-lane worker boundary for completed originals and new acquisitions.

Only restricted readers are supplied by the host. The worker requests the
next expected mark, never the proof or the bytes to persist. A new database
read must reproduce the exact mark before moving beyond it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Literal, Protocol

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Destination,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import (
    StrategyCustody,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    cited_root,
    reference_marks,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Checkpoint,
)
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_native import ComparisonCustody
from .experiment_native_capacity import Report, before_strategy
from .experiment_paid import Recovered
from .experiment_prefix_decision import Decision
from .experiment_reference_gate import Evidence, Original

if TYPE_CHECKING:
    from .experiment_bridge import Worker
    from .experiment_snapshot import Snapshot


@dataclass(frozen=True, repr=False)
class Reviewed:
    """The independently authenticated record binds transport to actual strategy."""

    report: Report
    strategy: ComparisonCustody
    approved: Hash

    def pin(self, decision: Decision, root: Hash) -> Hash:
        r = self.report
        return digest(
            [
                "cited-strategy-review-v1",
                decision.key,
                root,
                r.rules.key,
                r.directory.key,
                r.review.key,
                r.receipt,
                r.checked.isoformat(),
                self.strategy.key,
            ]
        )


class Custody(Protocol):
    def original(self, decision: Decision) -> Original:
        """Read the old grant and reviewer pins only. The worker reads bytes."""
        ...

    def strategy(self, worker: Worker, state: Origin) -> Reviewed:
        """Only the separately approved successor comparison and price evidence."""
        ...


@dataclass(frozen=True, repr=False)
class Origin:
    journal: Journal
    paid: Recovered
    evidence: Evidence
    destination: Destination
    until: datetime
    snapshot: Snapshot | None = None

    @classmethod
    def read(
        cls, worker: Worker, custody: Custody, head: Hash, *, resume: bool = False
    ) -> Origin:
        bridge = worker.bridge
        gate = bridge.reference_gate
        if gate is None or worker.ticket.lane != 1:
            raise PermissionError("A separate reference review is required.")
        snapshot, journal, paid, evidence = gate.restore(
            worker,
            head,
            custody.original,
            resume=resume,
        )
        current = evidence.current
        prior = current.prior
        ticket = worker.ticket
        reg = bridge.registration
        data = paid.root.collection
        link = reg.continuation
        if (
            link is None
            or journal.ticket != ticket
            or journal.head != head
            or journal.references != link.operations
            or snapshot.slices[-1].head != head
            or data.run != link.origin
            or paid.root.key != current.prefix.collection
            or data.generated != current.cutoff
            or any(s.generated is not None for s in evidence.sources.live[1:])
        ):
            raise PermissionError("Different active reference, source order or cutoff.")
        dest = Destination(prior.registration, reg, data.key, reg.seal)
        dest.identity(data, reg.scope, reg.order.closes)
        until = min(
            prior.until, gate.expected.expires, worker.lease.until, ticket.deadline
        )
        return cls(journal, paid, evidence, dest, until, snapshot)

    def require_root(self) -> None:
        j = self.journal
        if not j.checkpoints:
            raise PermissionError("Missing collection checkpoint.")
        entry = j.checkpoints[0]
        entry.check()
        root = cited_root(self.destination, j.ticket.binding)
        if (
            entry.ticket != j.ticket.ticket
            or (entry.kind, entry.position) != ("collection", 0)
            or entry.evidence != root
            or entry.content != root.encode("ascii")
        ):
            raise PermissionError("Foreign collection checkpoint.")

    def compare(self, worker: Worker, custody: Custody) -> StrategyCustody:
        strategy, _ = self.comparison(worker, custody)
        return strategy

    def comparison(
        self, worker: Worker, custody: Custody
    ) -> tuple[StrategyCustody, datetime]:
        """Reconcile each receipt and its original nonrenewable seal deadline."""
        self.require_root()
        j = self.journal
        entry = j.checkpoints[0]
        evidence = self.evidence
        decision = evidence.observed
        sources = evidence.sources
        worker.bridge.current()
        worker.args(j.head)
        if not evidence.current.prior.now <= worker.bridge.clock() < self.until:
            raise PermissionError("Expired before opening comparison material.")
        checked = custody.strategy(worker, self)
        r, strategy = checked.report, checked.strategy
        at = worker.bridge.clock()
        require_utc(strategy.at)
        require_utc(at)
        if (
            checked.pin(decision, entry.head) != checked.approved
            or not isinstance(strategy, ComparisonCustody)
            or strategy.target_kind is not None
            or strategy.proof != r.receipt
            or strategy.collection != self.destination.collection
            or r.directory.key != evidence.current.directory
            or r.rules.cutoff != evidence.current.cutoff
            or not entry.recorded <= r.checked <= strategy.at <= at < self.until
            or r.trace != worker.native_receipts()
            or any(row.issued < entry.recorded for row in r.trace.receipts)
        ):
            raise PermissionError(
                "Different strategy, cutoff or independent source review."
            )
        link = self.destination.successor.continuation
        if link is None:
            raise PermissionError("Not a referenced study.")
        before_strategy(
            sources.order,
            sources.live,
            (r,),
            lane=1,
            approved=link.allocation,
            ledger=sources.ledger,
            at=at,
        )
        picked = r.selected(sources.live[0].plan, at)
        bundle = strategy.captured
        target, *others = bundle.base.scope.subjects
        cutoff = evidence.current.cutoff
        if (
            not picked
            or tuple(s.identity for s in others) != tuple(f"Steam:{n}" for n in picked)
            or any(s.role != "experience_reference" for s in others)
            or target.original_report_id != self.paid.report.report.report_id
            or bundle.discovery is not None
            or bundle.decisions
            or bundle.profiles
            or len(bundle.histories) != 1
            or bundle.histories[0].subject_id != target.subject_id
        ):
            raise PermissionError("Changed comparison subject or additional source.")
        history = bundle.histories[0].snapshot
        request = history.request
        receipt = r.trace.receipts[0]
        if (
            receipt.call.stage != "history"
            or receipt.observed is None
            or not receipt.issued <= history.retrieved_at <= receipt.observed
            or history.response_bytes != receipt.received
            or request.window_end != cutoff
            or request.window_start != cutoff - timedelta(days=365)
            or request.baseline_lookback_days > 30
            or not history.observations
            or self.paid.report.pricing is None
            or request.binding != self.paid.report.pricing.binding
            or not entry.recorded <= history.retrieved_at <= strategy.at
        ):
            raise PermissionError("Missing or different price history.")
        strategy.verify_acquisitions(
            r, sources.live[0].plan, registration=self.destination.successor
        )
        deadline = self.destination.successor.order.closes
        strategy.validate_original(
            self.paid.report,
            expected=strategy.key,
            deadline=deadline,
            synthetic=False,
        )
        deadline = receipt.issued + timedelta(
            seconds=self.destination.successor.acquisition_seconds
        )
        if len(j.checkpoints) > 1:
            sealed = j.checkpoints[1].recorded
            if not strategy.at <= sealed < deadline:
                raise PermissionError("Invalid comparison seal time.")
        return strategy, deadline


def propose(
    worker: Worker,
    custody: Custody,
    head: Hash,
    kind: Literal["collection", "strategy"],
) -> tuple[Checkpoint, datetime]:
    state = Origin.read(worker, custody, head)
    journal, dest = state.journal, state.destination
    marks = journal.checkpoints
    until = state.until
    if journal.steps:
        raise PermissionError("A new model position already exists.")
    if not marks and kind == "collection":
        if worker.native_receipts().receipts:
            raise PermissionError("A cited root must not be recollected.")
        proof = cited_root(dest, journal.ticket.binding)
    elif len(marks) == 1 and kind == "strategy":
        strategy, deadline = state.comparison(worker, custody)
        until = min(until, deadline)
        proof = reference_marks(dest, journal.ticket.binding, strategy.key)[1][2]
    else:
        raise PermissionError("Not the next source checkpoint.")
    worker.bridge.current()
    if not state.evidence.current.prior.now <= worker.bridge.clock() < until:
        raise PermissionError("Source audit expired before checkpoint.")
    return Checkpoint(kind, head, proof, proof.encode("ascii")), until
