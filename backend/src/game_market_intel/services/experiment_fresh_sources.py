"""Reconstruct the later native target from its own lease and signed source marks."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
    ROOT,
    WIDTH,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_bridge import Worker
from .experiment_cited_sources import Comparisons, require_grants
from .experiment_fresh_plan import FreshPlan
from .experiment_linked_supervisor import Plan
from .experiment_material_recovery import comparison, fresh
from .experiment_native import STEAM, strategy_uses
from .experiment_native_capacity import Report
from .experiment_native_reader import PendingReader, SealedReader, inherited_comparison
from .experiment_native_replay import FreshLane, bind
from .experiment_native_request import Route
from .experiment_native_root import _assemble
from .experiment_native_strategy import Lineage, Result, _join
from .experiment_prefix_decision import SourceReview
from .experiment_projection_citation import original as check_original
from .experiment_reference_gate import Evidence
from .experiment_source_review import Phase, Proposal, Witness
from .experiment_timing import Phase as TimingPhase
from .experiment_timing import Timing, expiry_cause, margin, stop_cause


def _seal_margins(
    worker: Worker, source: datetime, evidence: Evidence, now: datetime | None = None
) -> None:
    """Report separate remaining durations. Never emit bindings or absolute times."""
    try:
        if now is None:
            now = worker.bridge.clock()
        limits: tuple[tuple[TimingPhase, datetime], ...] = (
            ("source_parent", source),
            ("source_lease", worker.lease.until),
            ("source_ticket", worker.ticket.deadline),
            ("source_authority", evidence.observed.expires),
            ("remaining_review", evidence.current.prior.until),
        )
        with Timing(HISTORY).turn():
            for phase, end in limits:
                margin(phase, (end - now).total_seconds(), insufficient=now >= end)
    except Exception:
        # This observer cannot authorize or veto a seal.
        pass


@dataclass(frozen=True, repr=False)
class Sources:
    plan: FreshPlan
    evidence: Evidence
    journal: Journal
    previous: tuple[Hash, ...]
    earlier: tuple[Report, ...]
    until: datetime

    @property
    def route(self) -> Route:
        s = self.evidence.sources
        return Route(
            s.order,
            s.live,
            s.ledger,
            self.evidence.observed.seal,
            self.plan.ticket,
            mapping=self.plan.mapping,
        )

    def check(self, w: Worker) -> None:
        b, t = w.bridge, w.ticket
        gate = b.reference_gate
        decision = self.evidence.observed
        view = self.evidence.current
        b.current()
        if (
            gate is None
            or gate.expected != decision
            or gate.approval != decision.key
            or b.permit is None
            or b.registration != view.suffix.target
            or t != self.journal.ticket
            or t.ticket != self.plan.ticket
            or t.lane != len(self.previous) + 1
            or t.lane < 2
            or b.registration.targets[t.lane - 1].sample != self.plan.sample
            or self.plan.history.synthetic != b.policy.synthetic
            or t.stopped is not None
            or self.journal.references != t.references(b.registration)
            or w.lease.head != self.journal.head
        ):
            raise PermissionError("No fresh source authority.")
        now = b.clock()
        if not view.prior.now <= now < self.until:
            stop_cause(
                "clock_reversal"
                if now < view.prior.now
                else expiry_cause(self.until, w.lease.until, t.deadline)
            )
            raise PermissionError("No fresh source authority.")
        if not self.until <= min(
            view.prior.until, decision.expires, t.deadline, w.lease.until
        ):
            raise PermissionError("No fresh source authority.")

    def admit(self, w: Worker) -> None:
        self.check(w)
        t, reg = w.ticket, w.bridge.registration
        s = self.evidence.sources
        if t.binding != bind(reg, self.previous, self.earlier, s, t.opens):
            raise PermissionError("Changed prior terminal delivery.")
        plan = self.plan
        current = s.live[t.lane - 1]
        target = current.plan
        if plan.paid_target_run is not None and (
            t.lane != 2
            or reg.third is None
            or reg.dispatch_retry is None
            or plan.paid_history_expiry is None
            or plan.paid_target_run.int == 0
            or plan.paid_target_run in {ref.run for ref in plan.grants}
        ):
            raise PermissionError("Unbound paid target run.")
        plan.root.check(target)
        if (reg.citation is None) != (plan.original_trace is None):
            raise PermissionError("Missing or unexpected historical metadata.")
        inherited = plan.comparison_trace
        prefix = reg.comparison
        if (prefix is None) != (inherited is None) or (
            prefix is not None
            and (
                inherited is None
                or inherited.key != prefix.receipt
                or inherited.key != s.order.lanes[t.lane - 1].comparison_receipt
                or not set(prefix.permits) <= current.permits
            )
        ):
            raise PermissionError("Missing or unrelated comparison receipts.")
        if plan.original_trace is not None:
            check_original(
                reg,
                t,
                plan.original_trace,
                current.permits,
                retained=s.order.lanes[t.lane - 1].retained,
            )
        if (
            len(plan.scopes) != s.order.lanes[t.lane - 1].references
            or not plan.history.collection
            or not plan.history.storage
            or not plan.history.model_metrics
            or not plan.history.display
            or not plan.history.export
            or plan.history.expires_at <= target.closes
            or plan.history.retention_until is not None
            and plan.history.retention_until <= target.closes
        ):
            raise PermissionError("Unavailable comparison or price permission.")
        uses = strategy_uses(plan.root.steam, set(STEAM), target.closes)
        uses.add(("itad", plan.root.price_use.version))
        require_grants(
            w, plan.scopes, plan.grants, plan.terms, uses, {x.plan.run for x in s.live}
        )
        check = self.route.validate_target if reg.dispatch_retry else self.route.proof
        for n, stream in enumerate(self.plan.root.steam.requested_streams):
            check(w, ROOT[0] + n, stream, scope=self.plan.root.steam)
        price = s.order.lanes[t.lane - 1].path[WIDTH]
        check(w, price, "itad", steam=reg.targets[t.lane - 1].steam)

    def current(
        self, w: Worker, head: Hash, route: Route, first: int, proof: Hash
    ) -> bool:
        self.check(w)
        if not proof or not head:
            return False
        route.subject(w, first)
        if first < HISTORY:
            return head == w.ticket.binding and route == self.route
        if first == HISTORY:
            return True
        n = (first - HISTORY - 1) // WIDTH
        return 0 <= n < len(self.plan.scopes) and proof == self.plan.scopes[n].sha256

    def approved(self, w: Worker, phase: Phase) -> Witness:
        self.check(w)
        index = int(phase == "strategy")
        marks = self.journal.checkpoints
        head = marks[index].prior if index < len(marks) else self.journal.head
        if len(marks) < index:
            raise PermissionError("No approved target.")
        saved = Witness.read(w, self.evidence.observed, phase, head)
        if saved is None or saved.approved is None:
            raise PermissionError("Independent endorsement required.")
        if index < len(marks):
            mark = marks[index]
            if (
                mark.kind != phase
                or mark.recorded < saved.approved
                or mark.evidence != saved.proof
                or mark.content != saved.proof.encode("ascii")
            ):
                raise PermissionError("Different signed source mark.")
        return saved

    def lane(self, w: Worker, data: Collection) -> FreshLane:
        s = self.evidence.sources
        states = list(s.live)
        i = w.ticket.lane - 1
        states[i] = replace(states[i], generated=data.generated)
        return FreshLane(
            w.bridge.registration,
            self.previous,
            self.earlier,
            SourceReview(s.order, tuple(states), s.ledger),
            data,
            w.trace(),
        )

    def target(self, w: Worker) -> tuple[FreshLane, Witness | Entry]:
        self.admit(w)
        terms, j = self.plan.root, self.journal
        saved: Witness | Entry
        if w.bridge.registration.third is not None:
            j.draft_completion(w.bridge.registration)
            saved = j.checkpoints[0]
        else:
            saved = self.approved(w, "collection")
        if not j.checkpoints:
            if j.steps or j.head != w.ticket.binding:
                raise PermissionError("Late target.")
            pending = PendingReader(w, self.route, j.head, self.until, self.current)
            pair, quote = pending.root(terms.steam)
            trace = w.trace()
            grant = terms.bind(
                self.route.inventory[w.ticket.lane - 1].plan, quote, trace
            )
            data = _assemble(pending, trace, terms.steam, pair, quote, grant)
            lane = self.lane(w, data)
        else:
            reader = SealedReader(
                w, self.route, j.checkpoints[0], j.head, self.until, self.current
            )
            lane = fresh(
                reader,
                j,
                self.evidence,
                terms.steam,
                terms,
                self.previous,
                self.earlier,
                original_trace=self.plan.original_trace,
                comparison_trace=self.plan.comparison_trace,
                paid_target_run=self.plan.paid_target_run,
            )
        if isinstance(saved, Witness):
            offer = self.plan.proposal(lane, w.ticket, saved.checked)
            if (
                offer.values() != saved.values()
                or self.approved(w, "collection") != saved
            ):
                raise PermissionError("Changed target proposal.")
        # Once the actual target is known, reject any invalid selection,
        # history window or scoped rights before even the first reservation.
        comparisons = self.plan.comparisons(lane, w.ticket, saved, w.bridge.clock())
        plan = comparisons.plan
        check = (
            plan.route.validate_target
            if lane.registration.dispatch_retry
            else plan.route.proof
        )
        check(w, HISTORY, "itad", history=plan.history)
        for group, scope in enumerate(plan.scopes):
            for i, stream in enumerate(STEAM):
                check(w, HISTORY + 1 + group * WIDTH + i, stream, scope=scope)
        self.check(w)
        return lane, saved

    def materials(
        self, w: Worker, lane: FreshLane, root: Witness | Entry
    ) -> tuple[JointReportExport, Comparisons[Plan]]:
        self.check(w)
        j = self.journal
        if not j.checkpoints or j.position < 2:
            raise PermissionError("Incomplete upstream.")
        source = lane.original(j, w.bridge.policy, [])
        if isinstance(source, Action):
            raise PermissionError("Missing upstream response.")
        materials = self.plan.comparisons(lane, w.ticket, root, w.bridge.clock())
        materials.require(w, source, {s.plan.run for s in lane.sources.live})
        return source, materials

    def physical(self, w: Worker) -> Trace:
        """A new citation has no current calls. Never merge the two books."""
        actual = w.native_receipts()
        if w.bridge.registration.dispatch_retry is None:
            return actual
        prior = self.evidence.sources.order.lanes[w.ticket.lane - 1].retained
        if w.ticket.lane != 2 or prior is None or actual.receipts:
            raise PermissionError("Missing or duplicated retained source group.")
        return prior.report.trace

    def offer(
        self, w: Worker, lane: FreshLane, original: JointReportExport, result: Result
    ) -> Proposal:
        self.check(w)
        marks = self.journal.checkpoints
        head = self.journal.head if len(marks) == 1 else marks[1].prior
        proof = result.attestation(
            lane.registration.seal, w.ticket.ticket, head, lane.data, original
        )
        if (
            result.reports[:-1] != self.earlier
            or result.report.trace != self.physical(w)
            or result.report.checked != result.strategy.at
            or result.strategy.target_kind != "fresh"
            or result.report.receipt != result.report.trace.key
        ):
            raise PermissionError("Changed comparison receipts.")
        return Proposal(
            prior=head,
            checked=result.strategy.at,
            scope=lane.data.key,
            receipt=result.report.receipt,
            review=digest(["fresh-strategy-v1", result.strategy.key, proof]),
            proof=proof,
        )

    def replay_pages(
        self,
        w: Worker,
        lane: FreshLane,
        original: JointReportExport,
        materials: Comparisons[Plan],
        checked: datetime,
    ) -> Result:
        """Bind the existing group to the current screening, rights and ticket."""
        self.check(w)
        j = self.journal
        plan = materials.plan
        if (
            not j.checkpoints
            or w.bridge.registration.dispatch_retry is None
            or lane.prefix is None
            or (len(j.checkpoints) == 1 and j.position != 2)
        ):
            raise PermissionError("Wrong source history.")
        reader: PendingReader | SealedReader
        if len(j.checkpoints) == 1:
            reader = PendingReader(
                w, plan.route, j.head, self.until, self.current, lane.prefix
            )
        else:
            reader = SealedReader(
                w, plan.route, j.checkpoints[1], j.head, self.until, self.current
            )
        trace = self.physical(w)
        history, pairs = inherited_comparison(
            reader, lane.prefix, plan.history, plan.use, plan.scopes
        )
        result = _join(
            reader,
            lane.data,
            original,
            plan.scopes,
            history,
            pairs,
            trace,
            materials.inspect(self.earlier, trace, checked),
            Lineage(self.earlier, None),
        )
        self.check(w)
        return result

    def strategy(self, w: Worker, lane: FreshLane, root: Witness | Entry) -> Result:
        j = self.journal
        pin = w.bridge.registration.third
        if pin is not None:
            j.draft_completion(w.bridge.registration)
            if root != j.checkpoints[0]:
                raise PermissionError("Changed target reference.")
            original, materials = self.materials(w, lane, root)
            plan = materials.plan
            result = self.replay_pages(
                w, lane, original, materials, j.checkpoints[1].recorded
            )
            item = result.strategy.captured.histories[0].snapshot
            if (
                result.report.receipt != pin.receipt
                or result.strategy.at != pin.checked
                or item.request != plan.history
                or item.use != plan.use
            ):
                raise PermissionError("Changed signed comparison.")
            return result
        saved = self.approved(w, "strategy")
        original, materials = self.materials(w, lane, root)
        plan = materials.plan
        if w.bridge.registration.dispatch_retry is not None:
            result = self.replay_pages(w, lane, original, materials, saved.checked)
        else:
            trace = self.physical(w)
            audit = materials.inspect(self.earlier, trace, saved.checked)
            lineage = Lineage(self.earlier, None)
            if len(j.checkpoints) == 1:
                if j.position != 2:
                    raise PermissionError("Late comparison.")
                pending = PendingReader(
                    w, plan.route, j.head, self.until, self.current, lane.prefix
                )
                history, pairs = pending.comparisons(
                    plan.history, plan.use, plan.scopes
                )
                result = _join(
                    pending,
                    lane.data,
                    original,
                    plan.scopes,
                    history,
                    pairs,
                    trace,
                    audit,
                    lineage,
                )
            else:
                reader = SealedReader(
                    w, plan.route, j.checkpoints[1], j.head, self.until, self.current
                )
                result = comparison(
                    reader,
                    j,
                    self.evidence,
                    lane.data,
                    original,
                    plan.scopes,
                    audit,
                    lineage,
                    lane.prefix,
                    current_use=plan.use,
                )
        item = result.strategy.captured.histories[0].snapshot
        if (
            self.offer(w, lane, original, result).values() != saved.values()
            or item.request != plan.history
            or item.use != plan.use
            or self.approved(w, "strategy") != saved
        ):
            raise PermissionError("Unconfirmed comparison.")
        self.check(w)
        return result

    def _seal_scope(self, until: datetime) -> Sources:
        return replace(self, until=min(self.until, until))

    def propose(
        self, worker: Worker, head: Hash, kind: Phase
    ) -> tuple[Checkpoint, datetime]:
        j = self.journal
        if head != j.head or len(j.checkpoints) != int(kind == "strategy"):
            raise PermissionError("Unexpected source phase.")
        reg = worker.bridge.registration
        if reg.third is not None:
            raise PermissionError("Settled sources cannot be proposed again.")
        if kind == "collection" and (item := reg.citation) is not None:
            self.admit(worker)
            review = self.approved(worker, kind)
            proposal = Proposal.cited(item, head, review.checked)
            if (
                review.values() != proposal.values()
                or review.inventory != item.inventory
                or worker.trace().receipts
            ):
                raise PermissionError(
                    "Wrong retained proposal or duplicated transport."
                )
            until = min(
                self.until,
                review.checked + timedelta(seconds=reg.acquisition_seconds),
            )
            self.check(worker)
            if worker.bridge.clock() >= until:
                raise PermissionError("Expired reference.")
            proof = item.proof
            return Checkpoint(kind, head, proof, proof.encode("ascii")), until
        retained = kind == "strategy" and reg.dispatch_retry is not None
        scoped = self
        if retained:
            review = self.approved(worker, kind)
            first = review.checked
            if worker.trace(strategy=True).receipts:
                raise PermissionError("New comparison acquisition is forbidden.")
            deadline = first + timedelta(seconds=reg.comparison_seal_seconds)
            at = worker.bridge.clock()
            _seal_margins(worker, deadline, self.evidence, at)
            if at >= min(self.until, deadline):
                raise PermissionError("Expired comparison before reconstruction.")
            # Bind both historical readers and their current() callbacks to
            # the approved proposal's original limit, including target work.
            scoped = self._seal_scope(deadline)
            until = scoped.until
        else:
            lane, root = self.target(worker)
            trace = worker.trace(strategy=kind == "strategy")
            first = trace.receipts[0].issued
            deadline = first + timedelta(seconds=lane.registration.acquisition_seconds)
            until = min(self.until, deadline)
            at = worker.bridge.clock()
        try:
            if retained:
                lane, root = scoped.target(worker)
            if kind == "collection":
                mark = lane.root(
                    worker.ticket, at, synthetic=worker.bridge.policy.synthetic
                )
            else:
                if isinstance(root, Entry):
                    raise PermissionError("No new comparison endorsement.")
                result = scoped.strategy(worker, lane, root)
                step = lane.decide(
                    j,
                    worker.bridge.policy,
                    root=root.proof,
                    result=result,
                    strategy=scoped.approved(worker, "strategy").proof,
                )
                if not isinstance(step, Checkpoint) or step.kind != kind:
                    raise PermissionError("Wrong strategy mark.")
                mark = step
        except Exception:
            if retained:
                _seal_margins(worker, deadline, self.evidence)
            raise
        self.check(worker)
        if mark.head != head:
            raise PermissionError("Different source checkpoint parent.")
        now = worker.bridge.clock()
        if now >= until:
            if retained:
                _seal_margins(worker, deadline, self.evidence, now)
            raise PermissionError("Expired source authority.")
        return mark, until
