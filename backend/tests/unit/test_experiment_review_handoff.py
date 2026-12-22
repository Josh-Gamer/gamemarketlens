"""Closed paid review, distinct one-shot claim and exact 39-item renewal."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy import Connection
from test_experiment_review_books import _case

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.claim_graph import Link
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
    Unit,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import BeforeArms
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Kind,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Rubric,
    retained_marks,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import Check
from game_market_intel.services.experiment_evidence import Review
from game_market_intel.services.experiment_prefix_decision import Decision
from game_market_intel.services.experiment_reference_inventory import Schedule
from game_market_intel.services.experiment_review_books import ReviewBooks
from game_market_intel.services.experiment_witness import Receipt
from tools.experiment_inventory_transfer import BoundUses, Signed, _upstream
from tools.experiment_reference_claim import Claim, Unconfirmed
from tools.experiment_reference_operator import Evidence
from tools.experiment_transfer import Transfer, audit_history, inspect
from tools.experiment_transfer_readback import _SETTLED, ReviewedPredecessor


def _grant(reg: Registration, transfer: Transfer, head: str) -> Evidence:
    link = reg.continuation
    assert link
    decision = Decision(
        request=uuid4(),
        owner=reg.order.owner,
        origin=link.origin,
        ticket=link.ticket,
        operations=link.operations,
        old=link.original_seal,
        seal=reg.seal,
        release=reg.deployment,
        head=head,
        basis=digest(["basis", head]),
        rights=digest(["rights", head]),
        carry=digest(["carry", head]),
        expires=reg.order.closes,
    )
    return Evidence(decision, decision.key, reg.trial, transfer)


def _link(books: ReviewBooks) -> Transfer:
    link = books.registration.continuation
    assert link and link.draft
    return Transfer(
        link.draft.previous,
        digest("history"),
        True,
        uuid4(),
        digest("initial"),
        uuid4(),
        digest("second"),
        uuid4(),
        digest("resumed"),
        uuid4(),
        digest("original signed"),
    )


def _mark(
    ticket: Ticket, seq: int, prior: str, tag: Kind, pos: int, proof: str, raw: bytes
) -> Entry:
    checksum = sha256(raw).hexdigest()
    worker = uuid4()
    stamp = (
        f"paired-entry-v1/{ticket.ticket}/{seq}/{prior}/{tag}/{pos}/"
        f"{proof}/{checksum}/{worker}/1"
    )
    return Entry(
        ticket=ticket.ticket,
        seq=seq,
        kind=tag,
        position=pos,
        prior=prior,
        evidence=proof,
        checksum=checksum,
        head=sha256(stamp.encode()).hexdigest(),
        recorded=ticket.opens,
        worker=worker,
        generation=1,
        content=raw,
    )


def _signed(books: ReviewBooks, n: int = 39) -> Signed:
    packet, ticket = books.registration, books.ticket
    authority = _grant(packet, _link(books), ticket.binding)
    head = digest("strategy marker")
    root, upstream = _upstream(packet, ticket.binding, head)
    uses = tuple(
        EvidenceUse(
            key=f"fact{i}",
            record=digest(["fact", i]),
            license_sha256=digest(["license", i]),
            control=frozenset({"review", "display", "export", "retain"}),
            candidate=frozenset({"review", "display", "export", "retain"}),
            valid_until=packet.order.closes + timedelta(minutes=1),
            revoked=False,
        )
        for i in range(n)
    )
    unit = Unit(
        key="one",
        dimension="fact",
        criterion=digest("criterion"),
        supporting=tuple(e.key for e in uses),
        contrary=(),
        important=True,
    )
    links = (Link(unit_id="one", relation="observation", depends_on=()),)
    old = BeforeArms(
        version="before-arms-v1",
        batch=packet.scope,
        collection=digest("collection"),
        strategy=digest("strategy"),
        common=digest("common"),
        at=ticket.opens,
        deadline=packet.order.closes,
        evidence=uses,
        inventory=(unit,),
    )
    rubric = Rubric(
        prior=old,
        links=links,
        criteria=("criterion",),
        excluded_inventory=digest("excluded"),
        inherited=digest("inherited"),
    )
    approval = inv.Approval(
        version="evidence-inventory-v1",
        policy=inv.POLICY,
        batch=packet.scope,
        rights=packet.order.selections[0].evidence_rights,
        collection=old.collection,
        strategy=old.strategy,
        common=old.common,
        head=head,
        denominator=inv.denominator(old.inventory),
        links=links,
        evidence=uses,
    )
    entry = _mark(ticket, 3, head, "inventory", 3, rubric.key, rubric.pack())
    ancestor = digest("custodian")
    receipt = Receipt(
        version="paired-reviewed-inventory-v2",
        registration=packet.seal,
        ticket=ticket.ticket,
        root=root,
        review=Review(
            version="paired-placement-review-v1",
            policy=inv.POLICY,
            batch=packet.scope,
            sample=packet.targets[0].key,
            head=head,
            upstream=upstream,
            links=links,
        ),
        approval=approval.key,
        frozen=ticket.opens,
        proof=rubric.key,
        checksum=entry.checksum,
        inherited_from=ancestor,
        schedule=Schedule.capture(
            authority.expected, approval, old.deadline, sources=digest("trace")
        ),
    )
    document = receipt.model_dump_json().encode()
    return Signed(
        packet,
        authority,
        ticket,
        sha256(document).hexdigest(),
        document,
        entry,
        books.records[0].operation,
        None,
        books,
        ancestor,
    )


def _successor(source: Signed, target: Registration) -> Evidence:
    chain = source.authority.transfer
    assert chain
    transfer = replace(
        chain,
        history=digest("new history"),
        review_of=source.ticket.ticket,
        rebound_approval=source.authority.approval,
    )
    return _grant(target, transfer, digest("new head"))


def test_signed_inventory_needs_all_items_an_old_charge_is_not_a_release() -> None:
    _, view, _, suffix = _case()
    books = view.review_books
    assert books
    source = _signed(books)
    _, rubric, approval = source.verify()
    for bad in (
        _signed(books, 38),
        replace(source, inherited_pin=digest("changed")),
        replace(source, released=source.ticket.stopped),
        replace(source, review_books=None),
    ):
        with pytest.raises(PermissionError):
            bad.verify()
    target = suffix.target
    accepted = _successor(source, target)
    ticket = Ticket(
        ticket=accepted.expected.ticket,
        binding=accepted.expected.head,
        lane=1,
        opens=target.order.opens,
        deadline=target.order.opens + timedelta(hours=1),
        stopped=None,
    )
    root, draft = retained_marks(target, ticket.binding)
    one = _mark(ticket, 1, ticket.binding, "collection", 0, root, root.encode())
    two = _mark(ticket, 2, one.head, "strategy", 2, draft, draft.encode())
    grants = tuple(
        use.model_copy(
            update={
                "license_sha256": digest(["renew", use.key]),
                "valid_until": target.order.closes + timedelta(minutes=1),
            }
        )
        for use in approval.evidence
    )

    def rebind(rows: tuple[EvidenceUse, ...]) -> Receipt:
        renewed = BoundUses(
            source.pin, target.seal, accepted.approval, ticket.ticket, rows
        )
        return source.rebind(
            target,
            accepted,
            ticket,
            (one, two),
            renewed,
            request=uuid4(),
            observed=ticket.opens,
            until=ticket.opens + timedelta(seconds=20),
        ).receipt

    result = rebind(grants)
    assert result.inherited_from == source.pin and result.schedule
    assert tuple(row.record for row in result.schedule.items) == tuple(
        e.record for e in rubric.prior.evidence
    )
    for altered in (
        grants[:-1],
        grants[::-1],
        (grants[0].model_copy(update={"revoked": True}), *grants[1:]),
        (grants[0].model_copy(update={"record": digest("foreign")}), *grants[1:]),
        approval.evidence,
    ):
        with pytest.raises((ValueError, PermissionError)):
            rebind(altered)


def test_review_uses_distinct_durable_slot_and_pins_closed_decision(
    tmp_path: Path,
) -> None:
    _, view, _, suffix = _case()
    books = view.review_books
    assert books
    source = _signed(books)
    grant = _successor(source, suffix.target)
    link = grant.transfer
    pin = grant.expected
    assert link and link.rebound_approval and link.review_of
    grant.check(suffix.target)
    for bad in (
        replace(link, rebound_approval=None),
        replace(link, rebound_approval=pin.key),
        replace(link, review_of=link.rebound_of),
        replace(link, review_of=pin.ticket),
        replace(link, review_of=None),
    ):
        with pytest.raises(PermissionError):
            bad.check(pin)
    with pytest.raises(PermissionError):
        replace(grant, transfer=source.authority.transfer).check(suffix.target)
    key = digest(["transfer-once-v1", str(pin.owner), str(link.previous)])
    for phase, ticket, proof in (
        ("recheck", link.recheck_of, link.prior_approval),
        ("resume", link.resume_of, link.recheck_approval),
        ("revisit", link.revisit_of, link.resume_approval),
        ("inherit", link.rebound_of, link.signed_approval),
    ):
        assert proof
        (tmp_path / (key + ".attempt")).write_bytes(proof.encode("ascii"))
        key = digest([phase + "-once-v1", key, str(ticket)])
    claim = Claim(suffix.target, grant, digest("operator"), tmp_path)
    with pytest.raises(Unconfirmed):
        claim._key()
    marker = tmp_path / (key + ".attempt")
    marker.write_bytes(digest("wrong").encode("ascii"))
    with pytest.raises(Unconfirmed):
        claim._key()
    marker.write_bytes(link.rebound_approval.encode("ascii"))
    assert claim._key() == digest(["review-once-v1", key, str(link.review_of)])
    assert claim._key() != key
    assert marker.read_bytes() == link.rebound_approval.encode("ascii")
    other = pin.model_copy(update={"request": uuid4()})
    renewed = Evidence(other, other.key, grant.trial, link)
    assert replace(claim, evidence=renewed)._key() == claim._key()


def test_review_uses_independent_history_and_separate_transfer_flag() -> None:
    _, view, _, suffix = _case()
    books = view.review_books
    assert books
    grant = _successor(_signed(books), suffix.target)
    link = grant.transfer
    assert link
    p = grant.expected
    actor = digest("observer")
    with pytest.raises(PermissionError):
        audit_history(recheck=True, reviewed=True)
    c = Mock(spec=Connection)
    c.exec_driver_sql.return_value.scalar_one.return_value = "on"
    c.execute.return_value.scalar_one_or_none.return_value = link.history
    c.execute.return_value.one_or_none.return_value = None
    assert not inspect(c, link, p, actor)
    query, fields = c.execute.call_args_list[0].args
    assert "gmi.evaluation_prefix_basis" not in str(query)
    assert "paid-review-transfer-v1" in str(query)
    assert "completed.rebound AND NOT completed.reviewed" in str(query)
    assert fields["completed"] == books.ticket.ticket
    assert fields["signed"] == link.rebound_of
    assert set(query.compile().params) == fields.keys()
    assert str(c.execute.call_args.args[0]).count("->>'reviewed'") == 2
    done = (
        p.ticket,
        link.previous,
        link.history,
        p.request,
        p.basis,
        p.rights,
        p.carry,
        actor,
        p.expires,
        p.head,
        True,
        True,
    )
    c.execute.return_value.one_or_none.return_value = done
    assert inspect(c, link, p, actor)
    c.execute.return_value.one_or_none.return_value = (*done[:-1], False)
    with pytest.raises(PermissionError):
        inspect(c, link, p, actor)


def _checks(books: ReviewBooks) -> list[dict[str, object]]:
    budget = books.registration.budget
    assert budget.daily
    base = Check(
        ticket=books.ticket.ticket,
        operation=None,
        reason="admit",
        checked=books.ticket.opens,
        policy_id="synthetic",
        ordinary=1,
        day_receipt=books.day,
        effective=budget.daily.nano,
        owner_limit=None,
        site_limit=None,
        exposure=budget.total,
        balances=((0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0)),
    )
    gates = [base.model_dump(mode="json")]
    for row in books.records:
        if row.issued:
            for reason in ("reserve", "dispatch", "confirm"):
                gate = base.model_copy(
                    update={
                        "operation": row.operation,
                        "reason": reason,
                        "checked": row.issued
                        if reason == "reserve"
                        else row.dispatched,
                        "balances": row.postings[0].balances,
                        "exposure": row.postings[0].held_change,
                    }
                )
                gates.append(gate.model_dump(mode="json"))
    return gates


def test_settled_readback_checks_two_projections_and_original_debits() -> None:
    _, view, _, suffix = _case()
    books, target = view.review_books, suffix.target.continuation
    assert books and target
    source = _signed(books)
    assert source.inherited_pin
    reader = ReviewedPredecessor(
        books.head, source.inventory.head, source.inherited_pin
    )
    row = {
        **source.inventory.model_dump(),
        "pin": source.pin,
        "document": source.document,
        "opens": source.ticket.opens,
        "deadline": source.ticket.deadline,
        "stopped": source.ticket.stopped,
        "day_receipt": books.day,
        "ops": [str(r.operation) for r in books.records[:-1]],
        "failed": books.records[-1].operation,
        "spent": books.consumed,
        "gates": _checks(books),
    }
    c = Mock(spec=Connection)

    def read(**changes: object) -> Signed:
        c.exec_driver_sql.return_value.scalar_one.side_effect = (
            "on",
            "repeatable read",
            "UTC",
        )
        c.execute.return_value.mappings.return_value.one_or_none.return_value = {
            **row,
            **changes,
        }
        c.execute.return_value.scalars.return_value = [
            r.model_dump(mode="json") for r in books.records
        ]
        return reader.verify(
            c, source.packet, source.authority, target.ticket, view.policy
        )

    assert read() == source
    assert books.records[-1].consumed
    assert set(_SETTLED.compile().params) == c.execute.call_args_list[0].args[1].keys()
    with pytest.raises(PermissionError):
        read(spent=books.consumed - books.records[-1].consumed)
    with pytest.raises(PermissionError):
        read(failed=uuid4())
    with pytest.raises(ValueError):
        read(gates=_checks(books)[:-1])
