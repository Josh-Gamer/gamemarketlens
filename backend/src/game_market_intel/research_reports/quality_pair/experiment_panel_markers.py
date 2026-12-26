"""Two closed, non-executable pointers for a separately registered R2 panel."""

from __future__ import annotations

from datetime import timedelta
from hashlib import sha256
from uuid import UUID

from .experiment_admission import Registration
from .experiment_journal import Ticket
from .experiment_panel_relations import PROTOCOL


def markers(registration: Registration) -> tuple[Ticket, Ticket]:
    """Derive current heads. The historical pair is verified independently."""
    reg = registration
    link, order = reg.continuation, reg.order
    if (
        link is None
        or order.rules.review_protocol != PROTOCOL
        or len(order.selections) != 2
        or not link.ticket.int
    ):
        raise ValueError("No R2 reference registration.")
    seal = reg.seal
    end = min(order.closes, order.opens + timedelta(seconds=order.rules.max_seconds))

    def pin(label: str) -> str:
        return sha256(f"sealed-panel-r2:{seal}:{label}".encode("ascii")).hexdigest()

    second = UUID(hex=pin("ticket")[:32])
    if not second.int or second in {
        order.rules.study,
        order.owner,
        reg.trial,
        *reg.budget.samples,
        link.origin,
        link.ticket,
        *link.execution_positions,
        *reg.second_execution,
    }:
        raise ValueError("Repeated R2 marker identity.")

    def reference(lane: int, ticket: UUID, binding: str) -> Ticket:
        item = Ticket(
            ticket=ticket,
            lane=lane,
            binding=binding,
            opens=order.opens,
            deadline=end,
            stopped=order.opens,
        )
        item.schedule(order)
        return item

    return (
        reference(1, link.ticket, pin("first")),
        reference(2, second, pin("second")),
    )
