"""A closed invalid review costs money but never advances the new cursor."""

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4, uuid5

import pytest
from test_experiment_carry import closed_prefix, following, ledger, verify

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Continuation,
    SettledDraft,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    route,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import _admission
from game_market_intel.services.experiment_carry import Carry, Suffix, quote, reconcile
from game_market_intel.services.experiment_incident import Incident, Readback
from game_market_intel.services.experiment_reference_reader import position
from game_market_intel.services.experiment_review_books import (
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
    targets = tuple(t.model_copy(update={"sample": uuid4()}) for t in old.targets)
    selections = tuple(
        s.model_copy(update={"sample": t.sample, "target": t.key})
        for s, t in zip(old.order.selections, targets, strict=True)
    )
    opens = old.order.opens + timedelta(days=1)
    order = old.order.model_copy(
        update={
            "rules": old.order.rules.model_copy(update={"study": uuid4()}),
            "approval": digest("new review decision"),
            "opens": opens,
            "closes": old.order.closes + timedelta(days=1),
            "selections": selections,
        }
    )
    daily = old.budget.daily
    assert daily
    fresh = daily.model_copy(update={"receipt": digest("review day")})
    intent = link.model_copy(
        update={"ticket": uuid4(), "until": order.closes, "review": books.transfer()}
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
    view = replace(
        view, review_books=books, now=opens, until=opens + timedelta(seconds=10)
    )
    proof = quote(event, view, new, batch=event.batch)
    target = new.model_copy(update={"budget": proof.budget})
    return event, view, proof, Suffix(target, (), (), {}, fresh.receipt)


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
