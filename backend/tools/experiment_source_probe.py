"""Observe an unsigned second-lane proposal without reading research content.

The controller first verifies the live grant, source allowance and predecessor.
Use one baseline on both sides of the polling handoff and again from a fresh
read-only snapshot while the Operator holds the ticket lock. The probe cannot
replace the independent evidence inspection, endorsement or committed readback.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Self
from uuid import UUID

from sqlalchemy import Connection, text

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    TRANSFER_ACQUISITION_SECONDS,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    LOOKUP_LEASE_SECONDS,
    TURNS,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.services.experiment_source_review import Phase, Proposal
from game_market_intel.storage.postgresql import (
    lookup_retry_catalog,
    observer_retry_catalog,
    sealed_pair_catalog,
    source_lease_catalog,
)
from tools.experiment_reference_operator import Evidence
from tools.experiment_review_window import Pending, SourcePoint
from tools.experiment_source_review import Review, cited_inventory, cited_proposal
from tools.experiment_source_timing import SourceObserver, check_pin, lease_seconds


def fence_lease_seconds(
    *, probe: "SourceProbe | None", lane: int, count: int, catalog: str
) -> int:
    """Resolve every local fence from the verified catalog and task position."""
    if type(lane) is not int or lane != 2 or type(count) is not int:
        raise PermissionError("Lease fence requires a second-lane position.")
    if catalog not in (
        sealed_pair_catalog.CONTRACT,
        lookup_retry_catalog.CONTRACT,
        source_lease_catalog.CONTRACT,
        observer_retry_catalog.CONTRACT,
    ):
        raise PermissionError("Lease fence catalog not recognized.")
    if count == 3:
        if probe is not None:
            raise PermissionError("Draft fence cannot use a source probe.")
        return lease_seconds(draft=True, lookup_lease=False)
    if not isinstance(probe, SourceProbe) or probe.ticket.lane != lane:
        raise PermissionError("Source fence missing matching probe.")
    if count != probe.positions:
        raise PermissionError("Source fence position differs from probe phase.")
    if catalog != (probe.catalog or sealed_pair_catalog.CONTRACT):
        raise PermissionError("Source fence and probe catalogs differ.")
    limit = lease_seconds(draft=False, lookup_lease=probe.lookup_lease)
    if probe.lookup_lease and limit != LOOKUP_LEASE_SECONDS:
        raise PermissionError("Source fence worker_seconds differs from issuer policy.")
    return limit


# Bounded metadata only. Do not read a projection here. The full independent
# verifier compares the material to the inventory before authorizing any write.
_LIVE = """
SELECT l.fence, encode(sha256(uuid_send(l.worker)), 'hex'), l.until_at,
       z.checked,z.scope,z.receipt,z.review,z.proof,z.inventory,z.proposed,
       calls.first, calls.slots, docs.slots, clock_timestamp()
FROM gmi.evaluation_tickets t
JOIN gmi.evaluation_plans p USING(study)
JOIN gmi.evaluation_source_windows w ON w.study=t.study AND w.sample=:sample
JOIN gmi.evaluation_leases l USING(ticket)
JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.owner_user_id=p.owner_id
JOIN gmi.evaluation_source_proposals z ON z.ticket=t.ticket
"""
# The new use starts at the current check. It has no supplier turn or copies.
_REFERENCE = """
JOIN LATERAL (
    SELECT z.checked AS first, ARRAY[]::integer[] AS slots
    WHERE z.kind='collection' AND w.activated_at<=z.checked
      AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls c WHERE c.sample=w.sample)
      AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan a WHERE a.sample=w.sample)
) calls ON true
JOIN LATERAL (
    SELECT ARRAY[]::integer[] AS slots
    WHERE NOT EXISTS (SELECT FROM gmi.evaluation_projections d
                      WHERE d.ticket=t.ticket OR d.sample=w.sample)
) docs ON true
"""
_FRESH = f"""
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
"""
_FENCE = """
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
"""
_LOOKUP = text(_LIVE + _FRESH + _FENCE)
_CITED = text(_LIVE + _REFERENCE + _FENCE)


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
        retry = link.lookup_retry if link is not None else None
        if retry is None:
            if self.catalog is not None or self.lookup_lease is not False:
                raise PermissionError("Source probe lease requires a lookup decision.")
        else:
            catalogs: tuple[str, ...]
            if retry.observer is not None:
                catalogs = (observer_retry_catalog.CONTRACT,)
            else:
                catalogs = (
                    lookup_retry_catalog.CONTRACT,
                    source_lease_catalog.CONTRACT,
                )
            if self.catalog not in catalogs:
                raise PermissionError("Source probe catalog and retry version differ.")
            if self.lookup_lease is not (self.catalog != lookup_retry_catalog.CONTRACT):
                raise PermissionError("Source probe lookup_lease differs from catalog.")
        if (
            self.packet.acquisition_seconds != TRANSFER_ACQUISITION_SECONDS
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
    def positions(self) -> int:
        return 0 if self.phase == "collection" else 2

    def preflight(self, observer: SourceObserver, *, catalog: str) -> Self:
        """Check the controller, observer and final fence before any invitation."""
        limit = fence_lease_seconds(
            probe=self, lane=self.ticket.lane, count=self.positions, catalog=catalog
        )
        if observer.scope != self.scope:
            raise PermissionError("Source observer scope differs from probe.")
        link = self.packet.continuation
        retry = link is not None and link.lookup_retry is not None
        if observer.lookup_retry is not retry:
            raise PermissionError("Source observer lookup_retry differs from packet.")
        if observer.strategy is not (self.lookup_lease and self.phase == "strategy"):
            raise PermissionError("Source observer strategy differs from phase.")
        if observer.lookup_lease is not self.lookup_lease:
            raise PermissionError("Source observer lookup_lease differs from catalog.")
        if observer.worker_seconds != limit:
            raise PermissionError("Source observer worker_seconds differs from fence.")
        return self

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
        row = self._read(reader)
        return row[0] if row else None

    def cited_review(
        self, reader: Connection, *, request: UUID, until: datetime
    ) -> tuple[Review, int, str, datetime]:
        """Use the fresh independent Owner session, never the polling result."""
        require_utc(until)
        p, t = self.packet, self.ticket
        if p.citation is None or self.phase != "collection":
            raise PermissionError("No authority for a closed collection.")
        inventory = cited_inventory(reader, p)
        row = self._read(reader)
        if row is None:
            raise PermissionError("No committed citation proposal.")
        point, generation, worker = row
        pending = point.point
        checked = pending.first
        if checked is None:
            raise PermissionError("Missing citation time.")
        limit = min(until, pending.lease, t.deadline, p.citation.until)
        pending.require(
            draft=False,
            deadline=limit,
            lookup_lease=self.lookup_lease,
            acquisition_seconds=p.acquisition_seconds,
        )
        review = Review(
            self.authority,
            t,
            self.phase,
            request,
            cited_proposal(p, t, checked),
            inventory,
            checked,
            pending.observed,
            min(limit, checked + timedelta(seconds=p.acquisition_seconds)),
        )
        review.parameters(p)
        return review, generation, worker, pending.lease

    def _read(self, reader: Connection) -> tuple[SourcePoint, int, str] | None:
        p, t = self.packet, self.ticket
        link = p.continuation
        if (
            link is None
            or not reader.in_transaction()
            or reader.in_nested_transaction()
        ):
            raise PermissionError("Missing independent observation.")
        initial = self.phase == "collection"
        cited = initial and p.citation is not None
        target = p.targets[1]
        row = reader.execute(
            _CITED if cited else _LOOKUP,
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
                positions=self.positions,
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
        route = [i for i in p.effective_path(t.lane) if (i < HISTORY) == initial]
        if (
            bool(route) == cited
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
        if cited:
            # The invitation predates the new claim. A short lease cannot be
            # explained by elapsed polling time or an old worker policy.
            earliest = self.baseline + timedelta(seconds=LOOKUP_LEASE_SECONDS)
            if (
                p.citation is None
                or not self.lookup_lease
                or until < min(t.deadline, earliest)
                or first != checked
                or offer != cited_proposal(p, t, first)
                or inventory != p.citation.inventory
            ):
                raise PermissionError("Unrelated citation or worker lease.")
        point = self._point(
            Pending(observed, until, first), generation, worker, offer, inventory
        )
        return point, generation, worker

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
        # Both the poll and the final reconstruction check the actual lease.
        # A renewal never changes pending.first or the acquisition budget.
        limit = lease_seconds(draft=False, lookup_lease=self.lookup_lease)
        if pending.lease > pending.observed + timedelta(seconds=limit):
            raise PermissionError("Source probe lease exceeds worker_seconds.")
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
