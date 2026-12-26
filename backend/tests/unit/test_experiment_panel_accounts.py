"""Fifty synthetic ledger frames, with no model body or database access."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta
from uuid import UUID, uuid4, uuid5

import pytest
import test_experiment_panel_risk as risk

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.services.experiment_panel_accounts import read
from game_market_intel.services.experiment_review import protocol
from game_market_intel.storage.postgresql.evaluation_store import Frame
from tools.verification.experiment_ledger_audit import invoice

pair = risk.pair
candidates = risk.candidates
case = risk.case
probe = risk.probe
review = risk.review
frozen = risk.frozen
legacy = risk.legacy

POLICY = calibrated_cost_policy(synthetic=True)
PAID = 45 * 15000
type Statement = tuple[Registration, str, tuple[Frame, ...]]


def _paid(
    budget: Budget,
    lane: int,
    op: UUID,
    slot: int,
    stamp: datetime,
    state: str,
) -> Record:
    held = charges()[slot - 1]
    prior = risk.books(0, PAID)
    active = risk.books(held, PAID, active=1)
    debit = Posting(
        reason="reserve",
        account_day=stamp.date(),
        held_change=held,
        spent_change=0,
        prior=prior,
        balances=active,
    )
    settled = Posting(
        reason="settle",
        account_day=stamp.date(),
        held_change=-held,
        spent_change=15000,
        prior=active,
        balances=risk.books(0, PAID + 15000),
    )
    row = invoice(risk.OLD, 1, 1, stamp, stamp).model_copy(
        update=dict(
            owner=budget.owner,
            study=budget.study,
            approval=budget.approval,
            sample=budget.samples[lane - 1],
            operation=op,
            slot=slot,
            pin=digest(["proof", str(op)]),
            evidence=digest(["evidence", str(op)]),
            request=digest(["packet", str(op)]),
            response=digest(["reply", str(op)]),
            state=state,
            postings=(debit, settled),
        )
    )
    if state == "skipped":
        return risk.unknown(row).model_copy(
            update=dict(
                request=None,
                state=state,
                issued=None,
                dispatched=None,
                consumed=0,
                postings=(),
                evidence=row.pin,
            )
        )
    return row


def _frame(reg: Registration, t: Ticket, seal: str, budget: Budget, r: Record) -> Frame:
    gates = risk.checks(t, (r,))
    checks = [
        gate.model_copy(
            update=dict(
                exposure=charges()[r.slot - 1] if gate.operation else gate.exposure,
                balances=(
                    r.postings[0].balances if gate.operation else risk.books(0, PAID)
                ),
                day_receipt=budget.daily.receipt if budget.daily else None,
                effective=budget.daily.nano if budget.daily else gate.ordinary,
            )
        ).model_dump(mode="json")
        for gate in (gates[1:] if t.lane else gates)
    ]
    data: dict[str, object] = dict(
        record=r.model_dump(mode="json"),
        trial=str(reg.trial),
        ticket=t.model_dump(mode="json"),
        seal=seal,
        budget=budget.model_dump(mode="json"),
        recorded=t.opens.isoformat() if t.lane else None,
        checks=checks,
    )
    tag = "research" if t.lane else "panel"
    return tag, t.lane, r.slot if t.lane else 1, data, None


@pytest.fixture(scope="module")
def statement(legacy: risk.Legacy) -> Statement:
    reg, historical, _ = legacy
    link, prefix, third, saved = reg.continuation, reg.comparison, reg.third, reg.frozen
    assert link and link.draft and link.review and link.recovery and link.recheck
    assert link.sealed and link.lookup_retry and prefix and third and saved
    rules = reg.order.rules.model_copy(update={"review_protocol": protocol()})
    order = reg.order.model_copy(update={"rules": rules})
    budget = reg.budget.model_copy(update={"scope": order.key})
    frames: list[Frame] = []

    def group(
        lane: int,
        seal: str,
        ticket: UUID,
        start: int,
        operations: tuple[UUID, ...],
        *,
        sample: UUID | None = None,
        study: UUID | None = None,
        current: bool = False,
    ) -> tuple[Record, ...]:
        when = order.opens + timedelta(seconds=len(frames) - (0 if current else 300))
        t = Ticket(
            lane=lane,
            ticket=ticket,
            binding=digest(str(ticket)),
            opens=when,
            deadline=when + timedelta(minutes=2),
            stopped=when + timedelta(seconds=1),
        )
        old = budget
        if not current:
            old = budget.model_copy(
                update=dict(
                    samples=(uuid4(), sample or uuid4()),
                    study=study or uuid4(),
                    approval=digest(str(uuid4())),
                )
            )
        records = []
        for slot, op in enumerate(operations, start):
            state = "answered"
            if slot == 17 or lane == 1 and slot in (9, 10):
                state = "skipped"
            if lane == 1 and (slot == 12 or start == 13 and slot == 19):
                state = "invalid"
            if lane == 2 and slot == 8 and not current:
                state = "invalid"
            r = _paid(old, lane, op, slot, when, state)
            frames.append(_frame(reg, t, seal, old, r))
            records.append(r)
        return tuple(records)

    ops = tuple(uuid5(link.origin, f"control-v1/{i}") for i in (1, 2))
    group(1, link.original_seal, link.origin, 1, ops)
    d, a, b, c = link.draft, link.review, link.recovery, link.recheck
    (draft,) = group(1, d.seal, d.previous, 3, (d.operation,))
    group(1, a.seal, a.ticket, 4, (*a.operations, a.failed))
    (recover,) = group(1, b.seal, b.ticket, 12, (b.operation,))
    group(1, c.seal, c.ticket, 13, (*c.operations, c.failed))
    tail = link.sealed
    group(1, tail.seal, tail.ticket, 19, tail.operations)
    first = group(
        2, prefix.prior_seal, prefix.ticket, 1, prefix.operations, sample=prefix.sample
    )
    (last,) = group(
        2, third.prior_seal, third.ticket, 3, (third.operation,), sample=third.sample
    )
    controls = group(
        2,
        saved.seal,
        saved.ticket,
        4,
        (*saved.operations, saved.failed),
        sample=saved.sample,
        study=saved.study,
    )
    paid = prefix.model_copy(
        update=dict(
            ledger=digest(
                [prefix.prior_seal, prefix.head, [r.binding() for r in first]]
            ),
            inputs=tuple(r.request for r in first),
            consumed=30000,
        )
    )
    prior = third.model_copy(
        update=dict(
            ledger=digest(last.model_dump(mode="json")),
            request=last.request,
            response_hash=last.response,
            response=last.evidence,
            consumed=15000,
        )
    )
    fixed = saved.model_copy(
        update=dict(
            ledger=digest([saved.seal, saved.head, [r.binding() for r in controls]]),
            requests=tuple(r.request for r in controls),
            responses=tuple(r.response for r in controls),
        )
    )
    live = link.model_copy(
        update=dict(
            operations=ops,
            draft=d.model_copy(
                update=dict(
                    consumed=15000,
                    response_hash=draft.response,
                    ledger=digest(draft.model_dump(mode="json")),
                )
            ),
            review=a.model_copy(update=dict(consumed=7 * 15000)),
            recovery=b.model_copy(
                update=dict(
                    request=recover.request, response=recover.response, consumed=15000
                )
            ),
            recheck=c.model_copy(update=dict(consumed=6 * 15000)),
            sealed=tail.model_copy(update=dict(consumed=5 * 15000)),
            lookup_retry=link.lookup_retry.model_copy(
                update=dict(comparison=paid, third=prior)
            ),
        )
    )
    source = reg.model_copy(
        update=dict(
            order=order, scope=order.key, budget=budget, continuation=live, frozen=fixed
        )
    )
    group(2, source.seal, uuid4(), 8, historical.positions[-16:], current=True)
    stamp = order.opens + timedelta(minutes=2)
    end = stamp + timedelta(seconds=10)
    t = historical.ticket.model_copy(update=dict(opens=stamp, stopped=end))
    held = risk.unknown(
        _paid(budget, 1, historical.unresolved[0], 24, stamp, "answered")
    )
    panel = _frame(source, t, source.seal, budget, held)
    panel[3].update(
        withdrawn=end.isoformat(),
        heads=[tail.binding(source.seal), digest("second closure")],
        unresolved=[str(held.operation)],
        new_evidence=False,
    )
    return source, t.binding, (*frames, panel)


def test_all_four_invalid_bills_count_once(statement: Statement) -> None:
    reg, key, frames = statement
    h, hold = read(reg, POLICY, key, frames[::-1], PAID)
    assert h.research_paid == PAID and h.exposure == PAID + UNIT
    assert len(h.positions) == 46 and len(h.submissions) == 45
    assert hold.state is None and hold.reconcile(POLICY) == (UNIT, 0)
    assert reg.continuation and reg.continuation.recovery
    assert h.positions[11] == reg.continuation.recovery.operation
    assert h.positions[11] in h.submissions
    with pytest.raises(ValueError):
        read(reg, POLICY, key, frames, PAID + 1)
    with pytest.raises(ValueError):
        read(reg, POLICY, key, frames, PAID + UNIT)
    with pytest.raises(ValueError):
        read(reg, POLICY, digest("wrong panel"), frames, PAID)


def test_reject_wrong_ticket_role_ledger_or_unknown(statement: Statement) -> None:
    reg, key, frames = statement
    for broken in (frames[:-1], (*frames[1:], frames[1])):
        with pytest.raises(ValueError):
            read(reg, POLICY, key, broken, PAID)
    mutations: tuple[tuple[int, str, object], ...] = (
        (2, "seal", digest("wrong predecessor")),
        (28, "trial", str(uuid4())),
        (32, "checks", []),
        (11, "ticket", frames[12][3]["ticket"]),
        (49, "new_evidence", True),
        (49, "unresolved", []),
        (49, "heads", [digest("old root"), digest("second closure")]),
    )
    for index, field, value in mutations:
        altered = deepcopy(frames)
        altered[index][3][field] = value
        with pytest.raises(ValueError):
            read(reg, POLICY, key, altered, PAID)
    records: tuple[tuple[int, str, object], ...] = (
        (12, "state", "answered"),
        (11, "state", "answered"),
        (26, "sample", str(uuid4())),
        (38, "approval", digest("foreign approval")),
        (49, "response", digest("late")),
        (0, "postings", []),
        (3, "operation", str(uuid4())),
        (21, "bill", {}),
        (19, "state", "answered"),
    )
    for index, field, value in records:
        altered = deepcopy(frames)
        data = altered[index][3]["record"]
        assert isinstance(data, dict)
        data[field] = value
        with pytest.raises(ValueError):
            read(reg, POLICY, key, altered, PAID)
