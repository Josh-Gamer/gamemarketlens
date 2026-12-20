"""Run the cited worker against a synthetic journal, with no client or database."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_inventory as inv,
)
from game_market_intel.research_reports.quality_pair import (
    experiment_preparation as prep,
)
from game_market_intel.research_reports.quality_pair import (
    experiment_progress as prog,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Destination,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import common_key
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.services import experiment_linked_worker as linked
from game_market_intel.services.experiment_bridge import Worker
from game_market_intel.services.experiment_evidence import Review
from game_market_intel.services.experiment_origin import Origin
from game_market_intel.services.experiment_reference_gate import _pending
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_snapshot import Contact, Snapshot
from game_market_intel.services.experiment_supervisor import Status
from game_market_intel.services.experiment_witness import Receipt

if TYPE_CHECKING:
    from test_experiment_assessment import freeze
    from test_experiment_fresh import records
    from test_experiment_input import replies
    from test_experiment_progress import POLICY, Storage, order, registration
    from test_experiment_stream import independent
else:
    from tests.unit.test_experiment_assessment import freeze
    from tests.unit.test_experiment_fresh import records
    from tests.unit.test_experiment_input import replies
    from tests.unit.test_experiment_progress import POLICY, Storage, order, registration
    from tests.unit.test_experiment_stream import independent


def test_recover_the_actual_draft_reservation_and_freeze_before_control(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ref = independent()
    data, strategy = records(ref)
    plan, receipt = freeze(ref, data.owner, strategy.at)
    base = order(plan.rules, data.owner, data.sample, data.generated)
    old = registration(
        base.model_copy(update={"closes": data.generated + timedelta(seconds=5)})
    )
    successor = registration(
        order(
            plan.rules.model_copy(update={"study": uuid4()}),
            data.owner,
            uuid4(),
            strategy.at,
        ).model_copy(update={"approval": digest("replacement")}),
        old,
    )
    link = successor.continuation
    assert link is not None
    address = Destination(old, successor, data.key, successor.seal)
    store = Storage(
        successor.order, 1, digest("independent binding"), registration=successor
    )
    store.ticket = store.ticket.model_copy(update={"ticket": link.ticket})
    for kind, position, pin in prep.reference_marks(
        address, store.ticket.binding, strategy.key
    ):
        store.mark(prog.Checkpoint(kind, store.tip, pin, pin.encode()))
        assert store.entries[-1].position == position
    common = replies()
    worker = Mock(spec=Worker)
    b = worker.bridge = Mock()
    b.registration = successor
    b.policy = POLICY
    b.clock.side_effect = lambda: store.now
    worker.ticket = store.ticket
    client, inventory = Mock(), Mock(spec=linked.Inventory)
    state = Mock(spec=Origin)
    state.destination = address
    state.evidence = Mock()
    state.evidence.current.prior.now = store.ticket.opens
    state.until = store.ticket.deadline
    state.paid = Mock()
    state.paid.root.collection = data
    state.paid.answers = common[:2]
    state.compare.return_value = strategy
    monkeypatch.setattr(Origin, "read", Mock(return_value=state))
    proof = Mock()
    monkeypatch.setattr(linked, "independent", proof)

    def cut() -> Snapshot:
        lane = Slice(
            store.ticket, tuple(store.entries), tuple(store.rows), store.tip, ()
        )
        return Snapshot((lane,), (), {})

    b.snapshot.side_effect = cut

    def resume() -> Status:
        worker.lease = Mock(head=store.tip, until=state.until)
        state.journal = store.recover()
        state.snapshot = cut()
        return linked.advance(worker, inventory, client)

    def reserve(action: prog.Action) -> str:
        assert action.proposal.slot == action.proposal.position == 3
        assert action.proposal.operation not in link.operations
        assert action.proposal.sample == successor.targets[0].sample
        assert not store.rows
        store.record(action, common[2].response_id, common[2].value)
        # Keep the separate database cuts at reserve, wire and settlement.
        lane = cut().slices[0]
        prepared = lane.records[0].model_copy(
            update={
                "state": None,
                "consumed": None,
                "evidence": None,
                "bill": None,
                "response": None,
                "dispatched": None,
                "postings": lane.records[0].postings[:1],
            }
        )
        before = replace(
            lane,
            entries=lane.entries[:3],
            records=(prepared,),
            head=lane.entries[2].head,
        )
        reserved.append(Snapshot((before,), (), {}))
        b.snapshot.side_effect = iter(reserved)
        return before.head

    reserved: list[Snapshot] = []
    worker.prepare.side_effect = reserve
    b.approval.scope.seal = successor.seal
    assert resume() == "recorded"
    assert worker.prepare.call_count == 1 and store.position == 3
    assert proof.call_count == 1

    # Emulate a withdrawal between contact confirmation and the final
    # transport authorization. The reserved slot must not be prepared twice.
    with monkeypatch.context() as overrides:
        cut_row = reserved[0].slices[0]
        state.journal = type(store.recover()).read(
            successor.order,
            cut_row.ticket,
            cut_row.entries,
            cut_row.records,
            expected=successor.scope,
            head=cut_row.head,
            policy=POLICY,
            registration=successor,
        )
        worker.lease = Mock(head=cut_row.head, until=state.until)
        state.snapshot = reserved[0]
        auth = Mock(side_effect=[True, False])
        b.apply.side_effect = auth

        def send(*args: object, **kwargs: object) -> None:
            assert kwargs["isolated"] is POLICY.synthetic
            check = kwargs["check"]
            assert callable(check)
            check()
            check()
            pytest.fail("Revoked contact reached transport")

        overrides.setattr(linked, "dispatch", send)
        with pytest.raises(PermissionError, match="Inactive"):
            linked.advance(worker, inventory, client)
        assert auth.call_count == 2
        assert worker.prepare.call_count == 1
        b.apply.side_effect = None
    client.assert_not_called()
    inventory.approved.assert_not_called()
    # Recover the same reservation. A dispatched record with no observed
    # response cannot be retried. A bound response permits only retrieval.
    settled = store.recover()
    step = settled.steps[0]
    ledger = step.ledger
    snapshot = cut()
    head = digest("active accounting")
    assert _pending(snapshot, settled, head) is None
    wire = ledger.model_copy(update={"state": None, "response": None})
    lost = replace(settled, steps=(replace(step, ledger=wire),))
    with pytest.raises(PermissionError):
        _pending(snapshot, lost, head)
    held = replace(lost, steps=(replace(lost.steps[0], sent=None),))
    pending = _pending(snapshot, held, head)
    assert (
        pending
        and pending.operation == ledger.operation
        and pending.state == "reserved"
    )
    response = replace(
        settled,
        steps=(replace(step, ledger=ledger.model_copy(update={"state": None})),),
    )
    with pytest.raises(PermissionError):
        _pending(snapshot, response, head)
    contact = Mock(
        spec=Contact, operation=ledger.operation, head=settled.head, pending=True
    )
    observed = replace(snapshot, events=(contact,))
    pending = _pending(observed, response, head)
    assert pending and pending.state == "bound"
    with pytest.raises(PermissionError):
        _pending(observed, held, head)
    contact.pending = False
    with pytest.raises(PermissionError):
        _pending(observed, response, head)

    def approve(decision: object, need: prep.Need) -> inv.Approval:
        assert need.kind == "inventory" and isinstance(need.source, Prepared)
        units, _ = inv.questions(need.source.compile(ref.links), need.source)
        seal = inv.Approval(
            version="evidence-inventory-v1",
            policy=inv.POLICY,
            rights=successor.order.selections[0].evidence_rights,
            batch=successor.scope,
            head=store.tip,
            collection=data.key,
            strategy=strategy.key,
            common=common_key(need.source, ref.links),
            links=ref.links,
            denominator=inv.denominator(units),
            evidence=receipt.evidence,
        )
        return seal

    inventory.proposal.side_effect = approve
    b.approval.scope.seal = successor.seal
    b.apply.return_value = None
    with pytest.raises(PermissionError, match="Missing operator confirmation"):
        resume()
    worker.checkpoint.assert_not_called()
    decision, need = inventory.proposal.call_args.args
    approved = approve(decision, need)
    signed = inv.LinkedInventory(address, data, strategy, store.ticket).freeze(
        need, approved, expected=approved.key, at=store.now
    )
    root, strategy_mark = settled.checkpoints
    review = Review(
        version="paired-placement-review-v1",
        policy=inv.POLICY,
        batch=successor.scope,
        sample=successor.targets[0].key,
        head=store.tip,
        upstream=digest(
            [
                "cited-draft-v1",
                successor.seal,
                root.evidence,
                strategy_mark.evidence,
                store.tip,
            ]
        ),
        links=approved.links,
    )
    saved = Receipt(
        version="paired-reviewed-inventory-v2",
        registration=successor.seal,
        ticket=store.ticket.ticket,
        root=root.evidence,
        review=review,
        approval=approved.key,
        frozen=store.now,
        proof=signed.proof,
        checksum=sha256(signed.payload).hexdigest(),
    )

    def envelope(value: Receipt) -> bytes:
        body = value.model_dump_json().encode()
        return sha256(body).digest() + body

    b.apply.return_value = envelope(saved)
    inventory.approved.return_value = digest("not the independent approval")
    with pytest.raises(ValueError, match="Unconfirmed inventory"):
        resume()
    inventory.approved.return_value = approved.key
    store.now += timedelta(seconds=2)
    for update in (
        {"frozen": saved.frozen - timedelta(seconds=1)},
        {"frozen": store.now + timedelta(seconds=1)},
        {"review": review.model_copy(update={"upstream": digest("wrong")})},
    ):
        b.apply.return_value = envelope(saved.model_copy(update=update))
        with pytest.raises(ValueError, match="Unconfirmed inventory"):
            resume()
    for changed in (
        {"frozen": store.now},
        {"proof": digest("wrong")},
        {"checksum": digest("wrong")},
    ):
        b.apply.return_value = envelope(saved.model_copy(update=changed))
        with pytest.raises(PermissionError, match="Different signed"):
            resume()
    b.apply.return_value = envelope(saved)
    worker.checkpoint.assert_not_called()

    def write(mark: prog.Checkpoint, *, until: object) -> str:
        assert mark.kind == "inventory" and until == state.until
        assert store.now > saved.frozen and mark == signed
        store.mark(mark)
        return store.tip

    b.snapshot.side_effect = cut
    worker.checkpoint.side_effect = write
    signature = inventory.approved.return_value
    inventory.approved.side_effect = [
        signature,
        signature,
        digest("withdrawn at freeze"),
    ]
    with pytest.raises(PermissionError, match="approval changed"):
        resume()
    worker.checkpoint.assert_not_called()
    inventory.approved.side_effect = None
    assert resume() == "recorded"
    assert proof.call_count == 2
    assert len(store.recover().checkpoints) == 3
    inventory.approved.side_effect = [
        signature,
        signature,
        digest("withdrawn before reserve"),
    ]
    with pytest.raises(PermissionError, match="approval changed"):
        resume()
    assert worker.prepare.call_count == 1
    inventory.approved.side_effect = None
    inventory.approved.return_value = digest("changed")
    with pytest.raises(ValueError, match="Unconfirmed inventory"):
        resume()
    state.until = store.now
    with pytest.raises(PermissionError):
        resume()
    assert worker.prepare.call_count == worker.checkpoint.call_count == 1
    assert store.spent == 15000
    client.assert_not_called()
