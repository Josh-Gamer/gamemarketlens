"""Run the first paid-prefix lane of a bound deployment, one turn at a time.

Only the host can bind the independent channels. In particular, producing a
comparison proposal neither authorizes it nor advances the journal. A restart
can use a completed review only after re-reading it from independent custody.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Literal, Protocol
from uuid import UUID

from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    retained_marks,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse

from .experiment_acquisition import Acquisition
from .experiment_bridge import Bridge, Lease, Worker
from .experiment_confirmation import Confirmations
from .experiment_deployment import Study
from .experiment_linked_worker import Inventory, advance, confirmed
from .experiment_native import REQUIRED
from .experiment_native_reader import Reader
from .experiment_native_request import Route
from .experiment_native_strategy import Inspection, Lineage, Result, collect
from .experiment_origin import Custody, Origin
from .experiment_reference_gate import Gate, resumable
from .experiment_snapshot import Snapshot
from .experiment_statement import independent
from .experiment_supervisor import Client, Status
from .joint_game_evidence import JointCollectorResources
from .research_report_execution import ResearchReportSyncExecutor


@dataclass(frozen=True, repr=False)
class Plan:
    route: Route
    history: HistoryRequest
    use: HistoryUse
    scopes: tuple[JointScope, ...]


class Channel(Custody, Protocol):
    """A plan is returned only for a missing review with a known safe resume.

    An undecided proposal must wait for review. A failed or ambiguous read
    must raise, never imply a need to collect.
    """

    def plan(
        self, worker: Worker, state: Origin
    ) -> Plan | Literal["pending", "approved"]: ...
    def current(
        self,
        worker: Worker,
        head: Hash,
        route: Route,
        first: int,
        proof: Hash,
        *,
        state: Origin,
    ) -> bool: ...
    def inspect(self, worker: Worker, state: Origin, trace: Trace) -> Inspection: ...
    def submit(self, worker: Worker, state: Origin, proposal: Result) -> None: ...


@dataclass(repr=False)
class FirstLane:
    study: Study
    gate: Gate
    custody: Channel
    inventory: Inventory
    executor: ResearchReportSyncExecutor
    resources: JointCollectorResources
    client: Client
    worker: Worker | None = field(default=None, init=False)
    _busy: bool = field(default=False, init=False)
    _stopped: bool = field(default=False, init=False)
    _bridge: Bridge = field(init=False)
    inventory_state: Hash | Literal["waiting"] | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        b = self.study.bridge
        if b.custody is not None or b.reference_gate is not None:
            raise PermissionError("Already bound continuation.")
        self._bridge = replace(b, custody=self.custody, reference_gate=self.gate)
        self._check()

    def _check(self) -> None:
        b = self._bridge
        reg = b.registration
        link = reg.continuation
        pin = self.gate.expected
        resources = self.resources
        if (
            b.custody is not self.custody
            or b.reference_gate is not self.gate
            or b.permit is None
            or b.policy.synthetic is not False
            or self.study.roster.synthetic is not False
            or self.study.roster.registration != reg.seal
            or resources.synthetic is not False
            or resources.transport_factory is not None
            or resources.igdb_credentials is not None
            or set(resources.configured_streams) != set(REQUIRED)
            or not resources.itad_key
            or link is None
            or self.gate.approval != pin.key
            or (pin.seal, pin.owner, pin.release)
            != (reg.seal, reg.order.owner, reg.deployment)
            or (pin.old, pin.origin, pin.operations)
            != (link.original_seal, link.origin, link.operations)
            or (pin.ticket, pin.expires) != (link.ticket, link.until)
            or b.clock() >= pin.expires
        ):
            raise PermissionError(
                "Unrelated deployment, grant or execution environment."
            )
        b.current()

    def attach(self, agent: UUID, lease: Lease) -> None:
        """Only carry a live worker identity, never bindings from a prior request."""
        if self.worker is not None or self._busy or self._stopped:
            raise PermissionError("Worker already active.")
        _, journal, _ = self.position()
        if self._bridge.clock() >= lease.until or not agent.int:
            raise PermissionError("No matching lease.")
        self.worker = Worker(self._bridge, journal.ticket, agent, lease)

    def position(self) -> tuple[Snapshot, Journal, Trace]:
        """Read one active position without claiming it."""
        self._check()
        b = self._bridge
        snap = b.snapshot()
        independent(b, snap)
        if len(snap.slices) != 1:
            raise PermissionError("One first lane required.")
        lane = snap.slices[0]
        ticket = lane.ticket
        pin = self.gate.expected
        prior = self.worker
        if (
            ticket.lane != 1
            or ticket.stopped is not None
            or ticket.ticket != pin.ticket
            or ticket.binding != pin.head
            or (prior is not None and (prior.bridge is not b or prior.ticket != ticket))
        ):
            raise PermissionError("Unrelated or closed research ticket.")
        Confirmations(b).active(pin.seal, ticket)
        journal = Journal.read(
            b.registration.order,
            ticket,
            lane.entries,
            lane.records,
            head=lane.head,
            expected=b.registration.scope,
            policy=b.policy,
            registration=b.registration,
        )

        sources = b.source_trace(ticket, None)
        if len(journal.references) == 3 and sources.receipts:
            raise PermissionError("Unexpected live acquisition on a retained lane.")
        self.inventory_state = self._inventory_state(journal)
        self._check()
        return snap, journal, sources

    def _inventory_state(self, journal: Journal) -> Hash | Literal["waiting"] | None:
        """Claim a review lease without reading any retained body before signoff."""
        reg = self._bridge.registration
        link = reg.continuation
        marks = journal.checkpoints
        if not link or not link.draft or len(marks) != 2:
            return None
        ticket = journal.ticket
        pins = retained_marks(reg, ticket.binding)
        if (
            journal.steps
            or len(journal.references) != 3
            or journal.position != 3
            or marks[1].head != journal.head
            or marks[1].prior != marks[0].head
            or any(
                (m.kind, m.position, m.evidence, m.content)
                != (kind, pos, pin, pin.encode("ascii"))
                for m, kind, pos, pin in zip(
                    marks, ("collection", "strategy"), (0, 2), pins, strict=True
                )
            )
        ):
            raise PermissionError("Changed retained inventory head.")
        result = Confirmations(self._bridge).observed(
            reg.seal, ticket.ticket, ticket.binding, journal.head
        )
        return "waiting" if result is None else result[1]

    def _claim(
        self, verify: Callable[[Snapshot, Journal, Trace], None] | None
    ) -> tuple[Worker, Journal]:
        snap, lane, sources = self.position()
        ticket = lane.ticket
        before_review = self.inventory_state
        b = self._bridge
        prior = self.worker
        if verify is not None:
            verify(snap, lane, sources)
        if not resumable(snap, lane, sources):
            raise PermissionError("Unconfirmed contact or source.")
        worker = (
            b.claim(ticket, lane.head)
            if prior is None or prior.lease.until <= b.clock()
            else prior.renew(lane.head)
        )
        self.worker = worker
        self._check()
        observed, current, receipts = self.position()
        if (
            current != lane
            or self.inventory_state != before_review
            or worker.lease.head != current.head
            or sources != receipts
            or observed.events != snap.events
            or not resumable(observed, current, receipts)
        ):
            raise PermissionError("Study changed during claim.")
        if verify is not None:
            verify(observed, current, receipts)
        return worker, current

    def _cite(self, worker: Worker, before: Journal) -> Status:
        self._check()
        Confirmations(self._bridge).active(self.gate.expected.seal, worker.ticket)
        worker.args(before.head)
        kind: Literal["collection", "strategy"] = (
            "strategy" if before.checkpoints else "collection"
        )
        head = worker.cite(before.head, kind)
        after = confirmed(worker, head)
        if (
            after.steps
            or after.head != head
            or after.checkpoints[:-1] != before.checkpoints
            or len(after.checkpoints) != len(before.checkpoints) + 1
            or after.checkpoints[-1].kind != kind
            or after.checkpoints[-1].prior != before.head
        ):
            raise PermissionError("Missing independent source checkpoint.")
        return "recorded"

    async def _sources(self, worker: Worker, journal: Journal) -> Status:
        execute = self.executor.run
        head = journal.head
        pin = self.gate.expected
        state = await execute(lambda: Origin.read(worker, self.custody, head))
        state.require_root()
        if state.journal != journal:
            raise PermissionError("Changed source position.")

        def require(w: Worker) -> None:
            self._check()
            Confirmations(self._bridge).active(pin.seal, w.ticket)
            w.args(head)
            if (
                not state.evidence.current.prior.now
                <= self._bridge.clock()
                < state.until
            ):
                raise PermissionError("Expired custody decision.")

        await execute(lambda: require(worker))
        plan = await execute(lambda: self.custody.plan(worker, state))
        if plan == "pending":
            return "wait"
        if plan == "approved":
            # cite reconstructs and verifies a separate signed strategy.
            return await execute(lambda: self._cite(worker, journal))

        if not isinstance(plan, Plan):
            raise PermissionError("No independent plan or review.")

        def current(w: Worker, h: Hash, route: Route, first: int, proof: Hash) -> bool:
            if (
                w.bridge is not self._bridge
                or w.ticket != worker.ticket
                or h != head
                or route != plan.route
                or not state.evidence.current.prior.now
                <= w.bridge.clock()
                < state.until
            ):
                return False
            return (
                self.custody.current(w, h, route, first, proof, state=state) is True
                and w.bridge.clock() < state.until
            )

        run = Acquisition(worker, head, self.executor, self.resources, None)
        reader = Reader(run, plan.route, current)

        def inspect(trace: Trace) -> Inspection:
            reader.check(
                HISTORY, digest([plan.history.sha256, plan.use.model_dump(mode="json")])
            )
            require(run.worker)
            return self.custody.inspect(run.worker, state, trace)

        result = await collect(
            reader,
            state.paid.root.collection,
            state.paid.report,
            plan.history,
            plan.use,
            plan.scopes,
            inspect,
            lineage=Lineage((), state),
        )
        self.worker = run.worker

        def submit() -> None:
            self._check()
            run.worker.args(head)
            if (
                confirmed(run.worker, head) != journal
                or run.worker.native_receipts() != result.report.trace
                or self._bridge.clock() >= state.until
            ):
                raise PermissionError("Source approval expired or changed.")
            reader.check(
                HISTORY,
                result.pin(reader, state.paid.root.collection, state.paid.report),
            )
            require(run.worker)
            self.custody.submit(run.worker, state, result)

        # Staging does not itself constitute a review.
        await execute(submit)
        return "wait"

    async def step(
        self, *, verify: Callable[[Snapshot, Journal, Trace], None] | None = None
    ) -> Status:
        if self._busy or self._stopped:
            raise ValueError("Worker is occupied or stopped.")
        self._busy = self._stopped = True
        try:
            execute = self.executor.run
            worker, journal = await execute(lambda: self._claim(verify))
            if self.inventory_state == "waiting":
                worker.args(journal.head)
                outcome: Status = "wait"
            elif len(journal.checkpoints) >= 2:
                outcome = await execute(
                    lambda: advance(worker, self.inventory, self.client)
                )
            elif journal.steps:
                raise PermissionError(
                    "Missing source checkpoint before model position."
                )
            elif journal.checkpoints and len(journal.references) != 3:
                outcome = await self._sources(worker, journal)
            else:
                outcome = await execute(lambda: self._cite(worker, journal))
            self._stopped = outcome not in {"recorded", "answered", "pending", "wait"}
            return outcome
        finally:
            self._busy = False
