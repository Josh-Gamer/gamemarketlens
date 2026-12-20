"""Paid-prefix reconstruction with synthetic identity, model and statement data."""

from __future__ import annotations

from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_delivery as delivery,
)
from game_market_intel.research_reports.quality_pair import experiment_fresh as fresh
from game_market_intel.research_reports.quality_pair import experiment_progress as prog
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import Answer, encoded
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
    Record,
    audit_budget,
)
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
from game_market_intel.research_reports.quality_pair.experiment_budget import (
    Budget,
    DailyCeiling,
)
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import Rules
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
    Kind,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    route,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Rubric,
    after_root,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    Case,
    DispatchPanel,
    Receipt,
)
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Observation,
    Stream,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Target
from game_market_intel.services import experiment_observation, experiment_panel
from tools.verification.experiment_journal_audit import fixture

if TYPE_CHECKING:
    from test_experiment_accounting import (
        balances,
    )
    from test_experiment_assessment import freeze
    from test_experiment_fresh import records
    from test_experiment_input import replies
    from test_experiment_responses import simulated
    from test_experiment_review import setup_review
    from test_experiment_rounds import _reply
    from test_experiment_stream import control, independent
else:
    from tests.unit.test_experiment_accounting import balances
    from tests.unit.test_experiment_assessment import freeze
    from tests.unit.test_experiment_fresh import records
    from tests.unit.test_experiment_input import replies
    from tests.unit.test_experiment_responses import simulated
    from tests.unit.test_experiment_review import setup_review
    from tests.unit.test_experiment_rounds import _reply
    from tests.unit.test_experiment_stream import control, independent


POLICY = calibrated_cost_policy(synthetic=True)


def order(rules: Rules, owner: UUID, sample: UUID, at: datetime) -> Order:
    amounts = charges()
    return Order(
        version="serial-control-v1",
        rules=rules,
        owner=owner,
        selections=(
            Pending(
                sample=sample,
                target=digest("test"),
                steam=2,
                evidence_rights=digest("use"),
                unseen=digest("new"),
            ),
        ),
        approval=digest("offline"),
        quote=quote_key(),
        opens=at,
        closes=at + timedelta(minutes=10),
        research_nano=sum(amounts[:23]),
        review_nano=sum(amounts[23:]),
        total_nano=sum(amounts),
    )


def registration(terms: Order, previous: Registration | None = None) -> Registration:
    choice = terms.selections[0]
    target = Target(
        version="paired-target-v1",
        sample=choice.sample,
        title="Test subject",
        steam=choice.steam,
    )
    terms = terms.model_copy(
        update={"selections": (choice.model_copy(update={"target": target.key}),)}
    )
    reference = None
    if previous:
        reference = Continuation(
            origin=uuid4(),
            ticket=uuid4(),
            original_seal=previous.seal,
            operations=(uuid4(), uuid4()),
            allocation=digest("allocation"),
            paths=(route(completed=True, mapped=False, references=1),),
            terms=digest("citation"),
            until=terms.closes,
        )
    return Registration(
        version="paired-continuation-v1" if previous else "paired-registration-v1",
        continuation=reference,
        trial=previous.trial if previous else uuid4(),
        order=terms,
        targets=(target,),
        scope=terms.key,
        deployment="a" * 40,
        budget=Budget.quoted(terms, daily=None),
    )


class Storage:
    """Project the independent fake postings and SQL rows only."""

    def __init__(
        self,
        data: Order,
        lane: int,
        bound: str,
        *,
        registration: Registration | None = None,
    ) -> None:
        self.registration = registration
        self.order = data
        self.ticket = Ticket(
            ticket=uuid4(),
            lane=lane,
            binding=bound,
            opens=data.opens,
            deadline=data.closes,
            stopped=None,
        )
        self.agent = uuid4()
        self.entries: list[Entry] = []
        self.rows: list[Record] = []
        self.tip = bound
        self.now = data.opens
        self.spent = 0
        self.last_simulation: Row | None = None

    @property
    def position(self) -> int:
        if not self.registration:
            return len(self.rows)
        return len(self.rows) + len(self.ticket.references(self.registration))

    def recover(self) -> Journal:
        return Journal.read(
            self.order,
            self.ticket,
            tuple(self.entries),
            tuple(self.rows),
            expected=self.order.key,
            head=self.tip,
            policy=POLICY,
            registration=self.registration,
        )

    def append(self, kind: Kind, pos: int, data: bytes, pin: str) -> None:
        self.now += timedelta(milliseconds=20)
        idx = len(self.entries) + 1
        key = sha256(data).hexdigest()
        worker = None if kind == "response" else self.agent
        gen = None if kind == "response" else 1
        t = self.ticket.ticket
        before = self.tip
        self.tip = sha256(
            (
                "/".join(
                    (
                        "paired-entry-v1",
                        str(t),
                        str(idx),
                        before,
                        kind,
                        str(pos),
                        pin,
                        key,
                        str(worker or "-"),
                        str(gen or "-"),
                    )
                )
            ).encode()
        ).hexdigest()
        self.entries.append(
            Entry(
                ticket=t,
                seq=idx,
                kind=kind,
                position=pos,
                prior=before,
                evidence=pin,
                checksum=key,
                head=self.tip,
                recorded=self.now,
                worker=worker,
                generation=gen,
                content=data,
            )
        )

    def mark(self, checkpoint: prog.Checkpoint) -> None:
        assert checkpoint.head == self.tip
        self.append(
            checkpoint.kind,
            0 if checkpoint.kind == "collection" else self.position,
            checkpoint.payload,
            checkpoint.proof,
        )
        if checkpoint.kind in ("pair", "review"):
            self.ticket = self.ticket.model_copy(update={"stopped": self.now})

    def record(
        self,
        action: prog.Action,
        rid: str = "",
        output: Row | None = None,
        seal: str | None = None,
        panel: DispatchPanel | None = None,
    ) -> None:
        p = action.proposal
        assert action.head == self.tip and p.position == self.position + 1
        common = dict(
            study=self.order.rules.study,
            owner=self.order.owner,
            approval=self.order.approval,
            sample=p.sample,
            operation=p.operation,
            slot=p.slot,
            pin=p.proof,
            request=p.checksum,
        )
        if p.request is None:
            assert action.kind == "skip" and output is None
            self.append("skip", p.position, p.content, p.proof)
            self.rows.append(
                Record.model_validate(
                    dict(
                        **common,
                        issued=None,
                        dispatched=None,
                        response=None,
                        state="skipped",
                        consumed=0,
                        evidence=p.proof,
                        bill=None,
                        postings=(),
                    )
                )
            )
            return
        assert action.kind == "prepare" and rid and output is not None
        self.append("request", p.position, p.content, p.proof)
        before = self.now
        hold = charges()[p.slot - 1]
        price = 15000
        held = balances(hold, self.spent, 1)
        reserve = Posting(
            reason="reserve",
            account_day=before.date(),
            held_change=hold,
            spent_change=0,
            prior=balances(0, self.spent, 0),
            balances=held,
        )
        self.append(
            "dispatch",
            p.position,
            p.operation.bytes + sha256(p.content).digest(),
            p.proof,
        )
        sent = self.now
        self.rows.append(
            Record.model_validate(
                dict(
                    **common,
                    issued=before,
                    dispatched=sent,
                    response=None,
                    state=None,
                    consumed=None,
                    evidence=None,
                    bill=None,
                    postings=(reserve,),
                )
            )
        )
        journal = self.recover()
        unknown = prog.compare(journal, p, POLICY)
        assert isinstance(unknown, prog.Action) and unknown.kind == "unknown"
        raw = {
            **fixture(1)[1].bill,
            "id": rid,
            "status": "completed",
            "metadata": p.request.envelope["metadata"],
            "store": panel is None,
            "background": panel is None,
            "tools": [],
            "tool_choice": "none",
            "output": [
                dict(
                    type="message",
                    status="completed",
                    content=[dict(type="output_text", text=encoded(output))],
                )
            ],
        }
        self.last_simulation = raw
        received = experiment_observation.inspect(
            journal, unknown, raw, POLICY, panel=panel
        )
        assert received.actual == price and received.state == "answered"
        assert received.document and received.document.review_seal == seal
        assert received.binding == {"request": p.checksum, "response_id": rid}
        if p.position == 1:
            with pytest.raises(ValueError, match="confirmed"):
                received.settlement(journal)
            with pytest.raises(ValueError, match="Unattributed"):
                experiment_observation.inspect(
                    journal, unknown, {**raw, "metadata": {}}, POLICY, panel=panel
                )
            absent = experiment_observation.inspect(
                journal, unknown, {**raw, "usage": {}}, POLICY, panel=panel
            )
            assert absent.state == "unknown" and absent.actual is None
            queued = experiment_observation.inspect(
                journal, unknown, {**raw, "status": "queued"}, POLICY, panel=panel
            )
            assert queued.state == ("unknown" if panel else "pending")
            bad = experiment_observation.inspect(
                journal, unknown, {**raw, "output": []}, POLICY, panel=panel
            )
            assert bad.state == "invalid" and bad.actual == price
        self.rows[-1] = self.rows[-1].model_copy(
            update={"response": sha256(rid.encode()).hexdigest()}
        )
        bound = self.recover()
        if p.position == 1:
            next_step = prog.compare(bound, p, POLICY)
            assert isinstance(next_step, prog.Action) and next_step.kind == "bound"
            with pytest.raises(ValueError, match="Unattributed"):
                experiment_observation.inspect(
                    bound,
                    next_step,
                    {**raw, "id": "resp_unrelated"},
                    POLICY,
                    panel=panel,
                )
        invoice, doc = received.settlement(bound)
        proof = sha256(doc).hexdigest()
        assert invoice["evidence"] == proof
        self.append("response", p.position, doc, proof)
        self.spent += price
        final = Posting(
            reason="settle",
            account_day=before.date(),
            held_change=-hold,
            spent_change=price,
            prior=held,
            balances=balances(0, self.spent, 0),
        )
        self.rows[-1] = self.rows[-1].model_copy(
            update=dict(
                state="answered",
                consumed=price,
                evidence=proof,
                bill=invoice["bill"],
                postings=(reserve, final),
            )
        )


def test_new_control_reconstruction_to_published_candidate() -> None:
    ref = independent()
    data, strategy = records(ref)
    at = strategy.at
    plan, receipt = freeze(ref, data.owner, at)
    spec = ref.spec
    packet = registration(order(plan.rules, data.owner, spec.sample, at))
    terms = packet.order
    store = Storage(terms, 1, digest("test ticket"))
    store.append("collection", 0, data.model_dump_json().encode(), data.key)
    answers: list[Answer] = []
    common = replies()
    baseline = control()
    deadline = terms.closes
    for n in range(3):
        result = prog.replay(
            store.recover(),
            data.sample,
            data.root(expected=data.key, deadline=deadline),
            POLICY,
            1,
            2,
            answers,
        )
        if n < 2:
            assert isinstance(result, prog.Action)
            store.record(result, common[n].response_id, common[n].value)
            answers.clear()
        else:
            assert not isinstance(result, prog.Action)
    store.append("strategy", 2, strategy.model_dump_json().encode(), strategy.key)

    def draft() -> Prepared | prog.Action:
        partial = answers[:2]
        out = prog.replay(
            store.recover(),
            data.sample,
            fresh.shared(
                data,
                strategy,
                (answers[0], answers[1]),
                expected_collection=data.key,
                expected_strategy=strategy.key,
                deadline=deadline,
            ),
            POLICY,
            3,
            3,
            partial,
        )
        return out if isinstance(out, prog.Action) else out[0]

    planned = draft()
    assert isinstance(planned, prog.Action)
    store.record(planned, common[2].response_id, common[2].value)
    ready = draft()
    assert not isinstance(ready, prog.Action)
    prior = fresh.BeforeArms(
        version="before-arms-v1",
        batch=terms.key,
        collection=data.key,
        strategy=strategy.key,
        common=fresh.common_key(ready, ref.links),
        at=store.now,
        deadline=deadline,
        evidence=receipt.evidence,
        inventory=plan.inventory,
    )
    rubric = Rubric(
        prior=prior, links=ref.links, criteria=("qualifications", "uncertainty")
    )
    rubric = Rubric.model_validate_json(rubric.pack())
    rubric.check(
        ready,
        batch=terms.key,
        collection=data.key,
        strategy=strategy.key,
        at=store.now,
        deadline=deadline,
    )
    store.append("inventory", 3, rubric.pack(), rubric.key)
    for i in range(5):
        current = list(common)
        made = prog.replay(
            store.recover(),
            data.sample,
            fresh.control(
                data,
                strategy,
                rubric.links,
                common,
                expected_collection=data.key,
                expected_strategy=strategy.key,
                deadline=deadline,
                prior=prior,
                expected_prior=prior.key,
                expected_batch=terms.key,
                at=store.now,
            ),
            POLICY,
            4,
            7,
            current,
        )
        if i < 4:
            assert isinstance(made, prog.Action)
            store.record(made, baseline[i].response_id, baseline[i].value)
    assert not isinstance(made, prog.Action) and made == ref
    matched = rubric.match(
        data, ready, tuple(current[3:]), made, terms.rules, store.now
    )
    store.mark(matched.checkpoint(store.tip))
    stream = Stream(ref)
    for i in range(16):
        action = delivery.advance(store.recover(), matched, POLICY)
        assert isinstance(action, prog.Action)
        if not stream.request():
            store.record(action)
            stream.skip()
            continue
        task = candidate(stream)
        value = simulated(stream, task, "shared")
        ask = task.request
        stream.accept(
            Observation(ordinal=ask.slot.ordinal, pin=ask.pin, body=task.decode(value))
        )
        store.record(action, f"resp_candidate_{i}", value)
    final = delivery.advance(store.recover(), matched, POLICY)
    assert isinstance(final, prog.Checkpoint) and final.kind == "pair"
    store.mark(final)
    case = delivery.advance(store.recover(), matched, POLICY)
    assert isinstance(case, Case)
    before = store.tip, tuple(store.rows), store.spent
    rebuilt = after_root(
        packet,
        store.recover(),
        data,
        strategy,
        (common[0], common[1]),
        POLICY,
        synthetic=False,
    )
    assert rebuilt == case
    assert (store.tip, tuple(store.rows), store.spent) == before
    restored = case.restore(store.now)
    assert restored.result.audit and restored.result.audit.revised
    assert restored.baseline == ref.baseline and restored.result.delivery.first_visible
    budget = Budget.quoted(
        terms,
        daily=DailyCeiling(
            version="controlled-day-v1",
            receipt=digest("independent"),
            nano=terms.total_nano + 9,
        ),
    )
    total = audit_budget(
        terms,
        tuple(store.rows),
        expected=terms.key,
        custody=tuple(row.binding() for row in store.rows),
        policy=POLICY,
        budget=budget,
        seal=budget.key,
        day_receipt=digest("independent"),
        ordinary={r.operation: 1 for r in store.rows},
    )
    assert total.settled == 16 and total.skipped == 7 and total.spent == 240000
    assert not total.held and not total.complete


def test_panel_journal_rebuilds_unshared_nonce_and_disagreement() -> None:
    panel, _ = setup_review()
    case = panel.cases[0]
    terms = order(
        panel.batch.rules, panel.batch.owner, case.inputs.spec.sample, panel.opened
    )
    store = Storage(terms, 0, panel.key)
    start = experiment_panel.advance(panel, store.recover(), POLICY)
    assert isinstance(start, prog.Checkpoint)
    store.mark(start)
    history: tuple[Receipt, ...] = ()
    for pos in range(1, 19):
        action = experiment_panel.advance(panel, store.recover(), POLICY)
        assert isinstance(action, prog.Action)
        p = action.proposal
        assert p.position == pos
        if not p.request:
            store.record(action)
            continue
        nonce = p.request.nonce
        assert nonce and nonce not in str(p.request.envelope)
        ask = panel.advance(
            history, expected=panel.key, at=panel.opened, nonce=nonce
        ).next_vote
        assert ask and p.proof == ask.key and p.slot == 23 + ask.ordinal
        answer = _reply(ask.packet)
        if pos == 2:
            answer = answer.model_copy(update={"preference": "tie"})
        rid = f"resp_anonymous_{pos}"
        seal = ask.packet.seal(
            case.plan,
            answer,
            expected=ask.packet.key,
            context=digest(["private-context-v1", rid]),
        ).key
        store.record(action, rid, answer.model_dump(mode="json"), seal, panel)
        vote = ask.record(
            case.plan,
            answer,
            context=digest(["private-context-v1", rid]),
            accounting=store.rows[-1].binding(),
            expected=p.proof,
        )
        history = (*history, vote)
    last = experiment_panel.advance(panel, store.recover(), POLICY)
    assert isinstance(last, prog.Checkpoint)
    store.mark(last)
    report = experiment_panel.advance(panel, store.recover(), POLICY)
    assert isinstance(report, experiment_panel.Reviewed)
    assert report.history == history and len(history) == 13
    assert len(report.assessment.results) == 6 and len(report.assessment.skipped) == 5
    bad = store.recover()
    with pytest.raises(ValueError):
        experiment_panel.advance(
            panel,
            Journal(
                bad.ticket.model_copy(update={"binding": digest("unrelated")}),
                bad.checkpoints,
                bad.steps,
                bad.head,
            ),
            POLICY,
        )
