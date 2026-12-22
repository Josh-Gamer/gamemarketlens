"""Completed references occupy their original positions. No provider access."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import timedelta
from threading import Lock
from uuid import uuid4

import pytest
from test_experiment_carry import closed_prefix, following, ledger
from test_experiment_review_books import recovered_case

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_continuation import (
    Claim,
    Current,
    References,
    Unconfirmed,
    Use,
    check_uses,
    prepare,
    resume,
    strategy_uses,
)
from game_market_intel.services.experiment_incident import Incident
from game_market_intel.services.experiment_paid import CompletedPrefix, Prefix


def ready() -> tuple[Incident, References, Current]:
    event, view, proof, suffix = closed_prefix()
    order = suffix.target.order
    generated = view.trace.receipts[15].issued + timedelta(seconds=1)
    prefix = CompletedPrefix(
        generated=generated,
        incident=event.key,
        ticket=uuid4(),
        operations=proof.operations,
        collection=digest("trace"),
        journal=digest("journal"),
        output=digest("original"),
        contacts=digest("polls"),
        postings=digest([r.model_dump(mode="json") for r in view.records]),
        rights=digest("original authority"),
        evaluation=digest("prior evaluation"),
        fresh_until=event.issued + timedelta(seconds=60),
    )
    positions = (1, 5, 9, 10, 14)
    projections = tuple(digest(i) for i in positions)
    rows = [("projection", i, digest(i)) for i in positions] + [
        ("settled", r.slot, r.binding()) for r in view.records
    ]
    uses = tuple(
        Use(
            kind="settled" if k == "settled" else "projection",
            position=n,
            original=pin,
            permission=digest(["new purpose", pin]),
            purposes="both-arms-blind-adjudication-restricted-display-export-retention-v1",
            valid_from=order.opens,
            right_end=order.closes,
            retention_end=order.closes,
            withdrawn=False,
        )
        for k, n, pin in rows
    )
    link = References(
        version="completed-prefix-v1",
        carry=proof.key,
        ticket=uuid4(),
        prefix=prefix.key,
        protocol=digest("new protocol"),
        common=digest("two arms same input"),
        directory=digest("screened and frozen"),
        cutoff=generated,
        opens=order.opens,
        closes=order.opens + timedelta(hours=1),
        uses=uses,
    )
    current = Current(
        view,
        suffix,
        prefix,
        projections,
        link.key,
        link.protocol,
        link.common,
        link.directory,
        link.cutoff,
        link.ticket,
        order.opens + timedelta(hours=1),
        uuid4(),
        suffix.target.targets[0].sample,
        3,
        0,
        0,
    )
    return event, link, current


def test_settled_review_needs_its_own_twelfth_use() -> None:
    _, references, current = ready()
    _, prior, _, suffix = recovered_case()
    grant = suffix.target.continuation
    books, verified = prior.review_books, prior.recovery_books
    assert grant and books and verified and prior.third
    current = replace(current, prior=prior, suffix=suffix)
    positions = [("projection", u.position, u.original) for u in references.uses[:5]]
    positions.extend(("settled", r.slot, r.binding()) for r in prior.records)
    positions.extend(strategy_uses(grant))
    positions.append(("settled", 3, prior.third.binding()))
    positions.extend(
        ("settled", r.slot, r.binding()) for r in books.records if r.state == "answered"
    )
    positions.append(("settled", 12, verified.record.binding()))
    uses = tuple(
        references.uses[0].model_copy(
            update={
                "kind": kind,
                "position": slot,
                "original": pin,
                "permission": digest(["renewed", pin]),
            }
        )
        for kind, slot, pin in positions
    )
    valid = references.model_copy(update={"uses": uses})
    check_uses(valid, current)
    for changed in (
        uses[:-1],
        (*uses[:-1], uses[-1].model_copy(update={"withdrawn": True})),
        (
            *uses[:-1],
            uses[-1].model_copy(update={"original": books.records[-1].binding()}),
        ),
    ):
        with pytest.raises(PermissionError):
            check_uses(valid.model_copy(update={"uses": changed}), current)
    with pytest.raises(PermissionError):
        check_uses(valid, replace(current, prior=replace(prior, recovery_books=None)))


@dataclass
class Worker:
    current: Current
    fault: str = ""
    claim: Claim | None = None
    result: str | None = None
    sends: int = 0
    guard: Lock = field(default_factory=Lock)

    def read(self) -> Current:
        return self.current

    def reserve(self, claim: Claim) -> bool:
        with self.guard:
            if self.claim is not None:
                return False
            self.claim = claim
            if self.fault == "commit":
                raise TimeoutError
            if self.fault == "withdraw":
                self.current = replace(self.current, approved=digest("revoked"))
            return True

    def read_claim(self, claim: Claim) -> Claim | None:
        return None if self.fault == "read" else self.claim

    def advance(self, claim: Claim) -> str:
        assert claim == self.claim and claim.slot == 3
        self.sends += 1
        self.result = digest([claim.key, "answer"])
        if self.fault == "send":
            raise TimeoutError
        return self.result

    def read_result(self, claim: Claim) -> str | None:
        return None if self.fault == "result" else self.result


def test_single_claim_and_closed_books_across_a_restart() -> None:
    event, link, current = ready()
    host = Worker(current)
    assert current.prefix.fresh_until < link.opens
    assert event.closure.unknown == 1
    original = current.prior.records

    def step(_: int) -> str | None:
        try:
            return resume(event, link, host)
        except Unconfirmed:
            return None

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(step, range(2)))
    assert host.sends == 1 and host.result and results.count(host.result) == 1
    assert host.claim and host.claim.operations == current.prefix.operations
    assert host.claim.until == current.prior.until
    assert current.prior.records == original
    third = following(current.suffix, 1, 3)
    fourth = replace(
        current,
        suffix=ledger(current.suffix, third),
        slot=4,
        operation=uuid4(),
    )
    assert prepare(event, link, fourth).head != host.claim.head
    with pytest.raises(PermissionError):
        prepare(event, link, replace(fourth, slot=3))


@pytest.mark.parametrize("fault", ["commit", "read", "withdraw", "send", "result"])
def test_unknown_acknowledgement_does_not_restart_a_dispatch(fault: str) -> None:
    event, link, current = ready()
    host = Worker(current, fault)
    with pytest.raises(Unconfirmed):
        resume(event, link, host)
    assert host.claim is not None
    again = Worker(current, claim=host.claim)
    with pytest.raises(Unconfirmed):
        resume(event, link, again)
    assert not again.sends and host.sends == int(fault in ("send", "result"))


@pytest.mark.parametrize("index", range(7))
def test_every_use_is_checked_even_with_a_new_review_pin(index: int) -> None:
    event, link, current = ready()
    for change in (
        {"withdrawn": True},
        {"right_end": current.prior.now},
        {"retention_end": current.prior.now},
        {"valid_from": current.prior.now},
        {"original": digest("other")},
        {"permission": "0" * 64},
    ):
        rows = list(link.uses)
        rows[index] = rows[index].model_copy(update=change)
        changed = link.model_copy(update={"uses": tuple(rows)})
        with pytest.raises(PermissionError):
            prepare(event, changed, replace(current, approved=changed.key))


def test_cutoff_requires_the_exact_original_even_after_rereview() -> None:
    event, link, current = ready()
    prefix = current.prefix
    assert prefix.generated == link.cutoff
    for shifted in (
        link.cutoff - timedelta(microseconds=1),
        link.cutoff + timedelta(microseconds=1),
        current.prior.trace.receipts[13].issued,
        event.issued - timedelta(microseconds=1),
    ):
        changed = link.model_copy(update={"cutoff": shifted})
        host = Worker(replace(current, cutoff=shifted, approved=changed.key))
        with pytest.raises(PermissionError):
            resume(event, changed, host)
        assert host.claim is None and host.sends == 0
        wrong = prefix.model_copy(update={"generated": shifted})
        assert wrong.key != prefix.key
        with pytest.raises(PermissionError):
            prepare(event, link, replace(current, prefix=wrong))


def test_original_time_must_follow_acquisition_and_precede_paid_work() -> None:
    event, link, current = ready()
    for bad in (
        current.prior.trace.receipts[13].issued,
        event.issued - timedelta(microseconds=1),
    ):
        wrong = current.prefix.model_copy(update={"generated": bad})
        changed = link.model_copy(update={"cutoff": bad, "prefix": wrong.key})
        host = Worker(replace(current, prefix=wrong, cutoff=bad, approved=changed.key))
        with pytest.raises(PermissionError):
            resume(event, changed, host)
        assert host.claim is None and host.sends == 0


def test_old_association_digest_cannot_authorize_continuation() -> None:
    event, link, current = ready()
    raw = current.prefix.model_dump(mode="json", exclude={"generated"})
    old = Prefix.model_validate(current.prefix.model_dump(exclude={"generated"}))
    assert Prefix.model_validate_json(old.model_dump_json()) == old
    assert old.key == digest(raw) and old.key != current.prefix.key
    stale = link.model_copy(update={"prefix": old.key})
    with pytest.raises(PermissionError):
        prepare(event, stale, replace(current, approved=stale.key))


def test_changed_material_old_operations_and_over_limit_rejected() -> None:
    """Retain all prior tamper, permission and budget checks."""
    event, link, current = ready()
    for wrong in (
        replace(current, projections=current.projections[::-1]),
        replace(current, cutoff=current.prior.now),
        replace(current, sample=uuid4()),
        replace(current, ticket=current.prefix.ticket),
        replace(current, ticket=uuid4()),
        replace(current, operation=current.prefix.operations[1]),
        replace(current, slot=1),
        replace(current, slot=2),
        replace(current, slot=4),
        replace(current, common=digest("different inputs")),
        replace(current, directory=digest("another directory")),
        replace(current, protocol=digest("different protocol")),
        replace(current, used=10**15),
        replace(current, deadline=current.prior.now),
        replace(current, approved=digest("withdrawn")),
    ):
        host = Worker(wrong)
        with pytest.raises((PermissionError, ValueError)):
            resume(event, link, host)
        assert host.claim is None and not host.sends
