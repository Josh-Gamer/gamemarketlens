"""One bounded study command per authenticated request.

Only the ticket's short worker lease survives a successful step in this
adapter. It holds no account cookie, credentials, material or model client.
Durable state belongs to the journal. If an outcome is uncertain read it
back, let any abandoned lease expire, and never replay that command here.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime
from threading import Lock
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    PANEL_PROTOCOLS,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import Need
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.quality_pair.experiment_target import Lookup
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_bridge import Lease, Worker
from game_market_intel.services.experiment_confirmation import Confirmations
from game_market_intel.services.experiment_deployment import Study
from game_market_intel.services.experiment_fresh_run import Run
from game_market_intel.services.experiment_linked_supervisor import FirstLane
from game_market_intel.services.experiment_panel import Reviewed
from game_market_intel.services.experiment_panel_runtime import PanelRuntime
from game_market_intel.services.experiment_reference_gate import resumable
from game_market_intel.services.experiment_seal_handoff import finish
from game_market_intel.services.experiment_sequence import Admission, Blocked, State
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_source_review import Witness
from game_market_intel.services.experiment_statement import independent
from game_market_intel.services.experiment_successor import Position, Successor
from game_market_intel.services.experiment_supervisor import Client, Status
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)
    experiment: Literal["controlled-pair-v1"]
    action: Literal[
        "stage",
        "register",
        "read",
        "enter",
        "advance",
        "inventory",
        "release",
        "progress",
        "resume",
    ]
    registration: Hash
    lane: str | None = Field(default=None, pattern=r"^(0|[1-9]|[1-5][0-9]|6[0-4])$")
    permission: UUID | None = Field(default=None, repr=False)
    ticket: UUID | None = None
    expected: Hash | None = None

    @model_validator(mode="after")
    def shape(self) -> Self:
        keys = {"experiment", "action", "registration"}
        if self.action == "enter":
            keys.update(("ticket", "permission", "expected", "lane"))
        if self.action in {"advance", "inventory", "release", "progress", "resume"}:
            keys.update(("ticket", "expected"))
        if (
            self.model_fields_set != keys
            or any(getattr(self, k) is None for k in keys)
            or self.permission is not None
            and (not self.permission.int or self.permission == self.ticket)
            or self.ticket is not None
            and not self.ticket.int
        ):
            raise ValueError("Invalid study instruction.")
        return self


type Phase = Literal["enter", "advance", "inventory", "blocked", "complete"]


def comparison_queue(packet: Registration) -> bool:
    """The recovered dispatch inherits its comparison without a new source task."""
    return packet.comparison is not None and not isinstance(packet.dispatch_retry, str)


@dataclass(frozen=True, repr=False)
class View:
    phase: Phase
    lane: int
    ticket: UUID | None
    cursor: Hash
    head: Hash | None
    contacts: int
    planned: UUID | None = None
    review: Literal["prepare", "waiting"] | None = None
    collection: str | None = None
    panel: str | None = None

    @classmethod
    def current(cls, snapshot: Snapshot, state: State) -> Self:
        step = state.next_step
        journal = state.journals[-1] if state.journals else None
        ticket = journal.ticket if journal else None
        head = journal.head if journal else None
        phase: Phase
        if isinstance(step, Admission):
            lane = step.lane
            phase = "enter"
        else:
            if ticket is None:
                raise ValueError("Missing study ticket.")
            lane = ticket.lane
            if isinstance(step, Reviewed):
                phase = "complete"
            elif (
                isinstance(step, Blocked)
                or ticket.stopped is not None
                or any(contact.received is None for contact in snapshot.events)
                or isinstance(step, Action)
                and step.kind in ("failed", "unknown")
            ):
                phase = "blocked"
            elif isinstance(step, Need) and step.kind == "inventory":
                phase = "inventory"
            else:
                phase = "advance"
        return cls._cursor(snapshot, state.registration.seal, phase, lane, ticket, head)

    @classmethod
    def linked(
        cls,
        snapshot: Snapshot,
        journal: Journal,
        sources: Trace,
        seal: Hash,
        inventory: str | None = None,
    ) -> Self:
        """The original two records never appear as new operations."""
        ticket = journal.ticket
        if (
            len(snapshot.slices) != 1
            or ticket.lane != 1
            or ticket != snapshot.slices[0].ticket
            or journal.head != snapshot.slices[0].head
            or len(journal.references) not in (2, 3)
        ):
            raise PermissionError("Different referenced study position.")
        phase: Phase = "advance"
        if not resumable(snapshot, journal, sources):
            phase = "blocked"
        elif (
            len(journal.checkpoints) == 2
            and journal.position == 3
            and all(step.state == "done" for step in journal.steps)
        ):
            phase = "inventory"
        binding = canonical_sha256(["linked-cursor-v1", seal, sources.key])
        if inventory is not None:
            binding = canonical_sha256(["retained-review-v1", binding, inventory])
        return cls._cursor(snapshot, binding, phase, ticket.lane, ticket, journal.head)

    @staticmethod
    def _following_key(
        seal: Hash, head: Hash, receipt: Hash, decision: Hash, trace: Trace | None
    ) -> Hash:
        return canonical_sha256(
            [
                "successor-cursor-v1",
                seal,
                head,
                receipt,
                decision,
                trace.key if trace else None,
            ]
        )

    @classmethod
    def initial_panel(cls, lane: Successor, snap: Snapshot) -> Self:
        """Reconstruct the original explicit instruction, even after the mark."""
        study = lane.study
        grant = study.panel
        retained = lane.review.order.lanes[0].retained
        if grant is None or retained is None or len(snap.slices) != 3 or snap.events:
            raise PermissionError("Missing initial panel.")
        part = snap.slices[-1]
        t = part.ticket
        if (
            t.ticket != grant.ticket
            or t.lane
            or t.stopped is not None
            or t.deadline > grant.deadline
            or part.records
            or len(part.entries) > 1
            or any(e.kind != "panel" or e.evidence != t.binding for e in part.entries)
        ):
            raise PermissionError("Not an empty panel.")
        key = cls._following_key(
            grant.seal,
            snap.slices[0].head,
            retained.report.receipt,
            grant.projection,
            None,
        )
        return cls._cursor(snap, key, "advance", 0, t, t.binding)

    @classmethod
    def following(cls, state: Position, seal: Hash) -> Self:
        snap, j, trace = state.snapshot, state.journal, state.trace
        key = cls._following_key(
            seal,
            state.prior.head,
            state.prior.report.receipt,
            state.prior.decision,
            trace,
        )
        if j is None:
            last = snap.slices[-1]
            lane = 0 if state.second is not None and len(snap.slices) == 2 else 2
            return cls._cursor(snap, key, "enter", lane, last.ticket, last.head)
        phase: Phase = "advance"
        if state.vote is not None:
            return cls._cursor(snap, key, state.vote.phase(snap), 0, j.ticket, j.head)
        if state.second is not None:
            return cls._cursor(snap, key, "enter", 0, j.ticket, j.head)
        if not trace or not resumable(snap, j, trace):
            phase = "blocked"
        elif (
            len(j.checkpoints) == 2
            and j.position == 3
            and (j.steps or len(j.references) == 3)
            and all(step.state == "done" for step in j.steps)
        ):
            phase = "inventory"
        return cls._cursor(snap, key, phase, 2, j.ticket, j.head)

    @classmethod
    def _cursor(
        cls,
        snapshot: Snapshot,
        seal: Hash,
        phase: Phase,
        lane: int,
        ticket: Ticket | None,
        head: Hash | None,
    ) -> Self:
        # A retrieval can progress without moving the journal head.
        # Include the last pending/received event as well as its ordinal.
        cursor = canonical_sha256(
            [
                "study-request-v1",
                seal,
                phase,
                lane,
                ticket.model_dump(mode="json") if ticket else None,
                head,
                len(snapshot.events),
                snapshot.events[-1].model_dump(mode="json")
                if snapshot.events
                else None,
            ]
        )
        return cls(
            phase,
            lane,
            ticket.ticket if ticket else None,
            cursor,
            head,
            len(snapshot.events),
        )

    def require(self, command: Command) -> None:
        action = "resume" if self.collection == "resumable" else self.phase
        if (
            action != command.action
            or self.cursor != command.expected
            or (self.phase == "enter" and str(self.lane) != command.lane)
            or (self.phase != "enter" and self.ticket != command.ticket)
        ):
            raise PermissionError("Stale or unrelated instruction.")


@dataclass(frozen=True, repr=False)
class _Continuation:
    seal: Hash
    ticket: UUID
    agent: UUID
    lease: Lease
    references_only: bool = False


@dataclass(repr=False)
class Control:
    """Use on the host's synchronous worker thread, never the server event loop."""

    _gate: Lock = field(default_factory=Lock, init=False)
    _saved: _Continuation | None = field(default=None, init=False)
    _running: View | None = field(default=None, init=False)

    def collecting(self) -> bool:
        return self._running is not None

    def progress(self, study: Study, ticket: UUID, cursor: Hash) -> str:
        """Read one original request without acquiring or extending a worker."""
        bridge = study.bridge
        if not comparison_queue(bridge.registration):
            raise PermissionError("No independent comparison task.")
        result = bridge.apply("comparison_progress", ticket, cursor)
        if type(result) is not str or result not in {
            "ready",
            "running",
            "proposed",
            "approved",
            "sealed",
            "unknown",
            "resumable",
            "observing",
        }:
            raise PermissionError("Unconfirmed comparison status.")
        # Do not interrupt a live local worker between saving and proposing.
        active = self._running
        if (
            result in ("resumable", "observing")
            and active is not None
            and (active.ticket, active.cursor) == (ticket, cursor)
        ):
            return "running"
        return result

    def _comparison_view(self, study: Study, view: View) -> View:
        if view.ticket is None or view.head is None or view.lane != 2:
            raise PermissionError("No comparison head.")
        # Source receipts change the normal view cursor during collection.
        # Pin this single task to the original, immutable journal checkpoint.
        cursor = canonical_sha256(
            [
                "comparison-v1",
                study.bridge.registration.seal,
                str(view.ticket),
                view.head,
            ]
        )
        status = self.progress(study, view.ticket, cursor)
        if status == "sealed":
            raise PermissionError("Changed comparison head.")
        if view.phase != "advance":
            status = "unknown"
        if status == "approved":
            cursor = canonical_sha256(["comparison-seal-v1", cursor])
        return replace(
            view,
            cursor=cursor,
            phase="blocked" if status == "unknown" else "advance",
            collection=status,
        )

    def enroll(self, study: Study, command: Command) -> View | Status:
        """Open only the predeclared first ticket. There is no model client here."""
        bridge = study.bridge
        registration = bridge.registration
        grant = registration.continuation
        if (
            Command.model_validate_json(command.model_dump_json(exclude_unset=True))
            != command
            or command.registration != registration.seal
            or command.registration != bridge.approval.scope.seal
            or grant is None
            or bridge.permit is None
            or command.action not in ("stage", "register", "read", "enter")
            or not self._gate.acquire(blocking=False)
        ):
            raise PermissionError("Invalid continuation enrollment.")
        try:
            bridge.current()
            if command.action == "stage":
                study.stage()
                return "recorded"
            if command.action == "register":
                study.register()
                return "recorded"
            if grant.sealed is not None and command.action != "read":
                raise PermissionError("Only the independent sealed transfer can enter.")
            snapshot = bridge.snapshot()
            statement = independent(bridge, snapshot)
            if grant.sealed is not None:
                if snapshot.slices or snapshot.events or snapshot.ordinary:
                    raise PermissionError("Transfer state changed during registration.")
                # The client reads back immediately after register. Expose the
                # planned pointer only as blocked. No ticket or lease is issued.
                head = grant.sealed.binding(registration.seal)
                cursor = canonical_sha256(
                    ["pending-sealed-pair-v1", registration.seal, head]
                )
                bridge.current()
                return View("blocked", 1, grant.ticket, cursor, head, 0)
            if snapshot.slices or snapshot.events or snapshot.ordinary:
                # An entry acknowledgement may be lost. Recover only a pristine,
                # independently confirmed ticket. No claim or lease follows a read.
                if (
                    command.action != "read"
                    or len(snapshot.slices) != 1
                    or snapshot.events
                    or snapshot.ordinary
                ):
                    raise PermissionError(
                        "Existing ticket requires claim verification."
                    )
                part = snapshot.slices[0]
                ticket = part.ticket
                if (
                    ticket.ticket != grant.ticket
                    or ticket.lane != 1
                    or part.entries
                    or part.records
                    or part.head != ticket.binding
                    or ticket.binding
                    != Lookup.start(
                        registration.order,
                        registration.targets[0],
                        (),
                        expected=registration.scope,
                        owner=registration.order.owner,
                        at=ticket.opens,
                    ).key
                ):
                    raise PermissionError("Different pending claim.")
                Confirmations(bridge).active(registration.seal, ticket)
                return View._cursor(
                    snapshot, registration.seal, "blocked", 1, ticket, part.head
                )
            state = snapshot.reconstruct(
                registration,
                statement,
                bridge.policy,
                bridge.approval.reviewers,
                withdrawn=False,
                synthetic=study.roster.synthetic,
            )
            if state.next_step != Admission(1):
                raise PermissionError("No first ticket available.")
            ready = View.current(snapshot, state)
            bridge.current()
            if command.action == "read":
                return replace(ready, planned=grant.ticket)
            ready.require(command)
            if command.permission is None or command.ticket != grant.ticket:
                raise PermissionError("Missing permit or wrong first ticket.")
            bridge.enter(state, command.permission, grant.ticket)
            self._saved = None
            return "recorded"
        finally:
            self._gate.release()

    def linked(self, lane: FirstLane, command: Command) -> View | Status:
        """Execute one already bound lane under the same lock as fresh work."""
        if (
            Command.model_validate_json(command.model_dump_json(exclude_unset=True))
            != command
            or command.registration != lane.gate.expected.seal
            or command.action not in ("read", "advance", "inventory")
            or lane.worker is not None
            or not self._gate.acquire(blocking=False)
        ):
            raise PermissionError("Foreign or busy continuation.")
        try:
            seal = command.registration
            if command.action == "read":
                position = lane.position()
                view = View.linked(*position, seal, lane.inventory_state)
                if view.phase == "inventory" and lane.inventory_state == "waiting":
                    held = self._saved
                    if (
                        held
                        and held.seal == seal
                        and held.ticket == view.ticket
                        and held.lease.head == view.head
                    ):
                        return replace(view, review="waiting")
                    return replace(view, review="prepare")
                return view
            ticket = command.ticket
            if ticket is None or ticket != lane.gate.expected.ticket:
                raise PermissionError("Different continuation ticket.")
            prior = self._saved
            if (
                prior
                and prior.seal == seal
                and prior.ticket == ticket
                and lane.study.bridge.clock() < prior.lease.until
            ):
                lane.attach(prior.agent, prior.lease)

            def verify(snapshot: Snapshot, journal: Journal, sources: Trace) -> None:
                View.linked(
                    snapshot, journal, sources, seal, lane.inventory_state
                ).require(command)
                if (
                    lane.inventory_state == "waiting"
                    and self._saved is not None
                    and self._saved.seal == seal
                    and self._saved.ticket == ticket
                    and self._saved.lease.head == journal.head
                ):
                    raise PermissionError("Inventory review lease already held.")
                self._saved = None

            status = asyncio.run(lane.step(verify=verify))
            self._remember(status, lane.worker, seal, ticket)
            return status
        finally:
            self._gate.release()

    def _fresh_view(self, lane: Successor, state: Position, seal: Hash) -> View:
        view = View.following(state, seal)
        if view.phase != "inventory":
            return view
        journal = state.journal
        if (
            journal is None
            or journal.ticket.lane != 2
            or journal.references
            != journal.ticket.references(lane.study.bridge.registration)
            or journal.carried
            or journal.position != 3
            or any(step.state != "done" for step in journal.steps)
            or journal.head != state.snapshot.slices[-1].head
            or journal.ticket != state.snapshot.slices[-1].ticket
        ):
            raise PermissionError("Different fresh inventory head.")
        ticket = journal.ticket
        result = Confirmations(lane.study.bridge).observed(
            seal, ticket.ticket, ticket.binding, journal.head
        )
        cursor = canonical_sha256(
            ["fresh-review-v1", view.cursor, result[1] if result else None]
        )
        if result is not None:
            return replace(view, cursor=cursor)
        held = self._saved
        waiting = (
            held is not None
            and held.seal == seal
            and held.ticket == ticket.ticket
            and not held.references_only
            and held.lease.head == journal.head
            and lane.study.bridge.clock() < held.lease.until
        )
        return replace(view, cursor=cursor, review="waiting" if waiting else "prepare")

    def follow(
        self,
        lane: Successor,
        command: Command,
        resources: JointCollectorResources,
        client: Client,
        *,
        review_client: Client | None = None,
        panel: PanelRuntime | None = None,
        launch_until: datetime | None = None,
        handoff: Callable[[Run, Hash, Callable[[Worker | None], None]], None]
        | None = None,
        pickup_until: datetime | None = None,
        accepted: Callable[[], None] | None = None,
    ) -> View | Status | Literal["accepted", "recovering"]:
        """Require a new cursor, permission and lease for each later lane."""
        b = lane.study.bridge
        seal = command.registration
        linked = b.registration.order.rules.review_protocol in PANEL_PROTOCOLS
        if (
            Command.model_validate_json(command.model_dump_json(exclude_unset=True))
            != command
            or seal != b.registration.seal
            or linked != (panel is not None)
            or panel is not None
            and (
                lane.study.panel != panel.grant
                or panel.packet != b.registration
                or command.action not in ("read", "enter", "advance")
                or command.action != "read"
                and command.ticket != panel.grant.ticket
                or review_client is None
            )
            or command.action == "resume"
            and not comparison_queue(b.registration)
            or accepted is not None
            and (
                command.action != "advance"
                or not isinstance(b.registration.dispatch_retry, str)
            )
        ):
            raise PermissionError("Foreign second lane.")
        running = self._running
        if command.action == "read" and running is not None:
            return self._comparison_view(lane.study, running)
        # Never discard a committed pickup merely because a page is reading
        # progress. Only the cold claimant may wait, within the original signal.
        wait = 0.0
        if command.action == "resume" and pickup_until is not None:
            wait = max(0.0, (pickup_until - b.clock()).total_seconds())
        if not self._gate.acquire(timeout=wait):
            raise PermissionError("Busy second lane.")
        delegated = False
        try:
            if pickup_until is not None and b.clock() >= pickup_until:
                raise PermissionError("Comparison pickup expired.")
            if (
                panel is not None
                and panel.durable_launch is True
                and command.action == "advance"
            ):
                from .experiment_panel_launch import submit

                submit(panel, lane, command, launch_until)
                return "recovering"
            state = lane.position()
            view = self._fresh_view(lane, state, seal)
            journal = state.journal
            if (
                comparison_queue(b.registration)
                and journal is not None
                and journal.ticket.lane == 2
                and len(journal.checkpoints) == 1
                and journal.position == 2
            ):
                view = self._comparison_view(lane.study, view)
                if command.action != "read" and (
                    view.collection not in ("ready", "resumable", "approved")
                    or (view.collection != "approved" and handoff is None)
                ):
                    raise PermissionError("Comparison requires readback.")
            if panel is not None:
                if view.lane != 0:
                    raise PermissionError("R2 cannot open a research lane.")
                if state.vote is not None:
                    if journal is None or journal.ticket.ticket != panel.grant.ticket:
                        raise PermissionError("Unbound review ticket.")
                    panel_state: str = (
                        panel.queue.status(
                            b, journal.ticket.binding, journal.checkpoints[0].head
                        )
                        if journal.checkpoints
                        else "absent"
                    )
                    if panel.durable_launch is True and panel_state == "absent":
                        # A concurrent listener can move beyond the earlier read.
                        panel_state = panel.pending(b, journal.ticket.binding)
                    if panel_state == "absent" and view.phase == "advance":
                        view = replace(view, panel=panel_state)
                    elif panel_state == "sealed" and view.phase == "complete":
                        pass
                    elif panel_state in (
                        "accepted",
                        "inactive",
                        "reconcile",
                        "recovering",
                    ):
                        view = replace(view, phase="blocked", panel=panel_state)
                    else:
                        raise PermissionError("Different review state.")
            if command.action == "read":
                if view.phase == "enter" and view.lane == 2:
                    return replace(view, planned=lane.plan.ticket)
                if view.phase == "enter" and view.lane == 0 and panel is not None:
                    return replace(view, planned=panel.grant.ticket)
                return view
            view.require(command)
            if view.review == "waiting":
                raise PermissionError("Fresh review lease already held.")
            before = self._saved
            self._saved = None
            if view.phase == "enter":
                if command.permission is None or command.ticket is None:
                    raise PermissionError("No new permission.")
                if view.lane == 0:
                    lane.open_panel(state, command.permission, command.ticket)
                elif view.lane == 2 and command.ticket == lane.plan.ticket:
                    lane.enter(state, command.permission)
                else:
                    raise PermissionError("Wrong fresh ticket.")
                return "recorded"
            if state.journal is None or command.ticket != state.journal.ticket.ticket:
                raise PermissionError("Wrong fresh position.")
            ticket = state.journal.ticket
            held = None
            if (
                before
                and before.seal == seal
                and before.ticket == ticket.ticket
                and b.clock() < before.lease.until
            ):
                held = Worker(b, ticket, before.agent, before.lease)
            if state.vote is not None:
                gate = state.voting_gate
                if gate is None or ticket.lane != 0 or command.action != "advance":
                    raise PermissionError("No active review.")
                if panel is not None:
                    if view.panel != "absent" or review_client is None:
                        raise PermissionError("Panel already taken.")
                    # A lost HTTP reply can leave just the checkpoint. A new
                    # explicit instruction may only admit that same empty head.
                    if state.journal.checkpoints:
                        worker = b.claim(ticket, state.journal.head)
                    else:
                        step = state.vote.step
                        if not isinstance(step, Checkpoint) or step.kind != "panel":
                            raise PermissionError("No initial panel checkpoint.")
                        result, worker = state.vote.execute(
                            b, gate, state.snapshot, None, review_client
                        )
                        if result != "recorded":
                            raise PermissionError("Unconfirmed panel checkpoint.")
                    panel.admit(worker, worker.read())
                    return "accepted"
                result, worker = state.vote.execute(
                    b,
                    gate,
                    state.snapshot,
                    held,
                    review_client if review_client is not None else client,
                    accepted=accepted,
                )
                self._remember(result, worker, seal, ticket.ticket)
                return result
            if ticket.ticket != lane.plan.ticket:
                raise PermissionError("Wrong research ticket.")
            if view.collection == "resumable" and held is not None:
                raise PermissionError("Local worker is still active.")
            # A cold host may also recover a verified, already endorsed
            # proposal for explicit sealing. It shares the same one-shot
            # database guard, with a distinct cursor and no collection path.
            recover = view.collection == "resumable" or (
                view.collection == "approved" and held is None
            )
            if pickup_until is not None and b.clock() >= pickup_until:
                raise PermissionError("Comparison pickup elapsed before claim.")
            run = (
                lane.claim(state, None, resources, client, resume=view.cursor)
                if recover
                else lane.claim(state, held, resources, client)
            )
            if (
                b.registration.third is not None
                and not state.journal.checkpoints
                and ticket.lane == 2
            ):
                # Source references alone never reserve the personal review.
                run.check()
                run.sources.admit(run.worker)
                self._saved = _Continuation(
                    seal, ticket.ticket, run.worker.agent, run.worker.lease, True
                )
                if accepted is not None:
                    accepted()
                return "wait"
            if view.phase == "inventory":
                # No polling time or acquisition lease can stand in for the
                # dedicated review lease. Recheck sign-off after rotation.
                self._fresh_view(lane, state, seal).require(command)
                if view.review == "prepare":
                    run.check()
                    run.sources.admit(run.worker)
                    self._remember("wait", run.worker, seal, ticket.ticket)
                    return "wait"
            if view.collection in ("ready", "resumable"):
                if handoff is None:
                    raise PermissionError("Missing comparison worker.")

                def finished(active: Worker | None) -> None:
                    try:
                        self._remember("wait", active, seal, ticket.ticket)
                    finally:
                        self._running = None
                        self._gate.release()

                self._running = view
                handoff(run, view.cursor, finished)
                delegated = True
                return "accepted"
            if accepted is not None:
                # claim() committed and independently checked the ticket and
                # journal under the original cursor. Keep this single step
                # under the same lock, lease and live authorization.
                if run.worker.ticket != ticket or run.worker.lease.head != view.head:
                    raise PermissionError("Different accepted study position.")
                accepted()
            status = asyncio.run(
                run.step(require_witness=True)
                if view.collection == "approved"
                else run.step()
            )
            if (
                status == "wait"
                and isinstance(b.registration.seal_retry, str)
                and isinstance(run.pending_seal, Witness)
            ):
                # Hold the same request lock. No new command or model advance.
                run = finish(
                    lane,
                    run,
                    run.pending_seal,
                    remember=lambda active: self._remember(
                        "wait", active, seal, ticket.ticket
                    ),
                )
            self._remember(status, run.worker, seal, ticket.ticket)
            return status
        finally:
            if not delegated:
                self._running = None
                self._gate.release()

    def _remember(
        self, status: Status, worker: Worker | None, seal: Hash, ticket: UUID
    ) -> None:
        """Only retain the new lease after a confirmed transition or wait."""
        if status in ("recorded", "answered", "pending", "wait") and worker:
            self._saved = _Continuation(seal, ticket, worker.agent, worker.lease)

    def execute(
        self,
        study: Study,
        command: Command,
        *,
        resources: JointCollectorResources,
        client: Client,
    ) -> View | Status:
        if (
            Command.model_validate_json(command.model_dump_json(exclude_unset=True))
            != command
            or command.registration != study.bridge.approval.scope.seal
            or study.bridge.registration.continuation is not None
            or not self._gate.acquire(blocking=False)
        ):
            raise PermissionError("Foreign or busy deployment.")
        try:
            return self._execute(study, command, resources, client)
        finally:
            self._gate.release()

    def _execute(
        self,
        study: Study,
        command: Command,
        resources: JointCollectorResources,
        client: Client,
    ) -> View | Status:
        if command.action == "stage":
            study.stage()
            return "recorded"
        if command.action == "register":
            study.register()
            return "recorded"
        if command.action == "read":
            return View.current(*study.read())
        ticket = command.ticket
        if ticket is None:
            raise PermissionError("No execution ticket.")
        if command.action == "enter":
            ready = View.current(*study.read())
            ready.require(command)
            if command.permission is None:
                raise PermissionError("No independent permission.")
            study.enter(lane=ready.lane, permission=command.permission, ticket=ticket)
            self._saved = None
            return "recorded"

        supervisor = study.resume(
            ticket=ticket,
            executor=InlineResearchReportExecutor(),
            resources=resources,
            client=client,
        )
        prior = self._saved

        def verify(snapshot: Snapshot, state: State) -> None:
            View.current(snapshot, state).require(command)
            current = state.journals[-1].ticket
            if (
                prior
                and prior.seal == command.registration
                and prior.ticket == ticket
                and study.bridge.clock() < prior.lease.until
            ):
                supervisor.worker = Worker(
                    study.bridge, current, prior.agent, prior.lease
                )
            self._saved = None

        status = asyncio.run(supervisor.step(verify=verify))
        self._remember(status, supervisor.worker, command.registration, ticket)
        return status
