"""A sealed first sample contributes historical costs, never a new dispatch."""

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4, uuid5

import pytest
from test_experiment_carry import following, ledger
from test_experiment_sealed_restore import signed_context

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_risk import _admission
from game_market_intel.services.experiment_carry import (
    Carry,
    Suffix,
    check_next,
    quote,
    reconcile,
)
from game_market_intel.services.experiment_continuation import (
    Current,
    References,
    Use,
    check_uses,
    prepare,
    strategy_uses,
)
from game_market_intel.services.experiment_handover import ROOT
from game_market_intel.services.experiment_incident import Incident, Readback
from game_market_intel.services.experiment_paid import CompletedPrefix
from game_market_intel.services.experiment_reference_reader import position
from game_market_intel.services.experiment_sequence import Slice

type Study = tuple[Incident, Readback, Carry, Suffix]


def sealed_case() -> Study:
    """Requote from the full ceiling using only synthetic historical books."""
    event, prior, signed = signed_context()
    reg = signed.reg
    assert reg.budget.daily
    # Use new decisions, including relative to the earliest review predecessor.
    order = reg.order.model_copy(update={"approval": digest("sealed decision")})
    day = reg.budget.daily.model_copy(update={"receipt": digest("sealed day")})
    target = reg.model_copy(
        update={
            "order": order,
            "scope": order.key,
            "budget": Budget.quoted(order, daily=day),
        }
    )
    now = order.opens + timedelta(seconds=2)
    view = replace(
        prior,
        now=now,
        until=now + timedelta(seconds=15),
        sealed_books=signed.books,
    )
    proof = quote(event, view, target, batch=event.batch)
    target = target.model_copy(update={"budget": proof.budget})
    signed.use.check(target, signed.books, now)
    return event, view, proof, Suffix(target, (), (), {}, day.receipt)


def _positions(view: Readback) -> tuple[tuple[Record, ...], tuple[Record, Record]]:
    """Return 23 logical positions and the two superseded, still paid attempts."""
    base, recovered = view.review_books, view.recovery_books
    review, final = view.recheck_books, view.sealed_books
    assert view.third and base and recovered and review and final
    logical = (
        *view.records,
        view.third,
        *base.records[:-1],
        recovered.record,
        *review.records[:-1],
        *final.records,
    )
    assert tuple(row.slot for row in logical) == tuple(range(1, 24))
    return logical, (base.records[-1], review.records[-1])


def _second(suffix: Suffix) -> Ticket:
    order = suffix.target.order
    return Ticket(
        ticket=uuid4(),
        binding=digest("second reservation"),
        lane=2,
        opens=order.opens,
        deadline=order.opens + timedelta(minutes=40),
        stopped=None,
    )


def sealed_ready(study: Study) -> tuple[References, Current]:
    """The association points at the marker. The operation belongs to lane two."""
    event, view, proof, suffix = study
    target = suffix.target
    grant = target.continuation
    assert grant and grant.sealed and view.sealed_books
    generated = view.trace.receipts[15].issued + timedelta(seconds=1)
    prefix = CompletedPrefix(
        generated=generated,
        incident=event.key,
        ticket=grant.origin,
        operations=proof.operations,
        collection=digest("original collection"),
        journal=digest("journal"),
        output=digest("original"),
        contacts=digest("contacts"),
        postings=digest([r.model_dump(mode="json") for r in view.records]),
        rights=digest("original authority"),
        evaluation=digest("prior evaluation"),
        fresh_until=event.issued + timedelta(seconds=60),
    )
    rows = [("projection", i, digest(["projection", i])) for i in sorted(ROOT)]
    projections = tuple(pin for _, _, pin in rows)
    logical, _ = _positions(view)
    rows.extend(("settled", r.slot, r.binding()) for r in logical[:2])
    rows.extend(strategy_uses(grant))
    # The confirmed recovery has a separate use despite the original verdict.
    rows.extend(
        ("settled", r.slot, r.binding())
        for r in logical[2:]
        if r.state == "answered" or r.slot == 12
    )
    order = target.order
    uses = tuple(
        Use(
            kind="projection"
            if kind == "projection"
            else ("strategy" if kind == "strategy" else "settled"),
            position=slot,
            original=pin,
            permission=digest(["sealed review", pin, str(grant.ticket)]),
            purposes=(
                "both-arms-blind-adjudication-restricted-display-export-retention-v1"
            ),
            valid_from=order.opens,
            right_end=order.closes,
            retention_end=order.closes,
            withdrawn=False,
        )
        for kind, slot, pin in rows
    )
    refs = References(
        version="completed-prefix-v1",
        carry=proof.key,
        ticket=grant.ticket,
        prefix=prefix.key,
        protocol=digest("unchanged review"),
        common=view.sealed_books.case,
        directory=digest("same cohort"),
        cutoff=generated,
        opens=order.opens,
        closes=order.closes,
        uses=uses,
    )
    second = _second(suffix)
    op, sample, slot = position(target, Slice(second, (), (), second.binding, ()))
    assert op == uuid5(second.ticket, "control-v1/1")
    return refs, Current(
        prior=view,
        suffix=suffix,
        prefix=prefix,
        projections=projections,
        approved=refs.key,
        protocol=refs.protocol,
        common=refs.common,
        directory=refs.directory,
        cutoff=refs.cutoff,
        ticket=grant.ticket,
        deadline=order.closes,
        operation=op,
        sample=sample,
        slot=slot,
        used=0,
        ordinary=0,
    )


@pytest.fixture(scope="module")
def study() -> Study:
    return sealed_case()


def test_all_charges_once_then_lane_two(study: Study) -> None:
    event, view, proof, suffix = study
    logical, failed = _positions(view)
    old = view.registration.budget
    paid = sum(r.consumed or 0 for r in logical)
    assert (failed[0].slot, failed[1].slot) == (12, 19)
    assert all(r.state == "invalid" and r.consumed == 15000 for r in failed)
    historical = paid + 2 * 15000
    assert historical == 22 * 15000
    assert proof.budget.total == old.total - historical
    assert proof.budget.research == old.research - historical
    assert proof.budget.review == old.review
    assert proof == quote(event, view, suffix.target, batch=event.batch)
    assert _admission(suffix.target, _second(suffix), ()) == proof.budget.total
    original = reconcile(
        event, view, suffix, reviewed=proof.key, head=suffix.head, batch=event.batch
    )
    assert (original.original, original.additional, original.held) == (historical, 0, 0)
    assert (original.answered, original.skipped, original.state) == (20, 3, "open")
    refs, current = sealed_ready(study)
    assert current.prefix.fresh_until < refs.opens
    claim = prepare(event, refs, current)
    assert claim.sample == proof.budget.samples[1] and claim.slot == 1
    assert claim.operation == current.operation and claim.until == view.until
    assert claim == prepare(event, refs, current)
    row = following(suffix, 2, 1).model_copy(update={"operation": claim.operation})
    posted = ledger(suffix, row)
    later = reconcile(
        event, view, posted, reviewed=proof.key, head=posted.head, batch=event.batch
    )
    assert later.original == historical and later.additional == 15000
    assert later.answered == original.answered + 1 and later.held == 0
    with pytest.raises(PermissionError):
        prepare(event, refs, replace(current, suffix=posted))
    check_next(
        event,
        view,
        posted,
        reviewed=proof.key,
        head=posted.head,
        batch=event.batch,
        sample=claim.sample,
        slot=2,
        operation=uuid4(),
        day_used=15000,
        ordinary=0,
    )


def test_no_historical_dispatch_and_no_reusing_a_ticket(study: Study) -> None:
    event, view, proof, suffix = study
    grant = suffix.target.continuation
    assert grant and grant.draft and grant.review and grant.recovery
    assert grant.recheck and grant.sealed
    logical, failures = _positions(view)
    assert grant.execution_positions == tuple(row.operation for row in logical)
    ticket = _second(suffix)
    for prior in (
        grant.origin,
        grant.ticket,
        grant.draft.previous,
        grant.review.ticket,
        grant.recovery.ticket,
        grant.recheck.ticket,
        grant.sealed.ticket,
    ):
        repeated = ticket.model_copy(update={"ticket": prior})
        with pytest.raises(ValueError):
            repeated.execution_references(suffix.target)
    refs, current = sealed_ready(study)
    for bad in (
        replace(current, slot=2),
        replace(current, slot=19),
        replace(current, sample=proof.budget.samples[0]),
    ):
        with pytest.raises(PermissionError):
            prepare(event, refs, bad)
    first = following(suffix, 2, 1)
    for previous in (*logical, *failures):
        with pytest.raises(PermissionError):
            prepare(event, refs, replace(current, operation=previous.operation))
        for field in ("operation", "request", "response"):
            value = getattr(previous, field)
            if value is None:
                assert previous.state == "skipped"
                continue
            forged = ledger(suffix, first.model_copy(update={field: value}))
            with pytest.raises(ValueError):
                reconcile(
                    event,
                    view,
                    forged,
                    batch=event.batch,
                    reviewed=proof.key,
                    head=forged.head,
                )


def test_sealed_uses_include_every_terminal_answer(study: Study) -> None:
    event, view, _, _ = study
    refs, current = sealed_ready(study)
    logical, failed = _positions(view)
    check_uses(refs, current)
    assert len(refs.uses) == 28
    assert tuple(u.original for u in refs.uses[-5:]) == tuple(
        r.binding() for r in logical[-5:]
    )
    pins = {u.original for u in refs.uses}
    assert logical[11].binding() in pins
    assert not pins.intersection(r.binding() for r in failed)
    missing = replace(current, prior=replace(view, sealed_books=None))
    with pytest.raises(PermissionError):
        check_uses(refs, missing)
    for index in range(len(refs.uses) - 5, len(refs.uses)):
        for change in (
            {"withdrawn": True},
            {"right_end": refs.closes - timedelta(microseconds=1)},
            {"retention_end": refs.closes - timedelta(microseconds=1)},
            {"original": failed[1].binding()},
            {"permission": refs.uses[0].permission},
        ):
            rows = list(refs.uses)
            rows[index] = rows[index].model_copy(update=change)
            altered = refs.model_copy(update={"uses": tuple(rows)})
            with pytest.raises(PermissionError):
                check_uses(altered, current)
    trimmed = refs.model_copy(update={"uses": refs.uses[:-1]})
    with pytest.raises(PermissionError):
        prepare(event, trimmed, replace(current, approved=trimmed.key))


def test_current_day_limit_and_expiry_do_not_erase_the_history(study: Study) -> None:
    event, view, proof, suffix = study
    refs, current = sealed_ready(study)
    assert proof.budget.daily
    limit = proof.budget.daily.nano - charges()[0]
    prepare(event, refs, replace(current, used=limit))
    with pytest.raises(ValueError, match="ceiling"):
        prepare(event, refs, replace(current, used=limit + 1))
    with pytest.raises(ValueError):
        prepare(event, refs, replace(current, prior=replace(view, now=view.until)))
    end = refs.closes
    late = replace(view, now=end, until=end + timedelta(seconds=1))
    with pytest.raises(ValueError, match="Closed execution window"):
        prepare(event, refs, replace(current, prior=late))
    preserved = reconcile(
        event, late, suffix, batch=event.batch, reviewed=proof.key, head=suffix.head
    )
    assert preserved.original == 22 * 15000 and not preserved.additional
