"""Decode the closed SC128 lookup view against a separately reviewed manifest."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, StrictBool, StrictInt

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_archive_grant import ArchivedGrant
from game_market_intel.services.experiment_authentication import (
    Event,
    Journal,
    Phase,
    is_request,
)
from game_market_intel.services.experiment_lookup import Release
from game_market_intel.services.experiment_token_custody import Scope
from game_market_intel.services.experiment_turn import (
    Assignment,
    Control,
    Seal,
    Snapshot,
)

type CustodyStage = Literal[
    "receiving",
    "sealed",
    "unavailable",
    "recovering",
    "claim",
    "revoked",
    "uncertain",
    "destroyed",
]


def seal_proof(scope: str, at: datetime, worker: str, commitment: str) -> str:
    return digest(["lookup-seal-v1", scope, at.isoformat(), worker, commitment])


class Order(Frozen):
    request: UUID
    origin: UUID
    owner_id: UUID
    application: Hash
    assignment: Hash
    clearance: Hash
    history: Hash
    operation: Hash
    mandate: Hash
    executor: Hash
    custodian: Hash
    deployment: str = Field(pattern="^[0-9a-f]{40}$")
    subject: StrictInt | None
    authorized: datetime
    deadline: datetime
    cleanup_seconds: StrictInt


class Row(Frozen):
    request: UUID
    ordinal: StrictInt
    stage: Phase | CustodyStage | Literal["withdrawn"]
    proof: Hash
    permit: UUID | None
    worker: Hash | None
    bound: Hash
    stamp: datetime
    expires: datetime | None
    recorded: datetime


class Parent(Frozen):
    closed: StrictBool
    failed: StrictBool | None
    turn: str


class Inspection(Frozen):
    order: Order
    enabled: StrictBool
    cleanup: StrictBool
    cell_digest: Hash | None
    parent: Parent
    source_end: datetime | None
    facts: tuple[Row, ...]
    at: datetime


@dataclass(frozen=True, repr=False)
class Manifest:
    """The deployment, incident and worker pins come from the trusted controller."""

    order: Order
    assignment: Assignment
    clearance: Release
    turn: UUID

    def verify(self) -> None:
        o, a, r = self.order, self.assignment, self.clearance
        t, d = a.ticket, r.decision
        a.check()
        if (
            not isinstance(r.original, ArchivedGrant)
            or r.original.ticket != digest(["source-permit", str(o.origin)])
            or r.original.opening() != r.baseline
            or o.history != r.baseline.key
            or o.application != t.binding.application
            or o.assignment != a.key
            or o.clearance != r.key
            or o.operation != t.binding.operation
            or o.mandate != t.key
            or o.executor == o.custodian
            or digest(o.deployment) != t.binding.deployment
            or d.assignment != o.assignment
            or d.mandate != o.mandate
            or d.account != o.owner_id
            or a.account != o.owner_id
            or d.game != o.subject
            or d.approved != o.authorized
            or o.deadline != t.until
            or o.cleanup_seconds != t.cleanup_seconds
            or not o.authorized <= t.opens < t.until <= d.until
            or not self.turn.int
        ):
            raise PermissionError("Unbound lookup manifest.")

    def inspect(self, raw: str) -> Inspection:
        view = Inspection.model_validate_json(raw)
        require_utc(view.at)
        if view.order != self.order:
            raise PermissionError("Different lookup order.")
        for i, row in enumerate(view.facts, 1):
            require_utc(row.stamp)
            if (
                row.request != self.order.request
                or row.ordinal != i
                or not self.order.authorized <= row.stamp <= row.recorded <= view.at
                or (i > 1 and row.stamp < view.facts[i - 2].stamp)
            ):
                raise PermissionError("Incomplete lookup sequence.")
        return view

    def scope(self, view: Inspection) -> Scope:
        (issue,) = (row for row in view.facts if row.stage == "issuing")
        return Scope(
            account=self.assignment.account,
            mandate=self.assignment.ticket,
            issue=issue.proof,
        )

    def snapshot(self, view: Inspection) -> Snapshot:
        o = self.order
        if view.order != o:
            raise PermissionError("Different lookup order.")
        events = []
        remaining = 4
        seal = None
        intact = True
        until = None
        withdrawn = False
        for row in view.facts:
            if row.stage == "withdrawn":
                if row.bound != o.clearance:
                    raise PermissionError("Unbound withdrawal.")
                withdrawn = True
            elif row.worker is not None:
                if (
                    row.worker not in (o.executor, o.custodian)
                    or row.bound != self.scope(view).key
                ):
                    raise PermissionError("Unbound custody.")
                if row.stage == "receiving":
                    until = row.expires
                if row.stage == "sealed":
                    if until is None or row.worker != o.executor:
                        raise PermissionError("Invalid seal.")
                    intact = bool(
                        view.cell_digest
                        and row.proof
                        == seal_proof(
                            row.bound, row.stamp, row.worker, view.cell_digest
                        )
                    )
                    if intact:
                        seal = Seal(scope=row.bound, proof=row.proof, until=until)
            else:
                event = Event.model_validate(
                    dict(
                        operation=o.operation,
                        mandate=row.bound,
                        phase=row.stage,
                        at=row.stamp,
                        receipt=row.proof,
                        valid_until=row.expires,
                    )
                )
                sent = is_request(event.phase)
                if row.bound != o.mandate or sent != (row.permit is not None):
                    raise PermissionError("Unbound dispatch.")
                remaining -= int(sent)
                events.append(event)
        if view.source_end is not None:
            require_utc(view.source_end)
        live = (
            view.parent.turn == "running"
            and not view.parent.closed
            and view.source_end is not None
            and view.at < view.source_end
        )
        return Snapshot(
            at=view.at,
            journal=Journal(
                application=o.application,
                events=(*self.clearance.baseline.events, *events),
            ),
            control=Control(
                assignment=o.assignment,
                review=o.clearance,
                revision=len(view.facts) + 1,
                remaining=remaining,
                ceiling=self.clearance.decision.old_grants_at_risk,
                enabled=live
                and view.enabled
                and intact
                and not withdrawn
                and (not events or Control.business_open(events[-1].phase)),
                cleanup=live and view.cleanup,
                source_end=view.source_end,
                seal=seal,
            ),
        )
