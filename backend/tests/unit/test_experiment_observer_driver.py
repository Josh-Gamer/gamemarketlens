"""Synthetic inputs and isolation boundary, separate from the PG exercise."""

from contextlib import nullcontext
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
from experiment_observer_driver import _Isolated, _resources, driver
from experiment_observer_worker import Scenario, make_archive, make_scenario
from test_experiment_comparison_transfer import _book
from test_experiment_lookup_retry import _retry
from test_experiment_progress import Storage

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Attempt,
    Trace,
)
from game_market_intel.services.experiment_native_capacity import inventory
from game_market_intel.services.experiment_projection_citation import require_group
from game_market_intel.services.experiment_sealed_sources import documents
from game_market_intel.services.experiment_source_review import Proposal
from game_market_intel.storage.postgresql.evaluation_store import EvaluationStore

_DB = "gmi_g16w_000000000001"
_BASE = datetime(2026, 12, 23, 7, 30, tzinfo=UTC)


def test_real_clock_synthetic_inventory_and_fresh_closed_binding() -> None:
    case = make_scenario(_BASE)
    packet = case.packet
    assert packet.continuation and packet.continuation.lookup_retry
    retry = packet.continuation.lookup_retry
    assert retry.observer and retry.permit == case.permits[13]
    assert tuple(row.slot for row in case.positions) == tuple(range(1, 24))
    assert tuple(row.slot for row in case.failures) == (12, 19)
    assert len(case.sources.live[1].permits) == 22
    assert len(case.sources.order.lanes[1].remaining()) == 14
    assert packet.order.closes == _BASE + timedelta(hours=9)
    stopped = case.stopped(_BASE + timedelta(minutes=2))
    ticket = stopped.second(_BASE + timedelta(minutes=3))
    assert ticket.binding != case.second(ticket.opens).binding
    assert ticket.deadline == ticket.opens + timedelta(hours=3)
    late = stopped.second(_BASE + timedelta(hours=5))
    assert late.deadline == _BASE + timedelta(hours=6)
    with pytest.raises(PermissionError, match="interval"):
        stopped.second(late.deadline)
    with pytest.raises(ValueError, match="inventory"):
        make_scenario(_BASE, retry=retry)
    with pytest.raises(ValueError, match="lookup"):
        make_scenario(_BASE, retry=retry, permits=case.permits[::-1])

    assert packet.continuation.sealed
    external = case.with_history(
        trial=uuid4(),
        retry=retry,
        permits=case.permits,
        sealed=packet.continuation.sealed,
        prior=packet.continuation,
    )
    assert external.report == case.report
    assert external.packet.seal != packet.seal
    assert external.packet.trial != packet.trial
    assert external.packet.budget == packet.budget
    assert external.authority.transfer
    with pytest.raises(PermissionError):
        external.with_decision(case.authority.expected, external.authority.transfer)
    assert (
        external.with_decision(
            external.authority.expected, external.authority.transfer
        ).authority
        == external.authority
    )

    factory = Mock()

    task = driver(
        stopped,
        dbname=_DB,
        factory=factory,
        authorize=Mock(),
        permit=Mock(),
        release=lambda: packet.deployment,
        clock=lambda: ticket.opens,
    )
    assert task.bridge.policy.synthetic
    assert not task.wires
    with pytest.raises(PermissionError, match="Different synthetic source worker"):
        task.start(ticket.model_copy(update={"ticket": uuid4()}))
    factory.assert_not_called()


def test_cited_uses_old_projections_and_only_six_new_contacts() -> None:
    before = _BASE - timedelta(minutes=5)
    case = make_scenario(_BASE)
    retry = _retry(case.permits[:14])
    archive = make_archive(
        case,
        at=before,
        retry=retry,
        sample=uuid4(),
        ticket=uuid4(),
        study=uuid4(),
        approval=digest("old plan"),
        prior_head=digest("old first sealed head"),
    )
    old = archive.original
    receipts = tuple(
        row.model_copy(
            update={
                "permit": uuid4(),
                "issued": before + timedelta(seconds=i),
                "observed": before + timedelta(seconds=i, milliseconds=310),
            }
        )
        for i, row in enumerate(old.trace.receipts)
    )
    measured = old.trace.model_copy(update={"receipts": receipts})
    assert measured.key != old.trace.key
    final = archive.with_trace(
        measured,
        prior_seal=old.packet.seal,
        checked=before + timedelta(seconds=9),
        proposed=before + timedelta(seconds=10),
        stopped=before + timedelta(minutes=1),
    )
    verified = final.original.inspect(final.rows)
    assert verified.verified and verified.reason == "verified_unsigned"
    assert final.original.ticket.binding == old.ticket.binding
    assert final.original.proposal.approved is None
    assert final.original.proposal.proof != old.proposal.proof
    assert final.permits == (*case.permits[:14], *(r.permit for r in receipts))
    link = case.packet.continuation
    assert link and link.sealed
    current = case.with_history(
        trial=case.packet.trial,
        sealed=link.sealed,
        permits=final.permits,
        retry=final.retry,
        original_trace=measured,
    )
    p, t = current.packet, current.ticket
    item = p.citation
    assert item and item.cutoff == verified.cutoff == receipts[-1].observed
    assert current.plan.original_trace == measured
    assert current.report == case.report and current.packet.budget == case.packet.budget
    assert current.positions == case.positions and current.failures == case.failures
    assert p.effective_path(2) == tuple(range(52, 58))
    assert len(case.packet.effective_path(2)) == 14
    prior, fresh = current.sources.order.lanes
    assert not prior.remaining() and fresh.normal_ceiling == 28 and fresh.issued == 22
    assert tuple(c.provider for c in fresh.remaining()) == ("itad",) + ("steam",) * 5
    assert current.sources.order.reserve == case.sources.order.reserve
    factory = Mock()
    d = driver(
        current,
        dbname=_DB,
        factory=factory,
        authorize=Mock(),
        permit=Mock(),
        release=lambda: p.deployment,
        clock=lambda: t.opens,
    )
    invitation = d.collection_probe(t)
    assert invitation.head == t.binding and invitation.positions == 0
    collection = _resources(current, False, d.wires, t.opens)
    assert collection.transport_factory is not None
    with pytest.raises(PermissionError, match="cited collection"):
        collection.transport_factory("steam_store")
    assert not d.wires
    factory.assert_not_called()

    # The original unsigned proposal cannot be used as the current checkpoint.
    offer = Proposal.cited(item, t.binding, t.opens)
    assert offer.prior != item.prior and offer.proof == item.proof
    storage = Storage(p.order, 2, t.binding, registration=p)
    storage.ticket = t
    storage.now = t.opens
    storage.append("collection", 0, item.proof.encode("ascii"), item.proof)
    (entry,) = storage.recover().checkpoints
    empty = Trace(
        version="paired-source-receipts-v1",
        owner=p.order.owner,
        study=p.order.rules.study,
        sample=p.targets[1].sample,
        approval=p.order.approval,
        receipts=(),
    )
    rows = tuple((r.slot, r.content) for r in final.rows)
    cited = documents(p, t, entry, empty, rows)
    assert tuple(d.slot for d in cited) == (42, 43, 47)
    for doc in cited:
        require_group(doc, measured, item.cutoff)
    with pytest.raises(PermissionError):
        documents(p, t, entry, measured, rows)
    with pytest.raises(PermissionError):
        documents(p, t, entry, empty, tuple(reversed(rows)))
    with pytest.raises(PermissionError):
        documents(p, t, entry, empty, tuple((r.slot, r.content) for r in archive.rows))
    with pytest.raises(ValueError, match="original trace"):
        case.with_history(
            trial=p.trial, sealed=link.sealed, permits=final.permits, retry=final.retry
        )
    with pytest.raises(PermissionError, match="historical collection"):
        case.with_history(
            trial=p.trial,
            sealed=link.sealed,
            permits=final.permits,
            retry=final.retry,
            original_trace=old.trace,
        )
    with pytest.raises(ValueError, match="synthetic trace"):
        archive.with_trace(measured.model_copy(update={"sample": uuid4()}))


def test_paid_prefix_uses_original_ledger_and_only_four_contacts() -> None:
    case = make_scenario(_BASE)
    link = case.packet.continuation
    assert link and link.sealed
    archive = make_archive(
        case, at=_BASE - timedelta(minutes=5), retry=_retry(case.permits[:14])
    )
    old = case.with_history(
        trial=case.packet.trial,
        retry=archive.retry,
        permits=archive.permits,
        sealed=link.sealed,
        original_trace=archive.original.trace,
    )
    p, chain = old.packet, old.authority.transfer
    assert p.citation and chain and archive.retry.observer
    pin, _, _ = _book(p, old.authority, archive.retry.history)
    old = replace(old, plan=old.plan.model_copy(update={"ticket": pin.ticket}))
    fresh = make_scenario(_BASE + timedelta(minutes=10), owner=p.order.owner)
    trace = Trace(
        version="paired-source-receipts-v1",
        owner=p.order.owner,
        study=p.order.rules.study,
        sample=pin.sample,
        approval=p.order.approval,
        receipts=tuple(
            Attempt(
                call=call,
                permit=pin.permits[i],
                scope=digest(["binding", i]),
                issued=pin.completed + timedelta(seconds=i),
                observed=pin.completed + timedelta(seconds=i + 1),
                status=200,
                received=100,
                complete=True,
                cost_nano=0,
            )
            for i, call in enumerate(contacts((52, 53)))
        ),
    )
    assert trace.key == pin.receipt
    end = fresh.packet.order.closes
    pin = pin.model_copy(update={"until": end})
    permits = (*old.permits, *pin.permits)
    citation = p.citation.model_copy(update={"until": end})
    observer = archive.retry.observer.model_copy(update={"citation": citation})
    retry = archive.retry.model_copy(
        update={
            "observer": observer,
            "comparison": pin,
            "history": inventory(frozenset(permits)),
        }
    )
    approved = replace(
        chain, observer_approval=old.authority.approval, history=digest("new basis")
    )

    def bind(previous: Scenario, paid: Trace) -> Scenario:
        assert link and link.sealed
        return fresh.with_history(
            trial=p.trial,
            prior=p.continuation,
            retry=retry,
            permits=permits,
            sealed=link.sealed,
            transfer=approved,
            original_trace=archive.original.trace,
            comparison_trace=paid,
            previous_case=previous,
        )

    resumed = bind(old, trace)
    assert resumed.packet.effective_path(2) == (54, 55, 56, 57)
    assert resumed.packet.comparison == pin
    assert resumed.plan.comparison_trace == trace
    assert resumed.ticket.references(resumed.packet) == pin.operations
    assert resumed.report.trace == old.report.trace
    assert resumed.positions == old.positions and resumed.failures == old.failures
    assert resumed.sources.live[1].permits == frozenset(permits)
    assert len(resumed.sources.live[1].permits) == 24
    assert old.packet.order.closes != resumed.packet.order.closes
    assert old.packet.effective_path(2) == tuple(range(52, 58))
    with pytest.raises(ValueError, match="predecessor"):
        bind(old, trace.model_copy(update={"sample": uuid4()}))
    with pytest.raises(ValueError, match="predecessor"):
        bind(case, trace)


def test_retained_strategy_has_no_new_calls_only_on_the_bound_empty_route() -> None:
    from experiment_observer_run import _trace

    packet = make_scenario(_BASE).packet
    probe = Mock(_retained=True, positions=(1, 2))
    probe.packet.order = packet.order
    probe.packet.targets = packet.targets
    probe.packet.effective_path.return_value = ()
    c = Mock()
    rows = c.execute.return_value.mappings.return_value.all
    rows.return_value = []
    trace = _trace(c, probe)
    assert trace.receipts == () and trace.sample == packet.targets[1].sample
    assert trace.owner == packet.order.owner and trace.approval == packet.order.approval
    rows.return_value = [{"slot": 54}]
    with pytest.raises(PermissionError, match="physical receipt"):
        _trace(c, probe)
    probe.packet.effective_path.return_value = (54,)
    with pytest.raises(PermissionError, match="new source path"):
        _trace(c, probe)
    rows.return_value = []
    probe.packet.effective_path.return_value = ()
    probe._retained = False
    with pytest.raises(ValueError, match="physical source slots"):
        _trace(c, probe)


def test_two_retained_lanes_keep_all_spent_calls_and_recovery_margin() -> None:
    from experiment_observer_worker import _interrupted
    from test_experiment_native_capacity import contacts as amounts
    from test_experiment_native_strategy import record, review

    from game_market_intel.research_reports.quality_pair.experiment_recovery import (
        Contacts,
    )
    from game_market_intel.services import experiment_native_capacity as cap

    case = make_scenario(_BASE)
    old = make_scenario(_BASE - timedelta(minutes=2), owner=case.packet.order.owner)
    order = old.sources.order
    plan = old.sources.live[1].plan
    lane = order.lanes[1]
    cutoff = plan.opens - timedelta(minutes=1)
    checked = plan.opens + timedelta(seconds=1)
    screen = review(plan, cutoff, checked)
    app = screen.directory.entries[0].steam
    # Only the shape of the first lane's six calls is shared. Bind the
    # two paid prefix receipts and four review pages to separate histories.
    prior = old.report.trace.model_copy(
        update={
            "study": uuid4(),
            "sample": uuid4(),
            "receipts": tuple(
                row.model_copy(
                    update={"permit": uuid4(), "issued": cutoff, "observed": cutoff}
                )
                for row in old.report.trace.receipts[:2]
            ),
        }
    )
    pages = Trace(
        version="paired-source-receipts-v1",
        owner=plan.owner,
        study=plan.study,
        sample=plan.target.sample,
        approval=plan.approval,
        receipts=tuple(
            row.model_copy(
                update={
                    "permit": uuid4(),
                    "scope": cap.binding(order, lane, app, row.call, screen.reviewed),
                    "issued": checked,
                    "observed": checked,
                }
            )
            for row in old.report.trace.receipts[2:]
        ),
    )
    saved = cap.SealedSources(
        allocation=order.key,
        plan=plan,
        report=replace(record(screen, pages, checked), inherited=prior),
        sealed=checked,
        collection=digest("closed strategy"),
    )
    paid = tuple(r.permit for r in prior.receipts)
    retry = Mock(
        comparison=Mock(receipt=prior.key, permits=paid),
        permit=case.permits[13],
        dispatch_retry=old.packet.seal,
    )
    retry.observer.history = inventory(frozenset(case.permits[:14]))
    retry.observer.citation.cutoff = cutoff
    permits = (*case.permits, *paid, *(r.permit for r in pages.receipts))
    source = _interrupted(case.sources, permits, retry, saved)
    active = source.order
    assert [x.prior.business for x in active.lanes] == [32, 28]
    assert all(not x.remaining() for x in active.lanes)
    assert active.reserve == case.sources.order.reserve
    assert active.reserve.contacts.business == 32
    assert active.previous == amounts(20, 60, 6)
    assert active.maximum == amounts(7, 92, 6)

    def quote(order: cap.Allocation) -> Contacts:
        return cap.budget(order, source.live, approved=order.key, ledger=source.ledger)

    assert quote(active) == active.maximum
    with pytest.raises(ValueError, match="Incomplete provider path"):
        quote(active.model_copy(update={"previous": amounts(20, 59, 6)}))
    with pytest.raises(ValueError, match="Incomplete provider path"):
        quote(active.model_copy(update={"maximum": amounts(7, 86, 6)}))


@pytest.mark.parametrize("observed", [None, False, 1])
def test_isolation_is_mandatory_for_each_transaction(observed: object) -> None:
    owner = uuid4()
    session = Mock()
    tx = Mock()
    tx.evaluation = EvaluationStore(session, owner, Mock())
    factory = Mock(side_effect=lambda who: nullcontext(tx))
    for invalid in ("", "gmi", _DB + "f", _DB.upper()):
        with pytest.raises(PermissionError, match="synthetic"):
            _Isolated(factory, invalid)
    factory.assert_not_called()
    checked = _Isolated(factory, _DB)
    session.execute.return_value.scalar_one.side_effect = (True, observed)
    with checked(owner) as valid:
        assert valid is tx
    with pytest.raises(PermissionError, match="Isolated database"):
        with checked(owner):
            pytest.fail("Unverified database admitted.")
    assert session.execute.call_count == 2
    tx.commit.assert_not_called()


def test_independent_poll_does_not_acquire_the_workers_session_lock() -> None:
    from tools.verification.comparison_restart import observe_pending

    b = Mock(repair=None)
    b.policy.synthetic = True
    b.authorize.side_effect = AssertionError("second business lock")
    observe_pending(b)
    b.authorize.assert_not_called()
    b.permit.assert_called_once_with()
    b.approval.check.assert_called_once_with(
        b.registration, b.clock.return_value, b.release.return_value
    )
    b.policy.check_execution.assert_called_once_with()
    b.permit.side_effect = PermissionError("revoked")
    with pytest.raises(PermissionError, match="revoked"):
        observe_pending(b)
    b.permit = None
    with pytest.raises(PermissionError, match="scope"):
        observe_pending(b)
    b.permit = Mock()
    b.policy.synthetic = False
    with pytest.raises(PermissionError, match="scope"):
        observe_pending(b)
    b.policy.synthetic = True
    b.repair = Mock()
    with pytest.raises(PermissionError, match="scope"):
        observe_pending(b)
    b.permit.assert_not_called()
