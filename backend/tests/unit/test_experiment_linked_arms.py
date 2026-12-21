"""Closed chain reconstruction, using deterministic local observations only."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_fresh as fresh,
)
from game_market_intel.research_reports.quality_pair import (
    experiment_inventory as inv,
)
from game_market_intel.research_reports.quality_pair import (
    experiment_preparation as prep,
)
from game_market_intel.research_reports.quality_pair import experiment_progress as prog
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Destination,
    SettledDraft,
)
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Inputs,
    Observation,
    Stream,
)
from game_market_intel.services.experiment_closed_pair import restore
from game_market_intel.services.experiment_reference_reader import position as cursor
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_successor import closed
from game_market_intel.services.experiment_witness import Receipt

if TYPE_CHECKING:
    from test_experiment_assessment import freeze
    from test_experiment_fresh import records
    from test_experiment_input import replies
    from test_experiment_progress import POLICY, Storage, order, registration
    from test_experiment_reference_inventory import endorsed
    from test_experiment_responses import simulated
    from test_experiment_stream import control, independent
else:
    from tests.unit.test_experiment_assessment import freeze
    from tests.unit.test_experiment_fresh import records
    from tests.unit.test_experiment_input import replies
    from tests.unit.test_experiment_progress import POLICY, Storage, order, registration
    from tests.unit.test_experiment_reference_inventory import endorsed
    from tests.unit.test_experiment_responses import simulated
    from tests.unit.test_experiment_stream import control, independent


@pytest.mark.parametrize(
    "legacy,inherit", [(False, False), (True, False), (False, True)]
)
def test_generators_from_two_linked_replies_to_both_arms(
    legacy: bool, inherit: bool
) -> None:
    # The separate gate tests cover the Operator, original custody and review.
    # Here only the post-source algorithm is in scope. No external clients.
    ref = independent()
    data, strategy = records(ref)
    old_bytes = data.model_dump_json().encode()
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
            strategy.at - timedelta(milliseconds=30 if inherit else 0),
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
    # Place the old selection between the recovered root and strategy marks.
    for kind, position, pin in prep.reference_marks(
        address, store.ticket.binding, strategy.key
    ):
        store.mark(prog.Checkpoint(kind, store.tip, pin, pin.encode()))
        assert store.entries[-1].position == position
    endorsement: str | None = None
    retained: prep.RetainedDraft | None = None
    common = replies()
    paid = (common[0], common[1])

    def step() -> prog.Action | prep.Need | prog.Checkpoint | Case:
        result = prep.after_root(
            successor,
            store.recover(),
            data,
            strategy,
            paid,
            POLICY,
            synthetic=False,
            destination=address,
            inventory=endorsement,
            settled_draft=retained,
        )
        lane = Slice(
            store.ticket, tuple(store.entries), tuple(store.rows), store.tip, ()
        )
        operation, sample, slot = cursor(successor, lane)
        if isinstance(result, prog.Action):
            p = result.proposal
            assert (operation, sample, slot) == (p.operation, p.sample, p.slot)
        if isinstance(result, Case):
            assert not operation.int
        return result

    with pytest.raises(ValueError, match="Unbound reference"):
        prep.after_root(
            successor,
            store.recover(),
            data,
            strategy.model_copy(update={"proof": digest("other")}),
            paid,
            POLICY,
            synthetic=False,
            destination=address,
        )
    with pytest.raises(ValueError):
        prep.after_root(
            successor, store.recover(), data, strategy, paid, POLICY, synthetic=False
        )
    with pytest.raises(ValueError, match="Different predecessor"):
        prep.after_root(
            successor,
            store.recover(),
            data,
            strategy,
            (paid[1], paid[0]),
            POLICY,
            synthetic=False,
            destination=address,
        )
    draft = step()
    assert isinstance(draft, prog.Action) and draft.proposal.position == 3
    assert draft.proposal.sample == successor.targets[0].sample
    store.record(draft, common[2].response_id, common[2].value)
    ready = step()
    assert isinstance(ready, prep.Need) and isinstance(ready.source, Prepared)
    if inherit:
        row = store.rows[0]
        assert row.response and row.consumed == 15000
        original = store.recover()
        retained = prep.RetainedDraft(
            successor,
            store.ticket.model_copy(update={"stopped": store.now}),
            tuple(store.entries),
            row,
        )
        frozen_draft = SettledDraft(
            version="settled-draft-v1",
            previous=link.ticket,
            seal=successor.seal,
            head=store.tip,
            operation=row.operation,
            ledger=digest(row.model_dump(mode="json")),
            response_hash=row.response,
            root=original.checkpoints[0].evidence,
            strategy_proof=original.checkpoints[1].evidence,
            trace=digest(["approved trace", str(link.ticket)]),
            completed=store.now,
            consumed=row.consumed,
        )
        next_plan = registration(
            order(
                plan.rules.model_copy(update={"study": uuid4()}),
                data.owner,
                uuid4(),
                store.now + timedelta(seconds=1),
            ).model_copy(update={"approval": digest("fourth")}),
            old,
        )
        link = link.model_copy(
            update={
                "ticket": uuid4(),
                "until": next_plan.order.closes,
                "acquisition_seconds": 180,
                "draft": frozen_draft,
            }
        )
        successor = next_plan.model_copy(update={"continuation": link})
        successor.pack()
        address = Destination(old, successor, data.key, successor.seal)
        store = Storage(
            successor.order, 1, digest("new binding"), registration=successor
        )
        store.ticket = store.ticket.model_copy(update={"ticket": link.ticket})
        for kind, position, pin in prep.reference_marks(
            address, store.ticket.binding, strategy.key
        ):
            store.append(kind, position, pin.encode(), pin)
        assert store.position == 3 and not store.rows and not store.spent
        for bad in (
            replace(
                retained, ticket=retained.ticket.model_copy(update={"stopped": None})
            ),
            replace(
                retained,
                entries=tuple(
                    entry.model_copy(update={"recorded": retained.ticket.opens})
                    if i < 2
                    else entry
                    for i, entry in enumerate(retained.entries)
                ),
            ),
            replace(retained, entries=retained.entries[:-1]),
            replace(retained, record=row.model_copy(update={"consumed": 0})),
            replace(retained, registration=successor),
        ):
            with pytest.raises(ValueError):
                bad.recover(address, strategy, POLICY)
        with pytest.raises(ValueError):
            retained.recover(
                address, strategy.model_copy(update={"proof": digest("other")}), POLICY
            )
        with pytest.raises(ValueError):
            prep.after_root(
                successor,
                store.recover(),
                data,
                strategy,
                paid,
                POLICY,
                synthetic=False,
                destination=address,
            )
        resumed = step()
        assert isinstance(resumed, prep.Need)
        assert resumed.source == ready.source
        assert resumed.head != ready.head
        ready = resumed
    assert isinstance(ready.source, Prepared)
    graph = ready.source.compile(ref.links)
    units, criteria = inv.questions(graph, ready.source)
    approval = inv.Approval(
        version="evidence-inventory-v1",
        policy=inv.POLICY,
        rights=successor.order.selections[0].evidence_rights,
        batch=successor.scope,
        head=store.tip,
        collection=data.key,
        strategy=strategy.key,
        common=fresh.common_key(ready.source, ref.links),
        links=ref.links,
        denominator=inv.denominator(units),
        evidence=receipt.evidence,
    )
    inventory = inv.LinkedInventory(address, data, strategy, store.ticket)
    denied = approval.model_copy(update={"rights": digest("unrelated")})
    with pytest.raises(ValueError):
        inventory.freeze(ready, denied, expected=denied.key, at=store.now)
    with pytest.raises(ValueError):
        inventory.freeze(
            ready, approval, expected=approval.key, at=store.ticket.deadline
        )
    frozen = inventory.freeze(ready, approval, expected=approval.key, at=store.now)
    signed: list[Receipt] = []
    assert (
        endorsed(
            successor,
            store,
            ready,
            approval,
            frozen,
            subject=data,
            comparison=strategy,
            origin=old,
            paid=paid,
            receipts=signed,
            retained=retained,
        )
        == approval
    )
    rubric = prep.Rubric.model_validate_json(frozen.payload)
    assert rubric.excluded_inventory == digest(ready.source.excluded)
    if legacy:
        old_rubric = rubric.model_copy(update={"excluded_inventory": None})
        assert b'"excluded_inventory"' not in old_rubric.pack()
        assert old_rubric.key == digest(
            [
                rubric.prior.key,
                [link.model_dump(mode="json") for link in rubric.links],
                rubric.criteria,
            ]
        )
        frozen = prog.Checkpoint(
            "inventory", store.tip, old_rubric.key, old_rubric.pack()
        )
    store.mark(frozen)
    saved = store.recover().checkpoints[2]
    with pytest.raises(ValueError, match="independent inventory"):
        step()
    endorsement = denied.key
    with pytest.raises(ValueError, match="Unconfirmed inventory"):
        step()
    endorsement = approval.key
    inventory.verify(saved, expected=approval.key)
    with pytest.raises(ValueError):
        inventory.verify(saved, expected=denied.key)
    with pytest.raises(ValueError):
        inventory.verify(
            saved.model_copy(update={"ticket": link.origin}), expected=approval.key
        )
    assert prep.Rubric.model_validate_json(saved.content).criteria == criteria
    for ordinal, answer in enumerate(control(), 4):
        action = step()
        assert isinstance(action, prog.Action) and action.proposal.position == ordinal
        assert action.proposal.sample == successor.targets[0].sample
        store.record(action, answer.response_id, answer.value)
    mark = step()
    assert isinstance(mark, prog.Checkpoint) and mark.kind == "inputs"
    fixed = Inputs.model_validate_json(mark.payload)
    assert fixed.canonical == ref.canonical and fixed.spec.upstream == ref.spec.upstream
    assert fixed.spec.sample == successor.targets[0].sample
    assert fixed.spec.study == successor.order.rules.study
    assert fixed.packet == ref.packet and fixed.baseline == ref.baseline
    store.mark(mark)
    different = successor.order.rules.model_copy(update={"study": uuid4()})
    foreign = successor.model_copy(
        update={"order": successor.order.model_copy(update={"rules": different})}
    )
    lane = Slice(store.ticket, tuple(store.entries), tuple(store.rows), store.tip, ())
    with pytest.raises(PermissionError, match="candidate sample"):
        cursor(foreign, lane)
    stream = Stream(fixed)
    for i in range(16):
        action = step()
        assert isinstance(action, prog.Action) and action.proposal.position == 8 + i
        if not stream.request():
            store.record(action)
            stream.skip()
        else:
            task = candidate(stream)
            value = simulated(stream, task, "shared")
            request = task.request
            stream.accept(
                Observation(
                    ordinal=request.slot.ordinal,
                    pin=request.pin,
                    body=task.decode(value),
                )
            )
            store.record(action, f"resp_candidate_{i}", value)
    seal = step()
    assert isinstance(seal, prog.Checkpoint) and seal.kind == "pair"
    store.mark(seal)
    pair = step()
    assert isinstance(pair, Case)
    restored = pair.restore(store.now)
    assert restored.result.delivery.first_visible and restored.baseline == ref.baseline
    if inherit:
        assert [r.slot for r in store.rows] == list(range(4, 24))
        assert store.spent == 13 * 15000
        assert rubric.inherited == digest(ref.spec.upstream)
    else:
        assert [r.slot for r in store.rows] == list(range(3, 24))
        assert store.spent == 14 * 15000
        assert rubric.inherited is None
    assert set(link.positions).isdisjoint(r.operation for r in store.rows)
    assert sum(r.state == "skipped" for r in store.rows) == 7
    assert old.order.closes < store.ticket.opens
    assert data.model_dump_json().encode() == old_bytes

    # A later panel can read only the closed successor, not lease old work.
    lane = Slice(store.ticket, tuple(store.entries), tuple(store.rows), store.tip, ())
    at = store.now + timedelta(seconds=1)
    if legacy:
        with pytest.raises(ValueError, match="Changed first delivery"):
            restore(address, lane, POLICY, head=store.tip, approval=endorsement, at=at)
        return
    assert (
        restore(address, lane, POLICY, head=store.tip, approval=endorsement, at=at)
        == pair
    )
    # Re-authenticate the previous delivery for the second entry. The source
    # trace itself has separate physical permit and timing tests.
    bridge = Mock(registration=successor, policy=POLICY)
    bridge.clock.return_value = at
    bridge.approval.scope.seal = successor.seal
    history = strategy.captured.histories[0].snapshot
    data_plan = Mock(
        version="cited-source-plan-v1", history=history.request, use=history.use
    )
    data_plan.route.return_value.ticket = lane.ticket.ticket
    data_plan.route.return_value.history_request = history.request.sha256
    data_plan.route.return_value.quote = history.request.binding
    data_plan.archive.original.source.registration = old
    snap = Snapshot((lane,), (), {})
    issued = signed[0]
    assert issued.schedule

    def read(saved: Receipt) -> str:
        raw = saved.model_dump_json().encode()
        bridge.apply.return_value = sha256(raw).digest() + raw
        return closed(bridge, data_plan, sources, snap).head

    sources = Mock()
    trace_key = digest(
        [
            "approved trace",
            str(retained.ticket.ticket if retained else lane.ticket.ticket),
        ]
    )
    if retained:
        sources.order.lanes = (Mock(),)
        sources.order.lanes[0].retained.report.trace.key = trace_key
        bridge.source_trace.return_value.receipts = (Mock(),)
        with pytest.raises(PermissionError, match="mixed inherited"):
            read(issued)
        bridge.source_trace.return_value.receipts = ()
        bridge.source_trace.return_value.key = digest("empty live ledger")
    else:
        bridge.source_trace.return_value.key = trace_key
    assert read(issued) == store.tip
    unknown = Mock(received=None, operation=uuid4())
    snap = replace(snap, events=(unknown,))
    assert read(issued) == store.tip
    unknown.operation = store.rows[0].operation
    with pytest.raises(PermissionError, match="closed first lane"):
        read(issued)
    snap = replace(snap, events=())
    without = issued.schedule.model_copy(update={"items": issued.schedule.items[:-1]})
    other = issued.review.model_copy(update={"sample": digest("other")})
    wrong = issued.review.model_copy(update={"policy": digest("wrong policy")})
    for invalid in (
        issued.model_copy(update={"schedule": without}),
        issued.model_copy(
            update={
                "schedule": issued.schedule.model_copy(
                    update={"sources": digest("wrong")}
                )
            }
        ),
        issued.model_copy(update={"schedule": None}),
        issued.model_copy(update={"ticket": uuid4()}),
        issued.model_copy(update={"proof": digest("other proof")}),
        issued.model_copy(update={"review": other}),
        issued.model_copy(update={"review": wrong}),
    ):
        with pytest.raises((ValueError, PermissionError)):
            read(invalid)

    for where, source, tip, inventory_key, observed in (
        (
            replace(address, collection=digest("unrelated")),
            lane,
            store.tip,
            endorsement,
            at,
        ),
        (address, lane, digest("other head"), endorsement, at),
        (address, lane, store.tip, denied.key, at),
        (address, lane, store.tip, endorsement, successor.order.closes),
        (address, replace(lane, entries=lane.entries[:-1]), store.tip, endorsement, at),
        (
            address,
            replace(lane, ticket=lane.ticket.model_copy(update={"stopped": None})),
            store.tip,
            endorsement,
            at,
        ),
    ):
        with pytest.raises(ValueError):
            restore(
                where, source, POLICY, head=tip, approval=inventory_key, at=observed
            )
