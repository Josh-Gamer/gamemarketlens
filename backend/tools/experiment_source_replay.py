"""SC155 independent reconstitution from authorized in-memory projections.

The owner supplies the restricted lane and approved root. This verifier only
reconstructs deterministic inputs and checks the new use against that evidence.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from threading import Lock
from time import monotonic
from typing import TYPE_CHECKING, Self
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    TRANSFER_ACQUISITION_SECONDS,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import Action
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.services.experiment_collection import Projected
from game_market_intel.services.experiment_fresh_plan import FreshPlan
from game_market_intel.services.experiment_native import retained_history
from game_market_intel.services.experiment_native_capacity import before_strategy
from game_market_intel.services.experiment_native_reader import Material
from game_market_intel.services.experiment_native_replay import FreshLane
from game_market_intel.services.experiment_native_strategy import reconstruct
from game_market_intel.services.experiment_projection_citation import require_group
from game_market_intel.services.experiment_source_review import Proposal, Witness
from game_market_intel.sources.itad_history_contract import HistorySnapshot

if TYPE_CHECKING:
    from tools.experiment_source_probe import SourceProbe
    from tools.experiment_source_review import Review


class ScopedReplay:
    """One marked Owner load for two checks. Never retain a reader or loader.

    The caller checks live permission before each pass, supplies the earliest
    applicable deadline, and independently reads metadata in each check.
    The durable marker must raise on refusal or an uncertain acknowledgement.
    """

    def __init__(
        self, *, marker: Callable[[], None], clock: Callable[[], datetime]
    ) -> None:
        self._marker = marker
        self._clock = clock
        self._lock = Lock()
        self._open: bool | None = None
        self._bound: tuple[str, UUID] | None = None
        self._held: RetainedReplay | None = None
        self._last: datetime | None = None
        self._until: datetime | None = None
        self._stop = float("inf")

    def __enter__(self) -> Self:
        with self._lock:
            if self._open is not None:
                raise PermissionError("Replay cannot be reopened.")
            self._open = True
            return self

    def _close(self) -> None:
        self._held = None
        self._open = False

    def __exit__(self, *exc: object) -> None:
        with self._lock:
            self._close()

    def _time(self, start: datetime, end: datetime) -> None:
        tick = monotonic()
        now = self._clock()
        require_utc(now)
        if self._until is None:
            self._until = now + timedelta(seconds=TRANSFER_ACQUISITION_SECONDS)
        self._until = min(self._until, end)
        self._stop = min(self._stop, tick + (self._until - now).total_seconds())
        if not (self._last or start) <= now < self._until or monotonic() >= self._stop:
            raise TimeoutError("Outside the approved replay interval.")
        self._last = now

    def use(
        self,
        probe: "SourceProbe",
        *,
        request: UUID,
        until: datetime,
        load: Callable[[], "RetainedReplay"] | None,
        check: Callable[["RetainedReplay"], tuple["Review", int, str, datetime]],
    ) -> tuple["Review", int, str, datetime]:
        if not self._lock.acquire(blocking=False):
            raise PermissionError("Concurrent replay.")
        try:
            require_utc(until)
            p, t = probe.packet, probe.ticket
            pin, item = p.comparison, p.citation
            binding = probe.scope, request
            if (
                not self._open
                or not request.int
                or not probe._retained
                or pin is None
                or item is None
                or (self._bound is not None and self._bound != binding)
                or (load is None) != (self._held is not None)
            ):
                raise PermissionError("Unbound or repeated comparison read.")
            probe.authority.check(p)
            probe.authority.fields()
            limit = min(
                until,
                probe.authority.expected.expires,
                t.deadline,
                pin.until,
                item.until,
            )
            self._time(probe.baseline, limit)
            if load is not None:
                self._bound = binding
                self._marker()
                self._time(probe.baseline, limit)
                self._held = load()
                self._time(probe.baseline, limit)
            if self._held is None:
                raise PermissionError("Missing comparison replay.")
            result = check(self._held)
            self._time(probe.baseline, min(limit, result[0].until, result[3]))
            if load is None:
                self._close()
            return result
        except BaseException:
            self._close()
            raise
        finally:
            self._lock.release()


@dataclass(frozen=True, slots=True, repr=False)
class RetainedReplay:
    lane: FreshLane
    plan: FreshPlan
    journal: Journal
    root: Witness
    policy: ResearchCostPolicy

    def verify(
        self,
        packet: Registration,
        ticket: Ticket,
        head: str,
        checked: datetime,
        inventory: str,
        scope: str,
        receipt: str,
    ) -> Proposal:
        """Check the journal, physical source group and current rights separately."""
        require_utc(checked)
        lane, journal, root = self.lane, self.journal, self.root
        state, prefix = lane.sources, lane.prefix
        link, citation = packet.continuation, packet.citation
        synthetic = self.policy.synthetic
        if (
            link is None
            or packet.dispatch_retry is None
            or packet.effective_path(2)
            or citation is None
            or lane.registration != packet
            or journal.ticket != ticket
            or ticket.lane != 2
            or ticket.stopped is not None
            or journal.position != 2
            or journal.head != head
            or len(journal.checkpoints) != 1
            or journal.references != ticket.references(packet)
            or journal.steps
            or len(state.order.lanes) != 2
            or len(state.live) != 2
            or root.approved is None
            or root.inventory != citation.inventory
            or self.plan.history.synthetic is not synthetic
            or prefix is None
            or prefix.reviews is None
            or prefix.pin != packet.comparison
            or prefix.trace != self.plan.comparison_trace
            or prefix.pin.until <= checked
            or not isinstance(prefix.history.data, HistorySnapshot)
            or not isinstance(prefix.store.data, Projected)
            or not isinstance(prefix.reviews.data, Projected)
        ):
            raise PermissionError("Incomplete independent comparison record.")
        mark = journal.checkpoints[0]
        mark.check()
        if (
            (mark.ticket, mark.seq, mark.kind, mark.position, mark.prior, mark.head)
            != (ticket.ticket, 1, "collection", 0, ticket.binding, head)
            or mark.evidence != root.proof
            or mark.content != root.proof.encode("ascii")
            or not root.approved <= mark.recorded <= checked
        ):
            raise PermissionError("Wrong approved target mark.")
        retained = state.order.lanes[1].retained
        if retained is None or retained.collection != scope:
            raise PermissionError("Different sealed target scope.")
        retained.verify(state.order.lanes[1], state.live[1])
        report, doc = retained.report, prefix.reviews
        trace = report.trace
        checksum = sha256(doc.pack()).hexdigest()
        require_utc(doc.captured)
        if (
            report.receipt != receipt
            or trace.key != receipt
            or trace.sample != doc.sample
            or doc.ticket == ticket.ticket
            or doc.slot != HISTORY + 2
            or inventory != sha256(f"{doc.slot}/{checksum}".encode("ascii")).hexdigest()
            or doc.context
            != digest(
                [
                    # The pages belong to SC154, never the later unsigned attempt.
                    packet.dispatch_retry,
                    retained.plan.target.key,
                    doc.model_dump(mode="json", exclude={"context"}, warnings="error"),
                ]
            )
            or tuple(r.call for r in trace.receipts) != contacts((54, 55, 56, 57))
            or not retained.plan.opens
            <= doc.captured
            <= report.checked
            <= retained.sealed
            or retained.sealed >= ticket.opens
            or (
                sha256(prefix.history.pack()).hexdigest(),
                sha256(prefix.store.pack()).hexdigest(),
            )
            != prefix.pin.checksums
        ):
            raise PermissionError("Changed comparison projection or trace.")
        require_group(doc, trace, report.checked)
        original = lane.original(journal, self.policy, [])
        if isinstance(original, Action):
            raise PermissionError("Missing inherited control answers.")
        materials = self.plan.comparisons(lane, ticket, root, checked)
        plan = materials.plan
        (selection,) = plan.scopes
        history = retained_history(
            prefix.history.data, plan.use, checked, packet.order.closes, synthetic
        )
        store, reviews = prefix.store.data, prefix.reviews.data
        if (
            history.request != plan.history
            or history.use != plan.use
            or store.row.source.stream != "steam_store"
            or reviews.row.source.stream != "steam_reviews"
            or reviews.row.received is None
            or reviews.row.excluded is None
        ):
            raise PermissionError("Unrelated comparison selection or price.")
        for projection in (store, reviews):
            row = projection.row
            if (
                projection.igdb is not None
                or projection.steam is not None
                or row.official_site_record is not None
                or not row.has_substantive_evidence
            ):
                raise PermissionError("Unverified comparison evidence.")
            PublicationSource.capture(row).require_binding(
                selection, packet.order.closes, synthetic
            )
        audit = materials.inspect(lane.earlier, trace, checked)
        before_strategy(
            state.order,
            state.live,
            audit.reports,
            lane=2,
            approved=link.allocation,
            ledger=state.ledger,
            at=checked,
        )
        target = state.live[1].plan
        result = reconstruct(
            lane.data,
            original,
            plan.scopes,
            history,
            (Material(store.row, reviews.row, doc.captured),),
            audit,
            target,
            packet,
            ticket,
            cited=False,
            synthetic=synthetic,
            retained=retained,
        )
        result.verify_acquisitions(target, packet, retained, synthetic=synthetic)
        strategy = result.strategy
        strategy.validate_original(
            original, expected=strategy.key, deadline=target.closes, synthetic=synthetic
        )
        proof = result.attestation(
            packet.seal, ticket.ticket, head, lane.data, original
        )
        return Proposal(
            prior=head,
            checked=strategy.at,
            scope=lane.data.key,
            receipt=result.report.receipt,
            review=digest(["fresh-strategy-v1", strategy.key, proof]),
            proof=proof,
        )
