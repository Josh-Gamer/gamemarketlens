"""Reconcile all cost gates from the same restricted snapshot as a ticket.

A missing final confirmation on an unbound dispatch is unresolved risk.
Neither this audit nor the presence of a confirmation grants a send.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc

from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_accounting import Amount, Balances, Record
from .experiment_batch import Order, charges
from .experiment_budget import Budget
from .experiment_journal import Ticket
from .experiment_panel_compact import PANEL_PROTOCOLS

if TYPE_CHECKING:
    from .experiment_admission import Registration


class Check(Frozen):
    ticket: UUID
    operation: UUID | None
    reason: Literal["admit", "reserve", "dispatch", "confirm"]
    checked: datetime
    policy_id: str = Field(min_length=1, max_length=256)
    ordinary: Amount
    day_receipt: Hash | None
    effective: Amount
    owner_limit: Amount | None
    site_limit: Amount | None
    exposure: Amount
    balances: Balances

    def verify(self, budget: Budget, amount: int) -> None:
        require_utc(self.checked)
        day = budget.daily
        if (
            self.day_receipt != (day.receipt if day else None)
            or self.effective != (day.nano if day else self.ordinary)
            or self.exposure != amount
            or amount <= 0
        ):
            raise ValueError("Different authority or exposure.")
        extra = amount if self.reason == "admit" else 0
        for balance, limit in zip(
            self.balances,
            (self.owner_limit, self.site_limit, self.effective),
            strict=True,
        ):
            if (
                limit is not None
                and sum(balance[:3]) + extra > limit
                or not extra
                and balance[0] < amount
            ):
                raise ValueError("Uncovered exposure.")


def _admission(
    registration: Registration,
    ticket: Ticket,
    previous: tuple[Record, ...],
) -> int:
    """Mirror SC135 remaining_cost using only prior physical settlements."""
    budget = registration.budget
    link = registration.continuation
    if link is None:
        raise ValueError("Missing continuation.")
    if registration.order.rules.review_protocol in PANEL_PROTOCOLS:
        # Two non-executable markers. Original charges and the unresolved
        # contact stay in the separate signed historical reconciliation.
        if ticket.lane or previous or len(budget.samples) != 2:
            raise ValueError("No research allocation on R2.")
        return budget.review
    count = ticket.lane - 1 if ticket.lane else len(budget.samples)
    first_new = (
        len(link.execution_positions) + 1,
        len(registration.second_execution) + 1,
    )
    expected = (
        (sample, slot)
        for i, sample in enumerate(budget.samples[:count])
        for slot in range(first_new[i] if i < len(first_new) else 1, 24)
    )
    spent = 0
    seen = set(link.execution_positions)
    seen.update(registration.second_execution)
    if registration.frozen:
        seen.add(registration.frozen.failed)
    if link.review:
        seen.add(link.review.failed)
    if link.recheck:
        seen.add(link.recheck.failed)
    for row, position in zip(previous, expected, strict=True):
        if (
            (row.sample, row.slot) != position
            or (row.study, row.owner, row.approval)
            != (budget.study, budget.owner, budget.approval)
            or row.operation in seen
            or (
                registration.frozen
                and (
                    row.response in registration.frozen.responses
                    or (position == (budget.samples[1], 8) and row.state == "skipped")
                )
            )
            or (registration.third and row.response == registration.third.response_hash)
            or (
                link.recheck
                and position == (budget.samples[0], 19)
                and row.state == "skipped"
            )
            or (link.recovery is not None and row.response == link.recovery.response)
            or row.state not in ("answered", "skipped")
            or row.consumed is None
            or row.consumed < 0
            or row.consumed > budget.items[row.slot - 1]
            or (row.state == "skipped" and row.consumed != 0)
        ):
            raise ValueError("Invalid predecessor settlement.")
        seen.add(row.operation)
        spent += row.consumed
    if spent > budget.research:
        raise ValueError("Research ceiling exceeded.")
    remaining = budget.research - spent if ticket.lane else 0
    return min(budget.total - spent, budget.review + remaining)


def reconcile(
    order: Order,
    budget: Budget,
    ticket: Ticket,
    records: tuple[Record, ...],
    checks: tuple[Check, ...],
    *,
    previous: tuple[Record, ...] = (),
    seal: Hash,
    day_receipt: Hash | None,
    registration: Registration | None = None,
) -> dict[UUID, int]:
    """Return effective ordinary allowances for the separate posting audit."""
    budget.bind(order, expected=seal)
    if registration is not None and (
        registration.order != order or registration.budget != budget
    ):
        raise ValueError("Foreign statement.")
    refs = ticket.execution_references(registration) if registration else ()
    schedule = ticket.schedule(order)[len(refs) :]
    link = registration.continuation if registration else None
    blocked = set(link.execution_positions if link else ())
    if registration:
        blocked.update(registration.second_execution)
        if registration.frozen:
            blocked.add(registration.frozen.failed)
    if link and link.review:
        blocked.add(link.review.failed)
    if link and link.recheck:
        blocked.add(link.recheck.failed)
    if (
        not checks
        or len(records) > len(schedule)
        or (budget.daily.receipt if budget.daily else None) != day_receipt
    ):
        raise ValueError("Missing or foreign authority.")
    index = 0
    latest = ticket.opens

    def take(reason: str, operation: UUID | None, amount: int) -> Check:
        nonlocal index, latest
        if index >= len(checks):
            raise ValueError("Missing risk observation.")
        check = checks[index]
        check.verify(budget, amount)
        if (
            (check.ticket, check.operation, check.reason)
            != (ticket.ticket, operation, reason)
            or check.checked < latest
            or check.checked >= ticket.deadline
            or ticket.stopped is not None
            and check.checked > ticket.stopped
        ):
            raise ValueError("Foreign, late or reordered observation.")
        index += 1
        latest = check.checked
        return check

    n = len(order.selections)
    remaining = n - ticket.lane + 1 if ticket.lane else 0
    if registration is not None and registration.continuation is not None:
        amount = _admission(registration, ticket, previous)
    else:
        amount = order.review_nano + order.research_nano // n * remaining
    take("admit", None, amount)
    ordinary: dict[UUID, int] = {}
    for i, row in enumerate(records):
        if (
            (row.sample, row.slot) != schedule[i]
            or row.study != order.rules.study
            or row.owner != order.owner
            or row.approval != order.approval
            or row.operation in blocked
            or (
                registration
                and registration.frozen
                and (
                    row.response in registration.frozen.responses
                    or (
                        schedule[i] == (budget.samples[1], 8) and row.state == "skipped"
                    )
                )
            )
            or (
                link
                and link.recheck
                and schedule[i] == (budget.samples[0], 19)
                and row.state == "skipped"
            )
            or (link and link.recovery and row.response == link.recovery.response)
        ):
            raise ValueError("Foreign operation.")
        blocked.add(row.operation)
        if row.issued is None:
            if row.state != "skipped":
                raise ValueError("Missing reservation.")
            continue
        held = charges()[row.slot - 1]
        reserve = take("reserve", row.operation, held)
        if (
            not row.postings
            or row.postings[0].balances != reserve.balances
            or reserve.checked < row.issued
            or reserve.checked.date() != row.issued.date()
        ):
            raise ValueError("Reservation differs from posting.")
        ordinary[row.operation] = reserve.ordinary
        if row.dispatched is None:
            continue
        if row.dispatched < reserve.checked:
            raise ValueError("Dispatch predates reservation.")
        dispatch = take("dispatch", row.operation, held)
        if (
            dispatch.checked < row.dispatched
            or dispatch.checked.date() != row.issued.date()
        ):
            raise ValueError("Dispatch on the wrong day.")
        if (
            index == len(checks)
            and row.response is None
            and row.state is None
            and i + 1 == len(records)
        ):
            continue
        confirmed = take("confirm", row.operation, held)
        if confirmed.checked.date() != row.issued.date():
            raise ValueError("Expired confirmation.")
    if index != len(checks):
        raise ValueError("Unexpected risk observation.")
    return ordinary
