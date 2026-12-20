"""A cited target and a native target share the same sealed blind rounds."""

from __future__ import annotations

import asyncio
from contextlib import nullcontext
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Continuation,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    Order,
    Pending,
    charges,
    quote_key,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    route,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
    Receipt,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Target
from game_market_intel.services import experiment_native as native
from game_market_intel.services import experiment_panel
from game_market_intel.services import experiment_transmission as transport
from game_market_intel.services.experiment_cited_round import Round
from game_market_intel.services.experiment_cited_round import roster as reopen
from game_market_intel.services.experiment_comparison import compare
from game_market_intel.services.experiment_reference_reader import position
from game_market_intel.services.experiment_review import protocol
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_supervisor import dispatch

if TYPE_CHECKING:
    import test_joint_game_evidence as base
    from test_experiment_capabilities import declare
    from test_experiment_comparison import prepared, upstream
    from test_experiment_native import ballot, complete, exercise
    from test_experiment_progress import POLICY, Storage
    from test_native_collection import collect, scenario
else:
    from tests.unit import test_joint_game_evidence as base
    from tests.unit.test_experiment_capabilities import declare
    from tests.unit.test_experiment_comparison import prepared, upstream
    from tests.unit.test_experiment_native import ballot, complete, exercise
    from tests.unit.test_experiment_progress import POLICY, Storage
    from tests.unit.test_native_collection import collect, scenario


def roster(mp: pytest.MonkeyPatch) -> CitedPanel:
    # Real reducers, local synthetic providers only. Claim and closed-lane
    # authentication have separate tests. The two heads stand in for those reads.
    plan = scenario()
    nxt = declare(
        "steam-originals-v1",
        title="Autumn Harvest",
        steam=987654,
        owner=plan.owner,
        run=plan.run,
    )
    second = exercise(nxt)
    run, need, root, fx, _ = prepared(mp, 1)
    fx.cap = 1
    one, two, original = upstream(root)
    base_strategy = asyncio.run(compare(run, need, root, (), fx)).data
    data = root.collection.model_copy(update={"study": plan.study})
    at = base_strategy.at
    mp.setattr(base, "NOW", at)
    ref = collect(plan, archive=544321, source_only=True)
    assert isinstance(ref, Collection)
    history = base_strategy.captured.histories[0].snapshot
    bundle = native.comparison_bundle(
        original,
        native.selections((ref,)),
        history,
        base_strategy.grants,
        at=at,
        deadline=plan.closes,
        cited=True,
    )
    custody = native.ComparisonCustody(
        version="paired-strategy-v1",
        collection=data.key,
        proof=base_strategy.proof,
        at=at,
        captured=bundle,
        grants=base_strategy.grants,
        reports=(ref,),
    )
    rules = second.batch.rules.model_copy(update={"review_protocol": protocol()})
    targets = (
        Target(
            version="paired-target-v1",
            sample=data.sample,
            title=original.descriptor.scope.research_object.title.swapcase(),
            steam=root.selected.steam,
        ),
        nxt.target.model_copy(update={"notice": None}),
    )
    slots = charges()
    order = Order(
        version="serial-control-v1",
        owner=data.owner,
        rules=rules,
        approval=digest("both"),
        quote=quote_key(),
        selections=tuple(
            Pending(
                sample=t.sample,
                target=t.key,
                steam=t.steam,
                evidence_rights=digest(["use", t.key]),
                unseen=digest(["unused", t.key]),
            )
            for t in targets
        ),
        opens=plan.opens,
        closes=plan.closes,
        research_nano=2 * sum(slots[:23]),
        review_nano=2 * sum(slots[23:]),
        total_nano=2 * sum(slots),
    )
    prior = Continuation(
        origin=uuid4(),
        ticket=uuid4(),
        operations=(uuid4(), uuid4()),
        original_seal=digest("origin"),
        terms=digest("limited"),
        allocation=digest("both routes"),
        until=order.closes,
        paths=(
            route(completed=True, mapped=False, references=1),
            route(completed=False, mapped=False, references=3),
        ),
    )
    reg = Registration(
        version="paired-continuation-v1",
        order=order,
        continuation=prior,
        scope=order.key,
        trial=uuid4(),
        deployment="b" * 40,
        targets=targets,
        budget=Budget.quoted(order, daily=None),
    )
    first = complete(
        data, custody, (one, two), plan.closes, order.key, digest("rights"), at, 2
    )
    cases = tuple(
        replace(case, plan=case.plan.model_copy(update={"rules": rules}))
        for case in (first, second.cases[0])
    )
    return CitedPanel(
        order,
        cases,
        second.reviewers,
        at + timedelta(seconds=1),
        reg,
        (digest("closed one"), digest("closed two")),
        True,
    )


def check_dispatch(store: Storage, action: Action, panel: CitedPanel) -> None:
    # Replay only local pre-send snapshots, without touching the completed row.
    copy = Storage(
        store.order, 0, store.ticket.binding, registration=store.registration
    )
    copy.ticket = store.ticket
    row = store.rows[0]
    held = row.model_copy(
        update=dict(
            response=None,
            state=None,
            consumed=None,
            bill=None,
            evidence=None,
            postings=row.postings[:1],
        )
    )
    copy.entries = store.entries[:2]
    copy.tip = copy.entries[-1].head
    copy.rows = [held.model_copy(update={"dispatched": None})]
    before = copy.recover()
    reserved = Action("reserved", copy.tip, action.proposal)
    copy.entries.append(store.entries[2])
    copy.tip = copy.entries[-1].head
    copy.rows = [held]
    after = copy.recover()
    stamp = held.dispatched
    assert stamp

    def confirm(
        sending: Action, attempt: int, identifier: UUID
    ) -> transport.Confirmation:
        receipt = transport.Confirmation(
            operation=held.operation,
            ordinal=attempt,
            contact=identifier,
            head=sending.head,
            request=held.request or "",
            response_id=None,
            checked=stamp,
            deadline=min(store.ticket.deadline, stamp + timedelta(seconds=240)),
        )
        if fault == "ordinary":
            return receipt
        until = stamp + timedelta(seconds=1) if fault == "valid" else stamp
        return transport.Reviewed(**receipt.model_dump(), audit_until=until)

    for fault in ("ordinary", "expired", "wrong_head", "valid"):
        port, wire = Mock(), Mock()
        port.read.side_effect = [before, after]
        port.issue.return_value = after.head
        port.confirm.side_effect = confirm
        chosen = (
            replace(panel, heads=panel.heads[::-1]) if fault == "wrong_head" else panel
        )
        if fault == "valid":
            copy.rows = [held.model_copy(update={"response": row.response})]
            port.receipt.side_effect = [copy.recover(), store.recover()]
            port.complete.return_value = store.tip
            port.bridge.policy = POLICY
            port.bridge.clock.return_value = stamp
            wire.create.return_value = store.last_simulation
            assert (
                dispatch(
                    port,
                    lambda: nullcontext(wire),
                    reserved,
                    0,
                    panel=chosen,
                    check=lambda: None,
                    isolated=True,
                )
                == "answered"
            )
            wire.create.assert_called_once()
            wire.retrieve.assert_not_called()
            port.complete.assert_called_once()
            assert port.complete.call_args.args[-1] == store.entries[-1].content
            assert port.receipt.call_count == 2
            continue
        with pytest.raises(
            (ValueError, PermissionError), match="Stale transport|independent dispatch"
        ):
            transport._once(
                port, wire, reserved, 0, POLICY, chosen, lambda: None, lambda: stamp
            )
        assert (
            port.issue.call_count
            == port.confirm.call_count
            == int(fault != "wrong_head")
        )
        assert not wire.mock_calls


def _round(panel: CitedPanel, store: Storage) -> tuple[Round, Snapshot]:
    link = panel.registration.continuation
    assert link
    first = store.ticket.model_copy(
        update={"ticket": link.ticket, "lane": 1, "stopped": panel.opened}
    )
    second = first.model_copy(update={"ticket": uuid4(), "lane": 2})
    snap = Snapshot(
        (
            Slice(first, (), (), panel.heads[0], ()),
            Slice(second, (), (), panel.heads[1], ()),
            Slice(store.ticket, tuple(store.entries), tuple(store.rows), store.tip, ()),
        ),
        (),
        {},
    )
    bridge = Mock(registration=panel.registration, policy=POLICY)
    bridge.approval.reviewers = panel.reviewers
    bridge.clock.return_value = panel.opened
    if not store.entries:
        cases = panel.cases[0], panel.cases[1]
        assert reopen(bridge, snap, cases, panel.opened).key == panel.key
        for fault in (
            {"stopped": None},
            {"ticket": link.ticket},
            {"lane": 1},
            {"stopped": panel.opened + timedelta(seconds=1)},
        ):
            unsafe = replace(snap.slices[1], ticket=second.model_copy(update=fault))
            with pytest.raises(PermissionError):
                reopen(
                    bridge,
                    replace(snap, slices=(snap.slices[0], unsafe)),
                    cases,
                    panel.opened,
                )
        with pytest.raises(PermissionError):
            Round.read(replace(panel, heads=panel.heads[::-1]), snap, bridge)
        with pytest.raises(PermissionError):
            conflict = replace(
                snap.slices[2],
                ticket=store.ticket.model_copy(update={"ticket": link.ticket}),
            )
            Round.read(
                panel, replace(snap, slices=(*snap.slices[:2], conflict)), bridge
            )
    result = Round.read(panel, snap, bridge)
    assert result.journal == store.recover()
    assert result.phase(replace(snap, events=(Mock(received=None),))) == "blocked"
    return result, snap


def _admission(
    mp: pytest.MonkeyPatch, ready: Round, snap: Snapshot, store: Storage
) -> None:
    from game_market_intel.services import experiment_cited_round as voting
    from game_market_intel.services.experiment_bridge import Bridge
    from game_market_intel.services.experiment_control import Command, Control, View
    from game_market_intel.services.experiment_successor import (
        Position,
        Prior,
        Successor,
    )

    reg = ready.panel.registration
    j = ready.journal
    approval, client = Mock(), Mock()
    approval.scope.seal = reg.seal
    approval.reviewers = ready.panel.reviewers
    b = Bridge(Mock(), reg, approval, POLICY, Mock(), Mock(), lambda: store.now, Mock())
    plan = Mock(ticket=snap.slices[1].ticket.ticket)
    lane = Successor(Mock(bridge=b), Mock(), plan, Mock())
    prior = Prior(
        snap.slices[0].head,
        Mock(receipt=digest("one")),
        digest("prior"),
        ready.panel.cases[0],
    )
    before = replace(snap, slices=snap.slices[:2])
    start = Position(
        before,
        prior,
        Mock(ticket=before.slices[1].ticket, head=before.slices[1].head),
        second=ready.panel.cases[1],
    )
    cursor = View.following(start, reg.seal)
    assert cursor.phase == "enter" and cursor.lane == 0 and not cursor.planned
    decision = uuid4()
    cmd = Command(
        experiment="controlled-pair-v1",
        action="enter",
        lane="0",
        registration=reg.seal,
        expected=cursor.cursor,
        permission=decision,
        ticket=j.ticket.ticket,
    )
    gate = Mock()
    after = Position(snap, prior, j, gate=gate, second=start.second, vote=ready)
    read = Mock(return_value=start)
    send = Mock(return_value=j.ticket.deadline)
    port = Control()
    with mp.context() as patch:
        patch.setattr(Bridge, "apply", send)
        patch.setattr(Bridge, "current", Mock())
        patch.setattr(Successor, "position", read)
        for update in (
            {"permission": before.slices[0].ticket.ticket},
            {"ticket": plan.ticket},
            {"expected": digest("stale")},
            {"lane": "2"},
        ):
            with pytest.raises(PermissionError):
                port.follow(lane, cmd.model_copy(update=update), Mock(), client)
        send.assert_not_called()
        read.side_effect = [start, after]
        assert port.follow(lane, cmd, Mock(), client) == "recorded"
        read.side_effect = None
        read.return_value = after
        with pytest.raises(PermissionError):
            Control().follow(lane, cmd, Mock(), client)
        send.assert_called_once_with(
            "enter", j.ticket.ticket, ready.panel.key, decision, store.now
        )
        resumed = View.following(after, reg.seal)
        assert resumed.lane == 0 and resumed.phase == "advance"
        worker = Mock(ticket=j.ticket)
        worker.lease.head = j.head
        worker.lease.until = j.ticket.deadline
        gate.expected.seal = reg.seal
        gate.expected.expires = j.ticket.deadline
        gate.approval = gate.expected.key
        gate._books.return_value = j
        evidence = gate.auditor.read.return_value.current.prior
        evidence.now = store.now
        evidence.until = j.ticket.deadline
        patch.setattr(Bridge, "claim", Mock(return_value=worker))
        snapshots = Mock(return_value=snap)
        patch.setattr(Bridge, "snapshot", snapshots)
        patch.setattr(voting, "independent", Mock())
        command = Command(
            experiment="controlled-pair-v1",
            action="advance",
            registration=reg.seal,
            ticket=j.ticket.ticket,
            expected=resumed.cursor,
        )
        with pytest.raises(PermissionError, match="authority"):
            port.follow(lane, command, Mock(), client)
        # Use a production-shaped policy only for the non-network lease checks.
        real = replace(b, policy=calibrated_cost_policy())
        lane = replace(lane, study=Mock(bridge=real))
        send.reset_mock()
        send.return_value = False
        with pytest.raises(PermissionError, match="Inactive"):
            port.follow(lane, command, Mock(), client)
        send.return_value = True
        evidence.until = store.now
        with pytest.raises(PermissionError, match="expired"):
            port.follow(lane, command, Mock(), client)
        evidence.until = j.ticket.deadline
        worker.checkpoint.assert_not_called()
        assert isinstance(ready.step, Checkpoint)
        store.mark(ready.step)
        worker.checkpoint.return_value = store.tip
        active = replace(snap.slices[2], entries=tuple(store.entries), head=store.tip)
        snapshots.side_effect = [snap, replace(snap, slices=(*snap.slices[:2], active))]
        # Read back the real synthetic checkpoint using the fixture policy.
        validate = Round.read
        patch.setattr(
            Round, "read", Mock(side_effect=lambda p, s, _: validate(p, s, b))
        )
        assert port.follow(lane, command, Mock(), client) == "recorded"
        worker.checkpoint.assert_called_once_with(ready.step, until=j.ticket.deadline)
        client.assert_not_called()


def test_mixed_review_requires_distinct_closed_targets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    p = roster(monkeypatch)
    key = p.key
    at = p.opened
    assert p.advance((), expected=key, at=at).next_vote
    for invalid in (
        replace(p, synthetic=False),
        replace(p, heads=p.heads[:1]),
        replace(p, heads=(p.heads[0],) * 2),
        replace(p, cases=p.cases[::-1]),
        replace(p, cases=(p.cases[0],) * 2),
    ):
        with pytest.raises(ValueError):
            invalid.advance((), expected=invalid.key, at=at)
    with pytest.raises(ValueError):
        replace(p, heads=p.heads[::-1]).advance((), expected=key, at=at)
    with pytest.raises(ValueError):
        p.advance((), expected=key, at=p.batch.closes)

    store = Storage(p.batch, 0, key, registration=p.registration)
    store.ticket = store.ticket.model_copy(update={"opens": at})
    store.now = at
    with pytest.raises(ValueError, match="environment"):
        experiment_panel.advance(p, store.recover(), calibrated_cost_policy())
    start = experiment_panel.advance(p, store.recover(), POLICY)
    assert isinstance(start, Checkpoint)
    ready, observed = _round(p, store)
    assert ready.step == start and ready.phase(observed) == "advance"
    _admission(monkeypatch, ready, observed, store)
    history: tuple[Receipt, ...] = ()
    by_sample = {case.inputs.spec.sample: case.plan for case in p.cases}
    for pos in range(1, 37):
        fresh, snap = _round(p, store)
        assert fresh.phase(snap) == "advance"
        action = fresh.step
        assert isinstance(action, Action) and action.proposal.position == pos
        proposal = action.proposal
        lane = Slice(
            store.ticket, tuple(store.entries), tuple(store.rows), store.tip, ()
        )
        assert position(p.registration, lane) == (
            proposal.operation,
            proposal.sample,
            proposal.slot,
        )
        if not proposal.request:
            store.record(action)
            continue
        ask = p.advance(
            history, expected=key, at=at, nonce=proposal.request.nonce
        ).next_vote
        assert ask and ask.key == proposal.proof and ask.sample == proposal.sample
        plan = by_sample[ask.sample]
        answer = ballot(ask.packet.body, pos == 2)
        rid = f"resp_review_{pos}"
        context = digest(["private-context-v1", rid])
        seal = ask.packet.seal(
            plan, answer, expected=ask.packet.key, context=context
        ).key
        store.record(action, rid, answer.model_dump(mode="json"), seal, p)
        if pos == 1:
            check_dispatch(store, action, p)
        history += (
            ask.record(
                plan,
                answer,
                context=context,
                accounting=store.rows[-1].binding(),
                expected=ask.key,
            ),
        )
    finish = experiment_panel.advance(p, store.recover(), POLICY)
    assert isinstance(finish, Checkpoint)
    store.mark(finish)
    final = experiment_panel.advance(p, store.recover(), POLICY)
    assert isinstance(final, experiment_panel.Reviewed)
    done, observed = _round(p, store)
    assert done.phase(observed) == "complete" and done.step == final
    assert final.history == history and len(history) == 25
    assert len(final.assessment.skipped) == 11
    assert [r.language for r in final.assessment.results] == [
        "en",
        "zh-CN",
        "zh-TW",
    ] * 4
    assert store.spent == 25 * 15000
