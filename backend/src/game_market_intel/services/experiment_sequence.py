"""Rebuild a serial study from separately authorized private read models.

Use a consistent database snapshot for the ordered ticket heads, entries
and statements. Verify independent custody and approval pins separately.
Inspection after closure is supported. This module never authorizes a
model, supplier, ticket, registration, data disclosure or new spend.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.quality_pair import (
    experiment_preparation as prep,
)
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Record,
    Totals,
    audit_budget,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import Selection
from game_market_intel.research_reports.quality_pair.experiment_freeze import Triple
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import (
    Check,
    reconcile,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    Case,
    Panel,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Lookup
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services import experiment_panel, experiment_review


@dataclass(frozen=True, repr=False)
class Slice:
    ticket: Ticket
    entries: tuple[Entry, ...]
    records: tuple[Record, ...]
    head: Hash
    checks: tuple[Check, ...]


@dataclass(frozen=True, repr=False)
class Statement:
    registration: Hash
    budget: Hash
    day: Hash | None
    ordinary: dict[UUID, int]
    receipts: tuple[Hash, ...]


@dataclass(frozen=True, repr=False)
class Admission:
    lane: int


@dataclass(frozen=True, repr=False)
class Blocked:
    state: str


type Next = (
    Admission | Blocked | prep.Need | Action | Checkpoint | experiment_panel.Reviewed
)


@dataclass(frozen=True, repr=False)
class State:
    registration: Registration
    journals: tuple[Journal, ...]
    selections: tuple[Selection, ...]
    cases: tuple[Case, ...]
    reviewers: Triple
    totals: Totals
    next_step: Next
    panel: Panel | None

    def binding(self, at: datetime) -> Hash:
        """Candidate binding for the separately approved next research or panel lane."""
        require_utc(at)
        if not isinstance(self.next_step, Admission):
            raise ValueError("No further admission.")
        if self.journals:
            prior = self.journals[-1].ticket
            if prior.stopped is None or at < prior.stopped:
                raise ValueError("Unfinished prior ticket.")
        reg = self.registration
        n = self.next_step.lane
        if n == 0:
            panel = _panel(reg, self.selections, self.cases, self.reviewers, at)
            panel.advance((), expected=panel.key, at=at)
            return panel.key
        return Lookup.start(
            reg.order,
            reg.targets[n - 1],
            self.selections,
            expected=reg.scope,
            owner=reg.order.owner,
            at=at,
        ).key


def _panel(
    reg: Registration,
    selections: tuple[Selection, ...],
    cases: tuple[Case, ...],
    reviewers: Triple,
    opened: datetime,
) -> Panel:
    batch = reg.order.complete(
        selections, expected=reg.scope, owner=reg.order.owner, at=opened
    )
    if (
        len(set(reviewers)) != 3
        or len({c.inputs.spec.original_sha256 for c in cases}) != len(batch.selections)
        or batch.rules.review_protocol != experiment_review.protocol()
    ):
        raise ValueError("Unrelated panel or repeated control.")
    return Panel(batch, cases, reviewers, opened)


def reconstruct(
    reg: Registration,
    slices: tuple[Slice, ...],
    statement: Statement,
    policy: ResearchCostPolicy,
    reviewers: Triple,
    *,
    withdrawn: bool,
    synthetic: bool = False,
) -> State:
    """Read all lanes in order. Never carry a grant over to the next lane."""
    order = reg.order
    n = len(order.selections)
    if (
        reg.seal != statement.registration
        or len(slices) > n + 1
        or len({s.ticket.ticket for s in slices}) != len(slices)
        or type(withdrawn) is not bool
    ):
        raise ValueError("Duplicate, excessive or foreign study material.")
    journals = tuple(
        Journal.read(
            order,
            s.ticket,
            s.entries,
            s.records,
            head=s.head,
            expected=reg.scope,
            policy=policy,
        )
        for s in slices
    )
    ordinary = {
        operation: amount
        for lane in slices
        for operation, amount in reconcile(
            order,
            reg.budget,
            lane.ticket,
            lane.records,
            lane.checks,
            seal=statement.budget,
            day_receipt=statement.day,
        ).items()
    }
    if ordinary != statement.ordinary:
        raise ValueError("Different origin-day policy.")
    totals = audit_budget(
        order,
        tuple(r for s in slices for r in s.records),
        expected=reg.scope,
        custody=statement.receipts,
        policy=policy,
        budget=reg.budget,
        seal=statement.budget,
        day_receipt=statement.day,
        ordinary=statement.ordinary,
    )
    cases: tuple[Case, ...] = ()
    selections: tuple[Selection, ...] = ()
    panel = None
    latest = order.opens
    step: Next = Admission(1)
    for i, journal in enumerate(journals, 1):
        ticket = journal.ticket
        if (
            not isinstance(step, Admission)
            or ticket.lane != step.lane
            or ticket.opens < latest
        ):
            raise ValueError("Out of order or overlapping ticket.")
        terminal = "pair" if ticket.lane else "review"
        last = journal.checkpoints[-1] if journal.checkpoints else None
        # Outstanding dispatches still need the original parser for a late
        # settlement. They may never produce another send or registration.
        pending = bool(
            journal.steps and journal.steps[-1].state in ("unknown", "bound")
        )
        if (
            (ticket.stopped is not None or withdrawn)
            and not pending
            and (not last or last.kind != terminal)
        ):
            if i != len(journals):
                raise ValueError("Another lane after a stop.")
            step = Blocked(
                journal.steps[-1].state
                if journal.steps and journal.steps[-1].state != "done"
                else "stopped"
            )
            break
        if ticket.lane:
            result = prep.decide(reg, journal, selections, policy, synthetic=synthetic)
            if not isinstance(result, Case):
                step = result
                continue
            if ticket.stopped is None:
                raise ValueError("Control still open.")
            root = prep.Root.model_validate_json(journal.checkpoints[0].content)
            selections = (*selections, root.selected)
            cases = (*cases, result)
            latest = ticket.stopped
            step = Admission(i + 1 if i < n else 0)
        else:
            panel = _panel(reg, selections, cases, reviewers, ticket.opens)
            step = experiment_panel.advance(panel, journal, policy)
            if isinstance(step, experiment_panel.Reviewed) and not totals.complete:
                raise ValueError("Missing independent accounting.")
    if not isinstance(step, (Blocked, experiment_panel.Reviewed)) and not (
        isinstance(step, Action) and step.kind in ("unknown", "bound")
    ):
        if withdrawn:
            step = Blocked("withdrawn")
        elif any(
            prep.Root.model_validate_json(mark.content).intake.historical_release
            for journal in journals
            if journal.ticket.lane
            for mark in journal.checkpoints[:1]
        ):
            # Historical replay and outstanding settlements remain possible.
            # Never carry the old global-status shortcut into a new dispatch.
            step = Blocked("historical_release")
    return State(reg, journals, selections, cases, reviewers, totals, step, panel)
