"""Attest to a specific phase without handing any original to the Operator."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Literal, Self

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    ProjectionCitation,
)
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_bridge import Worker
from .experiment_prefix_decision import Decision

type Phase = Literal["collection", "strategy"]


class Proposal(Frozen):
    prior: Hash
    checked: datetime
    scope: Hash
    receipt: Hash
    review: Hash
    proof: Hash

    @classmethod
    def cited(cls, item: ProjectionCitation, head: Hash, at: datetime) -> Self:
        require_utc(at)
        if head == item.prior or not item.checked < at < item.until:
            raise PermissionError("Invalid reference or review time.")
        return cls(
            prior=head,
            checked=at,
            scope=item.scope,
            receipt=item.receipt,
            review=item.review,
            proof=item.proof,
        )

    def values(self) -> tuple[object, ...]:
        return self.checked, self.scope, self.receipt, self.review, self.proof


class Witness(Proposal):
    inventory: Hash
    proposed: datetime
    approved: datetime | None

    @classmethod
    def read(
        cls,
        worker: Worker,
        pin: Decision,
        kind: Phase,
        parent: Hash,
    ) -> Self | None:
        """Absence only means no proposal at this ticket and phase."""
        b, ticket = worker.bridge, worker.ticket
        tip = worker.lease.head
        _require(worker, pin, kind)
        value = b.apply("source_review", *worker.args(tip), kind, pin.rights)
        _require(worker, pin, kind)
        if value is None:
            if parent != tip:
                raise PermissionError("Missing sealed source approval.")
            return None
        saved = cls.model_validate_json(json.dumps(value, allow_nan=False))
        end = saved.approved or saved.proposed
        for stamp in (saved.checked, saved.proposed, end):
            require_utc(stamp)
        if (
            saved.prior != parent
            or not ticket.opens <= saved.checked <= saved.proposed <= end <= b.clock()
            or (parent != tip and saved.approved is None)
        ):
            raise PermissionError("Different source witness or expired observation.")
        return saved


def _require(worker: Worker, pin: Decision, kind: Phase) -> None:
    b = worker.bridge
    gate = b.reference_gate
    reg = b.registration
    link = reg.continuation
    ticket = worker.ticket
    b.current()
    if (
        b.permit is None
        or gate is None
        or link is None
        or gate.expected != pin
        or gate.approval != pin.key
        or (pin.owner, pin.seal, pin.release)
        != (reg.order.owner, reg.seal, reg.deployment)
        or not ticket.lane
        or ticket.stopped is not None
        or (ticket.lane == 1 and (kind != "strategy" or ticket.ticket != pin.ticket))
        or kind not in ("collection", "strategy")
        or not ticket.opens
        <= b.clock()
        < min(ticket.deadline, pin.expires, worker.lease.until)
    ):
        raise PermissionError("No active source decision.")


def submit(
    worker: Worker,
    pin: Decision,
    kind: Phase,
    proposal: Proposal,
) -> Witness:
    """Never retry the insert. Recovery starts with a new authenticated read."""
    b = worker.bridge
    _require(worker, pin, kind)
    require_utc(proposal.checked)
    if (
        proposal.prior != worker.lease.head
        or not worker.ticket.opens <= proposal.checked <= b.clock()
    ):
        raise PermissionError("Unrelated source proposal.")
    args = (*worker.args(proposal.prior), kind, pin.rights, *proposal.values())
    if b.apply("propose_sources", *args) is not True:
        raise PermissionError("Source proposal unconfirmed.")
    observed = Witness.read(worker, pin, kind, proposal.prior)
    if observed is None or proposal.values() != observed.values():
        raise PermissionError("Source proposal changed.")
    return observed
