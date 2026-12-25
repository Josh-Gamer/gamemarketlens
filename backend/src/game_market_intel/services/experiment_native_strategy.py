"""Bind the actual history response and every screened Steam comparison.

The independent custodian reviews committed source documents and the full
operator journal. The worker can request an assembly, never approve one.
An assembly alone does not authorize a model request.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import (
    JointDescriptor,
    JointScope,
    JointStop,
)
from game_market_intel.research_reports.joint_contract import (
    digest as report_digest,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.sources.itad_history_contract import (
    HistoryRequest,
    HistorySnapshot,
    HistoryUse,
)

from .experiment_capabilities import Plan
from .experiment_native import (
    ComparisonCustody,
    comparison_bundle,
    require_history,
    selections,
)
from .experiment_native_capacity import (
    Report,
    SealedSources,
    before_strategy,
    prior_lanes,
)
from .experiment_native_reader import Material, PendingReader, Reader, SealedReader
from .experiment_native_request import Selection
from .experiment_origin import Origin
from .experiment_supplement import capture, verify


@dataclass(frozen=True, repr=False)
class Reference:
    run: UUID
    manifest: UUID
    store: UUID
    reviews: UUID


@dataclass(frozen=True, repr=False)
class Inspection:
    """Separate, complete read through this lane. Includes older permits."""

    reports: tuple[Report, ...]
    grants: tuple[Reference, ...]
    terms: tuple[StrategySourceGrant, ...]
    at: datetime
    paid_history_expiry: datetime | None = None


@dataclass(frozen=True, repr=False)
class Lineage:
    earlier: tuple[Report, ...]
    origin: Origin | None

    def require(
        self,
        reader: Reader | PendingReader | SealedReader,
        target: Collection,
        original: JointReportExport,
    ) -> None:
        w = reader.worker
        route = reader.route
        state, _, _ = route.subject(w, HISTORY)
        plan = state.plan
        registration = w.bridge.registration
        link = registration.continuation
        if link is None:
            raise PermissionError("Missing continuation.")
        at = w.bridge.clock()
        prior_lanes(
            route.allocation,
            route.inventory,
            self.earlier,
            lane=w.ticket.lane,
            approved=link.allocation,
            ledger=route.ledger,
            at=at,
        )
        source = self.origin
        if state.completed is None:
            if source is not None or (target.study, target.sample, target.run) != (
                plan.study,
                plan.target.sample,
                plan.run,
            ):
                raise JointStop("identity_conflict")
            return
        if (
            source is None
            or w.ticket.lane != 1
            or source.journal.ticket != w.ticket
            or source.journal.head != w.lease.head
            or source.journal.head
            != (reader.tip if isinstance(reader, SealedReader) else reader.parent)
            or source.journal.references != link.operations
            or source.destination.successor != registration
            or source.evidence.sources.order != route.allocation
            or source.evidence.sources.live != route.inventory
            or source.evidence.sources.ledger != route.ledger
            or not source.evidence.current.prior.now <= at < source.until
            or target.run != link.origin
            or source.paid.prefix.ticket != link.origin
            or source.paid.prefix.operations != link.operations
            or source.paid.prefix.key != state.completed
            or source.paid.prefix.collection != source.paid.root.key
            or source.paid.root.collection != target
            or source.paid.report != original
        ):
            raise JointStop("identity_conflict")
        source.destination.identity(target, registration.scope, plan.closes)
        source.require_root()


def _reports(reports: tuple[Report, ...]) -> Hash:
    return digest(
        [
            [
                r.rules.key,
                r.directory.key,
                r.review.key,
                r.approved_method,
                r.current_method,
                r.reviewed,
                r.checked.isoformat(),
                r.trace.key,
                r.receipt,
            ]
            for r in reports
        ]
    )


@dataclass(frozen=True, repr=False)
class Result:
    reports: tuple[Report, ...]
    strategy: ComparisonCustody

    @property
    def report(self) -> Report:
        return self.reports[-1]

    def verify_acquisitions(
        self,
        plan: Plan,
        registration: Registration,
        retained: SealedSources | None,
        *,
        synthetic: bool,
    ) -> None:
        """Verify the original physical ledger separately from current use."""
        report, custody = self.report, self.strategy
        if retained is None:
            custody.verify_acquisitions(
                report, plan, registration=registration, synthetic=synthetic
            )
            return
        _retained(report, plan, registration, retained, report.checked)
        pin = registration.third
        if (
            custody.at != (pin.checked if pin else report.checked)
            or (pin is not None and pin.receipt != report.receipt)
            or custody.proof != report.receipt
            or len(custody.reports) != 1
            or not isinstance(custody.reports[0], Collection)
        ):
            raise PermissionError("Unbound sealed review projection.")
        item = custody.reports[0]
        verify(
            item,
            retained.report,
            retained.plan,
            group=1,
            at=retained.report.checked,
            registration=registration,
            synthetic=synthetic,
        )
        item.resolve(expected=item.key, deadline=plan.closes, synthetic=synthetic)

    def pin(
        self,
        reader: Reader | PendingReader | SealedReader,
        target: Collection,
        original: JointReportExport,
    ) -> Hash:
        return self.attestation(
            reader.route.registration,
            reader.route.ticket,
            reader.parent,
            target,
            original,
        )

    def attestation(
        self,
        registration: Hash,
        ticket: UUID,
        head: Hash,
        target: Collection,
        original: JointReportExport,
    ) -> Hash:
        """The same proof at acquisition and after a worker restart."""
        return digest(
            [
                "native-strategy-review-v1",
                registration,
                str(ticket),
                head,
                target.key,
                digest(original.model_dump(mode="json")),
                _reports(self.reports),
                self.strategy.key,
            ]
        )


def _target(
    reader: Reader | PendingReader | SealedReader,
    target: Collection,
    original: JointReportExport,
    request: HistoryRequest,
    lineage: Lineage,
) -> None:
    w = reader.worker
    state, app, _ = reader.route.subject(w, HISTORY)
    plan = state.plan
    lineage.require(reader, target, original)
    rows = target.resolve(
        expected=target.key,
        deadline=plan.closes,
        synthetic=reader.synthetic,
    )
    cutoff = state.generated
    if (
        cutoff is None
        or cutoff != target.generated
        or request.window_end != cutoff
        or target.owner != plan.owner
        or target.descriptor != original.descriptor
        or target.outcomes != original.outcomes
        or original.report.generated_at != cutoff
        or tuple(s.source for s in target.sources) != original.report.source_records
        or not original.pricing
        or original.pricing.binding != request.binding
        or not any(s.prices == original.pricing for s in target.sources)
        or request.binding.steam_app_id != app
        or (
            target.paid_target_run is not None
            and (w.ticket.lane != 2 or w.bridge.registration.third is None)
        )
        or original.report.report_id
        != "report-" + report_digest(str(target.report_run))[:12]
        or tuple(f for row in rows for f in row.facts)
        != original.report.structured_facts
    ):
        raise JointStop("identity_conflict")
    reader.check(
        HISTORY,
        digest(
            [
                "native-comparison-parent-v1",
                reader.route.registration,
                str(reader.route.ticket),
                reader.parent,
                target.key,
                _reports(lineage.earlier),
                state.completed,
                request.sha256,
                digest(original.model_dump(mode="json")),
            ]
        ),
    )


def _join(
    reader: Reader | PendingReader | SealedReader,
    target: Collection,
    original: JointReportExport,
    scopes: tuple[JointScope, ...],
    history: HistorySnapshot,
    pairs: tuple[Material, ...],
    trace: Trace,
    audit: Inspection,
    lineage: Lineage,
) -> Result:
    w = reader.worker
    route = reader.route
    reg = w.bridge.registration.continuation
    lane = w.ticket.lane
    at = audit.at
    require_utc(at)
    _target(reader, target, original, history.request, lineage)
    if reg is None or not audit.reports or audit.reports[:-1] != lineage.earlier:
        raise PermissionError("No independent source review.")
    report = audit.reports[-1]
    selection = Selection(
        report.rules,
        report.directory,
        report.review,
        report.approved_method,
        report.current_method,
        report.reviewed,
    )
    if (
        trace != report.trace
        or selection != route.selection
        or not report.checked <= at <= w.bridge.clock()
        or not w.ticket.opens <= at < w.ticket.deadline
        or not len(scopes) == len(pairs) == len(audit.grants)
    ):
        raise PermissionError("Wrong report, comparison set or observation time.")
    before_strategy(
        route.allocation,
        route.inventory,
        audit.reports,
        lane=lane,
        approved=reg.allocation,
        ledger=route.ledger,
        at=at,
    )
    plan = route.inventory[lane - 1].plan
    retained = route.allocation.lanes[1].retained if lane == 2 else None
    synthetic = reader.synthetic
    result = reconstruct(
        target,
        original,
        scopes,
        history,
        pairs,
        audit,
        plan,
        w.bridge.registration,
        w.ticket,
        cited=lineage.origin is not None,
        synthetic=synthetic,
        retained=retained,
    )
    custody = result.strategy
    entry = (
        trace.receipts[0]
        if report.inherited is not None
        else next(row for row in trace.receipts if row.call.stage == "history")
    )
    started = report.checked if retained is not None else entry.issued
    pin = result.pin(reader, target, original)
    reader.check(HISTORY, pin)
    result.verify_acquisitions(
        plan, w.bridge.registration, retained, synthetic=synthetic
    )
    custody.validate_original(
        original, expected=custody.key, deadline=plan.closes, synthetic=synthetic
    )
    reader.check(HISTORY, pin)
    route.subject(w, HISTORY)
    if (
        not at
        <= reader.acquired_by()
        < started + timedelta(seconds=w.bridge.registration.comparison_seal_seconds)
    ):
        raise JointStop("deadline")
    return result


def _retained(
    report: Report,
    plan: Plan,
    registration: Registration,
    retained: SealedSources,
    at: datetime,
) -> None:
    """A new-use check cannot restart the old physical acquisition clock."""
    paid = registration.comparison
    old = retained.report
    calls = old.trace.receipts
    picks = report.selected(plan, at)
    retained.confirm(report, picks)
    if (
        registration.dispatch_retry is None
        or registration.effective_path(2)
        or registration.citation is None
        or registration.citation.cutoff != old.rules.cutoff
        or paid is None
        or old.inherited is None
        or old.inherited.key != paid.receipt
        or tuple(r.permit for r in old.inherited.receipts) != paid.permits
        or len(picks) != 1
        or len(calls) != 4
        or retained.collection is None
        or not retained.plan.opens <= calls[0].issued <= old.checked <= retained.sealed
        or retained.sealed >= min(plan.opens, retained.plan.closes)
        or retained.sealed - calls[0].issued
        >= timedelta(seconds=registration.acquisition_seconds)
        or report.checked != at
        or not plan.opens <= at < plan.closes
    ):
        raise PermissionError("Unverified comparison citation or timing.")


def reconstruct(
    target: Collection,
    original: JointReportExport,
    scopes: tuple[JointScope, ...],
    history: HistorySnapshot,
    pairs: tuple[Material, ...],
    audit: Inspection,
    plan: Plan,
    registration: Registration,
    ticket: Ticket,
    *,
    cited: bool,
    synthetic: bool,
    retained: SealedSources | None = None,
) -> Result:
    """Derive the same immutable strategy for an original turn or sealed replay."""
    report = audit.reports[-1]
    at = audit.at
    trace = report.trace
    paid = registration.comparison if ticket.lane == 2 else None
    reuse = ticket.lane == 2 and registration.dispatch_retry is not None
    if (
        (retained is not None) != reuse
        or (reuse and (cited or len(pairs) != 1))
        or (report.inherited.key if report.inherited else None)
        != (paid.receipt if paid else None)
        or not trace.receipts
        or not report.checked <= at < min(ticket.deadline, plan.closes)
        or not ticket.opens <= at
        or (ticket.stopped is not None and at > ticket.stopped)
        or not len(scopes) == len(pairs) == len(audit.grants)
        or not any(r.call.stage == "history" for r in report.evidence)
    ):
        raise PermissionError("Missing history, subject or valid original clock.")
    require_history(history.request, history.use, at, plan.closes, synthetic)
    physical, source, observed = report, plan, at
    if retained is not None:
        _retained(report, plan, registration, retained, at)
        physical, source = retained.report, retained.plan
        observed = physical.checked
    permits = report.evidence
    pos = next(i for i, r in enumerate(permits) if r.call.stage == "history")
    entry = permits[pos]
    if (
        entry.observed is None
        or not entry.issued <= history.retrieved_at <= entry.observed
        or entry.received != history.response_bytes
        or not history.observations
        or (
            not reuse and not ticket.opens <= trace.receipts[0].issued <= report.checked
        )
        or (paid is None and entry.issued < ticket.opens)
        or (paid is not None and not paid.completed <= entry.issued < ticket.opens)
        or any(
            a.observed is None or a.observed > b.issued
            for a, b in zip(permits[pos:], permits[pos + 1 :], strict=False)
        )
        or any(pair.captured > physical.checked for pair in pairs)
    ):
        raise PermissionError("Incomplete history or out-of-order observation.")
    refs = tuple(
        capture(
            physical,
            source,
            group=n,
            descriptor=JointDescriptor(scope=scope),
            run=grant.run,
            manifest=grant.manifest,
            store_grant=grant.store,
            reviews_grant=grant.reviews,
            store=pair.store,
            reviews=pair.reviews,
            registration=registration,
            generated=pair.captured,
            at=observed,
            synthetic=synthetic,
        )
        for n, (grant, scope, pair) in enumerate(
            zip(audit.grants, scopes, pairs, strict=True), 1
        )
    )
    if any(r.run == target.run for r in refs):
        raise PermissionError("Target reused as comparison.")
    # Current screening and rights above are separate from the as-of instant
    # encoded in the already purchased comparison request.
    as_of = at
    expiry = audit.paid_history_expiry
    if ticket.lane == 2 and (pin := registration.third) is not None:
        if (
            retained is None
            or pin.receipt != report.receipt
            or not retained.sealed <= pin.checked <= pin.approved < pin.completed
            or pin.completed >= registration.order.opens
            or expiry is None
            or not pin.completed < expiry <= history.use.expires_at
        ):
            raise PermissionError("Unbound paid comparison time or source.")
        as_of = pin.checked
    elif expiry is not None:
        raise PermissionError("No historical request allowed.")
    bundle = comparison_bundle(
        original,
        selections(refs),
        history,
        audit.terms,
        at=as_of,
        deadline=plan.closes,
        cited=cited,
    )
    custody = ComparisonCustody(
        version="paired-strategy-v1",
        collection=target.key,
        proof=report.receipt,
        at=as_of,
        captured=bundle,
        grants=audit.terms,
        reports=refs,
        target_kind="fresh" if not cited else None,
        paid_history_expiry=expiry,
    )
    return Result(audit.reports, custody)


async def collect(
    reader: Reader,
    target: Collection,
    original: JointReportExport,
    request: HistoryRequest,
    use: HistoryUse,
    scopes: tuple[JointScope, ...],
    audit: Callable[[Trace], Inspection],
    *,
    lineage: Lineage,
) -> Result:
    """One history request and the approved comparisons, with no generation."""
    run = reader.run
    await run.executor.run(lambda: _target(reader, target, original, request, lineage))
    history, pairs = await reader.comparisons(request, use, scopes)
    trace = await run.executor.run(run.worker.native_receipts)
    inspection = await run.executor.run(lambda: audit(trace))
    return await run.executor.run(
        lambda: _join(
            reader, target, original, scopes, history, pairs, trace, inspection, lineage
        )
    )
