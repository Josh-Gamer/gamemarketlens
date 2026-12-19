"""Closed chain reconstruction, using deterministic local observations only."""

from datetime import timedelta
from typing import TYPE_CHECKING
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

if TYPE_CHECKING:
    from test_experiment_assessment import freeze
    from test_experiment_fresh import records
    from test_experiment_input import replies
    from test_experiment_progress import POLICY, Storage, order, registration
    from test_experiment_responses import simulated
    from test_experiment_stream import control, independent
else:
    from tests.unit.test_experiment_assessment import freeze
    from tests.unit.test_experiment_fresh import records
    from tests.unit.test_experiment_input import replies
    from tests.unit.test_experiment_progress import POLICY, Storage, order, registration
    from tests.unit.test_experiment_responses import simulated
    from tests.unit.test_experiment_stream import control, independent


def test_generators_from_two_linked_replies_to_both_arms() -> None:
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
    endorsement: str | None = None
    common = replies()
    paid = (common[0], common[1])

    def step() -> prog.Action | prep.Need | prog.Checkpoint | Case:
        return prep.after_root(
            successor,
            store.recover(),
            data,
            strategy,
            paid,
            POLICY,
            synthetic=False,
            destination=address,
            inventory=endorsement,
        )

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
    assert [r.slot for r in store.rows] == list(range(3, 24))
    assert set(link.operations).isdisjoint(r.operation for r in store.rows)
    assert (
        store.spent == 14 * 15000 and sum(r.state == "skipped" for r in store.rows) == 7
    )
    assert (
        data.model_dump_json().encode() == old_bytes
        and old.order.closes < store.ticket.opens
    )
