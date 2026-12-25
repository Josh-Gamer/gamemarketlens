"""SC155 replay of sealed synthetic projections through the actual worker step."""

import asyncio
from dataclasses import replace
from datetime import timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
from test_experiment_supplement import acquire
from test_native_collection import collect, price_and_grants

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Checkpoint,
)
from game_market_intel.services import experiment_fresh_run as runner
from game_market_intel.services import experiment_fresh_sources as sources
from game_market_intel.services.experiment_collection import Projected
from game_market_intel.services.experiment_native_reader import (
    PendingReader,
    SealedReader,
)
from game_market_intel.services.experiment_sealed_sources import _pages
from game_market_intel.services.experiment_source_review import Witness
from game_market_intel.services.experiment_steps import Document, _digest, subset
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)


def test_proposal_seal_and_restart_without_acquisition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    comparison, previous, plan = acquire()
    store, reviews = comparison.resolve(
        expected=comparison.key, deadline=plan.closes, synthetic=True
    )
    data = collect(plan)
    assert isinstance(data, Collection)
    history, _ = price_and_grants(data)
    trace = subset(previous.trace, 54)
    inherited = subset(previous.trace, 52, 53)
    old = replace(previous, trace=trace, receipt=trace.key, inherited=inherited)
    seal = digest("withdrawn registration")
    reg = Mock(dispatch_retry=seal, seal=digest("new registration"))
    reg.order.owner, reg.order.closes = plan.owner, plan.closes
    reg.comparison.receipt = inherited.key
    reg.effective_path.return_value = ()
    reg.acquisition_seconds = 180
    reg.comparison_seal_seconds = 180
    reg.seal_retry = None
    reg.third = None
    reg.targets = (Mock(), Mock(sample=uuid4()))
    earlier = Mock(seal=seal, targets=(Mock(), plan.target))
    prior = Mock(ticket=uuid4(), lane=2)
    doc = Document(
        ticket=prior.ticket,
        sample=trace.sample,
        prior=digest("previous strategy parent"),
        slot=54,
        binding=trace.receipts[0].scope,
        receipts=trace.key,
        captured=old.checked,
        data=Projected(reviews, None, None),
        context="0" * 64,
    )
    doc = doc.model_copy(update={"context": _digest(earlier, prior, doc)})
    t = old.checked + timedelta(seconds=10)
    until = t + timedelta(seconds=45)
    ticket = Mock(lane=2, ticket=uuid4(), opens=t, deadline=plan.closes, stopped=None)
    view = Mock()
    saved = Mock(plan=plan, report=old, sealed=old.checked)
    view.sources.order.lanes = (Mock(), Mock(retained=saved))
    pages = _pages(reg, view, ticket, (54, doc.pack()))
    assert pages == doc
    for change in (
        {"slot": 53},
        {"ticket": uuid4()},
        {"sample": uuid4()},
        {"prior": digest("foreign checkpoint")},
        {"binding": digest("wrong scope")},
        {"receipts": digest("different ledger")},
    ):
        with pytest.raises(PermissionError):
            _pages(reg, view, ticket, (54, doc.model_copy(update=change).pack()))
    with pytest.raises(PermissionError, match="Invalid retained review"):
        _pages(reg, view, ticket, (54, b"invalid synthetic body"))
    saved.report = replace(old, receipt=digest("wrong signed receipt"))
    with pytest.raises(PermissionError):
        _pages(reg, view, ticket, (54, doc.pack()))
    saved.report = old

    worker = Mock(ticket=ticket)
    b = worker.bridge
    b.registration = reg
    b.policy.synthetic, b.custody = True, None
    b.clock.return_value = t
    b.reference_gate.expected = view.observed
    b.reference_gate.approval = view.observed.key
    view.current.suffix.target = reg
    view.current.prior.now, view.current.prior.until = t, until
    view.observed.expires = worker.lease.until = until
    worker.native_receipts.return_value = worker.trace.return_value = trace.model_copy(
        update={"receipts": ()}
    )
    first = Mock(head=digest("first lane"))
    first.ticket.lane, first.ticket.stopped = 1, t
    second = Mock(ticket=ticket, head=digest("collection checkpoint"))
    worker.lease.head = second.head
    journal = Mock(
        ticket=ticket,
        head=second.head,
        references=ticket.references(reg),
        position=2,
        steps=(),
        checkpoints=(Mock(),),
    )
    setup = Mock(ticket=ticket.ticket, sample=reg.targets[1].sample)
    setup.history.synthetic = True
    setup.scopes = (comparison.descriptor.scope,)
    service = sources.Sources(setup, view, journal, (first.head,), (Mock(),), until)
    resources = Mock(synthetic=True, igdb_credentials=None)
    task = runner.Run(
        service,
        worker,
        Mock(slices=(first, second)),
        InlineResearchReportExecutor(),
        resources,
        Mock(),
    )
    lane = Mock(data=data, registration=reg)
    lane.prefix.pin = reg.comparison
    lane.prefix.trace = inherited
    lane.prefix.history.data = history
    lane.prefix.store.data = Projected(store, None, None)
    lane.prefix.reviews = pages
    root = Mock()
    materials = Mock()
    materials.plan.scopes = setup.scopes
    materials.plan.history, materials.plan.use = history.request, history.use
    result = Mock()
    result.reports = (*service.earlier, replace(old, checked=t))
    result.report = result.reports[-1]
    result.strategy.key = digest("reconstructed strategy")
    result.strategy.at, result.strategy.target_kind = t, "fresh"
    result.strategy.captured.histories = (Mock(snapshot=history),)
    proof = result.attestation.return_value = digest("signed strategy")
    joined = Mock(return_value=result)
    recorded = Mock(return_value=journal)
    submit = Mock()
    witness = Mock(return_value=None)
    charge = Mock(return_value="pending")
    # Isolate SQL, authorization issuance and the separately tested strategy
    # reducer. Use the real projection reader, proposal, seal and replay paths.
    monkeypatch.setattr(sources.Sources, "admit", Mock())
    monkeypatch.setattr(sources.Sources, "target", Mock(return_value=(lane, root)))
    monkeypatch.setattr(
        sources.Sources, "materials", Mock(return_value=(Mock(), materials))
    )
    monkeypatch.setattr(sources, "_join", joined)
    monkeypatch.setattr(runner, "confirmed", recorded)
    monkeypatch.setattr(runner, "submit", submit)
    monkeypatch.setattr(runner, "perform", charge)
    monkeypatch.setattr(Witness, "read", witness)
    monkeypatch.setattr(runner, "Confirmations", Mock())
    block = Mock(side_effect=AssertionError("No new acquisition"))
    monkeypatch.setattr(runner, "Acquisition", block)
    for flag in ("collect_only", "require_witness"):
        with pytest.raises(PermissionError):
            asyncio.run(task.step(**{flag: True}))
    assert asyncio.run(task.step()) == "wait"
    assert isinstance(joined.call_args.args[0], PendingReader)
    assert joined.call_args.args[6] == trace
    assert joined.call_args.args[5][0].reviews == reviews
    proposal = submit.call_args.args[-1]
    assert proposal.receipt == trace.key and proposal.scope == data.key
    signed = Witness(
        **proposal.model_dump(),
        inventory=digest("approved inventory"),
        proposed=t,
        approved=t,
    )
    witness.return_value = signed.model_copy(update={"approved": None})
    assert asyncio.run(task.step()) == "wait"
    witness.return_value = signed
    lane.decide.return_value = Checkpoint(
        "strategy", journal.head, proof, proof.encode("ascii")
    )
    mark, _ = service.propose(worker, journal.head, "strategy")
    saved_mark = Mock(
        ticket=ticket.ticket,
        prior=mark.head,
        evidence=proof,
        content=proof.encode("ascii"),
        kind="strategy",
        recorded=t,
    )
    sealed = Mock(
        ticket=ticket,
        head=digest("new strategy checkpoint"),
        checkpoints=(*journal.checkpoints, saved_mark),
        references=journal.references,
        position=2,
        steps=(),
    )
    recorded.return_value = sealed
    assert asyncio.run(task.step()) == "recorded"
    worker.seal_fresh.assert_called_once()
    submit.assert_called_once()
    charge.assert_not_called()

    worker.lease.head = second.head = sealed.head
    restarted = replace(task, sources=replace(service, journal=sealed))
    assert asyncio.run(restarted.step()) == "pending"
    assert isinstance(joined.call_args.args[0], SealedReader)
    charge.assert_called_once()
    worker.native_receipts.return_value = trace
    with pytest.raises(PermissionError, match="duplicated retained"):
        asyncio.run(restarted.step())
    worker.native_receipts.return_value = worker.trace.return_value
    limited = history.use.model_copy(update={"model_metrics": False})
    materials.plan.use = limited
    with pytest.raises(ValueError, match="Insufficient price history rights"):
        asyncio.run(restarted.step())
    materials.plan.use = history.use
    changed = history.model_copy(update={"use": limited})
    result.strategy.captured.histories = (Mock(snapshot=changed),)
    with pytest.raises(PermissionError, match="Unconfirmed comparison"):
        asyncio.run(restarted.step())
    submit.assert_called_once()
    charge.assert_called_once()
    block.assert_not_called()
    resources.transport_factory.assert_not_called()
