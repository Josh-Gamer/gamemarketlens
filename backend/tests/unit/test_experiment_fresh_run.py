"""Verify the fresh worker before any model transport can be selected."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.services import experiment_fresh_run as fresh
from game_market_intel.services.experiment_bridge import Bridge, Worker
from game_market_intel.services.experiment_confirmation import Confirmations
from game_market_intel.services.experiment_control import Command, Control, View
from game_market_intel.services.experiment_fresh_plan import (
    FreshPlan,
    HistoryRights,
    ScreeningBasis,
)
from game_market_intel.services.experiment_fresh_sources import Sources
from game_market_intel.services.experiment_native import REQUIRED, STEAM
from game_market_intel.services.experiment_native_root import TargetTerms
from game_market_intel.services.experiment_native_strategy import Reference
from game_market_intel.services.experiment_prefix_decision import SourceReview
from game_market_intel.services.experiment_reference_gate import REFERENCE_TTL, Evidence
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_source_review import Witness
from game_market_intel.source_scheduling import SOURCE_TURN

if TYPE_CHECKING:
    from test_experiment_material_recovery import registered
    from test_experiment_native_reader import fixture
    from test_experiment_native_strategy import previous, review
    from test_experiment_prefix_decision import _case
    from test_experiment_progress import Storage
    from test_native_collection import subject
else:
    from tests.unit.test_experiment_material_recovery import registered
    from tests.unit.test_experiment_native_reader import fixture
    from tests.unit.test_experiment_native_strategy import previous, review
    from tests.unit.test_experiment_prefix_decision import _case
    from tests.unit.test_experiment_progress import Storage
    from tests.unit.test_native_collection import subject


def setup(patch: pytest.MonkeyPatch) -> tuple[fresh.Run, list[int], list[str]]:
    reader, steam, _, use, slots, wires = fixture(patch, 2)
    old = previous(reader)
    reader = registered(patch, reader, old)
    worker = reader.worker
    r = reader.route
    reg = worker.bridge.registration
    now = worker.bridge.clock()
    state = r.inventory[1]
    game = state.plan.target
    end = reg.order.closes
    selected = review(state.plan, now, now)
    entry = selected.directory.entries[0]
    grant = Reference(uuid4(), uuid4(), uuid4(), uuid4())
    scope = subject(entry.name, entry.steam, STEAM).model_copy(
        update={"use_versions": steam.use_versions}
    )
    price = (
        subject(game.title, game.steam, REQUIRED)
        .use_versions[-1]
        .model_copy(update={"retention_until": end + timedelta(days=1)})
    )
    terms = tuple(
        StrategySourceGrant(
            stream=u.stream,
            original_use_version=u.version,
            authorization_reference="signed fixture",
            model_text=u.model_text,
            model_metrics=u.model_metrics,
            storage=True,
            display=True,
            export=True,
            expires_at=end + timedelta(hours=1),
            synthetic=True,
        )
        for u in (*steam.use_versions, price)
    )
    rule = selected.rules
    packet = FreshPlan(
        version="fresh-study-plan-v1",
        ticket=worker.ticket.ticket,
        sample=game.sample,
        root=TargetTerms(steam, price, uuid4(), uuid4(), uuid4(), uuid4()),
        screening=ScreeningBasis(
            method=rule.method,
            permission=rule.permission,
            criteria=rule.criteria,
            target_features=rule.target_features,
            captured=selected.directory.captured,
            entries=selected.directory.entries,
            facts=selected.review.assessments,
            through=end,
        ),
        history=HistoryRights.model_validate(
            use.model_dump(exclude={"version", "request_sha256"})
        ),
        scopes=(scope,),
        grants=(grant,),
        terms=terms,
    )
    store = Storage(reg.order, 2, worker.ticket.binding, registration=reg)
    store.ticket = worker.ticket
    until = now + timedelta(seconds=30)
    evidence = Mock()
    evidence.sources = SourceReview(r.allocation, r.inventory, r.ledger)
    evidence.observed.seal = reg.seal
    evidence.observed.expires = until
    evidence.current.suffix.target = reg
    evidence.current.prior.now = now
    evidence.current.prior.until = until
    gate = Mock(expected=evidence.observed, approval=evidence.observed.key)
    patch.setattr(Bridge, "current", Mock())
    worker = replace(
        worker, bridge=replace(worker.bridge, permit=Mock(), reference_gate=gate)
    )
    signed = digest("independently checked closed pair")
    data = Sources(packet, evidence, store.recover(), (signed,), (old,), until)
    done = worker.ticket.model_copy(
        update=dict(lane=1, ticket=uuid4(), stopped=worker.ticket.opens)
    )
    before = Slice(done, (), (), signed, ())
    current = Slice(worker.ticket, (), (), worker.lease.head, ())
    snap = Snapshot((before, current), (), {})
    run = fresh.Run(
        data, worker, snap, reader.run.executor, reader.run.resources, Mock()
    )
    return run, slots, wires


@pytest.mark.parametrize(
    ("position", "marks", "current", "answer", "expected"),
    [
        (1, 1, "reserved", "answered", "answered"),
        (2, 1, "reserved", "pending", "pending"),
        (1, 1, "done", "recorded", "recorded"),
        (2, 1, "reserved", "answered", "wait"),
        (2, 1, "bound", "answered", "wait"),
        (2, 1, "reserved", "unknown", "unknown"),
        (3, 2, "bound", "answered", "answered"),
    ],
)
def test_only_second_answer_yields_before_fresh_comparison(
    monkeypatch: pytest.MonkeyPatch,
    position: int,
    marks: int,
    current: str,
    answer: str,
    expected: str,
) -> None:
    run, slots, wires = setup(monkeypatch)
    journal = replace(
        run.sources.journal,
        checkpoints=(Mock(),) * marks,
        steps=(Mock(state="done"),) * (position - 1) + (Mock(state=current),),
    )
    run.sources = replace(run.sources, journal=journal)
    monkeypatch.setattr(Sources, "target", Mock(return_value=(Mock(), Mock())))
    step = Mock(return_value=answer)
    monkeypatch.setattr(fresh.Run, "_advance", step)
    assert asyncio.run(run.step()) == expected
    step.assert_called_once()
    assert not slots and not wires


def test_fresh_claim_after_third_settlement_before_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.services.experiment_successor import Position

    run, slots, wires = setup(monkeypatch)
    w = run.worker
    seal = w.bridge.registration.seal
    journal = replace(
        run.sources.journal,
        checkpoints=(Mock(), Mock()),
        steps=(Mock(state="done"),) * 3,
    )
    run.sources = replace(run.sources, journal=journal)
    prior = Mock(head=run.sources.previous[0], decision=digest("earlier"))
    prior.report.receipt = digest("signed")
    trace = Mock(key=digest("14 receipts"), receipts=())
    state = Position(run.snapshot, prior, journal, trace)
    lane = Mock()
    lane.study.bridge = w.bridge
    lane.position.return_value = state
    lane.plan.ticket = w.ticket.ticket
    lane.claim.return_value = run
    observe = Mock(return_value=None)
    monkeypatch.setattr(Confirmations, "observed", observe)
    step = Mock()

    async def execute(self: fresh.Run) -> str:
        step()
        return "recorded"

    monkeypatch.setattr(fresh.Run, "step", execute)
    agent = Control()
    read = Command(experiment="controlled-pair-v1", action="read", registration=seal)

    def apply(action: Command) -> object:
        return agent.follow(lane, action, run.resources, run.client)

    initial = apply(read)
    assert isinstance(initial, View) and initial.review == "prepare"
    start = Command(
        experiment="controlled-pair-v1",
        action="inventory",
        registration=seal,
        expected=initial.cursor,
        ticket=w.ticket.ticket,
    )
    assert apply(start) == "wait"
    waiting = apply(read)
    assert isinstance(waiting, View) and waiting.review == "waiting"
    assert waiting.cursor == initial.cursor
    with pytest.raises(PermissionError):
        apply(start)
    lane.claim.assert_called_once()
    observe.return_value = (b"signed", digest("independent"))
    ready = apply(read)
    assert isinstance(ready, View) and ready.review is None
    assert ready.cursor != initial.cursor
    with pytest.raises(PermissionError):
        apply(start)
    step.assert_not_called()
    assert apply(start.model_copy(update={"expected": ready.cursor})) == "recorded"
    step.assert_called_once()
    observe.side_effect = [None, observe.return_value]
    agent = Control()
    with pytest.raises(PermissionError):
        apply(start)
    step.assert_called_once()
    assert not slots and not wires


def test_static_rejections_before_first_contact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, slots, wires = setup(monkeypatch)
    first, second = run.snapshot.slices
    for slices in (
        (second,),
        (replace(first, head="f" * 64), second),
        (
            replace(first, ticket=first.ticket.model_copy(update={"stopped": None})),
            second,
        ),
    ):
        with pytest.raises(PermissionError):
            asyncio.run(
                replace(run, snapshot=replace(run.snapshot, slices=slices)).step()
            )
    plan = run.sources.plan
    grant = plan.grants[0]
    cutoff = run.worker.bridge.registration.order.closes
    run_id = run.sources.evidence.sources.live[0].plan.run
    for change in (
        {"grants": (replace(grant, run=run_id),)},
        {"grants": (replace(grant, reviews=UUID(int=0)),)},
        {"history": plan.history.model_copy(update={"collection": False})},
        {"terms": plan.terms[:-1]},
        {"terms": (*plan.terms, plan.terms[0])},
        {
            "terms": tuple(
                g.model_copy(update={"expires_at": cutoff}) for g in plan.terms
            )
        },
    ):
        altered = replace(run.sources, plan=plan.model_copy(update=change))
        with pytest.raises((ValueError, PermissionError)):
            asyncio.run(replace(run, sources=altered).step())
    assert not slots and not wires


@pytest.mark.parametrize(
    "fault", ["ok", "spent", "late", "withdrawn", "scope", "overlong"]
)
def test_reobserve_before_fresh_source_permit(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    event, _, prior = _case(monkeypatch)
    run, slots, wires = setup(monkeypatch)
    start = run.worker.bridge.clock()
    old = replace(
        run.sources, until=min(start + timedelta(seconds=60), run.worker.lease.until)
    )
    half = start + timedelta(seconds=15)
    until = half + REFERENCE_TTL + timedelta(
        microseconds=int(fault == "overlong")
    )
    pin = old.evidence.observed
    pin.expires = until + timedelta(seconds=1)
    view = replace(prior.prior, now=start, until=old.until)
    current = replace(
        prior,
        prior=view,
        suffix=replace(prior.suffix, target=run.worker.bridge.registration),
    )
    proof = Evidence(event, Mock(), current, old.evidence.sources, pin)
    run.sources = replace(old, evidence=proof)
    fresh_view = replace(view, now=half, until=until)
    observed = replace(
        current, prior=fresh_view, used=current.used + int(fault == "spent")
    )
    gate = Mock(expected=pin, approval=pin.key)
    gate.auditor.read.return_value = replace(proof, current=observed)
    gate._books.return_value = old.journal
    b = replace(run.worker.bridge, reference_gate=gate, clock=lambda: half)
    run.worker = replace(run.worker, bridge=b)
    monkeypatch.setattr(Bridge, "snapshot", Mock(return_value=run.snapshot))
    monkeypatch.setattr(fresh, "independent", Mock())
    active = Mock()
    monkeypatch.setattr(Confirmations, "active", active)
    if fault == "late":
        gate.auditor.read.return_value = proof
    if fault == "withdrawn":
        active.side_effect = PermissionError("withdrawn")
    if fault == "scope":
        gate.auditor.read.return_value = replace(
            proof, current=observed, sources=Mock()
        )
    if fault == "ok":
        run._recheck(run.worker)
        assert run.sources.until == min(until, run.worker.lease.until)
        assert run.sources.evidence.current.prior == fresh_view
        run._recheck(run.worker)
        gate.auditor.read.assert_called_once()
    else:
        with pytest.raises(PermissionError):
            run._recheck(run.worker)
        assert run.sources.until == old.until
    assert not wires and not slots


def test_slow_observation_does_not_spend_source_permit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, slots, wires = setup(monkeypatch)
    checked: list[str] = []
    original = fresh.Run._recheck

    def slow_review(self: fresh.Run, worker: Worker) -> None:
        original(self, worker)
        turn = SOURCE_TURN.get()
        if turn is None:
            checked.append("before")
        else:
            checked.append("within")
            turn.deadline = asyncio.get_running_loop().time() + 0.1

    monkeypatch.setattr(fresh.Run, "_recheck", slow_review)
    monkeypatch.setattr(Witness, "read", Mock(return_value=None))
    with pytest.raises(PermissionError, match="Insufficient reviewed source turn"):
        asyncio.run(run.step())
    assert checked == ["before", "within"]
    assert not wires and not slots


def test_target_staged_once_then_rechecked_before_fee(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, slots, wires = setup(monkeypatch)
    s = run.sources
    read = Mock(return_value=None)
    submitted = Mock()
    monkeypatch.setattr(Witness, "read", read)
    monkeypatch.setattr(fresh, "submit", submitted)
    monkeypatch.setattr(fresh, "confirmed", Mock(return_value=s.journal))
    monkeypatch.setattr(Confirmations, "active", Mock())
    assert asyncio.run(run.step()) == "wait"
    assert slots == list(range(42, 50)) and len(wires) == 8
    submitted.assert_called_once()
    proposal = submitted.call_args.args[-1]
    now = run.worker.bridge.clock()
    witness = Witness(
        **proposal.model_dump(), inventory="a" * 64, proposed=now, approved=None
    )
    read.return_value = witness
    assert asyncio.run(run.step()) == "wait"
    assert not s.journal.checkpoints
    read.return_value = witness.model_copy(update={"approved": now})
    lane, _ = s.target(run.worker)
    assert lane.data.key == proposal.scope
    basis = s.plan.screening
    fact = basis.facts[0]
    with pytest.raises(PermissionError):
        basis.model_copy(update={"facts": (fact, fact)}).resolve(lane, now)
    for changed in (
        fact.model_copy(update={"features": ()}),
        fact.model_copy(update={"conflict": True}),
        fact.model_copy(update={"permitted": False}),
        fact.model_copy(update={"as_of": now.replace(tzinfo=None)}),
    ):
        invalid = s.plan.model_copy(
            update={"screening": basis.model_copy(update={"facts": (changed,)})}
        )
        offer = invalid.proposal(lane, run.worker.ticket, now)
        read.return_value = Witness(
            **offer.model_dump(), inventory="f" * 64, proposed=now, approved=now
        )
        with pytest.raises((PermissionError, ValueError)):
            replace(s, plan=invalid).target(run.worker)
    read.return_value = None
    with pytest.raises(PermissionError):
        s.target(run.worker)
    submitted.assert_called_once()
    assert len(wires) == len(slots) == 8
    assert isinstance(run.client, Mock)
    run.client.assert_not_called()
