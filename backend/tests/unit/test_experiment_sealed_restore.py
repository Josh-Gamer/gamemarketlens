"""Synthetic SC147 signature bytes, closed tail and independent use decisions."""

from dataclasses import dataclass, replace
from datetime import timedelta
from hashlib import sha256
from uuid import uuid4

import pytest
from test_experiment_recheck_books import _paid, scoped_case, signed_scope
from test_experiment_review_handoff import _grant, _mark
from test_experiment_review_resume import recheck_fixture

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    retained_marks,
)
from game_market_intel.services.experiment_incident import Incident, Readback
from game_market_intel.services.experiment_sealed_books import SealedBooks
from game_market_intel.services.experiment_sealed_restore import SealedUse, _receipt
from game_market_intel.services.experiment_sequence import Slice
from tools.experiment_inventory_transfer import BoundUses


@dataclass(frozen=True, repr=False)
class Context:
    reg: Registration
    part: Slice
    books: SealedBooks
    use: SealedUse
    prior: tuple[EvidenceUse, ...]

    def bind(self, use: SealedUse) -> tuple[Registration, SealedBooks]:
        """Test each rule even with a matching outer digest."""
        books = self.books.model_copy(update={"usage": use.key})
        link = self.reg.continuation
        assert link
        updated = link.model_copy(update={"sealed": books.transfer()})
        return self.reg.model_copy(update={"continuation": updated}), books


def signed_context() -> tuple[Incident, Readback, Context]:
    event, view, _, suffix = scoped_case()
    old = suffix.target
    link = old.continuation
    parent = signed_scope(view)
    chain = parent.authority.transfer
    assert link and chain and old.budget.daily
    transfer = replace(
        chain,
        history=digest("scope"),
        scoped_of=parent.ticket.ticket,
        recovery_approval=parent.authority.approval,
    )
    grant = _grant(old, transfer, digest("sealed binding"))
    ticket = Ticket(
        ticket=link.ticket,
        binding=grant.expected.head,
        lane=1,
        opens=old.order.opens,
        deadline=old.order.opens + timedelta(minutes=45),
        stopped=None,
    )
    root, draft = retained_marks(old, ticket.binding)
    one = _mark(ticket, 1, ticket.binding, "collection", 0, root, root.encode())
    two = _mark(ticket, 2, one.head, "strategy", 2, draft, draft.encode())
    _, rubric, approval = parent.verify()
    prior = tuple(
        row.model_copy(
            update={
                "valid_until": old.order.closes + timedelta(seconds=1),
                "license_sha256": digest(["prior", row.key]),
            }
        )
        for row in approval.evidence
    )
    receipt = parent.rebind(
        old,
        grant,
        ticket,
        (one, two),
        BoundUses(parent.pin, old.seal, grant.approval, ticket.ticket, prior),
        request=uuid4(),
        observed=ticket.opens,
        until=ticket.opens + timedelta(seconds=20),
    ).receipt
    assert receipt.schedule and receipt.inherited_from == parent.pin
    historical = rubric.prior.model_copy(
        update=dict(
            batch=old.scope, at=ticket.opens, deadline=old.order.closes, evidence=prior
        )
    )
    actual = rubric.model_copy(update={"prior": historical})
    entry = _mark(ticket, 3, two.head, "inventory", 3, actual.key, actual.pack())
    targets = tuple(t.model_copy(update={"sample": uuid4()}) for t in old.targets)
    selections = tuple(
        row.model_copy(update={"sample": t.sample, "target": t.key})
        for row, t in zip(old.order.selections, targets, strict=True)
    )
    order = old.order.model_copy(
        update={
            "rules": old.order.rules.model_copy(update={"study": uuid4()}),
            "approval": digest("new approval"),
            "opens": old.order.opens + timedelta(days=1),
            "closes": old.order.closes + timedelta(days=1),
            "selections": selections,
        }
    )
    use = SealedUse(
        version="sealed-pair-use-v1",
        case=digest("historical case"),
        inherited_from=parent.pin,
        study=order.rules.study,
        sample=targets[0].sample,
        opens=order.opens,
        closes=order.closes,
        authority=digest("current custody"),
        retain_until=order.closes + timedelta(minutes=1),
        revoked=False,
        items=tuple(
            row.model_copy(
                update={
                    "permission": digest(["new permission", row.identifier]),
                    "until": order.closes + timedelta(minutes=2),
                }
            )
            for row in receipt.schedule.items
        ),
    )
    rows = tuple(_paid(suffix, slot, "answered") for slot in range(19, 24))
    closed = ticket.model_copy(update={"stopped": ticket.opens + timedelta(minutes=20)})
    books = SealedBooks(
        registration=old,
        ticket=closed,
        head=digest("terminal head"),
        records=rows,
        custody=tuple(row.binding() for row in rows),
        ordinary=(1,) * 5,
        day=suffix.day,
        case=use.case,
        withdrawn=ticket.opens + timedelta(minutes=30),
        usage=use.key,
        collection=approval.collection,
        approval=receipt.approval,
        decision=grant.expected.key,
        receipt=sha256(receipt.model_dump_json().encode()).hexdigest(),
    )
    day = old.budget.daily.model_copy(update={"receipt": digest("new day")})
    debit = old.order.total_nano - old.budget.total + books.consumed
    registration = old.model_copy(
        update={
            "continuation": link.model_copy(
                update=dict(ticket=uuid4(), until=order.closes, sealed=books.transfer())
            ),
            "budget": Budget.quoted(order, daily=day).after_research(debit),
            "scope": order.key,
            "targets": targets,
            "order": order,
        }
    )
    registration.pack()
    assert view.third and view.review_books
    assert view.recovery_books and view.recheck_books
    books.verify(
        registration,
        view.policy,
        (*view.records, view.third),
        view.review_books,
        view.recovery_books,
        view.recheck_books,
    )
    # Only these three synthetic marks enter the signature helper.
    part = Slice(closed, (one, two, entry), rows, books.head, ())
    return event, view, Context(registration, part, books, use, prior)


@pytest.fixture(scope="module")
def signed() -> Context:
    return signed_context()[2]


def test_exact_closed_receipt(signed: Context) -> None:
    books, part, use = signed.books, signed.part, signed.use
    _receipt(books, part, use)
    for key in ("receipt", "collection", "approval", "decision"):
        bad = books.model_copy(update={key: digest("different")})
        with pytest.raises(ValueError):
            _receipt(bad, part, use)
    with pytest.raises(ValueError):
        wrong = use.model_copy(update={"inherited_from": digest("other")})
        _receipt(books, part, wrong)
    with pytest.raises(ValueError):
        _receipt(books, replace(part, entries=part.entries[:2]), use)


def test_only_new_joint_uses(signed: Context) -> None:
    use, reg, books = signed.use, signed.reg, signed.books
    use.check(reg, books, use.opens)
    grants = use.grants(signed.prior)
    assert len(grants) == 39
    for before, after in zip(signed.prior, grants, strict=True):
        assert before.valid_until < use.opens
        assert before.record == after.record and before.key == after.key
        assert before.license_sha256 != after.license_sha256
        assert before.control == after.control and before.candidate == after.candidate
        assert after.valid_until == use.retain_until
    for when in (use.opens - timedelta(seconds=1), use.closes):
        with pytest.raises(PermissionError):
            use.check(reg, books, when)
    with pytest.raises(ValueError):
        use.grants(signed.prior[:-1])
    with pytest.raises(PermissionError):
        use.grants(signed.prior[::-1])
    with pytest.raises(PermissionError):
        wrong = use.model_copy(update={"authority": digest("other")})
        wrong.check(reg, books, use.opens)


def test_fresh_digest_alone_cannot_reauthorize(signed: Context) -> None:
    use = signed.use
    first, *rest = use.items
    expired = first.model_copy(update={"until": use.closes})
    duplicate = first.model_copy(update={"permission": rest[0].permission})
    changes: tuple[dict[str, object], ...] = (
        {"revoked": True},
        {"retain_until": use.closes},
        {"sample": uuid4()},
        {"study": uuid4()},
        {"case": digest("foreign case")},
        {"authority": signed.books.decision},
        {"items": (expired, *rest)},
        {"items": (duplicate, *rest)},
        {"items": (first, first, *rest)},
    )
    for change in changes:
        bad = use.model_copy(update=change)
        reg, books = signed.bind(bad)
        with pytest.raises(PermissionError):
            bad.check(reg, books, use.opens)


def test_every_language_needs_a_recheck_and_each_is_paid_once() -> None:
    lane = recheck_fixture(all_languages=True).new
    journal = lane.recover()
    assert journal.ticket.stopped and journal.position == 23
    assert len(journal.prefix) == 18
    assert tuple(r.operation for r in lane.rows) == tuple(
        step.ledger.operation for step in journal.steps
    )
    assert len(set(journal.prefix).union(r.operation for r in lane.rows)) == 23
    assert lane.spent == 5 * 15000
