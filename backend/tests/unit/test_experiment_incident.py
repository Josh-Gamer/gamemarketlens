"""No supplier or execution authority. Reconcile a closed prefix only."""

from dataclasses import dataclass, replace
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from test_experiment_accounting import balances
from test_experiment_bridge import service

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
    Record,
    audit,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_capacity import cost
from game_market_intel.research_reports.quality_pair.experiment_recovery import (
    Closure,
    lineage,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    CALLS,
    Attempt,
    Trace,
)
from game_market_intel.services.experiment_incident import (
    Finding,
    Incident,
    Readback,
    reconcile,
)
from tools.verification.experiment_ledger_audit import invoice


@dataclass
class Book:
    view: Readback
    mode: str
    saved: Finding | None = None
    writes: int = 0
    reads: int = 0

    def independent(self, permit: UUID) -> Readback:
        assert permit == self.view.trace.receipts[-1].permit
        self.reads += 1
        return self.view

    def append_once(self, permit: UUID, finding: Finding) -> None:
        assert not self.writes and finding.key == self.view.approved
        self.writes += 1
        if self.mode != "unconfirmed":
            self.saved = finding
        if self.mode == "withdraw":
            self.view = replace(self.view, approved=digest("revoked"))
        if self.mode in ("unconfirmed", "ack-lost"):
            raise TimeoutError

    def read(self, permit: UUID) -> Finding | None:
        return self.saved


def example() -> tuple[Incident, Finding, Book]:
    bridge, _, _ = service()
    reg = bridge.registration
    order = reg.order
    daily = reg.budget.daily
    assert daily
    start = order.opens
    sample = order.selections[0].sample
    issued = start + timedelta(seconds=60)
    failed = issued + timedelta(seconds=2)
    stopped = failed + timedelta(seconds=60)
    trace = Trace(
        version="paired-source-receipts-v1",
        study=order.rules.study,
        sample=sample,
        owner=order.owner,
        approval=order.approval,
        receipts=tuple(
            Attempt(
                call=c,
                scope=digest(c.provider),
                permit=uuid4(),
                issued=start + timedelta(seconds=i) if i < 17 else issued,
                observed=start + timedelta(seconds=i) if i < 17 else None,
                status=200 if i < 17 else None,
                received=12 if i < 17 else None,
                complete=i < 17,
                cost_nano=0 if i < 17 else None,
            )
            for i, c in enumerate(CALLS[:17], 1)
        ),
    )

    def settled(slot: int) -> Record:
        stamp = start + timedelta(seconds=20 + slot)
        row = invoice(order, 1, slot, stamp, stamp)
        hold = charges()[slot - 1]
        before = (slot - 1) * 15000
        reserve = Posting(
            reason="reserve",
            account_day=stamp.date(),
            held_change=hold,
            spent_change=0,
            prior=balances(0, before, 0),
            balances=balances(hold, before, 1),
        )
        final = Posting(
            reason="settle",
            account_day=stamp.date(),
            held_change=-hold,
            spent_change=15000,
            prior=reserve.balances,
            balances=balances(0, before + 15000, 0),
        )
        return row.model_copy(update={"postings": (reserve, final)})

    rows = (settled(1), settled(2))
    pins = tuple(r.binding() for r in rows)
    totals = audit(order, rows, expected=reg.scope, custody=pins, policy=bridge.policy)
    closure = Closure(
        study=order.rules.study,
        lineage=lineage(reg),
        seal=reg.seal,
        readback=digest("closure"),
        opened=start,
        stopped=stopped,
        withdrawn=True,
        fault="unknown",
        usage=cost((1, 5, 9, 10, 14, 17)),
        retained=5,
        dispatches=2,
        posted=totals.spent,
        reserved=0,
        assessed=0,
        unknown=1,
        reusable=False,
        completed_inputs=0,
    )
    incident = Incident(
        application=digest("application"),
        batch=digest("batch"),
        closure=closure,
        trace=trace.key,
        permit=trace.receipts[-1].permit,
        slot=17,
        sample=sample,
        issued=issued,
        failed=failed,
        ledger=totals.receipt,
    )
    finding = Finding(
        incident=incident.key,
        application=incident.application,
        basis="issuer-no-grant",
        covers_from=start,
        covers_until=stopped,
        effective=failed,
        verified=stopped,
        reference=digest("external"),
        review=digest("review"),
    )
    view = Readback(
        stopped,
        stopped + timedelta(minutes=5),
        incident.key,
        finding.key,
        reg,
        trace,
        rows,
        pins,
        bridge.policy,
        {r.operation: 1 for r in rows},
        daily.receipt,
    )
    return incident, finding, Book(view, "normal")


@pytest.mark.parametrize(
    "basis", ["issuer-invalid", "independent-no-egress", "issuer-no-grant"]
)
def test_findings_do_not_reset_liability_or_authorize_replay(basis: str) -> None:
    event, proof, book = example()
    proof = proof.model_copy(update={"basis": basis})
    book.view = replace(book.view, approved=proof.key)
    original = book.view
    book.mode = "ack-lost"
    assert reconcile(event, proof, book) == proof.key
    assert book.saved == proof and book.reads == 2 and book.writes == 1
    book.mode = "normal"
    assert reconcile(event, proof, book) == proof.key
    assert book.writes == 1 and book.view == original
    assert event.closure.unknown == 1 and not event.closure.reusable
    assert not book.view.trace.receipts[-1].confirmed
    assert len(book.view.records) == 2 and event.closure.posted == 30000


@pytest.mark.parametrize(
    "fault",
    [
        "revoked",
        "expired",
        "different-app",
        "missed",
        "unconfirmed",
        "withdraw",
        "conflict",
        "forged-observation",
        "unsettled",
        "replayed",
        "dropped",
        "wrong-day",
        "other-batch",
        "other-sample",
        "future",
    ],
)
def test_insufficient_finding_is_not_clearance(fault: str) -> None:
    event, proof, book = example()
    book.mode = fault
    view = book.view
    first, second = view.records
    if fault == "expired":
        view = replace(view, now=view.until)
    elif fault == "revoked":
        view = replace(view, approved=digest("revoked"))
    elif fault in ("different-app", "missed", "future"):
        values: dict[str, dict[str, object]] = {
            "different-app": {"application": digest("other app")},
            "missed": {"covers_until": event.failed},
            "future": {"effective": view.until},
        }
        proof = proof.model_copy(update=values[fault])
        view = replace(view, approved=proof.key)
    elif fault == "conflict":
        book.saved = proof.model_copy(update={"reference": digest("other")})
    elif fault == "forged-observation":
        last = view.trace.receipts[-1].model_copy(update={"status": 200})
        trace = view.trace.model_copy(
            update={"receipts": (*view.trace.receipts[:-1], last)}
        )
        view = replace(view, trace=trace)
    elif fault == "unsettled":
        first = first.model_copy(update={"postings": first.postings[:1]})
        view = replace(view, records=(first, second))
    elif fault == "wrong-day":
        p, q = second.postings
        q = q.model_copy(update={"account_day": q.account_day + timedelta(days=1)})
        view = replace(
            view, records=(first, second.model_copy(update={"postings": (p, q)}))
        )
    elif fault == "replayed":
        view = replace(view, records=(first, first))
    elif fault == "dropped":
        view = replace(view, records=(), custody=())
    elif fault == "other-batch":
        event = event.model_copy(update={"batch": digest("another batch")})
    elif fault == "other-sample":
        event = event.model_copy(update={"sample": uuid4()})
    book.view = view
    with pytest.raises((ValueError, PermissionError)):
        reconcile(event, proof, book)
    assert book.writes == int(fault in ("withdraw", "unconfirmed"))
