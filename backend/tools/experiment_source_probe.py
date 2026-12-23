"""Observe an unsigned second-lane proposal without reading research content.

The controller first verifies the live grant, source allowance and predecessor.
Use one baseline on both sides of the polling handoff and again from a fresh
read-only snapshot while the Operator holds the ticket lock. The probe cannot
replace the independent evidence inspection, endorsement or committed readback.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Connection, text

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    TRANSFER_ACQUISITION_SECONDS,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    TURNS,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.services.experiment_source_review import Phase, Proposal
from game_market_intel.storage.postgresql.source_lease_catalog import CONTRACT
from tools.experiment_reference_operator import Evidence
from tools.experiment_review_window import Pending, SourcePoint
from tools.experiment_source_review import Review
from tools.experiment_source_timing import check_pin

# Bounded metadata only. Do not read a projection here. The full independent
# verifier compares the material to the inventory before authorizing any write.
_LOOKUP = text(f"""
SELECT l.fence, encode(sha256(uuid_send(l.worker)), 'hex'), l.until_at,
       z.checked,z.scope,z.receipt,z.review,z.proof,z.inventory,z.proposed,
       calls.first, calls.slots, docs.slots, clock_timestamp()
FROM gmi.evaluation_tickets t
JOIN gmi.evaluation_plans p USING(study)
JOIN gmi.evaluation_source_windows w ON w.study=t.study AND w.sample=:sample
JOIN gmi.evaluation_leases l USING(ticket)
JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.owner_user_id=p.owner_id
JOIN gmi.evaluation_source_proposals z ON z.ticket=t.ticket
JOIN LATERAL (
    SELECT min(c.issued) AS first, array_agg(c.slot ORDER BY c.slot) AS slots,
           bool_and(x.complete IS TRUE AND x.status=200 AND x.cost_nano=0
                    AND x.observed BETWEEN c.issued AND z.checked) AS valid
    FROM gmi.evaluation_source_calls c
    LEFT JOIN gmi.evaluation_source_results x USING(permit)
    WHERE c.sample=w.sample AND (c.slot<{HISTORY})=(z.kind='collection')
) calls ON calls.valid
JOIN LATERAL (
    SELECT array_agg(d.slot ORDER BY d.slot) AS slots,
           count(DISTINCT d.generation)=count(*) AND min(d.generation)>:before
           AND max(d.generation)=l.fence
           AND bool_or(d.generation=l.fence AND d.worker=l.worker)
           AND min(d.recorded)>=calls.first AND max(d.recorded)<=z.checked AS valid
    FROM gmi.evaluation_projections d
    WHERE d.ticket=t.ticket AND d.sample=w.sample AND d.prior=z.prior
) docs ON docs.valid
WHERE current_setting('transaction_read_only')='on'
  AND t.study=:study AND p.seal=:seal AND p.scope=:scope AND p.owner_id=:owner
  AND p.withdrawn IS NULL AND p.trial_id=:trial AND w.trial_id=:trial
  AND t.lane=2 AND t.ticket=:ticket AND t.binding=:bound AND t.stopped IS NULL
  AND t.opens=:opened AND t.deadline=:deadline AND t.deadline>clock_timestamp()
  AND w.owner_id=:owner AND w.target=:target AND w.approval=:approval
  AND w.activated_at BETWEEN t.opens AND clock_timestamp()
  AND w.deadline>=t.deadline AND w.stopped_at IS NULL
  AND q.kind='experiment' AND q.state='ready' AND q.deadline=t.deadline
  AND l.fence>:before AND l.until_at>clock_timestamp()
  AND z.kind=:phase AND z.rights=:rights AND z.prior=:head
  AND z.proposed<=clock_timestamp()
  AND z.issued_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements y
                  WHERE y.prior=z.prior)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_attestations a WHERE a.ticket=t.ticket)
  AND (SELECT count(*) FROM gmi.evaluation_positions WHERE ticket=t.ticket)=:positions
  AND coalesce((SELECT e.head FROM gmi.evaluation_entries e
                WHERE e.ticket=t.ticket ORDER BY seq DESC LIMIT 1),t.binding)=z.prior
  AND (z.kind='collection' OR EXISTS (
       SELECT FROM gmi.evaluation_entries e WHERE e.ticket=t.ticket
       AND e.kind='response' AND e.position=2 AND e.head=z.prior
       AND e.recorded<=calls.first))
""")


@dataclass(frozen=True, slots=True, repr=False)
class SourceProbe:
    packet: Registration
    authority: Evidence
    ticket: Ticket
    phase: Phase
    head: str
    generation: int
    worker: str | None
    baseline: datetime
    # The controller supplies the independently checked deployed catalog.
    # An older lookup packet alone never implies the longer worker lease.
    lookup_lease: bool = False
    catalog: str | None = None

    def __post_init__(self) -> None:
        self.authority.check(self.packet)
        self.authority.fields()
        self.ticket.schedule(self.packet.order)
        self.ticket.references(self.packet)
        require_utc(self.baseline)
        check_pin(self.head)
        initial = self.phase == "collection"
        if self.worker is not None:
            check_pin(self.worker)
        link = self.packet.continuation
        if (
            type(self.lookup_lease) is not bool
            or self.catalog != (CONTRACT if self.lookup_lease else None)
            or (self.lookup_lease and (link is None or link.lookup_retry is None))
            or self.packet.acquisition_seconds != TRANSFER_ACQUISITION_SECONDS
            or self.ticket.lane != 2
            or self.ticket.stopped is not None
            or not self.ticket.opens <= self.baseline < self.ticket.deadline
            or self.phase not in ("collection", "strategy")
            or (self.head == self.ticket.binding) != initial
            or type(self.generation) is not int
            or self.generation < 0
            or (self.generation == 0) != initial
            or (self.worker is None) != initial
        ):
            raise PermissionError("Unverified source predecessor.")

    @property
    def scope(self) -> str:
        return digest(
            [
                "second-source-observation-v1",
                self.authority.expected.seal,
                self.authority.approval,
                self.ticket.model_dump(mode="json"),
                self.phase,
                self.head,
                self.generation,
                self.worker,
                self.baseline.isoformat(),
                *((self.catalog,) if self.lookup_lease else ()),
            ]
        )

    def observe(self, reader: Connection) -> SourcePoint | None:
        p, t = self.packet, self.ticket
        link = p.continuation
        if (
            link is None
            or not reader.in_transaction()
            or reader.in_nested_transaction()
        ):
            raise PermissionError("Missing independent observation.")
        initial = self.phase == "collection"
        target = p.targets[1]
        row = reader.execute(
            _LOOKUP,
            dict(
                sample=target.sample,
                before=self.generation,
                study=p.order.rules.study,
                seal=self.authority.expected.seal,
                scope=p.scope,
                owner=p.order.owner,
                trial=p.trial,
                ticket=t.ticket,
                bound=t.binding,
                opened=t.opens,
                deadline=t.deadline,
                target=target.key,
                approval=p.order.approval,
                phase=self.phase,
                rights=self.authority.expected.rights,
                head=self.head,
                positions=0 if initial else 2,
            ),
        ).one_or_none()
        if row is None:
            return None
        generation, worker, until, checked, scope, receipt, review, proof = row[:8]
        inventory, proposed, first, calls, docs, observed = row[8:]
        for at in (until, checked, proposed, first, observed):
            require_utc(at)
        check_pin(worker)
        check_pin(inventory)
        route = [i for i in link.paths[1] if (i < HISTORY) == initial]
        if (
            not route
            or calls != route
            or docs != [i for i, _, _ in TURNS if i in route]
            or generation <= self.generation
            or worker == self.worker
            or not self.baseline <= first <= checked <= proposed <= observed < until
            or until > t.deadline
        ):
            raise PermissionError("Unrelated source proposal.")
        offer = Proposal(
            prior=self.head,
            checked=checked,
            scope=scope,
            receipt=receipt,
            review=review,
            proof=proof,
        )
        return self._point(
            Pending(observed, until, first), generation, worker, offer, inventory
        )

    def _point(
        self,
        pending: Pending,
        generation: int,
        worker: str,
        offer: Proposal,
        inventory: str,
    ) -> SourcePoint:
        if pending.first is None or type(generation) is not int:
            raise PermissionError("Missing first dispatch.")
        binding = digest(
            [
                "leased-source-proposal-v1",
                self.scope,
                generation,
                worker,
                pending.lease.isoformat(),
                pending.first.isoformat(),
                offer.model_dump(mode="json"),
                inventory,
            ]
        )
        return SourcePoint(
            self.scope,
            binding,
            pending,
            lookup_lease=self.lookup_lease,
            strategy=self.lookup_lease and self.phase == "strategy",
        )

    def match(
        self,
        reader: Connection,
        review: Review,
        generation: int,
        worker: str,
        lease: datetime,
    ) -> None:
        """Compare the independently rebuilt review to the live leased proposal."""
        review.parameters(self.packet)
        if (
            review.authority != self.authority
            or review.ticket != self.ticket
            or review.phase != self.phase
            or review.expected.prior != self.head
            or review.until > lease
        ):
            raise PermissionError("Unbound source confirmation.")
        expected = self._point(
            Pending(review.observed, lease, review.first),
            generation,
            worker,
            review.expected,
            review.projections,
        )
        current = self.observe(reader)
        if (
            current is None
            or current.binding != expected.binding
            or not review.observed <= current.point.observed < review.until
        ):
            raise PermissionError("Source lease or proposal changed.")
