"""Synthetic preflight of cumulative charges after a withdrawn window."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from uuid import UUID, uuid4, uuid5

import pytest
from test_experiment_accounting import balances
from test_experiment_incident import example

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
    Record,
    positions,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Continuation,
    Registration,
    SettledDraft,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    route,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import _admission
from game_market_intel.services.experiment_carry import (
    Carry,
    Suffix,
    check_next,
    quote,
    reconcile,
)
from game_market_intel.services.experiment_incident import Incident, Readback
from tools.verification.experiment_ledger_audit import invoice


def setup() -> tuple[Incident, Readback, Registration]:
    event, _, archive = example()
    source = archive.view.registration
    start = archive.view.now + timedelta(days=1)
    now = start + timedelta(minutes=1)
    view = replace(archive.view, now=now, until=now + timedelta(minutes=2))
    old = source.order
    order = old.model_copy(
        update={
            "rules": old.rules.model_copy(update={"study": uuid4()}),
            "approval": digest("new approval"),
            "opens": start,
            "closes": start + (old.closes - old.opens),
        }
    )
    daily = source.budget.daily
    assert daily
    budget = Budget.quoted(
        order, daily=daily.model_copy(update={"receipt": digest("new day")})
    )
    return (
        event,
        view,
        source.model_copy(
            update={"scope": order.key, "order": order, "budget": budget}
        ),
    )


def closed_prefix() -> tuple[Incident, Readback, Carry, Suffix]:
    event, view, draft = setup()
    proof = quote(event, view, draft, batch=event.batch)
    packet = draft.model_copy(update={"budget": proof.budget})
    assert proof.budget.daily
    return event, view, proof, Suffix(packet, (), (), {}, proof.budget.daily.receipt)


def verify(
    event: Incident,
    view: Readback,
    proof: Carry,
    suffix: Suffix,
    slot: int,
    *,
    used: int = 0,
    head: str | None = None,
    operation: UUID | None = None,
) -> None:
    check_next(
        event,
        view,
        suffix,
        reviewed=proof.key,
        head=head or suffix.head,
        operation=uuid4() if operation is None else operation,
        batch=event.batch,
        sample=suffix.target.targets[0].sample,
        slot=slot,
        day_used=used,
        ordinary=0,
    )


def test_same_charge_once_across_midnight_and_unadjusted_roster_rejected() -> None:
    event, view, proof, suffix = closed_prefix()
    original = view.registration.budget
    paid = event.closure.posted
    assert paid > 0 and event.closure.unknown == 1
    assert proof.budget.total == original.total - paid
    assert proof.budget.research == original.research - paid
    assert proof.budget.review == original.review
    assert proof.budget.phases == original.phases
    assert proof.budget.items == original.items
    assert proof.operations == tuple(r.operation for r in view.records)
    assert proof == quote(event, view, suffix.target, batch=event.batch)
    assert all(r.postings[0].account_day < view.now.date() for r in view.records)
    verify(event, view, proof, suffix, 3)
    for slot in (1, 2, 4):
        with pytest.raises(PermissionError):
            verify(event, view, proof, suffix, slot)
    for field in ("total", "research"):
        budget = proof.budget.model_copy(update={field: getattr(original, field)})
        changed = suffix.target.model_copy(update={"budget": budget})
        with pytest.raises((ValueError, PermissionError)):
            verify(event, view, proof, replace(suffix, target=changed), 3)
    with pytest.raises(PermissionError):
        wrong = proof.model_copy(update={"ledger": digest("other")})
        verify(event, view, wrong, suffix, 3)
    assert event.closure.posted == paid and not view.trace.receipts[-1].confirmed


def test_fresh_daily_receipt_and_phase_both_gate_the_first_unpaid_position() -> None:
    event, view, proof, suffix = closed_prefix()
    day = proof.budget.daily
    assert day
    used = day.nano - charges()[2]
    verify(event, view, proof, suffix, 3, used=used)
    with pytest.raises(ValueError):
        verify(event, view, proof, suffix, 3, used=used + 1)
    with pytest.raises(ValueError):
        verify(event, view, proof, replace(suffix, day=view.day), 3)
    limit = charges()[2] + event.closure.posted
    for delta in (0, -1):
        phases = (limit + delta, *proof.budget.phases[1:])
        tight = proof.budget.model_copy(update={"phases": phases})
        packet = suffix.target.model_copy(update={"budget": tight})
        checked = quote(event, view, packet, batch=event.batch)
        assert checked.budget == tight
        if delta:
            with pytest.raises(ValueError, match="ceiling"):
                verify(event, view, checked, replace(suffix, target=packet), 3)
        else:
            verify(event, view, checked, replace(suffix, target=packet), 3)


def test_reordered_same_games_or_weaker_daily_terms_do_not_match() -> None:
    event, view, draft = setup()
    daily = draft.budget.daily
    assert daily
    expanded = daily.model_copy(update={"nano": daily.nano + 1})
    wider = draft.budget.model_copy(update={"daily": expanded})
    with pytest.raises(ValueError):
        quote(
            event, view, draft.model_copy(update={"budget": wider}), batch=event.batch
        )
    order = draft.order.model_copy(update={"selections": draft.order.selections[::-1]})
    changed = draft.model_copy(
        update={
            "order": order,
            "scope": order.key,
            "targets": draft.targets[::-1],
            "budget": Budget.quoted(order, daily=daily),
        }
    )
    changed.pack()
    with pytest.raises(ValueError):
        quote(event, view, changed, batch=event.batch)


def test_dropping_the_daily_override_uses_the_real_ordinary_limit() -> None:
    event, view, draft = setup()
    plain = draft.model_copy(update={"budget": Budget.quoted(draft.order, daily=None)})
    proof = quote(event, view, plain, batch=event.batch)
    assert proof.budget.daily is None
    packet = plain.model_copy(update={"budget": proof.budget})
    current = Suffix(packet, (), (), {}, None)
    with pytest.raises(ValueError, match="ceiling"):
        verify(event, view, proof, current, 3)


def test_foreign_or_unsettled_books_never_create_headroom() -> None:
    event, view, draft = setup()
    one, two = view.records
    with pytest.raises(ValueError):
        quote(event, view, draft, batch=digest("other batch"))
    for target in (
        draft.model_copy(update={"trial": uuid4()}),
        view.registration,
        draft.model_copy(
            update={
                "budget": draft.budget.model_copy(
                    update={"daily": view.registration.budget.daily}
                )
            }
        ),
    ):
        with pytest.raises(ValueError):
            quote(event, view, target, batch=event.batch)
    for stale in (
        replace(view, now=view.until),
        replace(view, records=(two, one)),
        replace(view, records=(one, one)),
        replace(view, records=(one, two.model_copy(update={"state": None}))),
        replace(view, records=(one, two.model_copy(update={"postings": one.postings}))),
    ):
        with pytest.raises(ValueError):
            quote(event, stale, draft, batch=event.batch)
    for invalid in (True, -1, draft.budget.research):
        with pytest.raises(ValueError):
            draft.budget.after_research(invalid)


def following(suffix: Suffix, lane: int, pos: int) -> Record:
    order = suffix.target.order
    at = order.opens + timedelta(seconds=1)
    row = invoice(order, lane, pos, at, at)
    if row.state == "skipped":
        return row
    hold = charges()[row.slot - 1]
    reserve = Posting(
        reason="reserve",
        account_day=at.date(),
        held_change=hold,
        spent_change=0,
        prior=balances(0, 0, 0),
        balances=balances(hold, 0, 1),
    )
    settle = Posting(
        reason="settle",
        account_day=at.date(),
        held_change=-hold,
        spent_change=15000,
        prior=reserve.balances,
        balances=balances(0, 15000, 0),
    )
    return row.model_copy(update={"postings": (reserve, settle)})


def ledger(suffix: Suffix, *rows: Record) -> Suffix:
    return replace(
        suffix,
        records=rows,
        custody=tuple(r.binding() for r in rows),
        ordinary={r.operation: 1 for r in rows},
    )


def test_third_settlement_referenced_once_with_its_old_day_and_books() -> None:
    event, view, _, initial = closed_prefix()
    previous = uuid4()
    when = initial.target.order.opens - timedelta(hours=5)
    record = following(initial, 1, 3)
    op = uuid5(previous, "control-v1/3")
    third = record.model_copy(
        update={
            "operation": op,
            "issued": when,
            "dispatched": when,
            "study": uuid4(),
            "approval": digest("earlier grant"),
            "sample": uuid4(),
            "postings": tuple(
                p.model_copy(update={"account_day": when.date()})
                for p in record.postings
            ),
        }
    )
    assert third.response and third.consumed
    view = replace(view, third=third)
    reg = initial.target
    intent = Continuation(
        origin=uuid4(),
        original_seal=view.registration.seal,
        operations=(view.records[0].operation, view.records[1].operation),
        ticket=uuid4(),
        allocation=digest("new inventory"),
        paths=tuple(
            route(completed=i == 0, mapped=False, references=1)
            for i in range(len(reg.targets))
        ),
        terms=digest("new rights"),
        until=reg.order.closes,
        acquisition_seconds=180,
        draft=SettledDraft(
            version="settled-draft-v1",
            previous=previous,
            seal=digest("prior seal"),
            head=digest("last entry"),
            operation=op,
            ledger=digest(third.model_dump(mode="json")),
            response_hash=third.response,
            root=digest("original root"),
            strategy_proof=digest("strategy"),
            trace=digest("comparison"),
            completed=when + timedelta(seconds=1),
            consumed=third.consumed,
        ),
    )
    proposed = reg.model_copy(
        update={"version": "paired-continuation-v1", "continuation": intent}
    )
    proof = quote(event, view, proposed, batch=event.batch)
    current = replace(
        initial, target=proposed.model_copy(update={"budget": proof.budget})
    )
    paid = event.closure.posted + third.consumed
    assert proof.budget.total == view.registration.budget.total - paid
    assert proof.budget.research == view.registration.budget.research - paid
    assert proof.budget.review == view.registration.budget.review
    verify(event, view, proof, current, 4)
    for bad in (1, 2, 3, 5):
        with pytest.raises(PermissionError):
            verify(event, view, proof, current, bad)
    with pytest.raises(PermissionError):
        verify(event, view, proof, current, 4, operation=op)
    for altered in (
        None,
        third.model_copy(update={"consumed": 0}),
        third.model_copy(update={"postings": third.postings[:1]}),
        third.model_copy(update={"response": view.records[0].response}),
        third.model_copy(update={"owner": uuid4()}),
        third.model_copy(update={"state": None}),
    ):
        with pytest.raises(ValueError):
            verify(event, replace(view, third=altered), proof, current, 4)
    fourth = following(current, 1, 4)
    for changed in ({"operation": op}, {"response": third.response}):
        replay = ledger(current, fourth.model_copy(update=changed))
        with pytest.raises(ValueError):
            verify(event, view, proof, replay, 5)
    successor = ledger(current, fourth)
    verify(event, view, proof, successor, 5)
    audit = reconcile(
        event,
        view,
        successor,
        batch=event.batch,
        reviewed=proof.key,
        head=successor.head,
    )
    assert (audit.original, audit.additional, audit.held) == (paid, 15000, 0)
    assert audit.answered == 4 and audit.state == "open"
    assert event.closure.unknown == 1 and view.third == third

    # Independent opening risk on later tickets reads only physical settlements.
    first = tuple(following(current, 1, i) for i in range(4, 24))
    second = tuple(following(current, 2, i) for i in range(1, 24))
    for lane, rows in ((2, first), (0, first + second)):
        ticket = Ticket(
            ticket=uuid4(),
            binding=proposed.scope,
            lane=lane,
            opens=proposed.order.opens,
            deadline=proposed.order.closes,
            stopped=None,
        )
        spent = sum(row.state == "answered" for row in rows) * 15000
        remaining = proof.budget.total - spent
        review = proof.budget.review
        expected = min(
            remaining,
            review + (proof.budget.research - spent if lane else 0),
        )
        assert _admission(current.target, ticket, rows) == expected
        for invalid in (
            rows[1:],
            (third, *rows),
            (rows[0].model_copy(update={"operation": op}), *rows[1:]),
        ):
            with pytest.raises(ValueError):
                _admission(current.target, ticket, invalid)


def test_lost_commit_old_response_and_truncated_suffix_do_not_permit_a_retry() -> None:
    event, view, proof, suffix = closed_prefix()
    third = following(suffix, 1, 3)
    current = ledger(suffix, third)
    verify(event, view, proof, current, 4)
    for op in (*proof.operations, third.operation, UUID(int=0)):
        with pytest.raises(PermissionError):
            verify(event, view, proof, current, 4, operation=op)
    with pytest.raises(PermissionError):
        verify(event, view, proof, suffix, 3, head=current.head)
    for changed in (
        {"response": view.records[1].response},
        {"operation": view.records[0].operation},
        {"sample": uuid4()},
        {"approval": view.registration.order.approval},
        {"postings": third.postings[:1]},
        {"consumed": 0},
        {"dispatched": None},
        {"issued": view.until},
        {"state": None, "consumed": None, "postings": third.postings[:1]},
    ):
        wrong = ledger(suffix, third.model_copy(update=changed))
        with pytest.raises(ValueError):
            verify(event, view, proof, wrong, 4)


def test_the_second_sample_still_has_its_own_first_phase_and_all_panels() -> None:
    event, view, proof, suffix = closed_prefix()
    order = suffix.target.order
    assert len(order.selections) == 2
    schedule = positions(order)
    rows = [following(suffix, 1, i) for i in range(3, 24)]
    rows.extend(following(suffix, 2, i) for i in range(1, 24))
    rows.extend(following(suffix, 0, i) for i in range(1, 37))
    assert len(rows) + 2 == len(schedule) == 82
    for i in (21, 43, 44, 79):
        state = ledger(suffix, *rows[:i])
        who, step = schedule[i + 2]
        check_next(
            event,
            view,
            state,
            reviewed=proof.key,
            head=state.head,
            operation=uuid4(),
            batch=event.batch,
            sample=who,
            slot=step,
            day_used=0,
            ordinary=0,
        )
    with pytest.raises(PermissionError):
        verify(event, view, proof, ledger(suffix, *rows), 1)
