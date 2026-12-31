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
    SettledComparison,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    LOOKUP_LEASE_SECONDS,
    MAX_SOURCE_LEASE_SECONDS,
    TURNS,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.services.experiment_source_review import Phase, Proposal
from game_market_intel.storage.postgresql import (
    citation_recovery_catalog,
    comparison_resume_catalog,
    dispatch_recovery_catalog,
    lookup_retry_catalog,
    observer_retry_catalog,
    operator_recovery_catalog,
    registered_recovery_catalog,
    seal_recovery_catalog,
    sealed_pair_catalog,
    source_lease_catalog,
    standing_extension_catalog,
    third_recovery_catalog,
)
from game_market_intel.storage.postgresql.citation_handoff import EFFECTIVE
from tools.experiment_observation import valid_driver_tag
from tools.experiment_reference_operator import Evidence
from tools.experiment_review_window import Pending, SourcePoint
from tools.experiment_source_replay import RetainedReplay as RetainedReplay
from tools.experiment_source_review import (
    Review,
    cited_inventory,
    cited_proposal,
    retained_inventory,
)
from tools.experiment_source_timing import (
    SourceInvitation,
    SourceObserver,
    check_pin,
    lease_seconds,
)

_REGISTERED_CATALOGS = (
    registered_recovery_catalog.CONTRACT,
    standing_extension_catalog.CONTRACT,
)
_RETAINED_CATALOGS = (
    dispatch_recovery_catalog.CONTRACT,
    *_REGISTERED_CATALOGS,
    operator_recovery_catalog.CONTRACT,
    seal_recovery_catalog.CONTRACT,
)
_COMPARISON_CATALOGS = (
    comparison_resume_catalog.CONTRACT,
    citation_recovery_catalog.CONTRACT,
)


def fence_lease_seconds(
    *, probe: "SourceProbe | None", lane: int, count: int, catalog: str
) -> int:
    """Resolve every local fence from the verified catalog and task position."""
    if type(lane) is not int or lane != 2 or type(count) is not int:
        raise PermissionError("Lease fence requires a second-lane position.")
    if catalog == third_recovery_catalog.CONTRACT:
        if count != 3 or probe is not None:
            raise PermissionError("Only a settled draft lease is available.")
        return lease_seconds(draft=True, lookup_lease=False)
    if catalog not in (
        sealed_pair_catalog.CONTRACT,
        lookup_retry_catalog.CONTRACT,
        source_lease_catalog.CONTRACT,
        observer_retry_catalog.CONTRACT,
        *_RETAINED_CATALOGS,
        *_COMPARISON_CATALOGS,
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
    limit = lease_seconds(
        draft=False, lookup_lease=probe.lookup_lease, lease_check=probe
    )
    expected = (
        MAX_SOURCE_LEASE_SECONDS
        if catalog == seal_recovery_catalog.CONTRACT and count == 2
        else LOOKUP_LEASE_SECONDS
    )
    if probe.lookup_lease and limit != expected:
        raise PermissionError("Source fence worker_seconds differs from issuer policy.")
    return limit


# Bounded metadata only. Do not read a projection here. The full independent
# verifier compares the material to the inventory before authorizing any write.
_TASK = """
SELECT l.fence, encode(sha256(uuid_send(l.worker)), 'hex'), l.until_at,
       z.checked,z.scope,z.receipt,z.review,z.proof,z.inventory,z.proposed,
       calls.first, calls.slots, docs.slots, clock_timestamp()
FROM gmi.evaluation_tickets t
JOIN gmi.evaluation_plans p USING(study)
JOIN gmi.evaluation_source_windows w ON w.study=t.study AND w.sample=:sample
JOIN gmi.evaluation_leases l USING(ticket)
JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.owner_user_id=p.owner_id
JOIN {proposals} z ON z.ticket=t.ticket
"""
_LIVE = _TASK.format(proposals="gmi.evaluation_source_proposals")
# The new use starts at the current check. It has no supplier turn or copies.
_REFERENCE = """
JOIN LATERAL (
    SELECT z.checked AS first, ARRAY[]::integer[] AS slots
    WHERE z.kind=:phase AND w.activated_at<=z.checked
      AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls c WHERE c.sample=w.sample)
      AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan a WHERE a.sample=w.sample)
) calls ON true
JOIN LATERAL (
    SELECT ARRAY[]::integer[] AS slots
    WHERE NOT EXISTS (SELECT FROM gmi.evaluation_projections d
                      WHERE d.ticket=t.ticket OR d.sample=w.sample)
) docs ON true
"""
_CALLS = f"""
JOIN LATERAL (
    SELECT min(c.issued) AS first, array_agg(c.slot ORDER BY c.slot) AS slots,
           bool_and(x.complete IS TRUE AND x.status=200 AND x.cost_nano=0
                    AND x.observed BETWEEN c.issued AND z.checked) AS valid
    FROM gmi.evaluation_source_calls c
    LEFT JOIN gmi.evaluation_source_results x USING(permit)
    WHERE c.sample=w.sample AND (c.slot<{HISTORY})=(z.kind='collection')
) calls ON calls.valid
"""
_FRESH = (
    _CALLS
    + """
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
)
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
"""
_PRIOR = """
  AND (z.kind='collection' OR EXISTS (
       SELECT FROM gmi.evaluation_entries e WHERE e.ticket=t.ticket
       AND e.kind='response' AND e.position=2 AND e.head=z.prior
       AND e.recorded<=calls.first))
"""
_LOOKUP = text(_LIVE + _FRESH + _FENCE + _PRIOR)
_CITED = text(_LIVE + _REFERENCE + _FENCE + _PRIOR)
_RETAINED = text(
    _LIVE
    + _REFERENCE
    + _FENCE
    + f"""
  AND z.kind='strategy'
  AND NOT EXISTS (SELECT FROM gmi.evaluation_comparison_tasks WHERE ticket=t.ticket)
  AND NOT EXISTS (SELECT FROM gmi.source_turns WHERE operation_id=t.ticket)
  AND EXISTS (
      SELECT FROM gmi.evaluation_entries root
      JOIN {EFFECTIVE} signed_root ON signed_root.ticket=root.ticket
        AND signed_root.kind='collection' AND signed_root.prior=root.prior
        AND signed_root.proof=root.evidence AND signed_root.rights=z.rights
      JOIN gmi.evaluation_source_endorsements approval ON approval.prior=root.prior
        AND approval.accepted_tx<>signed_root.issued_tx
        AND approval.approved BETWEEN signed_root.proposed AND root.recorded
      WHERE root.ticket=t.ticket AND root.seq=1 AND root.kind='collection'
        AND root.position=0 AND root.prior=t.binding AND root.head=z.prior
        AND root.evidence=:root_proof AND root.recorded<=z.checked)
"""
)
_RECOVERABLE = text(
    _TASK.format(proposals=EFFECTIVE)
    + _REFERENCE
    + _FENCE
    + _PRIOR
    + """
  AND NOT EXISTS (SELECT FROM gmi.evaluation_citation_successors u
                  WHERE u.prior=z.prior AND u.generation<>l.fence)
"""
)

# SC153 and SC154 inherit the response at position two. The collection checkpoint
# anchors the accepted task. A single saved review projection may belong to
# the immediately preceding worker only after a committed recovery.
_COMPARISON = text(
    _LIVE
    + _CALLS
    + """
JOIN gmi.evaluation_comparison_tasks a ON a.ticket=t.ticket AND a.head=z.prior
  AND a.request_hash=:cursor AND a.accepted<=calls.first AND a.generation>:before
JOIN gmi.evaluation_entries root ON root.ticket=t.ticket AND root.seq=1
  AND root.kind='collection' AND root.position=0 AND root.prior=t.binding
  AND root.head=a.head AND root.recorded<=a.accepted
JOIN LATERAL (
    SELECT array_agg(d.slot ORDER BY d.slot) AS slots
    FROM gmi.evaluation_projections d
    WHERE d.ticket=t.ticket AND d.sample=w.sample AND d.prior=z.prior
    HAVING count(*)=1 AND bool_and(
        d.generation>a.generation AND d.recorded BETWEEN calls.first AND z.checked
        AND ((d.generation=l.fence AND d.worker=l.worker
              AND d.generation>coalesce(a.resume_epoch,a.generation))
             OR (a.resume_epoch=l.fence AND d.generation=l.fence-1
                 AND d.worker<>l.worker)))
) docs ON true
"""
    + _FENCE
)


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
    retained_scope: str | None = None
    retained_receipt: str | None = None

    @property
    def _retained(self) -> bool:
        return self.phase == "strategy" and self.packet.dispatch_retry is not None

    @property
    def adaptive_lease(self) -> bool:
        """Only position 2 has the signed same-ticket sample required by SC159."""
        return (
            self._retained
            and self.lookup_lease
            and self.catalog == seal_recovery_catalog.CONTRACT
            and isinstance(self.packet.seal_retry, str)
        )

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
        if isinstance(self.packet.third, SettledComparison):
            raise PermissionError("Settled comparison has no source proposal.")
        if retry is None:
            if self.catalog is not None or self.lookup_lease is not False:
                raise PermissionError("Source probe lease requires a lookup decision.")
        else:
            catalogs: tuple[str, ...]
            if retry.dispatch_retry is not None:
                if retry.seal_retry is not None:
                    catalogs = (seal_recovery_catalog.CONTRACT,)
                elif retry.operator_retry is not None:
                    catalogs = (operator_recovery_catalog.CONTRACT,)
                elif retry.registered_retry is not None:
                    catalogs = _REGISTERED_CATALOGS
                else:
                    catalogs = (dispatch_recovery_catalog.CONTRACT,)
                if self.packet.effective_path(2):
                    raise PermissionError("Comparison cannot acquire new sources.")
            elif retry.citation_retry is not None:
                catalogs = (citation_recovery_catalog.CONTRACT,)
            elif retry.comparison is not None:
                catalogs = (comparison_resume_catalog.CONTRACT,)
            elif retry.observer is not None:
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
        if self._retained:
            if self.retained_scope is None or self.retained_receipt is None:
                raise PermissionError("Missing sealed comparison reference.")
            check_pin(self.retained_scope)
            check_pin(self.retained_receipt)
        elif self.retained_scope is not None or self.retained_receipt is not None:
            raise PermissionError("Unexpected sealed comparison reference.")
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
        strategy = self.phase == "strategy" and not self._retained
        if observer.strategy is not (self.lookup_lease and strategy):
            raise PermissionError("Source observer strategy differs from phase.")
        if observer.lookup_lease is not self.lookup_lease:
            raise PermissionError("Source observer lookup_lease differs from catalog.")
        dispatch = catalog in _RETAINED_CATALOGS
        recovery = dispatch or catalog == citation_recovery_catalog.CONTRACT
        if (
            (observer.cold is not None) != recovery
            or (observer.receipt_seconds is not None) != recovery
            or observer.cited_only is not (recovery and not strategy)
        ):
            raise PermissionError("Wrong timing profile for source catalog or phase.")
        retained_seal = self._retained and isinstance(self.packet.seal_retry, str)
        if (
            retained_seal != (observer.seal_ack_seconds is not None)
            or retained_seal
            and catalog != seal_recovery_catalog.CONTRACT
            or not retained_seal
            and observer.seal_service_seconds is not None
        ):
            raise PermissionError("Wrong retained seal timing profile.")
        remaining = strategy and self.packet.comparison is not None
        # A signed, retained comparison has no new four-page source budget.
        route = () if dispatch else tuple(range(54, 58))
        if observer.reviews_only is not remaining or (
            (remaining or recovery) and self.packet.effective_path(2) != route
        ):
            raise PermissionError("Comparison source budget differs from packet.")
        # No extended lease has been issued at invitation time. Check the
        # ordinary launch budget separately from the actual lease ceiling.
        default = LOOKUP_LEASE_SECONDS if self.adaptive_lease else limit
        if observer.worker_seconds != default:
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
                *(
                    (self.retained_scope, self.retained_receipt)
                    if self._retained
                    else ()
                ),
            ]
        )

    def signal_pickup(
        self,
        operator: Connection,
        invitation: SourceInvitation,
        *,
        accepted_generation: int,
        checked_until: datetime,
    ) -> datetime:
        """Bind a fresh independent observer to the original, verified baseline.

        Only the controller commits. Do not retry a lost acknowledgement.
        Neither the original dispatch clock nor the baseline moves forward.
        """
        require_utc(checked_until)
        packet, ticket = self.packet, self.ticket
        if (
            self.phase != "strategy"
            or packet.comparison is None
            or self.catalog not in _COMPARISON_CATALOGS
            or ticket.lane != 2
            or not invitation.claimed
            or invitation.scope != self.scope
            or invitation.finished.is_set()
            or type(accepted_generation) is not int
            or accepted_generation <= self.generation
            or not operator.in_transaction()
            or operator.in_nested_transaction()
        ):
            raise PermissionError("Missing independent comparison observer.")
        invitation.check()
        pid, now = operator.execute(
            text("SELECT pg_backend_pid(), clock_timestamp()")
        ).one()
        if type(pid) is not int or pid <= 0 or type(now) is not datetime:
            raise PermissionError("Unconfirmed Operator clock.")
        wire = operator.connection.driver_connection
        tag = wire.info.backend_pid if wire is not None else None
        if (
            not valid_driver_tag(tag)
            or not valid_driver_tag(invitation.backend)
            or tag == invitation.backend
        ):
            raise PermissionError("Unverified independent Operator connection.")
        require_utc(now)
        stop: datetime = min(
            invitation.timing.trigger_before,
            checked_until,
            ticket.deadline,
            self.authority.expected.expires,
            now + timedelta(seconds=15),
        )
        if not self.baseline <= now < stop:
            raise PermissionError("Inactive comparison observation.")
        cursor = digest(["comparison-v1", packet.seal, str(ticket.ticket), self.head])
        ok = operator.scalar(
            text(
                "SELECT gmi.study_comparison_ready(:owner,:study,:seal,"
                ":release,:task,:request,:generation,:trigger)"
            ),
            {
                "owner": packet.order.owner,
                "study": packet.order.rules.study,
                "seal": packet.seal,
                "release": packet.deployment,
                "task": ticket.ticket,
                "request": cursor,
                "generation": accepted_generation,
                "trigger": stop,
            },
        )
        invitation.check()
        if (
            ok is not True
            or invitation.finished.is_set()
            or operator.execute(text("SELECT clock_timestamp()")).scalar_one() >= stop
        ):
            raise PermissionError("Unconfirmed recovery signal.")
        return stop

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
            lease_check=self,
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

    def retained_review(
        self,
        reader: Connection,
        *,
        request: UUID,
        until: datetime,
        rebuild: RetainedReplay,
    ) -> tuple[Review, int, str, datetime]:
        """Reconstruct a current-use proposal without any acquisition or model."""
        require_utc(until)
        p, t = self.packet, self.ticket
        if (
            not self._retained
            or p.comparison is None
            or self.retained_scope is None
            or self.retained_receipt is None
            or len(rebuild.journal.checkpoints) != 1
        ):
            raise PermissionError("Missing bound comparison reference.")
        row = self._read(reader)
        if row is None:
            raise PermissionError("No committed comparison reference.")
        point, generation, worker = row
        pending = point.point
        checked = pending.first
        if checked is None:
            raise PermissionError("Missing reference clock.")
        limit = min(
            until,
            pending.lease,
            t.deadline,
            p.comparison.until,
            self.authority.expected.expires,
            checked + timedelta(seconds=p.acquisition_seconds),
        )
        pending.require(
            draft=False,
            deadline=limit,
            lookup_lease=self.lookup_lease,
            lease_check=self,
            acquisition_seconds=p.acquisition_seconds,
        )
        inventory = retained_inventory(
            reader,
            p,
            t,
            self.head,
            checked,
            rights=self.authority.expected.rights,
            scope=self.retained_scope,
            receipt=self.retained_receipt,
            approved=(rebuild.root, rebuild.journal.checkpoints[0].recorded),
        )
        offer = rebuild.verify(
            p,
            t,
            self.head,
            checked,
            inventory,
            self.retained_scope,
            self.retained_receipt,
        )
        expected = self._point(pending, generation, worker, offer, inventory)
        if expected.binding != point.binding:
            raise PermissionError("Different comparison reference or proof.")
        review = Review(
            self.authority,
            t,
            self.phase,
            request,
            offer,
            inventory,
            checked,
            pending.observed,
            limit,
            retained_scope=self.retained_scope,
        )
        review.parameters(self.packet)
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
        query = _LOOKUP
        if cited:
            query = (
                _RECOVERABLE
                if self.catalog
                in (citation_recovery_catalog.CONTRACT, *_RETAINED_CATALOGS)
                else _CITED
            )
        args: dict[str, object] = dict(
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
        )
        if not initial and p.comparison is not None:
            args["positions"] = self.positions - len(p.comparison.operations)
            if self._retained:
                if p.citation is None:
                    raise PermissionError("Missing target reference.")
                query = _RETAINED
                args["root_proof"] = p.citation.proof
            else:
                query = _COMPARISON
                args["cursor"] = digest(
                    ["comparison-v1", p.seal, str(t.ticket), self.head]
                )
        row = reader.execute(query, args).one_or_none()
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
            bool(route) == (cited or self._retained)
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
        if cited or self._retained:
            # The invitation predates the new claim. A short lease cannot be
            # explained by elapsed polling time or an old worker policy.
            earliest = self.baseline + timedelta(seconds=LOOKUP_LEASE_SECONDS)
            if (
                p.citation is None
                or not self.lookup_lease
                or until < min(t.deadline, earliest)
                or first != checked
                or (cited and offer != cited_proposal(p, t, first))
                or (cited and inventory != p.citation.inventory)
                or (self._retained and receipt != self.retained_receipt)
            ):
                raise PermissionError("Unrelated citation or worker lease.")
        pending = Pending(
            observed,
            until,
            first,
            lease_scope=self.scope if self.adaptive_lease else None,
        )
        point = self._point(pending, generation, worker, offer, inventory)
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
        limit = fence_lease_seconds(
            probe=self,
            lane=self.ticket.lane,
            count=self.positions,
            catalog=self.catalog or sealed_pair_catalog.CONTRACT,
        )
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
            strategy=self.lookup_lease
            and self.phase == "strategy"
            and not self._retained,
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
            or review.retained_scope != self.retained_scope
            or (self._retained and review.expected.receipt != self.retained_receipt)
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
