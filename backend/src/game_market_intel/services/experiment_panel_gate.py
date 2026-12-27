"""Verify one live blind transition against two authenticated read paths.

The pre-admission books include the R1 hold and, for the replacement,
the R6 hold as well. Neither may fund a new reservation or be retried.
The database still fences every command by task, session, lease and head.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid5

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    CITATION_INHERITED,
    Request,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    UNIT,
    PanelHistory,
    panel_limits,
    reconcile_panel,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import reconcile
from game_market_intel.research_reports.quality_pair.experiment_rounds import CitedPanel
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_cited_round import Round
from .experiment_panel import _recover
from .experiment_panel_recovery import inspect
from .experiment_reference_gate import REFERENCE_TTL, Phase, _contact
from .experiment_review import _checked_call
from .experiment_sequence import Statement
from .experiment_snapshot import Snapshot
from .experiment_statement import independent

if TYPE_CHECKING:
    from .experiment_bridge import Bridge
    from .experiment_panel_runtime import PanelGrant


def require_observation(
    since: datetime, at: datetime, until: datetime, hard_stop: datetime
) -> None:
    """Only an elapsed observation inside continuing authority is replaceable."""
    from .experiment_bridge import ReviewElapsed

    if at < since or at >= hard_stop:
        raise PermissionError("Panel authority outside observation.")
    if at >= until:
        raise ReviewElapsed("Stale R2 observation.")


def _command(
    snapshot: Snapshot, phase: Phase, action: Action, args: tuple[object, ...]
) -> None:
    t = snapshot.slices[-1].ticket
    p = action.proposal
    if (
        len(args) < 6
        or args[:2] != (t.ticket, t.binding)
        or not isinstance(args[2], UUID)
        or not args[2].int
        or type(args[3]) is not int
        or args[3] < 1
        or not isinstance(args[4], UUID)
        or not args[4].int
        or args[5] != action.head
    ):
        raise PermissionError("Different R2 ticket, worker or head.")
    if phase == "prepare":
        if (
            action.kind not in ("prepare", "skip")
            or len(args) != 13
            or type(args[8]) is not int
            or type(args[9]) is not int
            or type(args[12]) is not bytes
            or args[6:10] != (p.operation, p.sample, p.position, p.slot)
            or args[10:] != (p.proof, p.checksum, p.content)
        ):
            raise PermissionError("Different R2 reservation.")
        return
    if (
        len(args) != 9
        or args[6] != p.operation
        or type(args[7]) is not int
        or args[7] != 0
        or not isinstance(args[8], UUID)
    ):
        raise PermissionError("No R2 resubmission.")
    _contact(snapshot, phase, action, 0, args[8], action.head)
    if phase == "confirm":
        last = snapshot.events[-1]
        if (last.worker, last.generation, last.contact) != (*args[2:4], args[8]):
            raise PermissionError("Different worker at confirmation.")


def _issued(before: Snapshot, after: Snapshot) -> None:
    """Only the first dispatch for this exact open reservation may intervene."""
    if not before.slices or not after.slices:
        raise PermissionError("Missing blind ticket.")
    a, b = before.slices[-1], after.slices[-1]
    if (
        before.slices[:-1] != after.slices[:-1]
        or before.ordinary != after.ordinary
        or a.ticket != b.ticket
        or not a.records
        or len(a.records) != len(b.records)
        or a.records[:-1] != b.records[:-1]
        or a.records[-1].state is not None
        or a.records[-1].dispatched is not None
        or b.records[-1].dispatched is None
        or b.records[-1].model_copy(update={"dispatched": None}) != a.records[-1]
        or not b.entries
        or not b.checks
        or a.entries != b.entries[:-1]
        or a.head != b.entries[-1].prior
        or a.checks != b.checks[:-1]
        or b.checks[-1].reason != "dispatch"
        or before.events != after.events[:-1]
        or not after.events
        or after.events[-1].checked is not None
        or after.events[-1].received is not None
        or after.events[-1].operation != a.records[-1].operation
    ):
        raise PermissionError("Changed R2 reservation or competing contact.")


def _proposal(
    current: Round, proposed: Action | Checkpoint, policy: ResearchCostPolicy
) -> None:
    step = current.step
    if not isinstance(step, Action) or step.kind != "prepare":
        if step != proposed:
            raise PermissionError("Different blind transition.")
        return

    # A new proposal uses private randomness. Rebuild the *same* assignment
    # with its original nonce rather than comparing two fresh permutations.
    if not isinstance(proposed, Action):
        raise PermissionError("Missing blind action.")
    p, panel = proposed.proposal, current.panel
    if p.request is None or not p.request.nonce:
        raise PermissionError("Missing blind request.")
    votes, _ = _recover(current.journal, panel)
    ask = panel.advance(
        votes, expected=panel.key, at=panel.opened, nonce=p.request.nonce
    ).next_vote
    if ask is None or ask.nonce != p.request.nonce:
        raise PermissionError("No corresponding blind position.")
    call = _checked_call(panel, ask, step.proposal.operation, UNIT, policy)
    request = Request(nonce=ask.nonce, envelope=call.envelope())
    if (
        proposed.kind != "prepare"
        or proposed.head != step.head
        or p.operation != step.proposal.operation
        or p.position != step.proposal.position
        or p.parser is not None
        or p.sample != ask.sample
        or p.slot != ask.ordinal + 23
        or p.proof != ask.key
        or p.content != request.model_dump_json().encode()
    ):
        raise PermissionError("Foreign assignment, nonce or envelope.")


@dataclass(frozen=True, repr=False)
class PanelGate:
    grant: PanelGrant
    panel: CitedPanel
    history: PanelHistory
    old: Record
    snapshot: Snapshot
    observed_at: datetime
    until: datetime
    fingerprint: Hash

    def _books(
        self,
        snap: Snapshot,
        statement: Statement,
        step: Action | Checkpoint,
        policy: ResearchCostPolicy,
        now: datetime,
    ) -> None:
        reg = self.panel.registration
        lane = snap.slices[-1]
        t, rows = lane.ticket, lane.records
        pending = isinstance(step, Action) and step.kind in ("reserved", "unknown")
        closed = rows[:-1] if pending else rows
        size = len(closed)
        if (
            self.grant.allocated != (self.history.prior_choice is not None)
            or (self.grant.inline or self.grant.blocks)
            != (self.history.prior_launch is not None)
            or self.grant.blocks != (self.history.prior_inline is not None)
            or self.grant.renewed != (self.history.prior_blocks is not None)
            or self.grant.blocks != self.panel.blocks
            or self.grant.inline != self.panel.inline
            or self.history.ticket.stopped != self.history.withdrawn
            or len(self.history.submissions) != 45
            or (pending and not rows)
            or t.ticket != self.grant.ticket
            or t.stopped is not None
            or statement.registration != reg.seal
            or statement.budget != reg.budget.key
            or statement.day != (reg.budget.daily.receipt if reg.budget.daily else None)
            or statement.ordinary != snap.ordinary
            or statement.receipts != tuple(r.binding() for r in rows)
            or any(c.checked > now for c in lane.checks)
            or any(e.recorded > now for e in lane.entries)
            or any((e.received or e.checked or e.issued) > now for e in snap.events)
        ):
            raise PermissionError("Changed R2 statement or historical liability.")
        settled = tuple(
            c for c in lane.checks if not pending or c.operation != rows[-1].operation
        )
        exposure = reconcile_panel(
            self.history,
            self.old,
            reg.order,
            t,
            closed,
            expected=self.grant.history,
            protocol=self.grant.protocol,
            deadline=self.grant.deadline,
            binding=self.panel.key,
            budget=reg.budget,
            policy=policy,
            checks=settled,
            custody=statement.receipts[:size],
        )
        limit, _, total = panel_limits(
            self.grant.protocol,
            replacement=self.grant.allocated,
            inline=self.grant.inline,
            blocks=self.grant.blocks,
            renewed=self.grant.renewed,
        )
        if (
            exposure.ceiling > total
            or exposure.submissions + exposure.remaining_positions > limit
        ):
            raise PermissionError("Insufficient full panel coverage.")
        if isinstance(step, Checkpoint):
            return
        p = step.proposal
        seen = {self.old.request, self.old.pin}
        for choice in self.history.contacts:
            if p.operation in choice.identities:
                raise PermissionError("Excluded R6 operation.")
            seen.update(choice.pins)
        for failed in self.history.exclusions:
            if p.operation in failed.identities:
                raise PermissionError("Excluded panel operation.")
            seen.update(failed.pins)
        ordered = self.history.prior_ordered
        if ordered is not None:
            schedule = t.schedule(reg.order)
            if (
                p.position != size + 1
                or size >= len(schedule)
                or (p.sample, p.slot) != schedule[size]
                or p.operation != uuid5(t.ticket, f"blind-v1/{size + 1}")
                or p.operation in ordered.identities
            ):
                raise PermissionError("Different citation review position.")
            if size < CITATION_INHERITED and (
                step.kind != "skip"
                or p.request is not None
                or p.proof != ordered.reference(t.binding, p.position)
            ):
                raise PermissionError("A retained vote can only be referenced.")
            seen.update(ordered.pins)
        for prior in closed:
            seen.update((prior.pin, prior.request, prior.response))
        if (
            p.operation in self.history.positions + self.history.submissions
            or p.operation in (self.old.operation, self.history.ticket.ticket)
            or p.proof in seen
            or p.checksum is not None
            and p.checksum in seen | {p.proof}
        ):
            raise PermissionError("Repeated R2 operation or vote.")
        if not pending:
            return

        # The open hold is part of remaining_positions, not an extra vote.
        # Include it in the actual checks and the original UTC-day allowance.
        ordinary = reconcile(
            reg.order,
            reg.budget,
            t,
            rows,
            lane.checks,
            seal=statement.budget,
            day_receipt=statement.day,
            registration=reg,
        )
        row = rows[-1]
        spent = exposure.research_paid + exposure.review_paid
        if (
            ordinary != statement.ordinary
            or row.operation != p.operation
            or row.pin != p.proof
            or row.request != p.checksum
            or row.response is not None
            or row.issued is None
            or row.issued.date() != now.date()
            or row.reconcile(policy) != (UNIT, 0)
            or not self.history.covered(
                row.postings[0].prior, row.issued.date(), spent, reserved=False
            )
            or any(
                not self.history.covered(
                    c.balances, c.checked.date(), spent, reserved=True
                )
                for c in lane.checks
                if c.operation == row.operation
            )
        ):
            raise PermissionError("Unresolved R2 hold or missing legacy reserve.")
        reg.budget.check(
            tuple(
                (r.sample, r.slot, r.consumed) for r in closed if r.consumed is not None
            ),
            sample=row.sample,
            slot=row.slot,
            day_used=sum(row.postings[0].prior[2]),
            ordinary=statement.ordinary.get(row.operation, -1),
            authorized_day=statement.day,
        )

    def _verify(
        self,
        bridge: Bridge,
        step: Action | Checkpoint,
        phase: Phase | None,
        args: tuple[object, ...],
    ) -> datetime:
        from .experiment_panel_admission import verify_history

        require_utc(self.observed_at)
        require_utc(self.until)
        if (
            bridge.panel_gate is not self
            or bridge.reference_gate is not None
            or bridge.policy.synthetic
            or bridge.permit is None
            or bridge.repair is not None
            or bridge.custody is not None
            or len(self.snapshot.slices) != 3
            or self.panel.registration != bridge.registration
            or self.panel.reviewers != bridge.approval.reviewers
            or self.panel.execution != self.grant.execution
            or self.panel.inline != self.grant.inline
            or self.panel.blocks != self.grant.blocks
            or self.panel.synthetic
            or self.until > self.observed_at + REFERENCE_TTL
        ):
            raise PermissionError("Missing independent R2 authority.")
        t = self.snapshot.slices[-1].ticket
        hard_stop = min(self.grant.deadline, t.deadline)
        if self.observed_at < t.opens:
            raise PermissionError("Observation before ticket.")
        require_observation(self.observed_at, bridge.clock(), self.until, hard_stop)
        bridge.current()
        queue = self.grant.queue(bridge.registration, bridge.release())
        auth = queue._session(bridge)
        hard_stop = min(hard_stop, auth.admission_deadline)
        verify_history(bridge, self.grant, self.fingerprint)

        # independent() rereads and hashes every journal body without
        # requesting a second copy. Only an issue should change the head.
        snap = self.snapshot
        if phase == "confirm":
            snap = bridge.snapshot()
            _issued(self.snapshot, snap)
        statement = independent(bridge, snap)
        current = Round.read(self.panel, snap, bridge)
        _proposal(current, step, bridge.policy)
        journal = current.journal
        if phase != "confirm":
            if current.phase(snap) != "advance":
                raise PermissionError("Unresolved or closed panel.")
            if (
                journal.checkpoints
                and queue.status(bridge, t.binding, journal.checkpoints[0].head)
                != "accepted"
            ):
                raise PermissionError("Missing durable R2 acceptance.")
        # An issued contact is intentionally not eligible for queue pickup.
        # Only its current fenced worker may confirm this specific issue.
        now = bridge.clock()
        if isinstance(step, Action):
            if phase is not None:
                _command(snap, phase, step, args)
            finding = inspect(
                snap,
                journal,
                step.proposal.operation,
                bridge.policy,
                at=now,
                withdrawn=False,
            )
            expected = "reserved" if step.kind == "reserved" else "absent"
            if phase == "confirm":
                expected = "issued"
            if finding.closed or finding.stage != expected:
                raise PermissionError("R2 contact requires reconciliation.")
        elif phase is not None:
            raise PermissionError("No model operation at a checkpoint.")
        self._books(snap, statement, step, bridge.policy, now)
        bridge.current()
        if queue._session(bridge) != auth:
            raise PermissionError("Changed R2 authority.")
        require_observation(now, bridge.clock(), self.until, hard_stop)
        return min(self.until, hard_stop)

    def review(
        self, bridge: Bridge, proposal: Action | Checkpoint
    ) -> tuple[datetime, datetime]:
        return self.observed_at, self._verify(bridge, proposal, None, ())

    def check(
        self,
        bridge: Bridge,
        phase: Phase,
        reviewed: Action,
        args: tuple[object, ...],
    ) -> datetime:
        return self._verify(bridge, reviewed, phase, args)
