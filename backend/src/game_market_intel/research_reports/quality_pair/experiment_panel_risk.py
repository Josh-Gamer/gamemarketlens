"""Reconcile R2 against sealed research and the one withdrawn blind contact.

The independent reader must check custody, withdrawals, physical submissions
(including failures), other activity and new evidence before projecting history.
The decision pin and approved R2 protocol come from separate custody. This
calculation cannot authorize a contact, resolve a hold or validate a vote.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid5

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc

from ..cost_policy import ResearchCostPolicy
from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_accounting import Record, checked_position
from .experiment_admission import Registration
from .experiment_batch import Order, charges
from .experiment_budget import Amount, Budget
from .experiment_journal import Ticket
from .experiment_protocol import SLOTS
from .experiment_risk import Check, reconcile

UNIT = 255_076_000
R2_LIMIT = 36 * UNIT
BLIND_LIMIT = R2_LIMIT + UNIT
TOTAL_LIMIT = 14_000_000_000
SUBMISSION_LIMIT = 82


class PanelHistory(Frozen):
    """Observed metadata. Exposure already includes the unresolved hold once."""

    version: Literal["paired-panel-risk-r2"]
    order: Order
    budget: Budget
    ticket: Ticket
    withdrawn: datetime
    checks: tuple[Check, Check, Check, Check]
    heads: tuple[Hash, Hash]
    positions: tuple[UUID, ...] = Field(min_length=46, max_length=46)
    submissions: tuple[UUID, ...] = Field(min_length=42, max_length=45)
    research_paid: Amount
    exposure: Amount
    unresolved: tuple[UUID, ...]
    new_evidence: bool

    def pin(
        self,
        old: Record,
        order: Order,
        budget: Budget,
        ticket: UUID,
        deadline: datetime,
    ) -> Hash:
        """Bind enrollment before the actual opening time and panel key exist."""
        require_utc(deadline)
        if not ticket.int or not order.opens < deadline <= order.closes:
            raise ValueError("Invalid R2 enrollment.")
        return digest(
            [
                self.model_dump(mode="json"),
                old.model_dump(mode="json"),
                order.key,
                order.rules.review_protocol,
                budget.key,
                str(ticket),
                deadline.isoformat(),
            ]
        )


@dataclass(frozen=True)
class PanelExposure:
    """USD nanos. The old contact has no place among the R2 positions."""

    legacy_held: int
    research_paid: int
    review_paid: int
    submissions: int
    remaining_positions: int

    @property
    def ceiling(self) -> int:
        future = self.remaining_positions * UNIT
        return self.research_paid + self.legacy_held + self.review_paid + future


def verify_legacy(
    registration: Registration,
    history: PanelHistory,
    *,
    paid: tuple[UUID, ...],
    positions: tuple[UUID, ...],
    panel: Hash,
    heads: tuple[Hash, Hash],
) -> None:
    """Bind SC161 to independent closed-lane and payment reads before R2.

    Positions and their paid subsequence follow lane then slot order. Actual
    submissions include three failed predecessors in physical ledger order.
    The reader still verifies individual charges and the sealed skip decisions.
    reconcile_panel separately requires the pending contact's exact ledger.
    """
    registration.pack()
    h = PanelHistory.model_validate_json(history.model_dump_json())
    require_utc(h.withdrawn)
    ticket = h.ticket
    link, frozen = registration.continuation, registration.frozen
    if (
        not link
        or not link.draft
        or not link.review
        or not link.recovery
        or not link.recheck
        or not link.sealed
        or not link.lookup_retry
        or not registration.third
        or not frozen
        or h.order != registration.order
        or h.budget != registration.budget
        or ticket.lane
        or ticket.stopped != h.withdrawn
        or ticket.binding != panel
        or h.heads != heads
        or len({panel, *heads}) != 3
        or "0" * 64 in {panel, *heads}
        or positions != h.positions
        or positions[:23] != link.execution_positions
        or positions[23:30] != registration.second_execution
    ):
        raise ValueError("Missing SC161 closure or different historical panel.")

    ticket.schedule(h.order)
    ticket.references(registration)
    failed = (link.review.failed, link.recheck.failed, frozen.failed)
    attempts = {*positions, *failed}
    reserved = {
        registration.trial,
        h.order.owner,
        h.order.rules.study,
        *h.budget.samples,
        link.origin,
        link.ticket,
        link.draft.previous,
        link.review.ticket,
        link.recovery.ticket,
        link.recheck.ticket,
        link.sealed.ticket,
        *(link.lookup_retry.identities - set(registration.second_prefix)),
        frozen.study,
        frozen.sample,
        frozen.ticket,
    }
    pending = uuid5(ticket.ticket, "blind-v1/1")
    answered = set(paid)
    if (
        len(attempts) != 49
        or any(not op.int for op in attempts)
        or attempts & reserved
        or ticket.ticket in attempts | reserved
        or pending in attempts | reserved
        or len(paid) != 42
        or tuple(op for op in positions if op in answered) != paid
        or len(h.submissions) != 45
        or set(h.submissions) != answered.union(failed)
    ):
        raise ValueError("Different research addresses or physical submissions.")

    # SC161 inherits ReviewBooks and RecheckBooks with three verified skips.
    # A second-lane revision and its recheck are always taken or skipped together.
    prior_skips = {positions[8], positions[9], positions[16]}
    if set(positions[:23]) - answered != prior_skips or not answered.issuperset(
        registration.second_execution
    ):
        raise ValueError("Different paid prefix or historical skip.")
    for slot in SLOTS:
        index = 23 + 7 + slot.ordinal - 1
        sent = positions[index] in answered
        if (
            slot.purpose in ("content_review", "language", "final_review")
            and not sent
            or slot.purpose in ("content_recheck", "language_recheck")
            and sent != (positions[index - 1] in answered)
        ):
            raise ValueError("Missing required position or partial repair pair.")

    known = (
        link.draft.consumed
        + link.review.consumed
        + link.recovery.consumed
        + link.recheck.consumed
        + link.sealed.consumed
        + registration.comparison_debit
    )
    if (
        h.new_evidence
        or h.unresolved != (pending,)
        or h.research_paid < known
        or h.exposure != h.research_paid + UNIT
        or h.exposure + R2_LIMIT > TOTAL_LIMIT
    ):
        raise ValueError("Missing research costs or changed old risk.")
    latest = ticket.opens
    stages = ("admit", "reserve", "dispatch", "confirm")
    for stage, check in zip(stages, h.checks, strict=True):
        require_utc(check.checked)
        check.verify(h.budget, R2_LIMIT if stage == "admit" else UNIT)
        if (
            check.reason != stage
            or check.ticket != ticket.ticket
            or check.operation != (None if stage == "admit" else pending)
            or not latest <= check.checked <= h.withdrawn
            or check.checked >= ticket.deadline
        ):
            raise ValueError("Foreign or late historical risk evidence.")
        latest = check.checked


def _legacy(history: PanelHistory, old: Record, policy: ResearchCostPolicy) -> None:
    h = history
    require_utc(h.withdrawn)
    ticket = h.ticket
    pending = uuid5(ticket.ticket, "blind-v1/1")
    research = set(h.positions)
    submitted = set(h.submissions)
    if (
        h.new_evidence
        or h.unresolved != (pending,)
        or len(h.order.selections) != 2
        or ticket.lane
        or old.operation != pending
        or old.response is not None
        or old.dispatched is None
        or old.reconcile(policy) != (UNIT, 0)
        or old.issued is None
        or old.issued < ticket.opens
        or h.checks[-1].checked > h.withdrawn
        or len(set(h.heads)) != 2
        or "0" * 64 in h.heads
        or len(research) != 46
        or len(submitted) != len(h.submissions)
        or len(research & submitted) != 42
        or any(not k.int for k in research | submitted)
        or pending in research | submitted
        or h.exposure != h.research_paid + UNIT
    ):
        raise ValueError("Changed historical exposure or incomplete custody.")
    reconcile(
        h.order,
        h.budget,
        ticket,
        (old,),
        h.checks,
        seal=h.budget.key,
        day_receipt=h.budget.daily.receipt if h.budget.daily else None,
    )


def reconcile_panel(
    history: PanelHistory,
    old: Record,
    order: Order,
    ticket: Ticket,
    records: tuple[Record, ...],
    *,
    expected: Hash,
    protocol: Hash,
    deadline: datetime,
    binding: Hash,
    budget: Budget,
    policy: ResearchCostPolicy,
    checks: tuple[Check, ...],
    custody: tuple[Hash, ...],
) -> PanelExposure:
    """Check only settled R2 prefixes, independently of skip and scoring review.

    The independent reader must supply the registered deadline and reconstruct
    binding from both actual cases, the roster and the measured opening time.
    The canonical schedule fixes nine slots per sample per round. Including
    the one legacy hold, only the first cell reaches ten, its row and column
    nineteen, and the batch thirty-seven. Skips never transfer capacity.
    """
    policy.check_execution()
    ticket = Ticket.model_validate_json(ticket.model_dump_json())
    schedule = ticket.schedule(order)
    h = PanelHistory.model_validate_json(history.model_dump_json())
    old = Record.model_validate_json(old.model_dump_json())
    _legacy(h, old, policy)
    previous = h.order
    prior_calls = len(h.submissions) + 1
    blocked = {*h.positions, *h.submissions, old.operation, h.ticket.ticket}
    if (
        h.pin(old, order, budget, ticket.ticket, deadline) != expected
        or ticket.binding != binding
        or ticket.deadline > min(deadline, ticket.opens + timedelta(hours=3))
        or order.owner != previous.owner
        or order.rules.study == previous.rules.study
        or order.approval in (previous.approval, "0" * 64)
        or protocol in (previous.rules.review_protocol, "0" * 64)
        or order.rules.review_protocol != protocol
        or tuple(s.steam for s in order.selections)
        != tuple(s.steam for s in previous.selections)
        or order.opens < h.withdrawn
        or ticket.lane
        or ticket.ticket in blocked
        or ticket.binding in (h.ticket.binding, "0" * 64)
        or charges()[23:] != (UNIT,) * 18
        or budget.review != R2_LIMIT
        or budget.total < R2_LIMIT
        or budget.phases[5:] != (9 * UNIT, 9 * UNIT)
        or budget.items[23:] != (UNIT,) * 18
        or h.exposure + R2_LIMIT > TOTAL_LIMIT
        or prior_calls + 36 > SUBMISSION_LIMIT
        or len(records) != len(custody)
    ):
        raise ValueError("Different panel, protocol or risk limits.")
    day = budget.daily.receipt if budget.daily else None
    ordinary = reconcile(
        order,
        budget,
        ticket,
        records,
        checks,
        seal=budget.key,
        day_receipt=day,
    )
    if any(
        balance[0] < UNIT * (1 if gate.reason == "admit" else 2)
        for gate in checks
        for balance in gate.balances[:2]
    ):
        raise ValueError("Missing historical hold in current books.")

    latest = ticket.opens
    seen = {old.pin, old.request}
    paid: list[tuple[UUID, int, int]] = []
    for i, (raw, key) in enumerate(zip(records, custody, strict=True)):
        row = checked_position(order, schedule[i], raw, key, latest)
        held, spent = row.reconcile(policy)
        if (
            row.operation in blocked
            or row.operation != uuid5(ticket.ticket, f"blind-v1/{i + 1}")
            or row.state not in ("answered", "skipped")
            or held
            or row.pin in seen
        ):
            raise ValueError("Unsettled or repeated R2 position.")
        blocked.add(row.operation)
        seen.add(row.pin)
        if row.state == "skipped":
            continue
        if any(balance[0] < UNIT for balance in row.postings[-1].balances[:2]):
            raise ValueError("Historical hold missing after settlement.")
        if row.request in seen or row.response in seen or row.request == row.response:
            raise ValueError("Repeated blind contact or result.")
        seen.update((row.request, row.response))
        budget.check(
            tuple(paid),
            sample=row.sample,
            slot=row.slot,
            day_used=sum(row.postings[0].prior[2]),
            ordinary=ordinary[row.operation],
            authorized_day=day,
        )
        latest = row.dispatched or latest
        paid.append((row.sample, row.slot, spent))
    return PanelExposure(
        UNIT,
        h.research_paid,
        sum(cost for _, _, cost in paid),
        prior_calls + len(paid),
        len(schedule) - len(records),
    )
