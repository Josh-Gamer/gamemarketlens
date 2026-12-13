"""One bounded study command per authenticated request.

Only the ticket's short worker lease survives a successful step in this
adapter. It holds no account cookie, credentials, material or model client.
Durable state belongs to the journal. If an outcome is uncertain read it
back, let any abandoned lease expire, and never replay that command here.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from threading import Lock
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair.experiment_preparation import Need
from game_market_intel.research_reports.quality_pair.experiment_progress import Action
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_bridge import Lease, Worker
from game_market_intel.services.experiment_deployment import Study
from game_market_intel.services.experiment_panel import Reviewed
from game_market_intel.services.experiment_sequence import Admission, Blocked, State
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_supervisor import Client, Status
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)
    experiment: Literal["controlled-pair-v1"]
    action: Literal["stage", "register", "read", "enter", "advance", "inventory"]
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
        if self.action in {"advance", "inventory"}:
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


@dataclass(frozen=True, repr=False)
class View:
    phase: Phase
    lane: int
    ticket: UUID | None
    cursor: Hash
    head: Hash | None
    contacts: int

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
        # A retrieval can progress without moving the journal head.
        # Include the last pending/received event as well as its ordinal.
        cursor = canonical_sha256(
            [
                "study-request-v1",
                state.registration.seal,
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
        if (
            self.phase != command.action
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


@dataclass(repr=False)
class Control:
    """Use on the host's synchronous worker thread, never the server event loop."""

    _gate: Lock = field(default_factory=Lock, init=False)
    _saved: _Continuation | None = field(default=None, init=False)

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
        if status in ("recorded", "answered", "pending", "wait") and supervisor.worker:
            worker = supervisor.worker
            self._saved = _Continuation(
                command.registration, ticket, worker.agent, worker.lease
            )
        return status
