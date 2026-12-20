"""Exercise both actual generators from a fresh, separately acquired target."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_fresh as fresh
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair import experiment_progress as prog
from game_market_intel.research_reports.quality_pair.claim_graph import Link, Relation
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    Rubric,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Inputs,
    Observation,
    Stream,
)
from game_market_intel.services.experiment_closed_pair import restore_fresh
from game_market_intel.services.experiment_native_capacity import Report
from game_market_intel.services.experiment_native_reader import Reader
from game_market_intel.services.experiment_native_replay import FreshLane, bind
from game_market_intel.services.experiment_native_strategy import Result
from game_market_intel.services.experiment_prefix_decision import SourceReview
from game_market_intel.services.experiment_reference_reader import position
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_successor import recorded
from game_market_intel.services.experiment_witness import Receipt

if TYPE_CHECKING:
    from test_experiment_native import drive
    from test_experiment_progress import POLICY, Storage
    from test_experiment_reference_inventory import endorsed
    from test_experiment_responses import simulated
else:
    from tests.unit.test_experiment_native import drive
    from tests.unit.test_experiment_progress import POLICY, Storage
    from tests.unit.test_experiment_reference_inventory import endorsed
    from tests.unit.test_experiment_responses import simulated


def prepare_fresh(
    reader: Reader, data: fresh.Collection, old: Report
) -> tuple[Reader, FreshLane, Storage]:
    worker = reader.run.worker
    reg = worker.bridge.registration
    route = reader.route
    earlier = (old,)
    previous = (digest("independently checked closed pair"),)
    sources = SourceReview(route.allocation, route.inventory, route.ledger)
    trace = worker.trace()
    current = FreshLane(reg, previous, earlier, sources, data, trace)
    opens = earlier[0].checked + timedelta(seconds=1)
    binding = bind(reg, previous, earlier, sources, opens)
    store = Storage(reg.order, 2, binding, registration=reg)
    store.ticket = worker.ticket.model_copy(
        update={
            "binding": binding,
            "opens": opens,
            "deadline": min(
                reg.order.closes, opens + timedelta(seconds=reg.order.rules.max_seconds)
            ),
        }
    )
    store.now = data.generated
    stamp = current.root(store.ticket, store.now, synthetic=True)
    for wrong in ("0" * 64, "f" * 63, "X" * 64):
        with pytest.raises(PermissionError):
            bind(reg, (wrong,), earlier, sources, opens)
    a, b, *rest = trace.receipts
    out_of_order = b.model_copy(update={"issued": b.issued - timedelta(seconds=1)})
    disorder = trace.model_copy(update={"receipts": (a, out_of_order, *rest)})
    with pytest.raises(PermissionError, match="source clock"):
        replace(current, trace=disorder).root(store.ticket, store.now, synthetic=True)
    for invalid in (
        replace(current, previous=(digest("other head"),)),
        replace(current, earlier=()),
        replace(current, trace=trace.model_copy(update={"receipts": (a, b)})),
        replace(
            current, data=data.model_copy(update={"sample": reg.targets[0].sample})
        ),
    ):
        with pytest.raises((ValueError, PermissionError)):
            invalid.root(store.ticket, store.now, synthetic=True)
    with pytest.raises(PermissionError):
        current.root(store.ticket, store.now + timedelta(seconds=120), synthetic=True)
    store.mark(stamp)
    root = stamp.proof
    original, answers = drive(
        data.root(expected=data.key, deadline=reg.order.closes, synthetic=True),
        range(1, 3),
    )
    for item in answers:
        action = current.decide(store.recover(), POLICY, root=root)
        assert isinstance(action, prog.Action)
        check_position(store, action)
        store.record(action, item.response_id, item.value)
    need = current.decide(store.recover(), POLICY, root=root)
    assert isinstance(need, Need) and need.source == original
    updated = replace(worker, lease=worker.lease.model_copy(update={"head": store.tip}))
    run = replace(reader.run, worker=updated, head=store.tip)
    return replace(reader, run=run), current, store


def check_position(store: Storage, action: prog.Action) -> None:
    reg = store.registration
    assert reg is not None
    lane = Slice(store.ticket, tuple(store.entries), tuple(store.rows), store.tip, ())
    p = action.proposal
    assert position(reg, lane) == (p.operation, p.sample, p.slot)


def replay_fresh(
    reader: Reader, current: FreshLane, store: Storage, result: Result
) -> None:
    reg, data = current.registration, current.data
    root = store.entries[0].evidence
    original, answers = drive(
        data.root(expected=data.key, deadline=reg.order.closes, synthetic=True),
        range(1, 3),
    )
    assert reader.run.head == store.tip
    choice = result.strategy
    proof = result.pin(reader, data, original)
    stale = result.attestation(
        reg.seal, store.ticket.ticket, store.ticket.binding, data, original
    )
    approved: str | None = None

    def step() -> prog.Action | Need | prog.Checkpoint | Case:
        proposed = current.decide(
            store.recover(),
            POLICY,
            root=root,
            result=result,
            strategy=proof,
            inventory=approved,
        )
        if isinstance(proposed, prog.Action):
            check_position(store, proposed)
        return proposed

    with pytest.raises(PermissionError):
        current.decide(
            store.recover(), POLICY, root=root, result=result, strategy=stale
        )
    record = store.recover()
    early = record.ticket.model_copy(update={"deadline": choice.at})
    with pytest.raises(PermissionError, match="comparison authority"):
        current.decide(
            replace(record, ticket=early),
            POLICY,
            root=root,
            result=result,
            strategy=proof,
        )
    compare = step()
    assert isinstance(compare, prog.Checkpoint) and compare.kind == "strategy"
    assert store.now < choice.at
    store.now = choice.at
    store.mark(compare)
    (prepared, common), drafts = drive(
        fresh.shared(
            data,
            choice,
            (answers[0], answers[1]),
            expected_collection=data.key,
            expected_strategy=choice.key,
            deadline=reg.order.closes,
            synthetic=True,
        ),
        range(3, 4),
        subjects=2,
    )
    draft = step()
    assert isinstance(draft, prog.Action)
    store.record(draft, drafts[0].response_id, drafts[0].value)
    todo = step()
    assert isinstance(todo, Need) and isinstance(todo.source, Prepared)
    assert todo.source.canonical == prepared.canonical
    roles: dict[str, Relation] = {
        "observation": "observation",
        "quotation": "testimony",
        "analysis_judgement": "experience_contrast",
    }
    links = tuple(
        Link(unit_id=u["unit_id"], relation=roles[u["classification"]], depends_on=())
        for u in prepared.packet["units"]
    )
    graph = prepared.compile(links)
    units, _ = inv.questions(graph, prepared)
    rights = reg.order.selections[1].evidence_rights
    plan = inv.Approval(
        version="evidence-inventory-v1",
        policy=inv.POLICY,
        batch=reg.scope,
        rights=rights,
        head=store.tip,
        collection=data.key,
        strategy=choice.key,
        common=fresh.common_key(prepared, links),
        links=links,
        denominator=inv.denominator(units),
        evidence=tuple(
            EvidenceUse(
                key=f.evidence,
                record=f.record_sha256,
                license_sha256=rights,
                control=frozenset({"review", "display", "export", "retain"}),
                candidate=frozenset({"review", "display", "export", "retain"}),
                valid_until=reg.order.closes + timedelta(hours=1),
                revoked=False,
            )
            for f in graph.facts
        ),
    )
    frozen = inv._freeze(
        todo,
        data,
        choice,
        plan,
        expected=plan.key,
        batch=reg.scope,
        at=store.now,
        deadline=reg.order.closes,
        linked=True,
    )
    receipts: list[Receipt] = []
    assert (
        endorsed(
            reg,
            store,
            todo,
            plan,
            frozen,
            subject=data,
            comparison=choice,
            origin=None,
            receipts=receipts,
        )
        == plan
    )
    store.mark(frozen)
    with pytest.raises(PermissionError):
        step()
    approved = digest("wrong")
    with pytest.raises(ValueError):
        step()
    approved = plan.key
    prior = Rubric.model_validate_json(frozen.payload).prior
    inputs, controls = drive(
        fresh.control(
            data,
            choice,
            links,
            common,
            expected_collection=data.key,
            expected_strategy=choice.key,
            deadline=reg.order.closes,
            synthetic=True,
            prior=prior,
            expected_prior=prior.key,
            expected_batch=reg.scope,
            at=store.now,
        ),
        range(4, 8),
        subjects=2,
    )
    for answer in controls:
        action = step()
        assert isinstance(action, prog.Action)
        store.record(action, answer.response_id, answer.value)
    checkpoint = step()
    assert isinstance(checkpoint, prog.Checkpoint) and checkpoint.kind == "inputs"
    assert Inputs.model_validate_json(checkpoint.payload) == inputs
    store.mark(checkpoint)
    stream = Stream(inputs)
    for i in range(16):
        action = step()
        assert isinstance(action, prog.Action) and action.proposal.position == 8 + i
        if not stream.request():
            store.record(action)
            stream.skip()
        else:
            task = candidate(stream)
            value = simulated(stream, task, "number")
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
    case = step()
    assert isinstance(case, Case)
    assert case.restore(store.now).result.delivery.first_visible
    assert [r.slot for r in store.rows] == list(range(1, 24))
    assert len({r.operation for r in store.rows}) == 23
    assert store.spent == sum(r.consumed or 0 for r in store.rows)

    part = Slice(store.ticket, tuple(store.entries), tuple(store.rows), store.tip, ())
    bridge = Mock(registration=reg, policy=POLICY)
    bridge.approval.scope.seal = reg.seal
    raw = receipts[0].model_dump_json().encode()
    bridge.apply.return_value = sha256(raw).digest() + raw
    assert receipts[0].schedule
    bridge.source_trace.return_value.key = receipts[0].schedule.sources
    audit, saved, _, _ = recorded(bridge, part)
    assert saved == receipts[0]
    bridge.source_trace.return_value.key = digest("changed permit")
    with pytest.raises(PermissionError, match="source ledger"):
        recorded(bridge, part)
    assert restore_fresh(reg, audit, POLICY, at=store.now) == case
    with pytest.raises(ValueError):
        restore_fresh(reg, audit, POLICY, at=reg.order.closes)
    with pytest.raises(PermissionError):
        recorded(
            bridge,
            replace(part, ticket=part.ticket.model_copy(update={"stopped": None})),
        )
