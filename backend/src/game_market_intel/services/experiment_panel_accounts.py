"""Read one independent, body-free SC161 statement before R2 admission.

The restricted reader verifies the snapshot, terminal contacts, absence of
other activity and late evidence. Its caller must compare both returned
heads with the separately replayed CitedPanel and bind the SQL ledger pin.
This projection has no authority to resolve, spend or release a reservation.
"""

from __future__ import annotations

import json
from datetime import datetime
from uuid import UUID, uuid5

from pydantic import Field, StrictBool

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    UNIT,
    PanelHistory,
    _legacy,
    verify_legacy,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import Check
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.storage.postgresql.evaluation_store import Frame

from .experiment_review import protocol
from .experiment_review_books import RecheckBooks, ReviewBooks
from .experiment_sealed_books import SealedBooks


class _Book(Frozen):
    record: Record
    trial: UUID
    seal: Hash
    ticket: Ticket
    budget: Budget
    recorded: datetime | None
    checks: tuple[Check, ...] = Field(max_length=4)


class _Panel(_Book):
    withdrawn: datetime
    heads: tuple[Hash, Hash]
    unresolved: tuple[UUID, ...] = Field(max_length=1)
    new_evidence: StrictBool


def _parse(
    reg: Registration, frames: tuple[Frame, ...]
) -> tuple[_Panel, dict[UUID, _Book]]:
    panel = None
    rows: dict[UUID, _Book] = {}
    if type(frames) is not tuple or len(frames) != 50:
        raise ValueError("Missing physical panel history.")
    for tag, lane, position, metadata, body in frames:
        if (
            body is not None
            or type(metadata) is not dict
            or type(lane) is not int
            or type(position) is not int
            or (tag, lane) not in (("panel", 0), ("research", 1), ("research", 2))
        ):
            raise ValueError("Unexpected accounting frame.")
        encoded = json.dumps(metadata, allow_nan=False)
        book = (_Panel if not lane else _Book).model_validate_json(encoded)
        row, budget = book.record, book.budget
        if (
            book.trial != reg.trial
            or book.ticket.lane != lane
            or not book.ticket.ticket.int
            or not row.operation.int
            or len(budget.samples) != 2
            or row.sample != budget.samples[(lane or 1) - 1]
            or position != (row.slot if lane else 1)
            or row.owner != reg.order.owner
            or (row.owner, row.study, row.approval)
            != (budget.owner, budget.study, budget.approval)
        ):
            raise ValueError("Foreign ticket, account or position.")
        if isinstance(book, _Panel):
            panel = book
        else:
            rows[row.operation] = book
    if panel is None or len(rows) != 49 or panel.record.operation in rows:
        raise ValueError("Missing or repeated settlement address.")
    return panel, rows


def _settlement(book: _Book, policy: ResearchCostPolicy, latest: datetime) -> int:
    row, ticket = book.record, book.ticket
    held, spent = row.reconcile(policy)
    end = book.recorded
    if held or ticket.stopped is None or end is None:
        raise ValueError("Missing final research settlement.")
    require_utc(end)
    if not latest <= end <= ticket.stopped:
        raise ValueError("Out of order research result.")
    if row.state == "skipped":
        if book.checks:
            raise ValueError("Risk check on a skipped position.")
        return spent
    if (
        row.state not in ("answered", "invalid")
        or not spent
        or row.issued is None
        or row.dispatched is None
        or not latest <= row.issued <= row.dispatched <= end
        or tuple(c.reason for c in book.checks) != ("reserve", "dispatch", "confirm")
    ):
        raise ValueError("Missing paid submission.")
    reserve, dispatch, confirm = book.checks
    for check in book.checks:
        check.verify(book.budget, charges()[row.slot - 1])
        if (
            check.ticket != ticket.ticket
            or check.operation != row.operation
            or check.checked.date() != row.issued.date()
        ):
            raise ValueError("Foreign risk check.")
    if (
        not row.issued <= reserve.checked <= row.dispatched <= dispatch.checked
        or not dispatch.checked <= confirm.checked <= end
        or confirm.checked >= ticket.deadline
        or reserve.balances != row.postings[0].balances
    ):
        raise ValueError("Late or inconsistent reservation.")
    return spent


def _research(
    reg: Registration,
    policy: ResearchCostPolicy,
    rows: dict[UUID, _Book],
    panel: _Panel,
) -> tuple[tuple[Record, ...], tuple[UUID, ...], int]:
    link, prefix = reg.continuation, reg.comparison
    third, frozen = reg.third, reg.frozen
    if (
        not link
        or not link.draft
        or not link.review
        or not link.recovery
        or not link.recheck
        or not link.sealed
        or not prefix
        or not third
        or not frozen
    ):
        raise ValueError("Incomplete SC161 linkage.")
    ordered: list[Record] = []
    studies: set[UUID] = set()
    tickets = {panel.ticket.ticket, link.ticket}
    total = 0

    def take(
        lane: int,
        ticket: UUID,
        seal: Hash,
        start: int,
        operations: tuple[UUID, ...],
        outcomes: tuple[str, ...] = (),
        consumed: int | None = None,
    ) -> tuple[Record, ...]:
        nonlocal total
        first = rows[operations[0]]
        t, budget = first.ticket, first.budget
        if (
            t.lane != lane
            or t.ticket != ticket
            or t.stopped is None
            or ticket in tickets
            or budget.study in studies
            or not t.opens < t.deadline
            or not t.opens <= t.stopped <= panel.ticket.opens
        ):
            raise ValueError("Different research ticket or closure.")
        studies.add(budget.study)
        tickets.add(ticket)
        require_utc(t.opens)
        require_utc(t.deadline)
        require_utc(t.stopped)
        prior: list[tuple[UUID, int, int]] = []
        result: list[Record] = []
        latest = t.opens
        for i, op in enumerate(operations):
            book = rows.pop(op)
            row = book.record
            if (
                book.seal != seal
                or book.ticket != t
                or book.budget != budget
                or row.slot != start + i
                or (row.slot <= 7 and op != uuid5(ticket, f"control-v1/{row.slot}"))
                or (row.state != outcomes[i] if outcomes else row.state == "invalid")
                or book.recorded is None
            ):
                raise ValueError("Different source, slot or judgment.")
            spent = _settlement(book, policy, latest)
            if spent:
                budget.check(
                    tuple(prior),
                    sample=row.sample,
                    slot=row.slot,
                    day_used=sum(row.postings[0].prior[2]),
                    ordinary=book.checks[0].ordinary,
                    authorized_day=book.checks[0].day_receipt,
                )
            latest = book.recorded
            prior.append((row.sample, row.slot, spent))
            result.append(row)
        actual = sum(cost for _, _, cost in prior)
        if consumed is not None and actual != consumed:
            raise ValueError("Different historical ticket charge.")
        total += actual
        ordered.extend(result)
        return tuple(result)

    take(1, link.origin, link.original_seal, 1, link.operations)
    draft, review, recovery = link.draft, link.review, link.recovery
    recheck, sealed = link.recheck, link.sealed
    (saved,) = take(1, draft.previous, draft.seal, 3, (draft.operation,))
    take(
        1,
        review.ticket,
        review.seal,
        4,
        (*review.operations, review.failed),
        ReviewBooks.outcomes,
        review.consumed,
    )
    (recovered,) = take(
        1, recovery.ticket, recovery.seal, 12, (recovery.operation,), ("invalid",)
    )
    take(
        1,
        recheck.ticket,
        recheck.seal,
        13,
        (*recheck.operations, recheck.failed),
        RecheckBooks.outcomes,
        recheck.consumed,
    )
    take(
        1,
        sealed.ticket,
        sealed.seal,
        19,
        sealed.operations,
        SealedBooks.outcomes,
        sealed.consumed,
    )
    pair = take(2, prefix.ticket, prefix.prior_seal, 1, prefix.operations)
    (last,) = take(2, third.ticket, third.prior_seal, 3, (third.operation,))
    controls = take(
        2,
        frozen.ticket,
        frozen.seal,
        4,
        (*frozen.operations, frozen.failed),
        ("answered",) * 4 + ("invalid",),
    )
    if (
        saved.response != draft.response_hash
        or saved.consumed != draft.consumed
        or digest(saved.model_dump(mode="json")) != draft.ledger
        or (recovered.request, recovered.response, recovered.consumed)
        != (recovery.request, recovery.response, recovery.consumed)
        or pair[0].sample != prefix.sample
        or tuple(r.request for r in pair) != prefix.inputs
        or digest([prefix.prior_seal, prefix.head, [r.binding() for r in pair]])
        != prefix.ledger
        or sum(r.consumed or 0 for r in pair) != prefix.consumed
        or (last.sample, last.request, last.response, last.evidence, last.consumed)
        != (
            third.sample,
            third.request,
            third.response_hash,
            third.response,
            third.consumed,
        )
        or digest(last.model_dump(mode="json")) != third.ledger
        or (controls[0].study, controls[0].sample) != (frozen.study, frozen.sample)
        or tuple(r.request for r in controls) != frozen.requests
        or tuple(r.response for r in controls) != frozen.responses
        or tuple(r.consumed for r in controls) != frozen.amounts
        or digest([frozen.seal, frozen.head, [r.binding() for r in controls]])
        != frozen.ledger
    ):
        raise ValueError("Different transferred evidence or cost.")

    tail = sorted(rows.values(), key=lambda x: x.record.slot)
    if len(tail) != 16 or tail[0].budget != reg.budget:
        raise ValueError("Missing current comparison suffix.")
    t = tail[0].ticket
    t.schedule(reg.order)
    t.references(reg)
    take(2, t.ticket, panel.seal, 8, tuple(b.record.operation for b in tail))
    omit = (review.failed, recheck.failed, frozen.failed)
    positions = tuple(r for r in ordered if r.operation not in omit)
    paid = tuple(r for r in ordered if r.state != "skipped")
    if len({r.request for r in (*paid, panel.record)}) != len(paid) + 1 or len(
        {r.response for r in paid}
    ) != len(paid):
        raise ValueError("Repeated request, response or operation.")
    return positions, tuple(r.operation for r in paid), total


def read(
    reg: Registration,
    policy: ResearchCostPolicy,
    historical_panel: Hash,
    frames: tuple[Frame, ...],
    expected_paid: int,
) -> tuple[PanelHistory, Record]:
    """Verify all physical entries against a separately established USD nano total."""
    policy.check_execution()
    try:
        reg_seal = reg.seal
        panel, rows = _parse(reg, frames)
        link = reg.continuation
        if (
            reg.order.rules.review_protocol != protocol()
            or type(expected_paid) is not int
            or panel.recorded is not None
            or panel.ticket.binding != historical_panel
            or panel.seal != reg_seal
            or panel.budget != reg.budget
            or not link
            or not link.sealed
            or panel.heads[0] != link.sealed.binding(reg_seal)
        ):
            raise ValueError("Unverified legacy panel.")
        ordered, submissions, total = _research(reg, policy, rows, panel)
        if total != expected_paid:
            raise ValueError("Unexpected actual research charges.")
        positions = tuple(r.operation for r in ordered)
        history = PanelHistory.model_validate(
            dict(
                version="paired-panel-risk-r2",
                order=reg.order,
                budget=reg.budget,
                ticket=panel.ticket,
                withdrawn=panel.withdrawn,
                checks=panel.checks,
                heads=panel.heads,
                positions=positions,
                submissions=submissions,
                research_paid=total,
                exposure=total + UNIT,
                unresolved=panel.unresolved,
                new_evidence=panel.new_evidence,
            )
        )
        verify_legacy(
            reg,
            history,
            paid=tuple(r.operation for r in ordered if r.state != "skipped"),
            positions=positions,
            panel=historical_panel,
            heads=panel.heads,
        )
        _legacy(history, panel.record, policy)
        return history, panel.record
    except (ValueError, TypeError, KeyError, IndexError, OverflowError):
        raise ValueError("Invalid SC161 accounting evidence.") from None
