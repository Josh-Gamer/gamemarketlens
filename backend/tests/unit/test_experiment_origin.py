"""Only synthetic archive, reviewer and database boundaries. No clients."""

from contextlib import nullcontext
from dataclasses import replace
from datetime import timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
from test_experiment_directory import NOW
from test_experiment_fresh import records
from test_experiment_native_capacity import proposal, report
from test_experiment_prefix_decision import _case, _decision, _sources
from test_experiment_progress import Storage
from test_experiment_stream import independent

from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Destination,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Root,
    cited_root,
    reference_marks,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Checkpoint,
)
from game_market_intel.services import experiment_origin as origin
from game_market_intel.services.experiment_bridge import Bridge, Lease, Worker
from game_market_intel.services.experiment_native import ComparisonCustody
from game_market_intel.services.experiment_paid import Recovered
from game_market_intel.services.experiment_reference_gate import Evidence, Gate


def test_worker_cites_only_a_read_back_original(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = _case(monkeypatch)
    event, citation, current = case
    decision = _decision(case, uuid4())
    old, new = current.prior.registration, current.suffix.target
    sources = _sources(event, current, new.targets)
    sources = replace(
        sources, live=(sources.live[0], replace(sources.live[1], generated=None))
    )
    evidence = Evidence(event, citation, current, sources, decision)
    store = Storage(new.order, 1, decision.head, registration=new)
    store.ticket = store.ticket.model_copy(
        update={
            "ticket": decision.ticket,
            "deadline": new.order.opens + timedelta(hours=1),
        }
    )
    journal = store.recover()
    data = records(independent())[0].model_copy(
        update={
            "owner": old.order.owner,
            "study": old.order.rules.study,
            "sample": old.targets[0].sample,
            "run": decision.origin,
            "generated": current.cutoff,
        }
    )
    restored = Mock(spec=Recovered)
    restored.root = Mock(spec=Root)
    restored.root.key = current.prefix.collection
    restored.root.collection = data
    gate = Mock(spec=Gate)
    gate.expected = decision
    snapshot = Mock()
    snapshot.slices = (Mock(head=journal.head),)
    gate.restore.return_value = (snapshot, journal, restored, evidence)
    custody = Mock(spec=origin.Custody)
    tx = Mock()
    tx.evaluation.apply.return_value = "c" * 64
    at = current.prior.now
    clock = Mock(return_value=at)
    bridge = Bridge(
        Mock(return_value=nullcontext(tx)),
        new,
        Mock(),
        Mock(),
        Mock(),
        Mock(),
        clock,
        reference_gate=gate,
        custody=custody,
    )
    worker = Worker(
        bridge,
        store.ticket,
        store.agent,
        Lease(permit=uuid4(), fence=1, until=current.prior.until, head=journal.head),
    )
    receipts = Mock(return_value=current.prior.trace)
    monkeypatch.setattr(Worker, "native_receipts", receipts)
    with pytest.raises(PermissionError, match="recollected"):
        worker.cite(journal.head, "collection")
    receipts.return_value = current.prior.trace.model_copy(update={"receipts": ()})
    with pytest.raises(PermissionError):
        worker.cite(journal.head, "strategy")
    with pytest.raises(PermissionError):
        worker.cite("e" * 64, "collection")
    with pytest.raises(PermissionError):
        worker.checkpoint(Checkpoint("collection", journal.head, "a" * 64, b"forged"))
    with pytest.raises(PermissionError):
        bridge.apply(
            "checkpoint",
            *worker.args(journal.head),
            "collection",
            "a" * 64,
            b"forged",
            origin=worker,
        )
    with pytest.raises(PermissionError):
        replace(worker, bridge=replace(bridge, custody=None)).cite(
            journal.head, "collection"
        )
    with pytest.raises(PermissionError):
        replace(worker, bridge=replace(bridge, reference_gate=None)).cite(
            journal.head, "collection"
        )
    tx.evaluation.apply.assert_not_called()
    assert worker.cite(journal.head, "collection") == "c" * 64
    pin = cited_root(Destination(old, new, data.key, new.seal), decision.head)
    assert tx.evaluation.apply.call_args.args[2] == (
        *worker.args(journal.head),
        "collection",
        pin,
        pin.encode(),
    )
    gate.restore.assert_called_with(
        worker, journal.head, custody.original, resume=False
    )
    custody.strategy.assert_not_called()
    store.mark(Checkpoint("collection", journal.head, pin, pin.encode()))
    snapshot.slices[-1].head = store.tip
    gate.restore.return_value = (snapshot, store.recover(), restored, evidence)
    with pytest.raises(PermissionError):
        worker.cite(store.tip, "collection")

    # The material reader gets the same first-lane proof as the journal.
    from game_market_intel.research_reports.joint_contract import JointStop
    from game_market_intel.services.experiment_native_reader import Reader
    from game_market_intel.services.experiment_native_request import Route
    from game_market_intel.services.experiment_native_strategy import Lineage

    restored.prefix = current.prefix
    restored.report = Mock()
    active = replace(worker, lease=worker.lease.model_copy(update={"head": store.tip}))
    recovered = origin.Origin.read(active, custody, store.tip)
    route = Route(
        sources.order,
        sources.live,
        sources.ledger,
        new.seal,
        worker.ticket.ticket,
        None,
    )
    lineage = Lineage((), recovered)
    reader = Reader(Mock(worker=active, head=store.tip), route, Mock())
    lineage.require(reader, data, restored.report)
    for stale in (
        Mock(worker=worker, head=store.tip),
        Mock(worker=active, head=journal.head),
    ):
        with pytest.raises(JointStop):
            lineage.require(replace(reader, run=stale), data, restored.report)
    for field in ("run", "study", "sample"):
        changed = data.model_copy(update={field: uuid4()})
        restored.root.collection = changed
        with pytest.raises((JointStop, ValueError)):
            lineage.require(reader, changed, restored.report)
    restored.root.collection = data
    with pytest.raises(JointStop):
        Lineage((), None).require(reader, data, restored.report)
    with pytest.raises(JointStop):
        lineage.require(reader, data, Mock())
    clock.return_value = current.prior.until
    with pytest.raises(ValueError):
        worker.cite(store.tip, "strategy")
    tx.commit.assert_called_once()


@pytest.mark.parametrize("seconds", (120, 180))
def test_review_matches_all_six_steps_before_strategy(
    monkeypatch: pytest.MonkeyPatch,
    seconds: int,
) -> None:
    # Source inventory and cutoff use the real transport verifier. The
    # separate content validator is observed here, not a live license.
    case = _case(monkeypatch)
    event, citation, current = case
    decision = _decision(case, uuid4())
    new = current.suffix.target
    link = new.continuation
    assert link is not None
    if seconds == 180:
        link = link.model_copy(update={"acquisition_seconds": 180})
    order, live = proposal()
    live = (live[0], replace(live[1], generated=None))
    r = report(order, live[0].plan, 0)
    sources = replace(
        _sources(event, current, new.targets),
        order=order,
        live=live,
        ledger=order.ledger,
    )
    observed = replace(
        current,
        directory=r.directory.key,
        cutoff=r.rules.cutoff,
        prior=replace(current.prior, now=NOW, until=NOW + timedelta(seconds=10)),
    )
    evidence = Evidence(event, citation, observed, sources, decision)
    dest = Destination(
        current.prior.registration,
        new.model_copy(
            update={"continuation": link.model_copy(update={"allocation": order.key})}
        ),
        "a" * 64,
        new.seal,
    )
    interval = new.order.model_copy(
        update={
            "opens": NOW - timedelta(seconds=1),
            "closes": NOW + timedelta(minutes=5),
        }
    )
    store = Storage(
        interval,
        1,
        decision.head,
        registration=new.model_copy(update={"order": interval}),
    )
    store.ticket = store.ticket.model_copy(update={"ticket": decision.ticket})
    pin = cited_root(dest, decision.head)
    store.mark(Checkpoint("collection", store.tip, pin, pin.encode()))
    gate = origin.Origin(
        store.recover(), Mock(), evidence, dest, NOW + timedelta(seconds=10)
    )
    worker = Mock(spec=Worker)
    worker.bridge = Mock()
    worker.bridge.clock.return_value = NOW
    worker.bridge.registration = dest.successor
    worker.native_receipts.return_value = r.trace
    custody = Mock(spec=origin.Custody)
    strategy = Mock(spec=ComparisonCustody)
    strategy.target_kind = None
    strategy.proof = r.receipt
    strategy.at = NOW
    strategy.collection = dest.collection
    strategy.key = "b" * 64
    bundle = Mock()
    strategy.captured = bundle
    target = Mock(original_report_id=gate.paid.report.report.report_id)
    (picked,) = r.selected(live[0].plan, NOW)
    comparator = Mock(identity=f"Steam:{picked}", role="experience_reference")
    bundle.base.scope.subjects = (target, comparator)
    bundle.discovery = None
    bundle.decisions = bundle.profiles = ()
    pricing = gate.paid.report.pricing
    assert pricing is not None
    request = Mock(
        window_end=observed.cutoff,
        window_start=observed.cutoff - timedelta(days=365),
        baseline_lookback_days=30,
        binding=pricing.binding,
    )
    snapshot = Mock(request=request, retrieved_at=NOW, observations=(Mock(),))
    bundle.histories = (Mock(subject_id=target.subject_id, snapshot=snapshot),)
    snapshot.response_bytes = r.trace.receipts[0].received
    draft = origin.Reviewed(r, strategy, "0" * 64)
    checked = replace(draft, approved=draft.pin(decision, store.tip))
    monkeypatch.setattr(origin.Origin, "read", classmethod(lambda *_: gate))
    for invalid in (
        draft,
        replace(checked, report=replace(r, receipt="a" * 64)),
        replace(checked, approved=checked.pin(decision, decision.head)),
    ):
        custody.strategy.return_value = invalid
        with pytest.raises(PermissionError):
            origin.propose(worker, custody, store.tip, "strategy")
    custody.strategy.return_value = checked
    custody.strategy.reset_mock()
    worker.bridge.clock.return_value = gate.until
    with pytest.raises(PermissionError):
        origin.propose(worker, custody, store.tip, "strategy")
    custody.strategy.assert_not_called()
    worker.bridge.clock.return_value = NOW
    worker.native_receipts.return_value = r.trace.model_copy(
        update={"receipts": r.trace.receipts[:-1]}
    )
    with pytest.raises(PermissionError):
        origin.propose(worker, custody, store.tip, "strategy")
    strategy.validate_original.assert_not_called()
    worker.native_receipts.return_value = r.trace
    for item, key, value in (
        (request, "window_end", NOW),
        (strategy, "target_kind", "fresh"),
        (request, "binding", Mock()),
        (snapshot, "response_bytes", 0),
        (snapshot, "retrieved_at", NOW - timedelta(microseconds=1)),
        (snapshot, "observations", tuple()),
        (comparator, "role", "direct_competitor"),
        (comparator, "identity", f"Steam:{picked + 1}"),
        (bundle, "profiles", (Mock(),)),
        (bundle, "histories", ()),
    ):
        with monkeypatch.context() as ctx:
            ctx.setattr(item, key, value)
            with pytest.raises(PermissionError):
                origin.propose(worker, custody, store.tip, "strategy")
    strategy.validate_original.assert_not_called()
    step, deadline = origin.propose(worker, custody, store.tip, "strategy")
    strategy.verify_acquisitions.assert_called_once_with(
        r, live[0].plan, registration=dest.successor
    )
    assert dest.successor.acquisition_seconds == seconds
    strategy.validate_original.assert_called_once_with(
        gate.paid.report,
        expected=strategy.key,
        deadline=new.order.closes,
        synthetic=False,
    )
    proof = reference_marks(dest, decision.head, strategy.key)[1][2]
    assert step == Checkpoint("strategy", store.tip, proof, proof.encode())
    assert gate.until == deadline

    # An independent decision cannot lend extra time to the acquisition.
    limit = r.trace.receipts[0].issued + timedelta(seconds=seconds)
    gate = replace(gate, until=limit + timedelta(seconds=15))
    worker.bridge.clock.return_value = limit - timedelta(microseconds=1)
    assert origin.propose(worker, custody, store.tip, "strategy") == (step, limit)
    worker.bridge.clock.return_value = limit
    with pytest.raises(PermissionError, match="expired before checkpoint"):
        origin.propose(worker, custody, store.tip, "strategy")


def test_real_comparison_type_rebuilds_all_subjects_before_slot_three() -> None:
    from test_experiment_native import drive
    from test_native_collection import AT, example, scenario

    from game_market_intel.research_reports.quality_pair import (
        experiment_fresh as fresh,
    )
    from game_market_intel.services import experiment_native as native

    plan = scenario()
    data, book, source = example(plan)
    original, root = drive(
        data.root(expected=data.key, deadline=plan.closes, synthetic=True), range(1, 3)
    )
    refs = source.reports
    bundle = native.comparison_bundle(
        original,
        native.selections(refs),
        source.history,
        source.grants,
        at=AT,
        deadline=plan.closes,
        cited=True,
    )
    custody = native.ComparisonCustody(
        version="paired-strategy-v1",
        collection=data.key,
        proof=book.key,
        at=AT,
        captured=bundle,
        grants=source.grants,
        reports=refs,
    )
    saved = native.ComparisonCustody.model_validate_json(custody.model_dump_json())
    assert saved.key == custody.key
    assert len(bundle.base.scope.subjects) == len(refs) + 1 == 4
    for wrong in (
        saved.model_copy(update={"reports": refs[:1]}),
        saved.model_copy(update={"reports": refs[::-1]}),
        saved.model_copy(update={"grants": source.grants[:-1]}),
    ):
        with pytest.raises(ValueError):
            wrong.validate_original(
                original, expected=wrong.key, deadline=plan.closes, synthetic=True
            )
    with pytest.raises(ValueError):
        saved.validate_original(original, expected=saved.key, deadline=plan.closes)
    (_, common), _ = drive(
        fresh.shared(
            data,
            saved,
            (root[0], root[1]),
            expected_collection=data.key,
            expected_strategy=saved.key,
            deadline=plan.closes,
            synthetic=True,
        ),
        range(3, 4),
    )
    assert tuple(root) == common[:2]


@pytest.mark.parametrize(
    "boundary",
    ("withdrawal", "deadline", "metadata", "late", "regressed", "shorter"),
)
def test_lease_rechecked_immediately_before_opening_paid_bytes(
    monkeypatch: pytest.MonkeyPatch, boundary: str
) -> None:
    from game_market_intel.services import experiment_statement
    from game_market_intel.services.experiment_reference_gate import Auditor, Original

    withdrawn = boundary == "withdrawal"

    case = _case(monkeypatch)
    event, citation, current = case
    decision = _decision(case, uuid4())
    target = current.suffix.target
    now = current.prior.now
    observed = Evidence(
        event, citation, current, _sources(event, current, target.targets), decision
    )
    auditor = Mock(spec=Auditor)
    auditor.read.return_value = observed
    gate = Gate(auditor, decision, decision.key)
    bridge = Mock(spec=Bridge)
    bridge.factory = Mock()
    bridge.registration = target
    bridge.policy = current.prior.policy
    bridge.reference_gate = gate
    bridge.clock = Mock(return_value=now)
    if withdrawn:
        from functools import partial

        # Exercise the real authority check inside the authorized read.
        bridge.panel_gate = Bridge.panel_gate
        bridge.apply.side_effect = partial(Bridge.apply, bridge)
        bridge.current.side_effect = [None, PermissionError("withdrawn")]
    original = Storage(target.order, 1, decision.head, registration=target).ticket
    ticket = original.model_copy(
        update={
            "ticket": decision.ticket,
            "opens": now,
            "deadline": min(
                target.order.closes,
                now + timedelta(seconds=target.order.rules.max_seconds),
            ),
        }
    )
    bridge.approval = Mock(scope=Mock(seal=decision.seal))
    bridge.apply.return_value = True
    bridge.snapshot.return_value.slices = (Mock(ticket=ticket),)
    journal = Mock(ticket=ticket, head=decision.head, steps=())
    monkeypatch.setattr(Gate, "_books", lambda *_: journal)
    monkeypatch.setattr(experiment_statement, "independent", lambda *_: Mock())

    def simulate_review(
        self: Gate, e: Evidence, read: object, *args: object, **kwargs: object
    ) -> None:
        assert callable(read)
        read(decision)
        pytest.fail("late protected read")

    reader = Mock()
    if boundary in {"late", "regressed", "shorter"}:
        # After metadata approval, a shorter independent grant limits even
        # an otherwise identical, longer final readback.
        tick = timedelta(microseconds=1)
        shorter = now + 3 * tick
        assert shorter < current.prior.until
        narrow = replace(
            observed,
            current=replace(
                current, prior=replace(current.prior, now=now + tick, until=shorter)
            ),
        )
        latest = replace(
            observed,
            current=replace(current, prior=replace(current.prior, now=now + 2 * tick)),
        )
        auditor.read.side_effect = [
            observed,
            narrow,
            observed if boundary == "regressed" else latest,
        ]
        packet = Mock(prefix=current.prefix)
        reader.return_value = Original(Mock(), ("a" * 64, "b" * 64, "c" * 64))
        monkeypatch.setattr(Original, "material", Mock(return_value=Mock()))
        monkeypatch.setattr(Gate, "_permission", Mock(return_value=decision))

        def reconstruct(
            self: Gate, e: Evidence, read: object, *args: object, **kwargs: object
        ) -> Recovered:
            assert callable(read)
            bridge.clock.return_value = now + tick
            read(decision)
            bridge.clock.return_value = (
                shorter if boundary == "late" else now + 2 * tick
            )
            return packet

        monkeypatch.setattr(Gate, "_recover_paid", reconstruct)
        lease = Lease(
            permit=uuid4(), fence=1, head=decision.head, until=current.prior.until
        )
        worker = Worker(bridge, ticket, uuid4(), lease)
        if boundary == "shorter":
            final = gate.restore(worker, decision.head, reader)[3]
            assert final.current.prior.until == shorter
            assert final.current.prior.now == now + 2 * tick
        else:
            with pytest.raises(PermissionError, match="expired|Changed custody"):
                gate.restore(worker, decision.head, reader)
        return
    monkeypatch.setattr(Gate, "_recover_paid", simulate_review)
    if boundary == "metadata":
        # A withdrawal between the custody metadata and the original bytes.
        def withdraw(pin: object) -> Original:
            assert pin == decision
            auditor.read.side_effect = PermissionError("Custodian withdrew")
            return Original(Mock(), ("a" * 64, "b" * 64, "c" * 64))

        reader.side_effect = withdraw
        expected = "Custodian withdrew"
    else:
        expected = "withdrawn" if withdrawn else "Access expired before opening"
    with pytest.raises(PermissionError, match=expected):
        lease = Lease(
            permit=uuid4(),
            fence=1,
            head=decision.head,
            until=now if boundary == "deadline" else current.prior.until,
        )
        gate.restore(Worker(bridge, ticket, uuid4(), lease), decision.head, reader)
    if boundary == "metadata":
        reader.assert_called_once_with(decision)
        assert auditor.read.call_count == 2
    else:
        assert not reader.called
    assert not bridge.factory.called
