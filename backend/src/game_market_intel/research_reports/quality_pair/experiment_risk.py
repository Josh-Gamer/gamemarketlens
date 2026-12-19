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


def reconcile(
    order: Order,
    budget: Budget,
    ticket: Ticket,
    records: tuple[Record, ...],
    checks: tuple[Check, ...],
    *,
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
    refs = ticket.references(registration) if registration is not None else ()
    schedule = ticket.schedule(order)[len(refs) :]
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
    take("admit", None, order.review_nano + order.research_nano // n * remaining)
    ordinary: dict[UUID, int] = {}
    for i, row in enumerate(records):
        if (
            (row.sample, row.slot) != schedule[i]
            or row.study != order.rules.study
            or row.owner != order.owner
            or row.approval != order.approval
            or row.operation in ordinary
            or row.operation in refs
        ):
            raise ValueError("Foreign operation.")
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
