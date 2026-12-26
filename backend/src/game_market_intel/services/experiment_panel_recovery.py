"""Read-only reconciliation of one blind operation after an interrupted turn.

Use the authenticated Snapshot.read projection after independent statement
confirmation, and its verified panel journal. Never return a ballot, nonce,
request or provider identifier. Blind requests are synchronous and unstored.
A check describes missing evidence only. It cannot authorize a lookup, send,
release, settlement or continued execution, even on a still-open ticket.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID, uuid5

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.quality_pair.experiment_accounting import Final
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    _Cursor,
    inherited_position,
)

from .experiment_snapshot import Contact, Snapshot, _inspect

type Stage = (
    Final
    | Literal[
        "absent", "reserved", "issued", "checked", "pending", "terminal", "inconsistent"
    ]
)
type Check = Literal[
    "custody", "reservation", "confirmation", "provider_receipt", "settlement", "none"
]


@dataclass(frozen=True)
class Finding:
    """Amounts are USD nano. Unsettled spend remains unknown."""

    stage: Stage
    closed: bool
    held: int | None
    spent: int | None
    next_check: Check


def _panel_contacts(snapshot: Snapshot, journal: Journal) -> dict[UUID, Contact]:
    if not snapshot.slices:
        raise ValueError("Missing panel.")
    lane = snapshot.slices[-1]
    ticket = journal.ticket
    rows = tuple(r for part in snapshot.slices for r in part.records)
    operations = {r.operation for r in rows}
    responses = [r.response for r in rows if r.response is not None]
    if (
        ticket.lane
        or ticket != lane.ticket
        or journal.prefix
        or journal.head != lane.head
        or len(journal.steps) != len(lane.records)
        or len({s.ticket.ticket for s in snapshot.slices}) != len(snapshot.slices)
        or any(not s.ticket.lane for s in snapshot.slices[:-1])
        or len(operations) != len(rows)
        or len(set(responses)) != len(responses)
        or len({e.contact for e in snapshot.events}) != len(snapshot.events)
        or any(e.operation not in operations for e in snapshot.events)
    ):
        raise ValueError("Different or duplicate custody records.")

    # Reuse journal and contact checks to reject mixed cursors even if the
    # last dispatch head stayed unchanged across a receipt binding.
    cursor = _Cursor(ticket, lane.entries)
    if (
        len(journal.checkpoints) not in (1, 2)
        or cursor.take("panel", 0) != journal.checkpoints[0]
        or journal.checkpoints[0].evidence != ticket.binding
    ):
        raise ValueError("Missing panel checkpoint.")
    for i, row in enumerate(lane.records, 1):
        if (
            row.slot <= 23
            or row.operation != uuid5(ticket.ticket, f"blind-v1/{i}")
            or cursor.consume(i, row) != journal.steps[i - 1]
            or (i < journal.position and journal.steps[i - 1].state != "done")
        ):
            raise ValueError("Different panel position.")
    if len(journal.checkpoints) == 2:
        if cursor.take("review", journal.position) != journal.checkpoints[1]:
            raise ValueError("Different panel seal.")
    if cursor.tip != lane.head or cursor.index != len(lane.entries):
        raise ValueError("Incomplete panel cursor.")
    panel_ops = {row.operation for row in lane.records}
    events = tuple(e for e in snapshot.events if e.operation in panel_ops)
    _inspect(lane, journal, events)
    return {e.operation: e for e in events}


def inspect(
    snapshot: Snapshot,
    journal: Journal,
    operation: UUID,
    policy: ResearchCostPolicy,
    *,
    at: datetime,
    withdrawn: bool,
) -> Finding:
    """Use server time and withdrawal evidence, never client assertions."""
    try:
        require_utc(at)
        ticket = journal.ticket
        if type(withdrawn) is not bool or at < ticket.opens:
            raise ValueError("Unverified ticket state.")
        closed = withdrawn or ticket.stopped is not None or at >= ticket.deadline
        events = _panel_contacts(snapshot, journal)
        step = next((s for s in journal.steps if s.ledger.operation == operation), None)
        if step is None:
            if (
                operation != uuid5(ticket.ticket, f"blind-v1/{journal.position + 1}")
                or len(journal.checkpoints) != 1
                or journal.position >= 18 * (len(snapshot.slices) - 1)
                or (journal.steps and journal.steps[-1].state != "done")
                or any(
                    r.operation == operation for s in snapshot.slices for r in s.records
                )
            ):
                raise ValueError("Unrelated operation.")
            return Finding("absent", closed, None, None, "reservation")

        row = step.ledger
        if step.request is not None:
            step.request.cost(policy, operation, row.slot)
        held, spent = row.reconcile(
            policy,
            inherited=inherited_position(
                journal.review_protocol, ticket.lane, step.prepared.position
            ),
        )
        event = events.get(operation)
        checks = snapshot.slices[-1].checks
        gates = tuple(c for c in checks if c.operation == operation)
        expected = [] if row.issued is None else ["reserve"]
        if event:
            expected.append("dispatch")
            if event.checked is not None:
                expected.append("confirm")
        if (
            [g.reason for g in gates] != expected
            or any(g.ticket != ticket.ticket or g.checked > at for g in gates)
            or (event and (event.received or event.checked or event.issued) > at)
            or (step.completed is not None and step.completed > at)
        ):
            raise ValueError("Unconfirmed panel activity.")
        if row.state is not None:
            return Finding(row.state, closed, held, spent, "none")
        if event is None:
            return Finding("reserved", closed, held, None, "reservation")
        if event.checked is None:
            return Finding("issued", closed, held, None, "confirmation")
        if event.received is None:
            # A committed pre-send check proves neither delivery nor non-delivery.
            return Finding("checked", closed, held, None, "provider_receipt")
        if event.pending:
            return Finding("pending", closed, held, None, "provider_receipt")
        return Finding("terminal", closed, held, None, "settlement")
    except (ValueError, ResearchCostUnavailable):
        return Finding("inconsistent", True, None, None, "custody")
