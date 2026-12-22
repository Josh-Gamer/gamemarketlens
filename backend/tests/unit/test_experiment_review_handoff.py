"""Closed paid review, distinct one-shot claim and exact 39-item renewal."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy import Connection
from test_experiment_review_books import _case, recovered_case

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
from game_market_intel.services.experiment_review_books import (
    RecheckBooks,
    RecoveryBooks,
    ReviewBooks,
)
from game_market_intel.services.experiment_witness import Receipt
from tools.experiment_inventory_rights import renew
from tools.experiment_inventory_transfer import BoundUses, Signed, _upstream
from tools.experiment_order_evidence import ExpectedOrder
from tools.experiment_reference_claim import Claim, Unconfirmed
from tools.experiment_reference_operator import Evidence
from tools.experiment_transfer import Transfer, audit_history, inspect
from tools.experiment_transfer_readback import _SCOPED, _SETTLED, ReviewedPredecessor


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


def _recovery_chain() -> tuple[Transfer, Decision, Transfer, Decision]:
    _, view, _, suffix = _case()
    books = view.review_books
    assert books
    old = _successor(_signed(books), suffix.target)
    prior = old.transfer
    assert prior and prior.review_of == books.ticket.ticket
    p = old.expected.model_copy(update={"ticket": uuid4(), "request": uuid4()})
    link = replace(
        prior,
        recovery_of=old.expected.ticket,
        review_approval=old.approval,
        history=digest("normalized"),
    )
    return prior, old.expected, link, p


def test_recovery_requires_the_closed_replacement_and_its_own_decision() -> None:
    _, _, link, p = _recovery_chain()
    link.check(p)
    for bad in (
        replace(link, recovery_of=None),
        replace(link, recovery_of=link.review_of),
        replace(link, recovery_of=p.ticket),
        replace(link, recovery_of=p.operations[0]),
        replace(link, review_of=None, rebound_approval=None),
        replace(link, review_approval=None),
        replace(link, review_approval=p.key),
        replace(link, review_approval=link.rebound_approval),
        replace(link, review_approval=link.prior_approval),
    ):
        with pytest.raises(PermissionError):
            bad.check(p)
    with pytest.raises(PermissionError):
        audit_history(
            recheck=True, resumed=True, revisited=True, rebound=True, verified12=True
        )


def test_recovery_checks_both_debits_and_separates_readback_generations() -> None:
    prior, old, link, p = _recovery_chain()
    actor = digest("auditor")
    c = Mock(spec=Connection)
    c.exec_driver_sql.return_value.scalar_one.return_value = "off"
    with pytest.raises(PermissionError, match="read-only"):
        inspect(c, link, p, actor)
    c.execute.assert_not_called()
    c.exec_driver_sql.return_value.scalar_one.return_value = "on"
    scoped = replace(
        link, history=digest("scoped"), scoped_of=p.ticket, recovery_approval=p.key
    )
    target = p.model_copy(update={"ticket": uuid4(), "request": uuid4()})
    for chain, decision in ((prior, old), (link, p), (scoped, target)):
        c.execute.return_value.scalar_one_or_none.return_value = chain.history
        c.execute.return_value.one_or_none.return_value = (
            decision.ticket,
            chain.previous,
            chain.history,
            decision.request,
            decision.basis,
            decision.rights,
            decision.carry,
            actor,
            decision.expires,
            decision.head,
            True,
            True,
        )
        assert inspect(c, chain, decision, actor)
        statement, fields = c.execute.call_args_list[-2].args
        query = str(statement)
        assert "gmi.evaluation_prefix_basis" not in query
        assert "paid-review-transfer-v1" in query
        assert fields["completed"] == prior.review_of
        assert set(statement.compile().params) == fields.keys()
        if chain.recovery_of:
            assert fields["paid12"] == old.ticket
            assert "paid12.ticket=:paid12" in query
            assert "paid12.history=" in query
            assert "product12.proof=recovery_link" in query
            assert "stored12.authority" in query
            assert "verified-review-transfer-v1" in query
        else:
            assert "paid12" not in fields
            assert "evaluation_key_orders" not in query
        status, params = c.execute.call_args.args
        assert str(status).count("->>'verified12'") == 2
        assert str(status).count("->>'rechecked19'") == 2
        assert params["paid12"] == chain.recovery_of
        assert params["paid19"] == chain.scoped_of
        assert set(status.compile().params) == params.keys()
        if chain.scoped_of:
            assert fields["paid19"] == p.ticket
            assert "scoped-review-transfer-v1" in query
            # Bind SC146's prior tickets within its own history, not SC147's.
            assert "successor.ticket=paid19.ticket" in query
            assert "completed.ticket=:completed AND paid12.ticket=:paid12)" in query
            assert "paid19.ticket=:paid19) prior(digest)" in query
        else:
            assert "paid19" not in fields
            assert "scoped-review-transfer-v1" not in query
    row = c.execute.return_value.one_or_none
    done = row.return_value
    for wrong in ((p.ticket, *done[1:]), (*done[:-2], False, True)):
        row.return_value = wrong
        with pytest.raises(PermissionError, match="Conflicting transfer"):
            inspect(c, scoped, target, actor)
    row.return_value = None
    assert not inspect(c, scoped, target, actor)
    c.execute.return_value.scalar_one_or_none.return_value = link.history
    with pytest.raises(PermissionError, match="Different predecessor history"):
        inspect(c, scoped, target, actor)
    c.execute.return_value.scalar_one_or_none.return_value = prior.history
    with pytest.raises(PermissionError, match="Different predecessor history"):
        inspect(c, link, p, actor)


def _checks(
    books: ReviewBooks | RecoveryBooks | RecheckBooks,
) -> list[dict[str, object]]:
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
    rows = (books.record,) if isinstance(books, RecoveryBooks) else books.records
    for row in rows:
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


def test_scoped_transfer_requires_a_distinct_closed_ticket_and_consent() -> None:
    from test_experiment_recheck_books import scoped_case, signed_scope

    _, view, _, suffix = scoped_case()
    source = signed_scope(view)
    previous = source.authority.transfer
    assert previous
    link = replace(
        previous,
        history=digest("scope"),
        scoped_of=source.ticket.ticket,
        recovery_approval=source.authority.approval,
    )
    grant = _grant(suffix.target, link, digest("destination"))
    p = grant.expected
    grant.check(suffix.target)
    link.check(p)
    for bad in (
        replace(link, scoped_of=None),
        replace(link, scoped_of=link.recovery_of),
        replace(link, scoped_of=link.review_of),
        replace(link, scoped_of=p.ticket),
        replace(link, scoped_of=p.operations[0]),
        replace(link, recovery_of=None, review_approval=None),
        replace(link, recovery_approval=None),
        replace(link, recovery_approval=p.key),
        replace(link, recovery_approval=link.review_approval),
        replace(link, recovery_approval=link.prior_approval),
        replace(link, recovery_approval="0" * 64),
    ):
        with pytest.raises(PermissionError):
            bad.check(p)
    for other in (previous, replace(link, scoped_of=uuid4())):
        with pytest.raises(PermissionError):
            replace(grant, transfer=other).check(suffix.target)
    with pytest.raises(PermissionError, match="Missing prior decision"):
        audit_history(
            recheck=True,
            resumed=True,
            revisited=True,
            rebound=True,
            reviewed=True,
            rechecked19=True,
        )


def test_scoped_readback_binds_paid_recovery_and_failed_recheck_separately() -> None:
    from test_experiment_recheck_books import scoped_case, signed_scope

    _, view, _, suffix = scoped_case()
    source = signed_scope(view)
    paid, books, prior = source.recovery_books, source.recheck_books, source.ancestor
    link = suffix.target.continuation
    assert paid and books and prior and prior.authority.transfer
    assert link and link.recheck
    reader = ReviewedPredecessor(books.head, source.inventory.head, prior.pin)
    order = ExpectedOrder(
        uuid4(), digest("authority"), digest("operator"), suffix.target.order.closes
    )
    row = {
        **source.inventory.model_dump(),
        "pin": source.pin,
        "document": source.document,
        "opens": source.ticket.opens,
        "deadline": source.ticket.deadline,
        "stopped": source.ticket.stopped,
        "day_receipt": books.day,
        "ops": [str(op) for op in link.recheck.operations],
        "failed": link.recheck.failed,
        "spent": link.recheck.consumed,
        "gates": _checks(books),
    }
    c = Mock(spec=Connection)
    c.execute.return_value.scalars.return_value = [
        r.model_dump(mode="json") for r in books.records
    ]

    def read(before: Signed | None = prior, **changes: object) -> Signed:
        c.exec_driver_sql.return_value.scalar_one.side_effect = (
            "on",
            "repeatable read",
            "UTC",
        )
        c.execute.return_value.mappings.return_value.one_or_none.return_value = {
            **row,
            **changes,
        }
        return reader.verify(
            c,
            source.packet,
            source.authority,
            link.ticket,
            view.policy,
            ancestor=before,
            recovery=paid.recovery,
            expected_order=order,
        )

    assert read() == source
    statement, fields = c.execute.call_args_list[0].args
    assert statement is _SCOPED
    assert set(_SCOPED.compile().params) == fields.keys()
    assert fields["signed"] == paid.ticket.ticket
    assert fields["ticket"] == books.ticket.ticket
    assert fields["old_inventory"] == prior.inventory.head
    assert fields["old_history"] == prior.authority.transfer.history
    assert fields["recovery"] == paid.recovery.model_dump_json()
    for key in ("request_id", "authority", "actor", "expires"):
        assert fields[f"order_{key}"] == getattr(order, key)
        assert f"product12.{key}=:order_{key}" in statement.text
    assert "product12.expires>clock_timestamp()" in statement.text
    assert "d.reviewed AND d.verified12" in statement.text
    assert "coalesce((to_jsonb(d)->>'rechecked19')::boolean,false)" in statement.text
    assert "d.rechecked19" not in statement.text
    assert "ARRAY[13,14,15,16,17,18,19]" in statement.text
    assert "failed_op.slot=19" in statement.text
    assert "last_reply.seq=23" in statement.text
    assert "'code','citation'" in statement.text
    assert "terminal.fingerprint=:observation" not in statement.text
    for wrong in (None, prior.ancestor, replace(prior, pin=source.pin)):
        with pytest.raises(PermissionError):
            read(wrong)
    assert c.execute.call_count == 2
    failed = books.records[-1]
    assert failed.consumed
    with pytest.raises(PermissionError, match="Disagreement"):
        read(spent=books.consumed - failed.consumed)
    with pytest.raises(PermissionError, match="Disagreement"):
        read(failed=paid.record.operation)
    with pytest.raises(PermissionError, match="Disagreement"):
        read(ops=[str(r.operation) for r in books.records])
    with pytest.raises(ValueError, match="Missing risk observation"):
        read(gates=_checks(books)[:-1])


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
    with pytest.raises(PermissionError, match="No independent closed review"):
        reader.verify(
            c,
            source.packet,
            source.authority,
            target.ticket,
            view.policy,
            expected_order=ExpectedOrder(
                uuid4(),
                digest("unrelated"),
                digest("operator"),
                suffix.target.order.closes,
            ),
        )
    assert books.records[-1].consumed
    assert set(_SETTLED.compile().params) == c.execute.call_args_list[0].args[1].keys()
    with pytest.raises(PermissionError):
        read(spent=books.consumed - books.records[-1].consumed)
    with pytest.raises(PermissionError):
        read(failed=uuid4())
    with pytest.raises(PermissionError):
        read(ops=None)
    with pytest.raises(ValueError):
        read(gates=_checks(books)[:-1])


def _signed_replacement(prior: Signed, paid: RecoveryBooks) -> Signed:
    packet = paid.registration
    ticket = paid.ticket.model_copy(update={"stopped": None})
    chain = _successor(prior, packet).transfer
    assert chain
    grant = _grant(packet, chain, ticket.binding)
    root, draft = retained_marks(packet, ticket.binding)
    one = _mark(ticket, 1, ticket.binding, "collection", 0, root, root.encode())
    two = _mark(ticket, 2, one.head, "strategy", 2, draft, draft.encode())
    _, rubric, approval = prior.verify()
    grants = tuple(
        use.model_copy(
            update={
                "license_sha256": digest(["renew", use.key]),
                "valid_until": packet.order.closes + timedelta(minutes=1),
            }
        )
        for use in approval.evidence
    )
    renewed = BoundUses(prior.pin, packet.seal, grant.approval, ticket.ticket, grants)
    receipt = prior.rebind(
        packet,
        grant,
        ticket,
        (one, two),
        renewed,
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
        grant,
        paid.ticket,
        sha256(document).hexdigest(),
        document,
        entry,
        paid.record.operation,
        None,
        prior.review_books,
        prior.pin,
        paid,
        prior,
    )


def test_replacement_reads_and_renews_only_the_verified_chain() -> None:
    _, view, _, suffix = recovered_case()
    books, paid = view.review_books, view.recovery_books
    link = suffix.target.continuation
    assert books and paid and link and link.recovery
    prior = _signed(books)
    source = _signed_replacement(prior, paid)
    reader = ReviewedPredecessor(paid.head, source.inventory.head, prior.pin)
    c = Mock(spec=Connection)
    row = {
        **source.inventory.model_dump(),
        "pin": source.pin,
        "document": source.document,
        "opens": source.ticket.opens,
        "deadline": source.ticket.deadline,
        "stopped": source.ticket.stopped,
        "day_receipt": paid.day,
        "ops": None,
        "failed": paid.record.operation,
        "spent": paid.recovery.consumed,
        "gates": _checks(paid),
    }

    sealed = ExpectedOrder(
        uuid4(),
        digest("recovery authority"),
        digest("operator"),
        suffix.target.order.closes,
    )

    def read(
        before: Signed | None,
        order: ExpectedOrder | None = sealed,
        *,
        at_expiry: bool = False,
        **changes: object,
    ) -> Signed:
        c.exec_driver_sql.return_value.scalar_one.side_effect = (
            "on",
            "repeatable read",
            "UTC",
        )

        def matching_row() -> dict[str, object] | None:
            query, params = c.execute.call_args.args
            for key in ("request_id", "authority", "actor", "expires"):
                assert f"AND product12.{key}=:order_{key}" in str(query)
                if params[f"order_{key}"] != getattr(sealed, key):
                    return None
            assert "AND product12.expires>clock_timestamp()" in str(query)
            now = sealed.expires if at_expiry else suffix.target.order.opens
            return {**row, **changes} if sealed.expires > now else None

        c.execute.return_value.mappings.return_value.one_or_none.side_effect = (
            matching_row
        )
        c.execute.return_value.scalars.return_value = [
            paid.record.model_dump(mode="json")
        ]
        return reader.verify(
            c,
            source.packet,
            source.authority,
            link.ticket,
            view.policy,
            ancestor=before,
            recovery=paid.recovery,
            expected_order=order,
        )

    assert read(prior) == source
    statement, fields = c.execute.call_args_list[0].args
    assert set(statement.compile().params) == fields.keys()
    assert fields["signed"] == books.ticket.ticket
    assert fields["ticket"] == paid.ticket.ticket
    assert fields["recovery"] == paid.recovery.model_dump_json()
    assert "d.reviewed AND NOT d.verified12" in str(statement)
    assert "product12.expires>clock_timestamp()" in str(statement)
    assert "last_reply.seq=7" in str(statement)
    assert "last_reply.seq=27" not in str(statement)
    sealed.check()
    before = c.execute.call_count
    for invalid in (
        None,
        replace(sealed, request_id=paid.record.operation),
        replace(sealed, request_id=link.ticket),
        replace(sealed, authority=source.packet.seal),
        replace(sealed, authority="0" * 64),
        replace(sealed, actor="invalid"),
        replace(sealed, actor=sealed.authority),
    ):
        with pytest.raises(PermissionError):
            read(prior, invalid)
    with pytest.raises(ValueError):
        read(prior, replace(sealed, expires=sealed.expires.replace(tzinfo=None)))
    assert c.execute.call_count == before
    for mismatch in (
        replace(sealed, request_id=uuid4()),
        replace(sealed, authority=digest("other authority")),
        replace(sealed, actor=digest("other operator")),
        replace(sealed, expires=sealed.expires + timedelta(microseconds=1)),
    ):
        with pytest.raises(PermissionError, match="No matching settled predecessor"):
            read(prior, mismatch)
    with pytest.raises(PermissionError, match="No matching settled predecessor"):
        read(prior, at_expiry=True)
    assert c.execute.call_count == before + 5
    with pytest.raises(PermissionError):
        read(None)
    with pytest.raises(PermissionError):
        read(replace(prior, pin=source.pin))
    with pytest.raises(PermissionError):
        read(prior, spent=0)
    with pytest.raises(PermissionError):
        read(prior, failed=books.records[-1].operation)
    with pytest.raises(ValueError):
        read(prior, gates=_checks(paid)[:-1])
    for altered in (
        replace(source, ancestor=None),
        replace(source, operation=books.records[-1].operation),
        replace(source, recovery_books=None),
        replace(source, inherited_pin=source.pin),
    ):
        with pytest.raises(PermissionError):
            altered.verify()

    chain = source.authority.transfer
    assert chain
    transfer = replace(
        chain,
        history=digest("verified recovery"),
        recovery_of=source.ticket.ticket,
        review_approval=source.authority.approval,
    )
    authority = _grant(suffix.target, transfer, digest("verified head"))
    source.successor(suffix.target, authority)
    citation = Mock()
    current = Mock(suffix=suffix, prior=replace(view, recovery_books=None))
    with pytest.raises(PermissionError, match="accounting"):
        renew(source, Mock(), Mock(), authority, citation, current)
    citation.verify.assert_not_called()
    current.prior = view
    citation.verify.side_effect = PermissionError("Expired material")
    with pytest.raises(PermissionError, match="Expired material"):
        renew(source, Mock(), Mock(), authority, citation, current)
