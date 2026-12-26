"""One independently authorized transition of a durable evaluation ticket.

The host owns registration, explicit per-lane admission, identity and clock.
A worker cannot enter another lane or infer consent from possession of a job.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Literal, Protocol

from game_market_intel.research_reports.quality_pair import (
    experiment_inventory as scoring,
)
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    Root,
    Strategic,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    DispatchPanel,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Lookup
from game_market_intel.services import experiment_transmission as transmission
from game_market_intel.services.experiment_acquisition import Acquisition, Custodian
from game_market_intel.services.experiment_bridge import Bridge, Worker
from game_market_intel.services.experiment_comparison import Rights, compare
from game_market_intel.services.experiment_panel import Reviewed
from game_market_intel.services.experiment_panel_wire import BlindBudget, BlindResponses
from game_market_intel.services.experiment_sequence import (
    Admission,
    Blocked,
    State,
    Statement,
)
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)


class Sources(Custodian, Rights, Protocol):
    """Available only on a currently authorized research ticket."""


class Witness(Protocol):
    def matches(self, bridge: Bridge, isolated: bool) -> bool: ...
    def sources(self, state: State) -> Sources: ...
    def statement(self, snapshot: Snapshot) -> Statement: ...
    def authorize(self, state: State) -> None: ...
    def inventory(
        self, root: Root, strategy: Strategic, data: Prepared, head: str
    ) -> Checkpoint: ...
    def approved(self, root: Root, head: str) -> str: ...


type Status = Literal[
    "recorded",
    "wait",
    "answered",
    "pending",
    "unknown",
    "failed",
    "invalid",
    "closed",
    "admission",
    "complete",
]
type Client = Callable[[], AbstractContextManager[transmission.Transport]]


def attempt(snapshot: Snapshot, action: Action, now: datetime) -> int | None:
    """Only a confirmed pending response permits a bounded retrieval."""
    op = action.proposal.operation
    events = tuple(e for e in snapshot.events if e.operation == op)
    if action.kind == "reserved" and not events:
        return 0
    if action.kind != "bound" or not events or action.proposal.slot > 23:
        raise ValueError("No new contact authorized.")
    event = events[-1]
    if (
        not event.pending
        or event.received is None
        or len(events) > 30
        or event.ordinal + 1 != len(events)
        or event.head != action.head
        or now >= events[0].issued + timedelta(seconds=240)
    ):
        raise ValueError("Unknown, completed or expired contact.")
    if now < event.received + timedelta(seconds=2):
        return None
    return len(events)


def verify_inventories(state: State, witness: Witness) -> None:
    """Check independent approvals before admission as well as execution."""
    for journal in state.journals:
        if journal.ticket.lane and len(journal.checkpoints) >= 3:
            first, second, third = journal.checkpoints[:3]
            root = Root.model_validate_json(first.content)
            scoring.verify_saved(
                root,
                Strategic.model_validate_json(second.content),
                third,
                expected=witness.approved(root, third.prior),
            )


def dispatch(
    worker: Worker,
    client: Client,
    step: Action,
    index: int,
    *,
    panel: DispatchPanel | None,
    check: Callable[[], None],
    isolated: bool,
    observed_until: datetime | None = None,
    dispatched: datetime | None = None,
    blind: BlindBudget | None = None,
) -> transmission.Outcome:
    """Use the same transport and lease-fenced commands for every model step."""
    if observed_until is not None:
        if (dispatched is not None) != bool(index):
            raise PermissionError("Missing or unexpected creation time.")
        window = transmission.ContactWindow(
            worker.bridge.clock(),
            observed_until,
            worker.lease.until,
            worker.ticket.deadline,
            dispatched,
            blind,
        )
        window.require(worker.bridge.clock(), observed_until)
        worker = replace(worker, window=window)
        check()
        # The identical final authorization must fit the five-second
        # confirmation fence, including commit and return from the server.
        elapsed = worker.bridge.clock() - window.started
        if not timedelta(0) <= elapsed < timedelta(seconds=4):
            raise PermissionError("Authorization too slow for final confirmation.")
    else:
        check()
    with client() as transport:
        live = BlindResponses if blind is not None else transmission.Responses
        if (
            type(isolated) is not bool
            or (blind is not None and (panel is None or index or not observed_until))
            or (not isolated and not isinstance(transport, live))
            or (
                isolated
                and isinstance(transport, (transmission.Responses, BlindResponses))
            )
        ):
            raise ValueError("Wrong model transport.")
        return transmission.run(
            worker,
            transport,
            step,
            index,
            worker.bridge.policy,
            panel=panel,
            authorize=check,
            clock=worker.bridge.clock,
            blind=blind,
        )


@dataclass(repr=False)
class Supervisor:
    """One step per lease in a normally admitted study."""

    bridge: Bridge
    executor: ResearchReportSyncExecutor
    resources: JointCollectorResources
    witness: Witness
    client: Client
    isolated: bool = False
    worker: Worker | None = field(default=None, init=False)
    _busy: bool = field(default=False, init=False)
    _stopped: bool = field(default=False, init=False)

    def read(self) -> tuple[Snapshot, State]:
        b = self.bridge
        if (
            type(self.isolated) is not bool
            or self.witness.matches(b, self.isolated) is not True
            or self.resources.synthetic is not self.isolated
            or (self.resources.transport_factory is not None) != self.isolated
        ):
            raise ValueError("Different execution environment.")
        snapshot = b.snapshot()
        state = snapshot.reconstruct(
            b.registration,
            self.witness.statement(snapshot),
            b.policy,
            b.approval.reviewers,
            withdrawn=False,
            synthetic=self.isolated,
        )
        verify_inventories(state, self.witness)
        return snapshot, state

    async def step(
        self, *, verify: Callable[[Snapshot, State], None] | None = None
    ) -> Status:
        """Stop on ambiguity. The host must inspect a new snapshot after any failure."""
        if self._busy or self._stopped:
            raise ValueError("Worker is occupied or stopped.")
        self._busy = True
        self._stopped = True
        try:
            outcome = await self._advance(verify)
            self._stopped = outcome not in {"recorded", "answered", "pending", "wait"}
            return outcome
        finally:
            self._busy = False

    async def _advance(
        self, verify: Callable[[Snapshot, State], None] | None
    ) -> Status:
        execute = self.executor.run
        snap, state = await execute(self.read)
        if verify is not None:
            verify(snap, state)
        step = state.next_step
        if isinstance(step, Reviewed):
            return "complete"
        if isinstance(step, Admission):
            return "admission"
        if isinstance(step, Blocked):
            return "closed"
        journal = state.journals[-1]
        ticket = journal.ticket
        if ticket.stopped is not None or step.head != journal.head:
            return "closed"
        if isinstance(step, Action) and step.kind in ("failed", "unknown"):
            return "unknown" if step.kind == "unknown" else "failed"

        def check() -> None:
            self.bridge.current()
            self.witness.authorize(state)
            if not ticket.opens <= self.bridge.clock() < ticket.deadline:
                raise ValueError("Ticket outside the approved window.")

        await execute(check)
        index = 0
        if isinstance(step, Action) and step.kind in ("bound", "reserved"):
            ordinal = attempt(snap, step, self.bridge.clock())
            if ordinal is None:
                return "wait"
            index = ordinal

        prior = self.worker
        if prior is not None and prior.ticket != ticket:
            raise ValueError("New ticket requires independent admission.")
        if prior is None or prior.lease.until <= self.bridge.clock():
            worker = await execute(lambda: self.bridge.claim(ticket, journal.head))
        else:
            worker = await execute(lambda: prior.renew(journal.head))
        self.worker = worker
        await execute(check)
        if isinstance(step, Action):
            if step.kind in ("prepare", "skip"):
                await execute(lambda: worker.prepare(step))
                return "recorded"

            return await execute(
                lambda: dispatch(
                    worker,
                    self.client,
                    step,
                    index,
                    panel=state.panel,
                    check=check,
                    isolated=self.isolated,
                )
            )

        if isinstance(step, Need):
            mark = await self._collect(state, journal, step, worker)
        else:
            mark = step
        await execute(check)
        current = self.worker
        await execute(lambda: current.checkpoint(mark))
        return "closed" if mark.kind in ("pair", "review") else "recorded"

    async def _collect(
        self, state: State, journal: Journal, step: Need, worker: Worker
    ) -> Checkpoint:
        sources = await self.executor.run(lambda: self.witness.sources(state))
        runner = Acquisition(worker, step.head, self.executor, self.resources, sources)
        if step.kind == "collection" and isinstance(step.source, Lookup):
            result = await runner.root(step.source, state.selections)
            self.worker = runner.worker
            return Checkpoint(
                "collection", step.head, result.key, result.model_dump_json().encode()
            )
        root = Root.model_validate_json(journal.checkpoints[0].content)
        if step.kind == "strategy":
            supplement = await compare(runner, step, root, state.selections, sources)
            self.worker = runner.worker
            return Checkpoint(
                "strategy",
                step.head,
                supplement.key,
                supplement.model_dump_json().encode(),
            )
        if step.kind != "inventory" or not isinstance(step.source, Prepared):
            raise ValueError("Unknown input requirement.")
        strategy = Strategic.model_validate_json(journal.checkpoints[1].content)
        data = step.source
        return await self.executor.run(
            lambda: self.witness.inventory(root, strategy, data, step.head)
        )
