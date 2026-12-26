"""Replay a single synthetic blind operation without another transport."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import uuid4, uuid5

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import Check
from game_market_intel.services.experiment_panel import advance
from game_market_intel.services.experiment_panel_recovery import Finding, inspect
from game_market_intel.services.experiment_snapshot import Contact, Frame, Snapshot

if TYPE_CHECKING:
    from test_experiment_progress import POLICY, Storage, order, registration
    from test_experiment_review import setup_review
    from test_experiment_rounds import _reply
else:
    from tests.unit.test_experiment_progress import POLICY, Storage, order, registration
    from tests.unit.test_experiment_review import setup_review
    from tests.unit.test_experiment_rounds import _reply


@pytest.fixture(scope="module")
def ballot() -> Storage:
    panel, _ = setup_review()
    case = panel.cases[0]
    terms = order(
        panel.batch.rules, panel.batch.owner, case.inputs.spec.sample, panel.opened
    )
    reg = registration(terms)
    store = Storage(reg.order, 0, panel.key, registration=reg)
    start = advance(panel, store.recover(), POLICY)
    assert isinstance(start, Checkpoint)
    store.mark(start)
    action = advance(panel, store.recover(), POLICY)
    assert isinstance(action, Action) and action.proposal.request
    ask = panel.advance(
        (), expected=panel.key, at=panel.opened, nonce=action.proposal.request.nonce
    ).next_vote
    assert ask
    answer = _reply(ask.packet)
    rid = "resp_synthetic_blind"
    seal = ask.packet.seal(
        case.plan,
        answer,
        expected=ask.packet.key,
        context=digest(["private-context-v1", rid]),
    ).key
    store.record(action, rid, answer.model_dump(mode="json"), seal, panel)
    return store


def read(store: Storage, stage: str) -> tuple[Snapshot, Journal]:
    """Cut the same journal at each commit, keeping the original operation."""
    reg = store.registration
    step = store.recover().steps[0]
    row, t = step.ledger, store.ticket
    assert reg and step.reply and row.issued and row.dispatched
    before = t.model_copy(
        update=dict(ticket=uuid4(), lane=1, binding=digest("prior"), stopped=t.opens)
    )
    hold = row.postings[0]
    admission = Check(
        ticket=before.ticket,
        operation=None,
        reason="admit",
        checked=t.opens,
        policy_id="synthetic",
        ordinary=reg.budget.total + sum(hold.prior[2]),
        day_receipt=None,
        effective=reg.budget.total + sum(hold.prior[2]),
        owner_limit=None,
        site_limit=None,
        exposure=reg.budget.total,
        balances=hold.prior,
    )
    reserve = admission.model_copy(
        update=dict(
            ticket=t.ticket,
            operation=row.operation,
            checked=row.issued,
            reason="reserve",
            exposure=hold.held_change,
            balances=hold.balances,
        )
    )
    dispatch = reserve.model_copy(
        update=dict(reason="dispatch", checked=row.dispatched)
    )
    issued = stage not in {"absent", "reserved"}
    checked = issued and stage != "issued"
    received = checked and stage != "checked"
    event = Contact(
        operation=row.operation,
        ordinal=0,
        contact=uuid4(),
        worker=store.agent,
        generation=1,
        head=store.entries[2].head,
        issued=row.dispatched,
        checked=row.dispatched if checked else None,
        received=step.completed if received else None,
        status="queued" if stage == "pending" else "completed" if received else None,
        fingerprint=step.reply.remote.response_sha256 if received else None,
    )
    count = {"absent": 1, "reserved": 2, "answered": 4}.get(stage, 3)
    entries = tuple(store.entries[:count])
    meta: dict[str, object] = dict(
        scope=reg.scope,
        seal=reg.seal,
        day=None,
        tickets=2,
        positions=int(count > 1),
        contacts=int(issued),
    )
    frames: list[Frame] = [("packet", -1, 0, meta, reg.pack())]
    for ticket, size, head, amount in (
        (before, 0, before.binding, reg.budget.total),
        (t, count, entries[-1].head, reg.budget.review),
    ):
        header = dict(ticket=ticket.model_dump(mode="json"), entries=size, head=head)
        gate = admission.model_copy(update=dict(ticket=ticket.ticket, exposure=amount))
        frames.append(("ticket", ticket.lane, 0, header, None))
        frames.append(("check", ticket.lane, 0, gate.model_dump(mode="json"), None))
    for entry in entries:
        fields = entry.model_dump(mode="json", exclude={"content"})
        frames.append(("entry", 0, entry.seq, fields, entry.content))
    if count > 1:
        if stage != "answered":
            row = row.model_copy(
                update=dict(
                    state=None,
                    dispatched=row.dispatched if issued else None,
                    response=row.response if received else None,
                    consumed=None,
                    bill=None,
                    evidence=None,
                    postings=(hold,),
                )
            )
        frames.append(("record", 0, 1, row.model_dump(mode="json"), None))
        frames.append(("check", 0, 4, reserve.model_dump(mode="json"), None))
    if issued:
        frames.append(("check", 0, 5, dispatch.model_dump(mode="json"), None))
        frames.append(("contact", 0, 31, event.model_dump(mode="json"), None))
    if checked:
        gate = dispatch.model_copy(update={"reason": "confirm"})
        frames.append(("check", 0, 6, gate.model_dump(mode="json"), None))
    snap = Snapshot.read(
        reg, tuple(frames), POLICY, seal=reg.seal, budget=reg.budget.key, day=None
    )
    lane = snap.slices[-1]
    journal = Journal.read(
        reg.order,
        t,
        lane.entries,
        lane.records,
        expected=reg.scope,
        head=lane.head,
        policy=POLICY,
        registration=reg,
    )
    return snap, journal


def test_interruption_never_authorizes_a_retry_or_infers_zero_cost(
    ballot: Storage,
) -> None:
    op = ballot.rows[0].operation
    hold = charges()[23]
    for expected in (
        Finding("absent", False, None, None, "reservation"),
        Finding("reserved", False, hold, None, "reservation"),
        Finding("issued", False, hold, None, "confirmation"),
        Finding("checked", False, hold, None, "provider_receipt"),
        Finding("pending", False, hold, None, "provider_receipt"),
        Finding("terminal", False, hold, None, "settlement"),
        Finding("answered", False, 0, ballot.spent, "none"),
    ):
        snap, journal = read(ballot, expected.stage)
        for at, revoked in (
            (ballot.now, False),
            (ballot.now, True),
            (ballot.ticket.deadline, False),
        ):
            result = inspect(snap, journal, op, POLICY, at=at, withdrawn=revoked)
            assert result == replace(expected, closed=revoked or at != ballot.now)
            assert "resp_synthetic" not in repr(result) and str(op) not in repr(result)


def test_mixed_cursors_and_ambiguous_postings_fail_closed(ballot: Storage) -> None:
    snap, journal = read(ballot, "answered")
    pending, waiting = read(ballot, "checked")
    _, bound = read(ballot, "terminal")
    assert waiting.head == bound.head
    previous, lane = snap.slices
    (event,) = snap.events
    (row,) = lane.records
    op = row.operation
    duplicate = replace(previous, records=(row,))
    foreign = lane.ticket.model_copy(update={"ticket": uuid4()})
    wrong = row.model_copy(update={"consumed": ballot.spent + 1})
    bad = replace(lane, records=(wrong,))
    altered = replace(journal, steps=(replace(journal.steps[0], ledger=wrong),))
    for observed, cursor, target in (
        (pending, bound, op),
        (snap, replace(journal, ticket=foreign), op),
        (snap, journal, uuid5(foreign.ticket, "blind-v1/1")),
        (pending, waiting, uuid5(waiting.ticket.ticket, "blind-v1/2")),
        (replace(snap, slices=(duplicate, lane)), journal, op),
        (replace(snap, events=(event, event)), journal, op),
        (replace(snap, events=()), journal, op),
        (replace(snap, slices=(previous, bad)), altered, op),
        (replace(snap, slices=(previous, replace(lane, checks=()))), journal, op),
    ):
        result = inspect(
            observed, cursor, target, POLICY, at=ballot.now, withdrawn=False
        )
        assert result == Finding("inconsistent", True, None, None, "custody")
