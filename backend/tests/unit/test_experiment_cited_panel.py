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
from game_market_intel.services.experiment_comparison import compare
from game_market_intel.services.experiment_reference_reader import position
from game_market_intel.services.experiment_review import protocol
from game_market_intel.services.experiment_sequence import Slice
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
    store.mark(start)
    history: tuple[Receipt, ...] = ()
    by_sample = {case.inputs.spec.sample: case.plan for case in p.cases}
    for pos in range(1, 37):
        action = experiment_panel.advance(p, store.recover(), POLICY)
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
    assert final.history == history and len(history) == 25
    assert len(final.assessment.skipped) == 11
    assert [r.language for r in final.assessment.results] == [
        "en",
        "zh-CN",
        "zh-TW",
    ] * 4
    assert store.spent == 25 * 15000
