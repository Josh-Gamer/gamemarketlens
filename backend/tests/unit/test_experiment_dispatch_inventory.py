"""SC155 binds scoring to the signed four pages, never to new physical calls."""

from datetime import timedelta
from hashlib import sha256
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest
import test_experiment_dispatch_transfer as transfer
from test_experiment_review_handoff import _signed
from test_experiment_supplement import acquire

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    retained_marks,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.services import experiment_prefix_decision as decision
from game_market_intel.services.experiment_native_capacity import inventory
from game_market_intel.services.experiment_reference_inventory import OperatorInventory
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_steps import subset
from game_market_intel.services.experiment_successor import recorded
from game_market_intel.services.experiment_witness import Receipt

pair = transfer.pair
candidates = transfer.candidates
case = transfer.case


@pytest.fixture(scope="module")
def pages(case: transfer.Case) -> Trace:
    trace = subset(acquire()[1].trace, 54)
    rows = tuple(
        row.model_copy(update={"permit": permit})
        for row, permit in zip(trace.receipts, case.pages, strict=True)
    )
    assert len(rows) == 4
    return trace.model_copy(update={"receipts": rows})


@pytest.mark.parametrize("stage", ["proposal", "recorded", "closed"])
@pytest.mark.parametrize(
    "fault",
    ["none", "missing", "wrong_permit", "unsigned", "late", "empty_key", "new_call"],
)
def test_signed_pages_and_empty_physical_trace(
    case: transfer.Case,
    pages: Trace,
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
    fault: str,
) -> None:
    link = case.packet.continuation
    assert link and link.lookup_retry and link.lookup_retry.comparison
    # Tie the synthetic pre-comparison ledger to this fixture's 22 prior permits.
    paid = link.lookup_retry.comparison.model_copy(
        update={"history": inventory(case.charged)}
    )
    retry = link.lookup_retry.model_copy(update={"comparison": paid})
    link = link.model_copy(update={"lookup_retry": retry})
    assert link.draft
    reg = case.packet.model_copy(update={"continuation": link})
    assert reg.citation and reg.dispatch_retry and not reg.effective_path(2)
    pin = case.fresh.expected.model_copy(update={"seal": reg.seal})
    order = reg.order
    now = order.opens
    ticket = Ticket(
        ticket=uuid4(),
        binding=digest("second lane"),
        lane=2,
        opens=now,
        deadline=now + timedelta(minutes=1),
        stopped=now if stage == "closed" else None,
    )
    empty = Trace(
        version="paired-source-receipts-v1",
        owner=order.owner,
        study=order.rules.study,
        sample=reg.targets[1].sample,
        approval=order.approval,
        receipts=(),
    )
    physical = empty.model_copy(
        update={"receipts": pages.receipts[:1] if fault == "new_call" else ()}
    )

    # Keep the actual SourceReview.bind and interrupted permit/receipt checks.
    # The allocation budget and journal replay have separate full-path tests.
    monkeypatch.setattr(decision, "budget", Mock())
    held = Mock(sealed=now if fault == "late" else now - timedelta(seconds=1))
    held.report.trace = pages
    held.report.receipt = pages.key
    held.report.inherited.key = paid.receipt
    held.report.inherited.receipts = tuple(Mock(permit=p) for p in paid.permits)
    first = Mock(path=link.paths[0], reused_at=None)
    first.retained.report.receipt = link.draft.trace
    first.retained.sealed = link.draft.completed
    second = Mock(
        path=link.paths[1],
        retained=None if fault == "unsigned" else held,
        comparison_receipt=paid.receipt,
        reused_at=reg.citation.cutoff,
        inventory_key=retry.history,
        issued=28,
        normal_ceiling=28,
    )
    second.prior.business = 28
    second.remaining.return_value = ()
    live = (Mock(completed=digest("closed first")), Mock(completed=None))
    for snap, target in zip(live, reg.targets, strict=True):
        snap.plan = Mock(
            target=target,
            owner=order.owner,
            study=order.rules.study,
            approval=order.approval,
            opens=order.opens,
            closes=order.closes,
            sources=(),
        )
    permits = case.charged.union(paid.permits, case.pages)
    if fault == "wrong_permit":
        permits = permits.difference(case.pages[:1]).union({uuid4()})
    live[1].permits = permits
    review = decision.SourceReview(Mock(lanes=(first, second)), live, digest("ledger"))
    sources = None if fault == "missing" else review

    signed = _signed(Mock(registration=reg, ticket=ticket, records=(Mock(),)), n=1)
    old = Receipt.read(signed.document, signed.pin)
    assert old.schedule
    schedule = old.schedule.model_copy(
        update={
            "decision": pin.key,
            "sources": empty.key if fault == "empty_key" else pages.key,
        }
    )
    placement = old.review.model_copy(update={"sample": reg.targets[1].key})
    saved = old.model_copy(update={"review": placement, "schedule": schedule})
    raw = saved.model_dump_json().encode()
    wire = sha256(raw).digest() + raw
    b = MagicMock(registration=reg)
    b.approval.scope = Mock(seal=reg.seal, owner=order.owner, release=reg.deployment)
    b.clock.return_value = now
    b.apply.return_value = wire
    db = b.factory.return_value.__enter__.return_value.evaluation
    db.apply.side_effect = [True, wire, [], True]
    b.decode_trace.return_value = b.source_trace.return_value = physical
    b.decode_snapshot.return_value.slices = (Mock(ticket=ticket),)
    root, strategy = retained_marks(reg, ticket.binding)
    marks: tuple[object, ...] = (Mock(evidence=root), Mock(evidence=strategy))
    if stage != "proposal":
        marks += (signed.inventory,)
    if stage == "closed":
        marks += (Mock(), Mock())
    journal = Mock(
        ticket=ticket,
        checkpoints=marks,
        position=23 if stage == "closed" else 3,
        head=placement.head,
    )
    journal.inventory_start.return_value = now
    monkeypatch.setattr(Journal, "read", Mock(return_value=journal))

    def read() -> Receipt:
        if stage == "closed":
            part = Slice(ticket, (), (), digest("sealed pair"), ())
            _, receipt, approved, actual = recorded(b, part, sources)
            assert approved == schedule and actual == empty
            b.source_trace.assert_called_once_with(ticket, None)
            return receipt
        reader = OperatorInventory(b, ticket, pin, sources=sources)
        return reader._read(pin, placement.head, proposing=stage == "proposal")

    if fault == "none":
        assert read() == saved
        assert schedule.sources == pages.key != empty.key
    else:
        reasons = {
            "missing": "mixed comparison history",
            "wrong_permit": "unresolved lookup inventory",
            "unsigned": "interrupted source inventory",
            "late": "earlier comparison signature",
            "empty_key": "source ledger" if stage == "closed" else "per-item rights",
            "new_call": "mixed comparison history",
        }
        with pytest.raises(PermissionError, match=reasons[fault]):
            read()
