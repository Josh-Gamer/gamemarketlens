"""A closed invalid review costs money but never advances the new cursor."""

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4, uuid5

import pytest
from test_experiment_carry import closed_prefix, following, ledger, verify

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Continuation,
    Registration,
    SettledDraft,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_field_review import (
    KEY_ORDER,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_key_order import (
    Recovery,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    route,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import _admission
from game_market_intel.services.experiment_carry import Carry, Suffix, quote, reconcile
from game_market_intel.services.experiment_incident import Incident, Readback
from game_market_intel.services.experiment_reference_reader import position
from game_market_intel.services.experiment_review_books import (
    RecoveryBooks,
    ReviewBooks,
    opening_operation,
)
from game_market_intel.services.experiment_sequence import Slice, Statement


def _case() -> tuple[Incident, Readback, Carry, Suffix]:
    event, view, _, initial = closed_prefix()
    reg = initial.target
    previous = uuid4()
    stamp = reg.order.opens - timedelta(hours=5)
    row = following(initial, 1, 3)
    third = row.model_copy(
        update={
            "operation": uuid5(previous, "control-v1/3"),
            "issued": stamp,
            "dispatched": stamp,
            "study": uuid4(),
            "approval": digest("third"),
            "sample": uuid4(),
            "postings": tuple(
                p.model_copy(update={"account_day": stamp.date()}) for p in row.postings
            ),
        }
    )
    assert third.response and third.consumed
    view = replace(view, third=third)
    link = Continuation(
        origin=uuid4(),
        original_seal=view.registration.seal,
        operations=(view.records[0].operation, view.records[1].operation),
        ticket=uuid4(),
        allocation=digest("inventory"),
        paths=tuple(
            route(completed=i == 0, mapped=False, references=1)
            for i in range(len(reg.targets))
        ),
        terms=digest("rights"),
        until=reg.order.closes,
        acquisition_seconds=180,
        draft=SettledDraft(
            version="settled-draft-v1",
            previous=previous,
            seal=digest("third seal"),
            head=digest("third head"),
            operation=third.operation,
            ledger=digest(third.model_dump(mode="json")),
            response_hash=third.response,
            root=digest("root"),
            strategy_proof=digest(
                ["cited-strategy-v1", digest("root"), digest("strategy")]
            ),
            trace=digest("trace"),
            completed=stamp + timedelta(seconds=1),
            consumed=third.consumed,
        ),
    )
    old = reg.model_copy(
        update={"version": "paired-continuation-v1", "continuation": link}
    )
    prior = quote(event, view, old, batch=event.batch)
    old = old.model_copy(update={"budget": prior.budget})
    ticket = Ticket(
        ticket=link.ticket,
        binding=digest("admitted"),
        lane=1,
        opens=reg.order.opens,
        deadline=reg.order.opens + timedelta(hours=2),
        stopped=reg.order.opens + timedelta(hours=1),
    )
    records = []
    for slot in range(4, 13):
        entry = following(initial, 1, slot)
        if slot < 8:
            op = uuid5(ticket.ticket, f"control-v1/{slot}")
            entry = entry.model_copy(update={"operation": op})
        if slot == 12:
            entry = entry.model_copy(update={"state": "invalid"})
        records.append(entry)
    statement = Statement(
        old.seal,
        old.budget.key,
        initial.day,
        {r.operation: 1 for r in records if r.issued},
        tuple(r.binding() for r in records),
    )
    books = ReviewBooks.from_ledger(
        old, ticket, digest("withdrawn"), tuple(records), statement, view.policy
    )
    return _next(event, replace(view, review_books=books), old)


def recovered_case() -> tuple[Incident, Readback, Carry, Suffix]:
    event, view, _, initial = _case()
    reg = initial.target
    link = reg.continuation
    assert link and link.review
    ticket = Ticket(
        ticket=link.ticket,
        binding=digest("review admission"),
        lane=1,
        opens=reg.order.opens,
        deadline=reg.order.opens + timedelta(hours=2),
        stopped=reg.order.opens + timedelta(hours=1),
    )
    row = following(initial, 1, 12).model_copy(
        update={
            "state": "invalid",
            "operation": uuid4(),
            "request": digest("review request"),
            "response": digest("review response"),
        }
    )
    assert row.request and row.response and row.consumed
    pin = Recovery(
        ticket=ticket.ticket,
        seal=reg.seal,
        head=digest("closed review"),
        operation=row.operation,
        response=row.response,
        request=row.request,
        consumed=row.consumed,
        protocol=KEY_ORDER,
        product=digest("verified product"),
        output=digest("normalized output"),
        decision="usable",
        observation=digest("completed"),
    )
    statement = Statement(
        reg.seal, reg.budget.key, initial.day, {row.operation: 1}, (row.binding(),)
    )
    books = RecoveryBooks.from_ledger(
        reg, ticket, pin.head, (row,), statement, view.policy, pin
    )
    return _next(event, replace(view, recovery_books=books), reg)


def _next(
    event: Incident, view: Readback, old: Registration
) -> tuple[Incident, Readback, Carry, Suffix]:
    books, recovery = view.review_books, view.recovery_books
    link = old.continuation
    assert books and link
    targets = tuple(t.model_copy(update={"sample": uuid4()}) for t in old.targets)
    selections = tuple(
        s.model_copy(update={"sample": t.sample, "target": t.key})
        for s, t in zip(old.order.selections, targets, strict=True)
    )
    opens = old.order.opens + timedelta(days=1)
    order = old.order.model_copy(
        update={
            "rules": old.order.rules.model_copy(update={"study": uuid4()}),
            "approval": digest("key order" if recovery else "new review decision"),
            "opens": opens,
            "closes": old.order.closes + timedelta(days=1),
            "selections": selections,
        }
    )
    daily = old.budget.daily
    assert daily
    fresh = daily.model_copy(
        update={"receipt": digest("new day for recovery" if recovery else "review day")}
    )
    intent = link.model_copy(
        update={
            "ticket": uuid4(),
            "until": order.closes,
            "review": books.transfer(),
            "recovery": recovery.recovery if recovery else None,
        }
    )
    new = old.model_copy(
        update={
            "continuation": intent,
            "order": order,
            "scope": order.key,
            "budget": Budget.quoted(order, daily=fresh),
            "targets": targets,
        }
    )
    view = replace(view, now=opens, until=opens + timedelta(seconds=10))
    proof = quote(event, view, new, batch=event.batch)
    target = new.model_copy(update={"budget": proof.budget})
    return event, view, proof, Suffix(target, (), (), {}, fresh.receipt)


def test_recovered_review_preserves_both_charges_and_opens_only_thirteen() -> None:
    event, view, proof, suffix = recovered_case()
    old, newer = view.review_books, view.recovery_books
    assert old and newer and view.third and view.third.consumed
    assert old.records[-1].state == newer.record.state == "invalid"
    assert old.records[-1].operation != newer.record.operation
    historical = event.closure.posted + view.third.consumed + 8 * 15000
    assert proof.budget.total == view.registration.budget.total - historical
    assert proof.budget.research == newer.registration.budget.research - 15000
    assert proof.budget.review == newer.registration.budget.review
    assert quote(event, view, suffix.target, batch=event.batch) == proof
    balance = reconcile(
        event, view, suffix, batch=event.batch, reviewed=proof.key, head=suffix.head
    )
    assert (balance.original, balance.additional, balance.held) == (historical, 0, 0)
    assert (balance.answered, balance.skipped, balance.state) == (10, 2, "open")
    link = suffix.target.continuation
    assert link and link.review and link.recovery
    ticket = Ticket(
        ticket=link.ticket,
        binding=digest("recovery admission"),
        lane=1,
        opens=suffix.target.order.opens,
        deadline=suffix.target.order.opens + timedelta(minutes=10),
        stopped=None,
    )
    lane = Slice(ticket, (), (), ticket.binding, ())
    op, sample, slot = position(suffix.target, lane)
    assert sample == suffix.target.targets[0].sample and slot == 13
    assert op == opening_operation(link.ticket, 13) != opening_operation(link.ticket)
    assert _admission(suffix.target, ticket, ()) == proof.budget.total
    verify(event, view, proof, suffix, 13, operation=op)
    for forbidden in (*link.execution_positions, link.review.failed):
        with pytest.raises(PermissionError):
            verify(event, view, proof, suffix, 13, operation=forbidden)
    for wrong in (11, 12, 14):
        with pytest.raises(PermissionError):
            verify(event, view, proof, suffix, wrong)
    row = following(suffix, 1, 13)
    later = replace(view, now=view.now + timedelta(seconds=2))
    verify(event, later, proof, ledger(suffix, row), 14)
    for field in ("operation", "response", "request"):
        duplicate = row.model_copy(update={field: getattr(newer.record, field)})
        with pytest.raises(ValueError):
            verify(event, later, proof, ledger(suffix, duplicate), 14)


def test_recovered_settlement_checks_daily_limits_and_both_phase_debits() -> None:
    event, view, proof, suffix = recovered_case()
    budget = proof.budget
    assert budget.daily
    limit = budget.daily.nano - charges()[12]
    verify(event, view, proof, suffix, 13, used=limit)
    with pytest.raises(ValueError, match="ceiling"):
        verify(event, view, proof, suffix, 13, used=limit + 1)
    for delta in (0, -1):
        phases = list(budget.phases)
        phases[3] = charges()[12] + 3 * 15000 + delta
        tight = budget.model_copy(update={"phases": tuple(phases)})
        target = suffix.target.model_copy(update={"budget": tight})
        proposal = quote(event, view, target, batch=event.batch)
        current = replace(suffix, target=target)
        if delta:
            with pytest.raises(ValueError, match="ceiling"):
                verify(event, view, proposal, current, 13)
        else:
            verify(event, view, proposal, current, 13)


def test_recovery_must_match_closed_books_and_exact_decision() -> None:
    event, view, proof, suffix = recovered_case()
    fresh = view.recovery_books
    assert fresh and view.review_books
    for changed in (
        None,
        fresh.model_copy(update={"day": suffix.day}),
        fresh.model_copy(update={"head": digest("different head")}),
        fresh.model_copy(update={"custody": digest("different charge")}),
        fresh.model_copy(
            update={"ticket": fresh.ticket.model_copy(update={"stopped": None})}
        ),
        fresh.model_copy(
            update={"recovery": fresh.recovery.model_copy(update={"output": digest(1)})}
        ),
    ):
        with pytest.raises(ValueError):
            verify(event, replace(view, recovery_books=changed), proof, suffix, 13)
    for change in (
        {"state": "answered"},
        {"state": None},
        {"consumed": 0},
        {"sample": uuid4()},
        {"postings": fresh.record.postings[:1]},
        {"request": view.review_books.records[-1].request},
        {"response": view.review_books.records[-1].response},
        {"operation": view.review_books.records[-1].operation},
    ):
        row = fresh.record.model_copy(update=change)
        damaged = fresh.model_copy(update={"record": row, "custody": row.binding()})
        with pytest.raises(ValueError):
            verify(event, replace(view, recovery_books=damaged), proof, suffix, 13)


def test_recovery_includes_invalid_debit_but_quotes_only_the_new_twelfth() -> None:
    event, view, proof, current = _case()
    books = view.review_books
    assert books and view.third and view.third.consumed
    historical = event.closure.posted + view.third.consumed + 7 * 15000
    old = view.registration.budget
    assert proof.budget.total == old.total - historical
    assert proof.budget.research == old.research - historical
    assert proof.budget.review == old.review
    assert quote(event, view, current.target, batch=event.batch) == proof
    balance = reconcile(
        event,
        view,
        current,
        batch=event.batch,
        reviewed=proof.key,
        head=current.head,
    )
    assert (balance.original, balance.additional, balance.held) == (historical, 0, 0)
    assert (balance.answered, balance.skipped, balance.state) == (9, 2, "open")
    assert books.records[-1].state == "invalid"
    assert books.records[-1].consumed == 15000
    target = current.target
    link = target.continuation
    assert link and link.review
    ticket = Ticket(
        ticket=link.ticket,
        binding=digest("current"),
        lane=1,
        opens=target.order.opens,
        deadline=target.order.opens + timedelta(minutes=10),
        stopped=None,
    )
    lane = Slice(ticket, (), (), ticket.binding, ())
    op, sample, slot = position(target, lane)
    assert op == opening_operation(link.ticket)
    assert sample == target.targets[0].sample and slot == 12
    assert _admission(target, ticket, ()) == proof.budget.total
    verify(event, view, proof, current, slot, operation=op)
    for bad in (3, 4, 9, 10, 11, 13):
        with pytest.raises(PermissionError):
            verify(event, view, proof, current, bad)
    for historical_op in (*link.execution_positions, link.review.failed):
        with pytest.raises(PermissionError):
            verify(event, view, proof, current, 12, operation=historical_op)


def test_phase_and_day_limits_and_second_admission_keep_separate_histories() -> None:
    event, view, proof, current = _case()
    budget = proof.budget
    assert budget.daily
    verify(event, view, proof, current, 12, used=budget.daily.nano - charges()[11])
    with pytest.raises(ValueError, match="ceiling"):
        verify(
            event, view, proof, current, 12, used=budget.daily.nano - charges()[11] + 1
        )
    for delta in (0, -1):
        phases = list(budget.phases)
        phases[3] = charges()[11] + 2 * 15000 + delta
        tight = budget.model_copy(update={"phases": tuple(phases)})
        packet = current.target.model_copy(update={"budget": tight})
        reviewed = quote(event, view, packet, batch=event.batch)
        revised = replace(current, target=packet)
        if delta:
            with pytest.raises(ValueError, match="ceiling"):
                verify(event, view, reviewed, revised, 12)
        else:
            verify(event, view, reviewed, revised, 12)
    twelfth = following(current, 1, 12).model_copy(
        update={
            "operation": uuid4(),
            "request": digest("corrected"),
            "response": digest("new response"),
        }
    )
    suffix = ledger(current, twelfth)
    later = replace(view, now=view.now + timedelta(seconds=2))
    verify(event, later, proof, suffix, 13)
    with pytest.raises(PermissionError):
        verify(event, later, proof, suffix, 12)
    assert view.review_books
    previous = (twelfth, *(following(current, 1, i) for i in range(13, 24)))
    second = view.review_books.ticket.model_copy(update={"lane": 2, "ticket": uuid4()})
    assert _admission(current.target, second, previous) == budget.total - sum(
        row.consumed or 0 for row in previous
    )
    for key in ("operation", "response", "request"):
        bad = twelfth.model_copy(
            update={key: getattr(view.review_books.records[-1], key)}
        )
        with pytest.raises(ValueError):
            verify(event, later, proof, ledger(current, bad), 13)


def test_wrong_history_and_unsettled_failure_do_not_create_headroom() -> None:
    event, view, proof, current = _case()
    books = view.review_books
    assert books
    end = books.records[-1]
    for changed in (
        None,
        books.model_copy(update={"head": digest("other")}),
        books.model_copy(update={"day": current.day}),
        books.model_copy(
            update={"ticket": books.ticket.model_copy(update={"stopped": None})}
        ),
    ):
        with pytest.raises(ValueError):
            verify(event, replace(view, review_books=changed), proof, current, 12)
    for change in (
        {"owner": uuid4()},
        {"sample": uuid4()},
        {"state": None},
        {"state": "answered"},
        {"response": books.records[0].response},
        {"consumed": 0},
        {"postings": end.postings[:1]},
    ):
        row = end.model_copy(update=change)
        changed = books.model_copy(
            update={
                "records": (*books.records[:-1], row),
                "custody": (*books.custody[:-1], row.binding()),
            }
        )
        with pytest.raises(ValueError):
            changed.audit(view.policy)
