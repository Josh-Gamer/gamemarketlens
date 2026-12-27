"""Route a sealed mixed pair to the existing blind protocol and transport.

The research tickets must already be closed. A review always needs a third,
independent permission. This module never obtains historical source bodies,
reopens a research lease or collects a new source.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from typing import TYPE_CHECKING, Literal

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    Case,
    CitedPanel,
)
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_bridge import Bridge, Worker
from .experiment_confirmation import Confirmations
from .experiment_panel import Reviewed, advance
from .experiment_panel_wire import BlindBudget
from .experiment_reference_gate import Gate
from .experiment_snapshot import Snapshot
from .experiment_statement import independent
from .experiment_supervisor import Client, Status, dispatch

if TYPE_CHECKING:
    from .experiment_panel_gate import PanelGate


def roster(
    bridge: Bridge,
    snap: Snapshot,
    cases: tuple[Case, Case],
    opened: datetime,
    *,
    execution: Hash | None = None,
    inline: bool = False,
    blocks: bool = False,
) -> CitedPanel:
    reg = bridge.registration
    if len(snap.slices) not in (2, 3):
        raise PermissionError("Need both closed research lanes.")
    one, two = snap.slices[:2]
    a, b = one.ticket, two.ticket
    if (
        reg.continuation is None
        or (a.lane, b.lane) != (1, 2)
        or a.stopped is None
        or b.stopped is None
        or not a.opens <= a.stopped <= b.opens <= b.stopped <= opened
        or a.ticket != reg.continuation.ticket
        or a.ticket == b.ticket
        or opened > bridge.clock()
    ):
        raise PermissionError("Incomplete or unrelated pair.")
    panel = CitedPanel(
        reg.order,
        cases,
        bridge.approval.reviewers,
        opened,
        reg,
        (one.head, two.head),
        bridge.policy.synthetic,
        execution=execution,
        inline=inline,
        blocks=blocks,
    )
    panel.advance((), expected=panel.key, at=opened)
    return panel


@dataclass(frozen=True, repr=False)
class Round:
    panel: CitedPanel
    journal: Journal
    step: Action | Checkpoint | Reviewed

    @classmethod
    def read(cls, panel: CitedPanel, snap: Snapshot, bridge: Bridge) -> Round:
        if (
            len(snap.slices) != 3
            or panel.registration != bridge.registration
            or panel.heads != tuple(s.head for s in snap.slices[:2])
            or panel.reviewers != bridge.approval.reviewers
        ):
            raise PermissionError("Different panel.")
        last = snap.slices[2]
        t = last.ticket
        if t.lane or t.ticket in {s.ticket.ticket for s in snap.slices[:2]}:
            raise PermissionError("Missing separate review ticket.")
        reg = bridge.registration
        j = Journal.read(
            reg.order,
            t,
            last.entries,
            last.records,
            expected=reg.scope,
            head=last.head,
            policy=bridge.policy,
            registration=reg,
        )
        return cls(panel, j, advance(panel, j, bridge.policy))

    def phase(self, snap: Snapshot) -> Literal["advance", "blocked", "complete"]:
        step, j = self.step, self.journal
        if any(c.received is None for c in snap.events):
            return "blocked"
        if isinstance(step, Reviewed):
            return "complete"
        if j.ticket.stopped is not None or j.head != step.head:
            return "blocked"
        if isinstance(step, Action) and (
            step.kind not in ("prepare", "skip", "reserved")
            or any(c.operation == step.proposal.operation for c in snap.events)
        ):
            return "blocked"
        return "advance"

    def execute(
        self,
        base: Bridge,
        gate: Gate | PanelGate,
        snap: Snapshot,
        held: Worker | None,
        client: Client,
        *,
        accepted: Callable[[], None] | None = None,
    ) -> tuple[Status, Worker]:
        from .experiment_panel_gate import PanelGate

        step, j = self.step, self.journal
        head, t = j.head, j.ticket
        if (
            base.policy.synthetic
            or base.reference_gate is not None
            or base.panel_gate is not None
            or base.permit is None
            or base.custody is not None
            or self.phase(snap) != "advance"
            or isinstance(step, Reviewed)
            or t.binding != self.panel.key
        ):
            raise PermissionError("No blind processing authority.")
        if isinstance(gate, PanelGate):
            if gate.panel != self.panel or gate.snapshot != snap:
                raise PermissionError("Different independent panel.")
            expires = gate.grant.deadline
            b = replace(base, panel_gate=gate)
        else:
            if (
                gate.expected.seal != base.registration.seal
                or gate.approval != gate.expected.key
            ):
                raise PermissionError("Different reference review.")
            expires = gate.expected.expires
            b = replace(base, reference_gate=gate)
        if held:
            if held.bridge is not base or held.ticket != t:
                raise PermissionError("Unrelated review lease.")
            worker = replace(held, bridge=b).renew(head)
        else:
            worker = b.claim(t, head)
        if isinstance(gate, PanelGate):
            observed, until = gate.review(b, step)
        else:
            readback = b.snapshot()
            statement = independent(b, readback)
            evidence = gate.auditor.read()
            if (
                readback != snap
                or gate._books(readback, statement, evidence, b.clock()) != j
            ):
                raise PermissionError("Changed panel or claim.")
            observed, until = evidence.current.prior.now, evidence.current.prior.until
        if worker.lease.head != head:
            raise PermissionError("Changed claim.")
        limit = min(t.deadline, expires, worker.lease.until, until)

        def check() -> None:
            Confirmations(b).active(b.registration.seal, t)
            worker.args(head)
            if not observed <= b.clock() < limit:
                raise PermissionError("Review evidence expired.")

        check()
        budget = None
        if not isinstance(step, Checkpoint) and step.kind != "skip":
            session = current_authorization()
            if session is None or session.owner != b.registration.order.owner:
                raise SessionAuthorizationRequired()
            budget = BlindBudget(
                b.clock(),
                min(t.deadline, expires, session.admission_deadline),
                send_until=limit,
            )
            budget.allowance(b.clock(), t.deadline)
        if accepted is not None:
            accepted()
        if isinstance(step, Checkpoint):
            if step.kind not in ("panel", "review"):
                raise PermissionError("Wrong review checkpoint.")
            changed = worker.checkpoint(step, until=limit)
            terminal = step.kind == "review"
            self.confirm(b, snap, changed, terminal)
            return ("closed" if terminal else "recorded"), worker
        if step.kind in ("prepare", "skip"):
            changed = worker.prepare(step)
            self.confirm(b, snap, changed, False)
            return "recorded", worker
        if step.kind != "reserved" or step.proposal.request is None:
            raise PermissionError("No blind retry.")
        result = dispatch(
            worker,
            client,
            step,
            0,
            panel=self.panel,
            check=check,
            isolated=False,
            observed_until=limit,
            blind=budget,
        )
        return result, worker

    def confirm(
        self, bridge: Bridge, snap: Snapshot, head: Hash, terminal: bool
    ) -> Journal:
        after = bridge.snapshot()
        independent(bridge, after)
        if (
            len(after.slices) != 3
            or after.slices[:2] != snap.slices[:2]
            or after.events != snap.events
            or after.slices[-1].head != head
            or after.slices[-1].ticket.model_copy(update={"stopped": None})
            != self.journal.ticket
            or (after.slices[-1].ticket.stopped is not None) != terminal
        ):
            raise PermissionError("Review write not confirmed.")
        verified = Round.read(self.panel, after, bridge)
        if (verified.phase(after) == "complete") != terminal:
            raise PermissionError("Unconfirmed review status.")
        return verified.journal
