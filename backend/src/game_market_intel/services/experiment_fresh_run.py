"""Run exactly one fresh research step on an independently reviewed ticket."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.quality_pair import (
    experiment_inventory as inv,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Entry
from game_market_intel.research_reports.quality_pair.experiment_preparation import Need
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.storage.persistence_errors import PersistenceUnavailableError

from .experiment_acquisition import Acquisition
from .experiment_bridge import Worker
from .experiment_confirmation import Confirmations
from .experiment_fresh_sources import Sources
from .experiment_linked_worker import confirmed, perform
from .experiment_native_reader import Reader
from .experiment_native_replay import FreshLane
from .experiment_native_request import Route
from .experiment_native_root import _assemble
from .experiment_native_strategy import Inspection, Lineage, Result, collect
from .experiment_reference_gate import REFERENCE_TTL
from .experiment_reference_inventory import OperatorInventory
from .experiment_snapshot import Snapshot
from .experiment_source_review import Phase, Proposal, Witness, submit
from .experiment_statement import independent
from .experiment_supervisor import Client, Status
from .experiment_timing import transaction
from .joint_game_evidence import JointCollectorResources
from .research_report_execution import ResearchReportSyncExecutor


@dataclass(repr=False)
class Run:
    sources: Sources
    worker: Worker
    snapshot: Snapshot
    executor: ResearchReportSyncExecutor
    resources: JointCollectorResources
    client: Client
    pending_seal: Witness | None = field(default=None, init=False)

    def check(self) -> None:
        self.sources.check(self.worker)
        b = self.worker.bridge
        if (
            b.policy.synthetic is not self.resources.synthetic
            or b.policy.synthetic != (self.resources.transport_factory is not None)
            or self.resources.igdb_credentials is not None
            or b.custody is not None
            or len(self.snapshot.slices) != self.worker.ticket.lane
            or any(
                part.ticket.lane != i
                or part.ticket.stopped is None
                or part.ticket.stopped > self.worker.ticket.opens
                for i, part in enumerate(self.snapshot.slices[:-1], start=1)
            )
            or tuple(part.head for part in self.snapshot.slices[:-1])
            != self.sources.previous
            or self.snapshot.slices[-1].ticket != self.worker.ticket
            or self.snapshot.slices[-1].head != self.worker.lease.head
        ):
            raise PermissionError("Different fresh execution scope.")

    def _current(
        self, w: Worker, head: Hash, route: Route, first: int, proof: Hash
    ) -> bool:
        return self.sources.current(w, head, route, first, proof)

    def _recheck(self, w: Worker) -> None:
        """Reobserve only between requests or before restoring a committed result."""
        s, b = self.sources, w.bridge
        s.check(w)
        # Keep the original refresh cadence even with a longer snapshot.
        at = b.clock()
        interval = timedelta(seconds=15)
        if at - s.evidence.current.prior.now < interval < s.until - at:
            return
        gate = b.reference_gate
        if (
            gate is None
            or b is not self.worker.bridge
            or w.ticket != self.worker.ticket
        ):
            raise PermissionError("Different fresh source worker.")
        Confirmations(b).active(s.evidence.observed.seal, w.ticket)
        snap = b.snapshot()
        statement = independent(b, snap)
        evidence = gate.auditor.read()
        prior = s.evidence.current.prior
        view = evidence.current.prior
        expected = replace(prior, now=view.now, until=view.until)
        current = replace(s.evidence.current, prior=expected)
        now = b.clock()
        if (
            snap != self.snapshot
            or gate._books(snap, statement, evidence, now) != s.journal
            or evidence != replace(s.evidence, current=current)
            or view.now.date() != prior.now.date()
            or not prior.now < view.now <= now < s.until
            or view.until > view.now + REFERENCE_TTL
        ):
            raise PermissionError("Fresh source review changed.")
        until = min(view.until, w.lease.until, w.ticket.deadline, gate.expected.expires)
        refreshed = replace(s, evidence=evidence, until=until)
        refreshed.admit(w)
        if min(s.until, until - timedelta(seconds=5)) <= b.clock():
            raise PermissionError("Insufficient time for another source operation.")
        self.sources = refreshed

    def _stage(self, phase: Phase, proposal: Proposal) -> Status:
        self.check()
        w = self.worker
        s = self.sources
        Confirmations(w.bridge).active(s.evidence.observed.seal, w.ticket)
        actual = w.trace() if phase == "collection" else s.physical(w)
        item = w.bridge.registration.citation if phase == "collection" else None
        if item is not None and (
            actual.receipts
            or Proposal.cited(item, w.ticket.binding, proposal.checked) != proposal
        ):
            raise PermissionError("Unexpected acquisition before citation.")
        if confirmed(w, w.lease.head) != s.journal or proposal.receipt != (
            item.receipt if item else actual.key
        ):
            raise PermissionError("Changed journal or transport before review.")
        self.check()
        posted = submit(w, s.evidence.observed, phase, proposal)
        if phase == "strategy" and isinstance(w.bridge.registration.seal_retry, str):
            self.pending_seal = posted
        return "wait"

    def seal_comparison(self, witness: Witness) -> Status:
        """A handoff can write only a strategy checkpoint for this parent."""
        j = self.sources.journal
        if (
            witness.approved is None
            or witness.prior != j.head
            or len(j.checkpoints) != 1
            or j.position != 2
            or j.steps
            or not isinstance(self.worker.bridge.registration.seal_retry, str)
        ):
            raise PermissionError("Different comparison seal.")
        return self._seal("strategy", witness)

    def _seal(self, phase: Phase, witness: Witness) -> Status:
        self.check()
        if witness.approved is None:
            return "wait"
        w, s = self.worker, self.sources
        prior = s.journal
        try:
            with transaction("seal_write"):
                head = w.seal_fresh(prior.head, phase, s)
            with transaction("seal_readback"):
                saved = confirmed(w, head)
        except (ConnectionError, TimeoutError, DBAPIError, PersistenceUnavailableError):
            # The receipt can be lost on either side of commit. Only an exact,
            # independently accounted checkpoint can resolve this attempt.
            if phase != "strategy" or not isinstance(
                w.bridge.registration.seal_retry, str
            ):
                raise
            with transaction("seal_readback"):
                self.check()
                observed = w.read()
                if (
                    observed.head == prior.head
                    or observed.steps != prior.steps
                    or observed.references != prior.references
                    or len(observed.checkpoints) != len(prior.checkpoints) + 1
                    or observed.checkpoints[-1].worker != w.agent
                    or observed.checkpoints[-1].generation != w.lease.fence
                ):
                    raise
                saved = confirmed(w, observed.head)
                if saved != observed:
                    raise
                self.check()
        if (
            len(saved.checkpoints) != len(prior.checkpoints) + 1
            or saved.checkpoints[:-1] != prior.checkpoints
            or saved.checkpoints[-1].kind != phase
            or saved.checkpoints[-1].prior != prior.head
            or saved.checkpoints[-1].evidence != witness.proof
            or saved.checkpoints[-1].content != witness.proof.encode("ascii")
        ):
            raise PermissionError("Unconfirmed source mark.")
        # Stop the client's advance loop at the confirmed handoff. In SC159
        # the model step requires another decision against the new head.
        reg = w.bridge.registration
        if (phase == "collection" and reg.dispatch_retry is not None) or (
            phase == "strategy" and isinstance(reg.seal_retry, str)
        ):
            return "wait"
        return "recorded"

    async def _collect(self) -> Status:
        s, w = self.sources, self.worker
        terms = s.plan.root
        run = Acquisition(
            w, w.lease.head, self.executor, self.resources, None, self._recheck
        )
        reader = Reader(run, s.route, self._current)
        pair, quote = await reader.root(terms.steam)
        self.worker = run.worker

        def offer() -> Status:
            self.check()
            current = self.worker
            s = self.sources
            plan = s.route.inventory[current.ticket.lane - 1].plan
            trace = current.trace()
            grants = terms.bind(plan, quote, trace)
            data = _assemble(reader, trace, terms.steam, pair, quote, grants)
            lane = s.lane(current, data)
            proposal = s.plan.proposal(lane, current.ticket, current.bridge.clock())
            return self._stage("collection", proposal)

        return await self.executor.run(offer)

    def _inherit(self, lane: FreshLane, root: Witness) -> Status:
        """Propose the retained comparison without a transport or new permits."""
        s, w = self.sources, self.worker
        original, materials = s.materials(w, lane, root)
        result = s.replay_pages(w, lane, original, materials, w.bridge.clock())
        return self._stage("strategy", s.offer(w, lane, original, result))

    async def _compare(self, lane: FreshLane, root: Witness) -> Status:
        s, w = self.sources, self.worker
        if w.bridge.registration.dispatch_retry is not None:
            raise PermissionError("Retained comparison cannot be acquired again.")
        original, materials = await self.executor.run(
            lambda: s.materials(w, lane, root)
        )
        run = Acquisition(
            w, w.lease.head, self.executor, self.resources, None, self._recheck
        )
        plan = materials.plan
        reader = Reader(run, plan.route, self._current, lane.prefix)

        def inspect(trace: Trace) -> Inspection:
            self.sources.check(run.worker)
            return materials.inspect(lane.earlier, trace, run.worker.bridge.clock())

        result = await collect(
            reader,
            lane.data,
            original,
            plan.history,
            plan.use,
            plan.scopes,
            inspect,
            lineage=Lineage(lane.earlier, None),
        )
        self.worker = run.worker
        return await self.executor.run(
            lambda: self._stage(
                "strategy", self.sources.offer(self.worker, lane, original, result)
            )
        )

    def _advance(self, lane: FreshLane, root: Witness | Entry) -> Status:
        s, w = self.sources, self.worker
        b = w.bridge
        j = s.journal
        pin = s.evidence.observed
        self.check()
        strategy: Result | None = None
        proof = None
        if len(j.checkpoints) >= 2:
            strategy = s.strategy(w, lane, root)
            proof = j.checkpoints[1].evidence

        def decide(approved: Hash | None) -> Action | Need | Checkpoint | Case:
            return lane.decide(
                j,
                b.policy,
                root=root.evidence if isinstance(root, Entry) else root.proof,
                result=strategy,
                strategy=proof,
                inventory=approved,
            )

        def freeze(
            need: Need, vote: inv.Approval, expected: Hash, at: datetime
        ) -> Checkpoint:
            if strategy is None:
                raise PermissionError("Missing signed comparison.")
            frozen = lane.registration.frozen if w.ticket.lane == 2 else None
            custody = strategy.strategy
            return inv._freeze(
                need,
                lane.data,
                custody.frozen_input(frozen) if frozen else custody,
                vote,
                expected=expected,
                batch=lane.registration.scope,
                at=at,
                deadline=lane.registration.order.closes,
                linked=True,
                inherited=len(j.references) == 3,
                frozen=frozen,
            )

        return perform(
            w,
            OperatorInventory(b, w.ticket, pin, sources=s.evidence.sources),
            self.client,
            self.snapshot,
            j,
            pin,
            s.until,
            self.check,
            decide,
            freeze,
        )

    async def step(
        self, *, collect_only: bool = False, require_witness: bool = False
    ) -> Status:
        s, w = self.sources, self.worker
        j = s.journal
        reg = w.bridge.registration
        reuse = isinstance(reg.dispatch_retry, str)
        if reuse and (
            j.ticket.lane != 2
            or reg.comparison is None
            or reg.citation is None
            or reg.effective_path(2)
        ):
            raise PermissionError("Invalid retained source authority.")
        pending = (
            reg.comparison is not None
            and j.ticket.lane == 2
            and len(j.checkpoints) == 1
            and j.position == 2
        )
        if reg.third is not None and (
            not reuse or len(j.checkpoints) < 2 or len(j.references) != 3
        ):
            raise PermissionError("Missing signed source references.")
        carry = pending and reuse
        comparison = pending and not carry
        if (
            (collect_only or require_witness) != comparison
            or (pending and j.steps)
            or (comparison and collect_only == require_witness)
        ):
            raise PermissionError("Invalid comparison handoff.")
        run = self.executor.run
        self.check()
        await run(lambda: s.admit(w))
        if not j.checkpoints:
            if j.steps or j.head != w.ticket.binding:
                raise PermissionError("Missing target checkpoint.")
            prior = await run(
                lambda: Witness.read(w, s.evidence.observed, "collection", j.head)
            )
            if prior is not None:
                return await run(lambda: self._seal("collection", prior))
            if item := w.bridge.registration.citation:
                return await run(
                    lambda: self._stage(
                        "collection",
                        Proposal.cited(item, w.ticket.binding, w.bridge.clock()),
                    )
                )
            return await self._collect()

        # The authenticated metadata read selects only the next step. A signed
        # inheritance gets its full target reconstruction inside seal_fresh,
        # under the final fence. Never reuse an earlier reconstruction there.
        def witness() -> Witness | None:
            return Witness.read(w, s.evidence.observed, "strategy", j.head)

        retained = await run(witness) if carry else None
        if retained is not None:
            if isinstance(reg.seal_retry, str):
                self.pending_seal = retained
                return "wait"
            return await run(lambda: self._seal("strategy", retained))

        lane, root = await run(lambda: s.target(w))
        if pending or (
            len(j.checkpoints) == 1
            and len(j.steps) == 2
            and j.steps[-1].state == "done"
        ):
            if isinstance(root, Entry):
                raise PermissionError("Cannot recollect signed sources.")
            saved = None if carry else await run(witness)
            if collect_only and saved is not None:
                raise PermissionError("Comparison was already proposed.")
            if require_witness and (saved is None or saved.approved is None):
                raise PermissionError("Missing independent comparison approval.")
            if saved is not None:
                return await run(lambda: self._seal("strategy", saved))
            if carry:
                return await run(lambda: self._inherit(lane, root))
            return await self._compare(lane, root)
        outcome = await run(lambda: self._advance(lane, root))
        # The next step is external acquisition. Yield after the confirmed
        # second answer so its observer can bind that head before any request.
        if outcome == "answered" and len(j.checkpoints) == 1 and j.position == 2:
            return "wait"
        return outcome
