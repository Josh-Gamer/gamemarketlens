"""SC147 keeps failed charges and renews only the closed, checked prefix."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from unittest.mock import Mock
from uuid import uuid4

import pytest
from test_experiment_accounting import balances
from test_experiment_carry import following, ledger, verify
from test_experiment_continuation import ready
from test_experiment_review_books import recovered_case
from test_experiment_review_handoff import _grant, _mark, _signed, _signed_replacement

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_field_review import (
    KEY_ORDER,
    SCOPED_REVIEW,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    retained_marks,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import _admission
from game_market_intel.services.experiment_carry import Carry, Suffix, quote, reconcile
from game_market_intel.services.experiment_continuation import check_uses, strategy_uses
from game_market_intel.services.experiment_incident import Incident, Readback
from game_market_intel.services.experiment_reference_reader import position
from game_market_intel.services.experiment_review_books import (
    RecheckBooks,
    opening_operation,
)
from game_market_intel.services.experiment_sequence import Slice, Statement
from tools.experiment_inventory_rights import renew
from tools.experiment_inventory_transfer import BoundUses, Signed


def _paid(suffix: Suffix, slot: int, state: str) -> Record:
    row = following(suffix, 1, 13)
    hold = charges()[slot - 1]
    first, last = row.postings
    posted = balances(hold, 0, 1)
    op = uuid4()
    return row.model_copy(
        update={
            "slot": slot,
            "operation": op,
            "state": state,
            "request": digest(["request", str(op)]),
            "response": digest(["response", str(op)]),
            "postings": (
                first.model_copy(update={"held_change": hold, "balances": posted}),
                last.model_copy(update={"held_change": -hold, "prior": posted}),
            ),
        }
    )


def scoped_case() -> tuple[Incident, Readback, Carry, Suffix]:
    event, view, _, suffix = recovered_case()
    old = suffix.target
    link = old.continuation
    assert link and old.budget.daily and b'"recheck"' not in old.pack()
    ticket = Ticket(
        ticket=link.ticket,
        binding=digest("closed enrollment"),
        lane=1,
        opens=old.order.opens,
        deadline=old.order.opens + timedelta(hours=2),
        stopped=old.order.opens + timedelta(hours=1),
    )
    rows = (
        *(following(suffix, 1, i) for i in range(13, 18)),
        _paid(suffix, 18, "answered"),
        _paid(suffix, 19, "invalid"),
    )
    statement = Statement(
        old.seal,
        old.budget.key,
        suffix.day,
        {r.operation: 1 for r in rows if r.issued},
        tuple(r.binding() for r in rows),
    )
    books = RecheckBooks.from_ledger(
        old, ticket, digest("withdrawn recheck"), rows, statement, view.policy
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
            "approval": digest("scoped decision"),
            "opens": opens,
            "closes": old.order.closes + timedelta(days=1),
            "selections": selections,
        }
    )
    day = old.budget.daily.model_copy(update={"receipt": digest("scoped day")})
    grant = link.model_copy(
        update={"ticket": uuid4(), "until": order.closes, "recheck": books.transfer()}
    )
    new = old.model_copy(
        update={
            "continuation": grant,
            "order": order,
            "scope": order.key,
            "budget": Budget.quoted(order, daily=day),
            "targets": targets,
        }
    )
    view = replace(
        view, now=opens, until=opens + timedelta(seconds=10), recheck_books=books
    )
    proof = quote(event, view, new, batch=event.batch)
    target = new.model_copy(update={"budget": proof.budget})
    return event, view, proof, Suffix(target, (), (), {}, day.receipt)


def signed_scope(view: Readback) -> Signed:
    old, paid, books = view.review_books, view.recovery_books, view.recheck_books
    assert old and paid and books
    source = _signed_replacement(_signed(old), paid)
    chain = source.authority.transfer
    assert chain
    packet = books.registration
    ticket = books.ticket.model_copy(update={"stopped": None})
    transfer = replace(
        chain,
        history=digest("verified recovery"),
        recovery_of=source.ticket.ticket,
        review_approval=source.authority.approval,
    )
    authority = _grant(packet, transfer, ticket.binding)
    root, draft = retained_marks(packet, ticket.binding)
    one = _mark(ticket, 1, ticket.binding, "collection", 0, root, root.encode())
    two = _mark(ticket, 2, one.head, "strategy", 2, draft, draft.encode())
    _, rubric, approval = source.verify()
    grants = tuple(
        use.model_copy(
            update={
                "license_sha256": digest(["recovered", use.key]),
                "valid_until": packet.order.closes + timedelta(minutes=1),
            }
        )
        for use in approval.evidence
    )
    uses = BoundUses(source.pin, packet.seal, authority.approval, ticket.ticket, grants)
    receipt = source.rebind(
        packet,
        authority,
        ticket,
        (one, two),
        uses,
        request=uuid4(),
        observed=ticket.opens,
        until=ticket.opens + timedelta(seconds=20),
    ).receipt
    rebased = rubric.prior.model_copy(
        update=dict(
            batch=packet.scope,
            at=ticket.opens,
            deadline=packet.order.closes,
            evidence=grants,
        )
    )
    decision = rubric.model_copy(update={"prior": rebased})
    entry = _mark(ticket, 3, two.head, "inventory", 3, decision.key, decision.pack())
    document = receipt.model_dump_json().encode()
    return Signed(
        packet,
        authority,
        books.ticket,
        sha256(document).hexdigest(),
        document,
        entry,
        books.records[0].operation,
        None,
        old,
        source.pin,
        paid,
        source,
        books,
    )


def test_only_nineteen_opens_and_failed_charges_never_reset() -> None:
    event, view, proof, suffix = scoped_case()
    books, link = view.recheck_books, suffix.target.continuation
    assert books and link and link.recheck and link.review and link.recovery
    assert link.recheck.protocol == SCOPED_REVIEW
    assert len(link.execution_positions) == 18
    ops = tuple(r.operation for r in books.records[:-1])
    assert link.execution_positions[-6:] == ops
    assert link.recheck.failed == books.records[-1].operation
    assert link.recheck.ledger == books.key
    assert books.consumed == link.recheck.consumed == 6 * 15000
    assert proof.budget == quote(event, view, suffix.target, batch=event.batch).budget
    old = books.registration.budget
    assert proof.budget.total == old.total - books.consumed
    assert proof.budget.research == old.research - books.consumed
    assert proof.budget.review == old.review
    balance = reconcile(
        event, view, suffix, batch=event.batch, reviewed=proof.key, head=suffix.head
    )
    assert balance.original == event.closure.posted + 15 * 15000
    assert (balance.additional, balance.held, balance.state) == (0, 0, "open")
    assert (balance.answered, balance.skipped) == (15, 3)
    ticket = Ticket(
        ticket=link.ticket,
        binding=digest("new binding"),
        lane=1,
        opens=view.now,
        deadline=view.now + timedelta(minutes=45),
        stopped=None,
    )
    lane = Slice(ticket, (), (), ticket.binding, ())
    op, sample, slot = position(suffix.target, lane)
    assert sample == proof.budget.samples[0] and slot == 19
    assert op == opening_operation(ticket.ticket, 19)
    verify(event, view, proof, suffix, slot, operation=op)
    for taken in (*link.execution_positions, link.review.failed, link.recheck.failed):
        with pytest.raises(PermissionError):
            verify(event, view, proof, suffix, slot, operation=taken)
    for wrong in (12, 13, 18, 20):
        with pytest.raises(PermissionError):
            verify(event, view, proof, suffix, wrong)
    later = replace(view, now=view.now + timedelta(seconds=2))
    new = _paid(suffix, 19, "answered")
    successful = ledger(suffix, new)
    verify(event, later, proof, successful, 20)
    with pytest.raises(PermissionError):
        verify(event, later, proof, successful, 19)
    for bad in (
        following(suffix, 1, 19),
        new.model_copy(update={"operation": link.recheck.failed}),
        new.model_copy(update={"response": books.records[-1].response}),
        new.model_copy(update={"request": books.records[-1].request}),
        new.model_copy(update={"state": "invalid"}),
        new.model_copy(update={"state": None}),
    ):
        with pytest.raises(ValueError):
            verify(event, later, proof, ledger(suffix, bad), 20)
    second = ticket.model_copy(update={"ticket": uuid4(), "lane": 2})
    assert second.execution_references(suffix.target) == ()
    tail = tuple(following(suffix, 1, i) for i in range(20, 24))
    assert _admission(suffix.target, second, (new, *tail)) == proof.budget.total - 15000
    with pytest.raises(ValueError):
        _admission(suffix.target, second, (following(suffix, 1, 19), *tail))


def test_independent_gate_denies_skip_before_reserving_nineteen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import test_experiment_review_handoff as handoff

    from game_market_intel.research_reports.quality_pair.experiment_progress import (
        Action,
        Proposal,
    )
    from game_market_intel.services.experiment_reference_gate import Evidence, Gate
    from game_market_intel.services.experiment_snapshot import Snapshot

    event, view, _, suffix = scoped_case()
    reg = suffix.target
    grant = reg.continuation
    assert grant and grant.recheck
    ticket = Ticket(
        ticket=grant.ticket,
        binding=digest("new signed inventory"),
        lane=1,
        opens=view.now,
        deadline=view.now + timedelta(minutes=30),
        stopped=None,
    )
    # Four sealed milestones from a single worker generation. Use the actual
    # independent journal and proposal checks before any dispatch approval.
    with monkeypatch.context() as patch:
        patch.setattr(handoff, "uuid4", Mock(return_value=uuid4()))
        one = _mark(ticket, 1, ticket.binding, "collection", 0, digest(1), b"one")
        two = _mark(ticket, 2, one.head, "strategy", 2, digest(2), b"two")
        three = _mark(ticket, 3, two.head, "inventory", 3, digest(3), b"three")
        four = _mark(ticket, 4, three.head, "inputs", 7, digest(4), b"four")
    lane = Slice(ticket, (one, two, three, four), (), four.head, ())
    statement = Statement(reg.seal, reg.budget.key, suffix.day, {}, ())
    _, _, empty = ready()
    current = replace(
        empty,
        prior=view,
        suffix=suffix,
        operation=uuid4(),
        slot=19,
        sample=reg.targets[0].sample,
    )
    pin = Mock(ticket=grant.ticket, head=ticket.binding)
    evidence = Evidence(event, Mock(), current, Mock(), pin)
    gate = Gate(Mock(), pin, digest("approval"))
    skip = Proposal(current.operation, current.sample, 19, 19, digest("skip"), None)
    with pytest.raises(PermissionError, match="reservation review"):
        gate.verify(
            Snapshot((lane,), (), {}),
            statement,
            evidence,
            "prepare",
            Action("skip", four.head, skip),
            None,
            None,
            at=view.now,
            synthetic=True,
        )


def test_resolution_phase_counts_failed_use_and_day_limit() -> None:
    event, view, proof, suffix = scoped_case()
    budget = proof.budget
    assert budget.daily and charges()[18] == 242788000
    daily = budget.daily.nano - charges()[18]
    verify(event, view, proof, suffix, 19, used=daily)
    with pytest.raises(ValueError, match="ceiling"):
        verify(event, view, proof, suffix, 19, used=daily + 1)
    for delta in (0, -1):
        phases = list(budget.phases)
        phases[4] = charges()[18] + 2 * 15000 + delta
        tight = budget.model_copy(update={"phases": tuple(phases)})
        packet = suffix.target.model_copy(update={"budget": tight})
        reviewed = quote(event, view, packet, batch=event.batch)
        revised = replace(suffix, target=packet)
        if delta:
            with pytest.raises(ValueError, match="ceiling"):
                verify(event, view, reviewed, revised, 19)
        else:
            verify(event, view, reviewed, revised, 19)


def test_predecessor_requires_all_records_exact_outcome_and_closed_settlement() -> None:
    event, view, proof, suffix = scoped_case()
    books, link = view.recheck_books, suffix.target.continuation
    assert books and link and link.recheck and link.recovery
    for changed in (
        None,
        books.model_copy(
            update={"ticket": books.ticket.model_copy(update={"stopped": None})}
        ),
        books.model_copy(update={"head": digest("different")}),
        books.model_copy(update={"day": suffix.day}),
        books.model_copy(update={"records": books.records[:-1]}),
    ):
        with pytest.raises(ValueError):
            verify(event, replace(view, recheck_books=changed), proof, suffix, 19)
    last = books.records[-1]
    for edit in (
        {"consumed": 0},
        {"postings": last.postings[:1]},
        {"state": "answered"},
        {"state": None},
        {"operation": link.recovery.operation},
        {"request": books.records[0].request},
        {"response": link.recovery.response},
        {"sample": uuid4()},
    ):
        changed_row = last.model_copy(update=edit)
        damaged = books.model_copy(
            update={
                "records": (*books.records[:-1], changed_row),
                "custody": (*books.custody[:-1], changed_row.binding()),
            }
        )
        with pytest.raises(ValueError):
            damaged.audit(view.policy)
    for update in (
        {"recovery": None},
        {"review": None},
        {"recheck": link.recheck.model_copy(update={"protocol": KEY_ORDER})},
        {"recheck": link.recheck.model_copy(update={"ticket": link.recovery.ticket})},
        {"recheck": link.recheck.model_copy(update={"failed": link.operations[0]})},
        {"recheck": link.recheck.model_copy(update={"ledger": digest("other")})},
    ):
        packet = suffix.target.model_copy(
            update={"continuation": link.model_copy(update=update)}
        )
        with pytest.raises(ValueError):
            quote(event, view, packet, batch=event.batch)


def test_exact_recheck_uses_and_signed_parent_are_mandatory() -> None:
    _, refs, current = ready()
    _, view, _, suffix = scoped_case()
    grant = suffix.target.continuation
    old, paid, books = view.review_books, view.recovery_books, view.recheck_books
    assert grant and old and paid and books and view.third
    source = signed_scope(view)
    chain = source.authority.transfer
    assert chain and source.ancestor
    receipt, _, approval = source.verify()
    assert len(approval.evidence) == 39
    assert receipt.inherited_from == source.ancestor.pin
    transfer = replace(
        chain,
        history=digest("recheck transfer"),
        scoped_of=source.ticket.ticket,
        recovery_approval=source.authority.approval,
    )
    authority = _grant(suffix.target, transfer, digest("recheck binding"))
    source.successor(suffix.target, authority)
    for bad in (
        replace(source, recheck_books=None),
        replace(source, operation=books.records[-1].operation),
        replace(source, ancestor=source.ancestor.ancestor),
        replace(source, recovery_books=None),
        replace(source, inherited_pin=source.pin),
    ):
        with pytest.raises(PermissionError):
            bad.verify()
    current = replace(current, prior=view, suffix=suffix)
    missing = replace(current, prior=replace(view, recheck_books=None))
    with pytest.raises(PermissionError, match="accounting"):
        renew(source, Mock(), Mock(), authority, Mock(), missing)
    rows = [("projection", u.position, u.original) for u in refs.uses[:5]]
    rows.extend(("settled", r.slot, r.binding()) for r in view.records)
    rows.extend(strategy_uses(grant))
    rows.append(("settled", 3, view.third.binding()))
    rows.extend(
        ("settled", r.slot, r.binding()) for r in old.records if r.state == "answered"
    )
    rows.append(("settled", 12, paid.record.binding()))
    rows.extend(
        ("settled", r.slot, r.binding()) for r in books.records if r.state == "answered"
    )
    assert [r[1] for r in rows[-5:]] == [13, 14, 15, 16, 18]
    uses = tuple(
        refs.uses[0].model_copy(
            update={
                "kind": kind,
                "position": slot,
                "original": pin,
                "permission": digest(["authorized", pin]),
            }
        )
        for kind, slot, pin in rows
    )
    valid = refs.model_copy(update={"uses": uses})
    check_uses(type(refs).model_validate_json(valid.model_dump_json()), current)
    with pytest.raises(PermissionError):
        check_uses(valid, missing)
    for change in (
        {"withdrawn": True},
        {"right_end": valid.opens},
        {"retention_end": valid.opens},
        {"original": books.records[-1].binding()},
        {"position": 17},
        {"position": 19},
    ):
        bad_uses = (*uses[:-1], uses[-1].model_copy(update=change))
        with pytest.raises(PermissionError):
            check_uses(valid.model_copy(update={"uses": bad_uses}), current)
