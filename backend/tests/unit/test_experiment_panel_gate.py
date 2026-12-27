"""Synthetic blind gate. No production material, credentials or model calls."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest
import test_experiment_panel_risk as risk

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    TOTAL_LIMIT,
    UNIT,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.services import experiment_panel_admission as admission
from game_market_intel.services import experiment_panel_gate as gate
from game_market_intel.services.experiment_cited_round import Round
from game_market_intel.services.experiment_panel_gate import PanelGate
from game_market_intel.services.experiment_reference_gate import REFERENCE_TTL
from game_market_intel.services.experiment_sequence import Statement
from game_market_intel.services.experiment_snapshot import Contact, Snapshot

if TYPE_CHECKING:
    from test_experiment_cited_panel import _round, roster
    from test_experiment_progress import POLICY, Storage
else:
    from tests.unit.test_experiment_cited_panel import _round, roster
    from tests.unit.test_experiment_progress import POLICY, Storage


def _gate(current: Round, snap: Snapshot) -> PanelGate:
    panel, t = current.panel, current.journal.ticket
    order = panel.batch
    legacy = risk.OLD.model_copy(
        update=dict(
            owner=order.owner,
            selections=order.selections,
            opens=order.opens - timedelta(days=1),
            closes=order.opens - timedelta(hours=15),
        )
    )
    stop = legacy.opens + timedelta(minutes=1)
    prior = risk.ticket(legacy).model_copy(update=dict(stopped=stop))
    held = risk.unknown(risk.row(legacy, prior, 1))
    history = risk.HISTORY.model_copy(
        update=dict(
            order=legacy,
            budget=Budget.quoted(legacy, daily=None),
            ticket=prior,
            checks=risk.checks(prior, (held,)),
            withdrawn=stop,
            unresolved=(held.operation,),
        )
    )
    grant = Mock(
        allocated=False,
        inline=False,
        blocks=False,
        renewed=False,
        execution=panel.execution,
        history=history.pin(
            held, order, panel.registration.budget, t.ticket, t.deadline
        ),
        deadline=t.deadline,
        ticket=t.ticket,
        protocol=order.rules.review_protocol,
    )
    return PanelGate(
        grant,
        panel,
        history,
        held,
        snap,
        t.opens,
        t.opens + REFERENCE_TTL,
        digest("ledger"),
    )


def _statement(g: PanelGate, snap: Snapshot) -> Statement:
    reg = g.panel.registration
    return Statement(
        reg.seal,
        reg.budget.key,
        None,
        snap.ordinary,
        tuple(r.binding() for r in snap.slices[-1].records),
    )


def _balances(snap: Snapshot, events: tuple[Contact, ...] = ()) -> Snapshot:
    lane = snap.slices[-1]
    size = 1 + len(lane.records) + len(events)
    checks = risk.checks(lane.ticket, lane.records)[:size]
    ordinary = {}
    if lane.records:
        row = lane.records[0]
        checks = tuple(
            c.model_copy(
                update={
                    "checked": row.issued if c.reason == "reserve" else row.dispatched
                }
            )
            if c.operation
            else c
            for c in checks
        )
        ordinary[row.operation] = TOTAL_LIMIT
    return Snapshot((*snap.slices[:2], replace(lane, checks=checks)), events, ordinary)


def test_first_transition_and_the_same_sole_unconfirmed_issue(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    panel = roster(monkeypatch, linked=True)
    store = Storage(panel.batch, 0, panel.key, registration=panel.registration)
    store.ticket = store.ticket.model_copy(update=dict(opens=panel.opened))
    store.now = panel.opened
    start, empty = _round(panel, store)
    assert isinstance(start.step, Checkpoint)
    empty = _balances(empty)
    g = _gate(start, empty)
    g._books(empty, _statement(g, empty), start.step, POLICY, store.now)
    gate._proposal(start, start.step, POLICY)
    with pytest.raises(PermissionError):
        gate._proposal(start, replace(start.step, payload=b"different"), POLICY)
    with pytest.raises(PermissionError):
        g.review(Mock(reference_gate=None, panel_gate=g, policy=POLICY), start.step)

    store.mark(start.step)
    planned, before = _round(panel, store)
    first = planned.step
    assert isinstance(first, Action) and first.kind == "prepare"
    p = first.proposal
    assert p.checksum and p.request
    again, _ = _round(panel, store)
    assert again.step != first
    gate._proposal(again, first, POLICY)
    for bad in (
        replace(p, proof=digest("swapped")),
        replace(p, operation=g.old.operation),
        replace(p, slot=25),
        replace(p, request=p.request.model_copy(update={"nonce": digest("other")})),
    ):
        with pytest.raises(PermissionError):
            gate._proposal(again, replace(first, proposal=bad), POLICY)
    t = store.ticket
    worker = (t.ticket, t.binding, store.agent, 1, uuid4())
    reserve = (
        *worker,
        first.head,
        p.operation,
        p.sample,
        p.position,
        p.slot,
        p.proof,
        p.checksum,
        p.content,
    )
    gate._command(before, "prepare", first, reserve)
    with pytest.raises(PermissionError):
        gate._command(before, "prepare", first, (*reserve[:-1], b"different"))

    store.append("request", 1, p.content, p.proof)
    row = risk.unknown(risk.row(panel.batch, t, 1)).model_copy(
        update=dict(pin=p.proof, request=p.checksum, issued=store.now, dispatched=None)
    )
    store.rows.append(row)
    reserved, initial = _round(panel, store)
    action = reserved.step
    assert isinstance(action, Action) and action.kind == "reserved"
    initial = _balances(initial)
    g = replace(g, snapshot=initial)
    statement = _statement(g, initial)
    g._books(initial, statement, action, POLICY, store.now)
    with pytest.raises(PermissionError):
        g._books(initial, replace(statement, receipts=()), action, POLICY, store.now)
    with pytest.raises(PermissionError):
        g._books(initial, statement, action, POLICY, store.now + timedelta(days=1))
    with pytest.raises(ValueError):
        late = g.history.model_copy(update={"new_evidence": True})
        replace(g, history=late)._books(initial, statement, action, POLICY, store.now)

    identity = uuid4()
    issue = (*worker, action.head, p.operation, 0, identity)
    gate._command(initial, "contact", action, issue)
    with pytest.raises(PermissionError):
        gate._command(initial, "contact", action, (*issue[:-2], 1, identity))
    store.append("dispatch", 1, p.operation.bytes + bytes.fromhex(p.checksum), p.proof)
    store.rows[0] = row.model_copy(update={"dispatched": store.now})
    issued, after = _round(panel, store)
    sending = issued.step
    assert isinstance(sending, Action) and sending.kind == "unknown"
    contact = Contact(
        operation=p.operation,
        ordinal=0,
        contact=identity,
        worker=store.agent,
        generation=1,
        head=store.tip,
        issued=store.now,
        checked=None,
        received=None,
        status=None,
        fingerprint=None,
    )
    after = replace(after, slices=(*initial.slices[:2], after.slices[-1]))
    after = _balances(after, (contact,))
    gate._issued(initial, after)
    confirmation = (*worker, sending.head, p.operation, 0, identity)
    gate._command(after, "confirm", sending, confirmation)
    g._books(after, _statement(g, after), sending, POLICY, store.now)
    lane = after.slices[-1]
    for balance in (
        risk.books(UNIT, risk.PAID, active=1),
        risk.books(2 * UNIT, risk.PAID - 1, active=1),
    ):
        last = lane.checks[-1].model_copy(update={"balances": balance})
        altered = replace(lane, checks=(*lane.checks[:-1], last))
        insufficient = replace(after, slices=(*after.slices[:2], altered))
        with pytest.raises(PermissionError, match="legacy"):
            g._books(insufficient, _statement(g, after), sending, POLICY, store.now)
    for invalid in (
        (*confirmation[:-1], uuid4()),
        (*confirmation[:2], uuid4(), *confirmation[3:]),
        (*confirmation[:3], 2, *confirmation[4:]),
    ):
        with pytest.raises(PermissionError):
            gate._command(after, "confirm", sending, invalid)
    checked = contact.model_copy(update={"checked": store.now})
    for other in (
        initial,
        replace(after, events=(checked,)),
        replace(after, events=(contact, contact)),
        replace(after, ordinary={}),
    ):
        with pytest.raises(PermissionError):
            gate._issued(initial, other)

    # Bind only fake sessions/reads. No SQL factory or transport exists.
    _session(monkeypatch, g, reserved, issued, after, issue, confirmation)


def test_ordered_gate_keeps_each_invalid_vote_out_of_the_pending_request() -> None:
    from game_market_intel.research_reports.quality_pair.experiment_journal import (
        Request,
    )
    from game_market_intel.research_reports.quality_pair.experiment_progress import (
        Proposal,
    )
    from game_market_intel.services.experiment_sequence import Slice

    order, t, history = risk.ordered_case()
    closed = history.ticket.model_copy(update={"stopped": history.withdrawn})
    history = history.model_copy(update={"ticket": closed})
    budget = Budget.quoted(order, daily=None)
    reg = Mock(
        order=order,
        budget=budget,
        seal=digest("new registration"),
        continuation=None,
        frozen=None,
        second_execution=(),
    )
    token = history.pin(risk.HOLD, order, budget, t.ticket, t.deadline)
    grant = Mock(
        allocated=False,
        inline=False,
        blocks=False,
        renewed=False,
        ticket=t.ticket,
        deadline=t.deadline,
        protocol=order.rules.review_protocol,
        history=token,
    )
    pending = risk.unknown(risk.row(order, t, 1))
    proposal = Proposal(
        pending.operation,
        pending.sample,
        1,
        pending.slot,
        pending.pin,
        Request(nonce=digest("current nonce"), envelope={}),
    )
    action = Action("reserved", digest("new head"), proposal)
    pending = pending.model_copy(
        update={"request": proposal.checksum, "dispatched": None}
    )
    fees = risk.PAID + sum(item.paid for item in history.exclusions)
    checks = risk.checks(t, (pending,), fees)[:2]
    lane = Slice(t, (), (pending,), action.head, checks)
    snap = Snapshot((lane,), (), {pending.operation: TOTAL_LIMIT})
    g = PanelGate(
        grant,
        Mock(registration=reg, key=t.binding, inline=False, blocks=False),
        history,
        risk.HOLD,
        snap,
        t.opens,
        t.opens + REFERENCE_TTL,
        digest("reviewed ledger"),
    )
    statement = _statement(g, snap)
    g._books(snap, statement, action, POLICY, t.opens)
    for flag in ("allocated", "inline", "blocks", "renewed"):
        setattr(grant, flag, True)
        with pytest.raises(PermissionError):
            g._books(snap, statement, action, POLICY, t.opens)
        setattr(grant, flag, False)
    for old in history.exclusions:
        for foreign in (
            replace(proposal, operation=old.operation),
            replace(proposal, operation=old.ticket),
            replace(proposal, proof=old.response),
            replace(proposal, proof=old.request),
        ):
            bad = replace(action, proposal=foreign)
            with pytest.raises(PermissionError, match="Excluded|Repeated"):
                g._books(snap, statement, bad, POLICY, t.opens)
        wrong = pending.model_copy(update={"request": old.request})
        changed = replace(snap, slices=(replace(lane, records=(wrong,)),))
        with pytest.raises(PermissionError, match="legacy"):
            g._books(changed, _statement(g, changed), action, POLICY, t.opens)


def _session(
    mp: pytest.MonkeyPatch,
    original: PanelGate,
    reserved: Round,
    issued: Round,
    after: Snapshot,
    issue: tuple[object, ...],
    confirmation: tuple[object, ...],
) -> None:
    action, sending = reserved.step, issued.step
    assert isinstance(action, Action) and isinstance(sending, Action)
    panel = Mock(
        synthetic=False,
        registration=original.panel.registration,
        reviewers=original.panel.reviewers,
        inline=original.panel.inline,
        blocks=original.panel.blocks,
        execution=original.panel.execution,
        key=original.panel.key,
    )
    g = replace(original, panel=panel)
    b = Mock(
        registration=panel.registration,
        reference_gate=None,
        panel_gate=g,
        policy=calibrated_cost_policy(),
        custody=None,
        repair=None,
    )
    b.approval.reviewers = panel.reviewers
    now = g.observed_at + timedelta(seconds=2)
    b.clock.return_value = now
    b.snapshot.return_value = after
    queue = b.queue
    queue._session.return_value.admission_deadline = g.until
    queue.status.return_value = "accepted"
    mp.setattr(g.grant, "queue", Mock(return_value=queue))
    history = Mock()
    mp.setattr(admission, "verify_history", history)
    mp.setattr(gate, "independent", lambda _, snap: _statement(g, snap))
    reducer = Mock(return_value=reserved)
    mp.setattr(Round, "read", reducer)

    panel.execution = digest("foreign execution")
    with pytest.raises(PermissionError, match="independent"):
        g.review(b, action)
    history.assert_not_called()
    panel.execution = original.panel.execution
    panel.inline = not original.panel.inline
    with pytest.raises(PermissionError):
        g.review(b, action)
    history.assert_not_called()
    panel.inline = original.panel.inline
    panel.blocks = not original.panel.blocks
    with pytest.raises(PermissionError, match="independent"):
        g.review(b, action)
    history.assert_not_called()
    panel.blocks = original.panel.blocks
    assert g.review(b, action) == (g.observed_at, g.until)
    assert g.check(b, "contact", action, issue) == g.until
    queue.status.return_value = "reconcile"
    with pytest.raises(PermissionError, match="acceptance"):
        g.check(b, "contact", action, issue)
    reducer.return_value = issued
    assert g.check(b, "confirm", sending, confirmation) == g.until
    history.assert_called_with(b, g.grant, g.fingerprint)
    assert history.call_count == 4
    b.apply.assert_not_called()

    b.clock.return_value = g.until
    with pytest.raises(PermissionError, match="Stale"):
        g.check(b, "confirm", sending, confirmation)
    b.clock.return_value = now
    history.side_effect = PermissionError("revoked")
    with pytest.raises(PermissionError, match="revoked"):
        g.check(b, "confirm", sending, confirmation)
    history.side_effect = None
    queue._session.side_effect = [Mock(admission_deadline=g.until), Mock()]
    with pytest.raises(PermissionError, match="Changed"):
        g.check(b, "confirm", sending, confirmation)
