"""The service half of a cited lane. A source proposal is never a vote."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from functools import partial
from typing import Literal
from uuid import UUID

from game_market_intel.research_reports.joint_contract import JointScope, Stream
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
    WIDTH,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    reference_marks,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from game_market_intel.sources.itad_projection import ItadBinding

from .experiment_bridge import Worker
from .experiment_deployment import ArchivedWindow, CitedPlan
from .experiment_fresh_plan import HistoryRights
from .experiment_linked_supervisor import Plan
from .experiment_material_recovery import comparison
from .experiment_native import STEAM, _scope, require_strategy_terms, strategy_uses
from .experiment_native_capacity import Report
from .experiment_native_reader import PendingReader, SealedReader
from .experiment_native_request import Route
from .experiment_native_strategy import Inspection, Lineage, Reference, Result, _join
from .experiment_origin import Origin, Reviewed
from .experiment_prefix_decision import Decision
from .experiment_reference_gate import Original
from .experiment_reference_reader import Archive, Reader
from .experiment_source_review import Proposal, Witness, submit


def require_grants(
    worker: Worker,
    scopes: tuple[JointScope, ...],
    grants: tuple[Reference, ...],
    terms: tuple[StrategySourceGrant, ...],
    required: set[tuple[Stream, str]],
    runs: set[UUID],
) -> None:
    """Check static grants even when a fresh price and its cutoff are not known."""
    deadline = worker.bridge.registration.order.closes
    if len(grants) != len(scopes):
        raise PermissionError("Different number of comparison grants.")
    seen = set(runs)
    uses = set(required)
    for ref, scope in zip(grants, scopes, strict=True):
        if ref.run in seen or not all(
            x.int for x in (ref.run, ref.manifest, ref.store, ref.reviews)
        ):
            raise PermissionError("Unbound or repeated comparison.")
        seen.add(ref.run)
        _scope(scope, STEAM, deadline)
        if scope.purchase_selection or not all(
            u.model_text for u in scope.use_versions
        ):
            raise PermissionError("Insufficient comparison rights.")
        uses.update(strategy_uses(scope, set(STEAM), deadline))
    require_strategy_terms(uses, terms, deadline, worker.bridge.policy.synthetic)


@dataclass(frozen=True, repr=False)
class Deferred:
    """No usable request until Origin.read verifies the leased paid pair."""

    route: Route
    history: ArchivedWindow
    use: HistoryRights
    scopes: tuple[JointScope, ...]

    def resolve(self, worker: Worker, state: Origin, archive: Archive) -> Plan:
        b = worker.bridge
        t = worker.ticket
        now = b.clock()
        state.require_root()
        cutoff = self.history.window_end
        if (
            state.journal.ticket != t
            or state.journal.head != worker.lease.head
            or t.lane != 1
            or self.history.archive != archive.key
            or state.paid.prefix != archive.prefix
            or state.paid.root.key != archive.prefix.collection
            or cutoff != archive.prefix.generated
            or state.destination.successor != b.registration
            or self.use.synthetic is not b.policy.synthetic
            or not state.evidence.current.prior.now <= now < state.until
            or state.until > min(worker.lease.until, t.deadline)
        ):
            raise PermissionError("Different leased quote origin.")
        _, app, _ = self.route.subject(worker, HISTORY)
        collection = state.paid.root.collection
        report = state.paid.report
        quote = report.pricing
        if (
            not quote
            or not isinstance(quote.binding, ItadBinding)
            or quote.binding.steam_app_id != app
            or quote.binding.selection_revision != 1
            or collection.run != archive.prefix.ticket
            or collection.generated != cutoff
            or report.report.generated_at != cutoff
            or [s.prices for s in collection.sources if s.prices is not None] != [quote]
        ):
            raise PermissionError("No matching archived price.")
        request = HistoryRequest(
            binding=quote.binding,
            window_start=cutoff - timedelta(days=365),
            window_end=cutoff,
        )
        use = self.use.resolve(request, now, b.registration.order.closes)
        route = replace(self.route, history_request=request.sha256, quote=quote.binding)
        route.validate_target(worker, HISTORY, "itad", history=request)
        return Plan(route, request, use, self.scopes)


def comparisons(data: CitedPlan, route: Route) -> Comparisons[Plan | Deferred]:
    plan: Plan | Deferred
    if (
        data.version == "cited-archive-plan-v2"
        and isinstance(data.history, ArchivedWindow)
        and isinstance(data.use, HistoryRights)
        and route.history_request is None
        and route.quote is None
    ):
        plan = Deferred(route, data.history, data.use, data.scopes)
    elif (
        data.version == "cited-source-plan-v1"
        and isinstance(data.history, HistoryRequest)
        and isinstance(data.use, HistoryUse)
        and route.history_request == data.history.sha256
        and route.quote == data.history.binding
    ):
        plan = Plan(route, data.history, data.use, data.scopes)
    else:
        raise PermissionError("Unbound cited route.")
    return Comparisons(plan, data.grants, data.terms)


@dataclass(frozen=True, repr=False)
class Comparisons[P: Plan | Deferred]:
    """Only screened scope and grant identities. No output or source payload."""

    plan: P
    grants: tuple[Reference, ...]
    terms: tuple[StrategySourceGrant, ...]
    inherited: Trace | None = None
    paid_history_expiry: datetime | None = None

    def require(
        self, worker: Worker, original: JointReportExport, runs: set[UUID]
    ) -> None:
        plan = self.plan
        deadline = worker.bridge.registration.order.closes
        required = strategy_uses(
            original.descriptor.scope,
            {r.stream for r in original.report.source_records},
            deadline,
        )
        require_grants(worker, plan.scopes, self.grants, self.terms, required, runs)
        for group, scope in enumerate(plan.scopes):
            for i, stream in enumerate(STEAM):
                plan.route.validate_target(
                    worker, HISTORY + 1 + group * WIDTH + i, stream, scope=scope
                )

    def inspect(
        self, earlier: tuple[Report, ...], trace: Trace, at: datetime
    ) -> Inspection:
        s = self.plan.route.selection
        if s is None:
            raise PermissionError("Missing screening.")
        report = Report(
            s.rules,
            s.directory,
            s.review,
            s.approved_method,
            s.current_method,
            s.reviewed,
            at,
            trace,
            trace.key,
            self.inherited,
        )
        if self.inherited is not None:
            route = self.plan.route
            if len(earlier) != 1 or len(route.allocation.lanes) != 2:
                raise PermissionError("Wrong comparison lane.")
            prior = route.allocation.lanes[1].retained
            if prior is not None:
                prior.confirm(report, report.selected(route.inventory[1].plan, at))
        return Inspection(
            (*earlier, report), self.grants, self.terms, at, self.paid_history_expiry
        )


def proposal(state: Origin, result: Result) -> Proposal:
    """Bind both the full reconstruction and the exact journal mark."""
    r, strategy = result.report, result.strategy
    journal = state.journal
    root = journal.checkpoints[0].head
    pin = state.evidence.observed
    if (
        len(result.reports) != 1
        or r.checked != strategy.at
        or strategy.target_kind is not None
        or strategy.collection != state.destination.collection
        or strategy.proof != r.receipt
        or r.receipt != r.trace.key
    ):
        raise PermissionError("Different cited source evidence.")
    return Proposal(
        prior=root,
        checked=r.checked,
        scope=result.attestation(
            pin.seal, pin.ticket, root, state.paid.root.collection, state.paid.report
        ),
        receipt=r.receipt,
        review=Reviewed(r, strategy, "0" * 64).pin(pin, root),
        proof=reference_marks(state.destination, journal.ticket.binding, strategy.key)[
            1
        ][2],
    )


@dataclass(frozen=True, repr=False)
class CitedSources:
    reader: Reader
    expected: Decision
    materials: Comparisons[Plan | Deferred]

    def _plan(self, worker: Worker, state: Origin) -> Plan:
        plan = self.materials.plan
        if isinstance(plan, Deferred):
            if state.evidence.observed != self.expected:
                raise PermissionError("Wrong reviewed origin.")
            return plan.resolve(worker, state, self.reader.archive)
        return plan

    def original(self, decision: Decision) -> Original:
        if decision != self.expected or self.reader.archive.key != self.reader.expected:
            raise PermissionError("Different original authority.")
        self.reader.archive.bind(decision, self.reader.bridge)
        return self.reader.archive.original

    def current(
        self,
        worker: Worker,
        head: Hash,
        route: Route,
        first: int,
        proof: Hash,
        *,
        state: Origin | None = None,
    ) -> bool:
        b = worker.bridge
        pin = self.expected
        gate = b.reference_gate
        b.current()
        if (
            b.custody is not self
            or gate is None
            or gate.auditor is not self.reader
            or gate.expected != pin
            or gate.approval != pin.key
            or b.registration != self.reader.bridge.registration
            or b.approval != self.reader.bridge.approval
            or b.permit is None
            or b.permit is not self.reader.bridge.permit
            or worker.ticket.lane != 1
            or worker.ticket.ticket != pin.ticket
            or worker.ticket.binding != pin.head
            or first < HISTORY
            or not proof
            or not head
        ):
            return False
        plan = self.materials.plan
        if isinstance(plan, Deferred):
            if (
                state is None
                or not state.journal.checkpoints
                or state.journal.checkpoints[0].head != head
                or self._plan(worker, state).route != route
            ):
                return False
        elif route != plan.route:
            return False
        route.subject(worker, first)
        if first != HISTORY:
            group = (first - HISTORY - 1) // WIDTH
            scopes = self.materials.plan.scopes
            if not 0 <= group < len(scopes) or proof != scopes[group].sha256:
                return False
        return b.clock() < min(worker.lease.until, worker.ticket.deadline, pin.expires)

    def _root(self, worker: Worker, state: Origin) -> tuple[Hash, Plan]:
        state.require_root()
        worker.bridge.current()
        j, plan = state.journal, self._plan(worker, state)
        root = j.checkpoints[0].head
        s, source = plan.route.selection, state.evidence.sources
        if (
            j.ticket != worker.ticket
            or j.head != worker.lease.head
            or state.evidence.observed != self.expected
            or source != self.reader.sources
            or (plan.route.allocation, plan.route.inventory, plan.route.ledger)
            != (source.order, source.live, source.ledger)
            or s is None
            or s.directory.key != state.evidence.current.directory
            or s.rules.cutoff != state.evidence.current.cutoff
            or len(plan.scopes) != len(self.materials.grants)
            or not self.current(
                worker, root, plan.route, HISTORY, plan.history.sha256, state=state
            )
            or not state.evidence.current.prior.now
            <= worker.bridge.clock()
            < state.until
        ):
            raise PermissionError("Changed reference source plan.")
        original = state.paid.report
        self.materials.require(
            worker, original, {state.paid.root.collection.run, source.live[0].plan.run}
        )
        return root, plan

    def plan(
        self, worker: Worker, state: Origin
    ) -> Plan | Literal["pending", "approved"]:
        root, plan = self._root(worker, state)
        if root != state.journal.head or len(state.journal.checkpoints) != 1:
            raise PermissionError("Comparison no longer open.")
        witness = Witness.read(worker, self.expected, "strategy", root)
        if witness is None:
            return plan
        return "pending" if witness.approved is None else "approved"

    def inspect(self, worker: Worker, state: Origin, trace: Trace) -> Inspection:
        if (
            self._root(worker, state)[0] != worker.lease.head
            or worker.native_receipts() != trace
        ):
            raise PermissionError("Different comparison trace.")
        return self.materials.inspect((), trace, worker.bridge.clock())

    def submit(self, worker: Worker, state: Origin, result: Result) -> None:
        root, _ = self._root(worker, state)
        if root != worker.lease.head or worker.native_receipts() != result.report.trace:
            raise PermissionError("Changed comparison before proposal.")
        submit(worker, self.expected, "strategy", proposal(state, result))

    def strategy(self, worker: Worker, state: Origin) -> Reviewed:
        root, plan = self._root(worker, state)
        sealed = state.evidence.sources.order.lanes[0].retained
        if sealed is not None:
            from .experiment_retained_sources import read, restore

            marks = state.journal.checkpoints
            if len(marks) < 2 or marks[1].prior != root:
                raise PermissionError("Missing retained strategy.")
            plan.route.validate_target(worker, HISTORY, "itad", history=plan.history)
            audit = self.materials.inspect((), sealed.report.trace, marks[1].recorded)
            frames = read(worker, state)
            reviewed = restore(
                state, frames, plan, audit, sealed, at=worker.bridge.clock()
            )
            if self._root(worker, state) != (root, plan):
                raise PermissionError("Retained approval changed during restoration.")
            return reviewed
        saved = Witness.read(worker, self.expected, "strategy", root)
        if saved is None or saved.approved is None:
            raise PermissionError("Missing independent comparison approval.")
        j = state.journal
        current = partial(self.current, state=state)
        trace = worker.native_receipts()
        audit = self.materials.inspect((), trace, saved.checked)
        lineage = Lineage((), state)
        collection, original = state.paid.root.collection, state.paid.report
        if len(j.checkpoints) == 1:
            if j.head != root or j.steps:
                raise PermissionError("Changed unsealed position.")
            pending = PendingReader(worker, plan.route, root, state.until, current)
            history, pairs = pending.comparisons(plan.history, plan.use, plan.scopes)
            result = _join(
                pending,
                collection,
                original,
                plan.scopes,
                history,
                pairs,
                trace,
                audit,
                lineage,
            )
        else:
            mark = j.checkpoints[1]
            if (
                mark.prior != root
                or mark.evidence != saved.proof
                or mark.recorded < saved.approved
            ):
                raise PermissionError("Different strategy checkpoint.")
            reader = SealedReader(
                worker, plan.route, mark, j.head, state.until, current
            )
            result = comparison(
                reader,
                j,
                state.evidence,
                collection,
                original,
                plan.scopes,
                audit,
                lineage,
            )
        if (
            proposal(state, result).values() != saved.values()
            or result.strategy.captured.histories[0].snapshot.request != plan.history
            or result.strategy.captured.histories[0].snapshot.use != plan.use
            or Witness.read(worker, self.expected, "strategy", root) != saved
            or self._root(worker, state) != (root, plan)
        ):
            raise PermissionError("Changed approved comparison.")
        return Reviewed(result.report, result.strategy, saved.review)
