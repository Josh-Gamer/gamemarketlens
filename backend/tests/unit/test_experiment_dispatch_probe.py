"""SC155. Retained comparison endorsement with synthetic metadata only."""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
import test_experiment_dispatch_transfer as transfer

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.services.experiment_collection import Projected
from game_market_intel.services.experiment_source_review import Proposal, Witness
from game_market_intel.sources.itad_history_contract import HistorySnapshot
from game_market_intel.storage.postgresql import citation_recovery_catalog
from game_market_intel.storage.postgresql.dispatch_recovery_catalog import CONTRACT
from tools.experiment_source_probe import (
    RetainedReplay,
    SourceProbe,
    fence_lease_seconds,
)
from tools.experiment_source_review import endorse, inspect
from tools.experiment_source_timing import SourceObserver

pair = transfer.pair
candidates = transfer.candidates
case = transfer.case


@pytest.fixture(scope="module")
def probe(case: transfer.Case) -> SourceProbe:
    p = case.packet
    t = Ticket(
        lane=2,
        ticket=uuid4(),
        opens=p.order.opens,
        deadline=min(p.order.closes, p.order.opens + timedelta(minutes=9)),
        binding=digest("new binding"),
        stopped=None,
    )
    return SourceProbe(
        p,
        case.fresh,
        t,
        "strategy",
        digest("new collection mark"),
        2,
        digest("prior worker"),
        t.opens + timedelta(seconds=10),
        lookup_lease=True,
        catalog=CONTRACT,
        retained_scope=digest("old target"),
        retained_receipt=digest("four old pages"),
    )


def test_only_new_authority_and_zero_contacts(probe: SourceProbe) -> None:
    initial = replace(
        probe,
        phase="collection",
        generation=0,
        worker=None,
        head=probe.ticket.binding,
        retained_scope=None,
        retained_receipt=None,
    )
    for source in (initial, probe):
        observer = SourceObserver(
            0,
            0.319,
            source.scope,
            lambda _: None,
            lookup_retry=True,
            lookup_lease=True,
            cited_only=True,
            cold=1.5,
            receipt_seconds=1.2,
        )
        source.preflight(observer, catalog=CONTRACT)
        assert (
            fence_lease_seconds(
                probe=source, lane=2, count=source.positions, catalog=CONTRACT
            )
            == 180
        )
        for changed in (
            replace(observer, strategy=True),
            replace(observer, cited_only=False),
            replace(observer, reviews_only=True),
        ):
            with pytest.raises(PermissionError):
                source.preflight(changed, catalog=CONTRACT)
        with pytest.raises(PermissionError):
            replace(source, catalog=citation_recovery_catalog.CONTRACT)
    with pytest.raises(PermissionError):
        replace(probe, retained_receipt=None)
    with pytest.raises(PermissionError):
        replace(initial, retained_scope=probe.retained_scope)
    assert fence_lease_seconds(probe=None, lane=2, count=3, catalog=CONTRACT) == 60
    assert replace(probe, retained_scope=digest("other")).scope != probe.scope
    reader = transfer._connection()
    reader.execute.return_value.one_or_none.return_value = None
    assert initial.observe(reader) is None
    query, args = reader.execute.call_args.args
    assert "evaluation_citation_successors" in str(query)
    assert set(query.compile().params) == args.keys()
    assert probe.observe(reader) is None
    query, args = reader.execute.call_args.args
    assert set(query.compile().params) == args.keys()
    assert args["positions"] == 0 and "cursor" not in args
    assert "NOT EXISTS (SELECT FROM gmi.evaluation_comparison_tasks" in str(query)
    assert "NOT EXISTS (SELECT FROM gmi.source_turns" in str(query)
    assert "approval.accepted_tx<>signed_root.issued_tx" in str(query)
    with pytest.raises(PermissionError):
        probe.signal_pickup(
            reader, Mock(), accepted_generation=4, checked_until=probe.ticket.deadline
        )
    reader.scalar.assert_not_called()


def _data(probe: SourceProbe) -> tuple[Mock, tuple[object, ...], tuple[object, ...]]:
    t = probe.ticket
    assert probe.packet.citation and probe.retained_receipt
    root = Proposal.cited(probe.packet.citation, t.binding, t.opens)
    witness = Witness(
        **root.model_dump(),
        inventory=probe.packet.citation.inventory,
        proposed=t.opens + timedelta(seconds=1),
        approved=t.opens + timedelta(seconds=2),
    )
    recorded = t.opens + timedelta(seconds=3)
    replay = Mock(spec=RetainedReplay, root=witness)
    replay.journal.checkpoints = (Mock(recorded=recorded),)
    checked = probe.baseline + timedelta(seconds=15)
    offer = Proposal(
        prior=probe.head,
        checked=checked,
        scope=digest("new target"),
        receipt=probe.retained_receipt,
        review=digest("review"),
        proof=digest("proof"),
    )
    replay.verify.return_value = offer
    inventory = digest("old slot 54 checksum")
    row = (
        4,
        digest("new worker"),
        probe.baseline + timedelta(seconds=181),
        *offer.values(),
        inventory,
        checked,
        checked,
        [],
        [],
        checked + timedelta(seconds=1),
    )
    reference = (
        inventory,
        probe.retained_scope,
        probe.retained_receipt,
        witness.checked,
        witness.proposed,
        witness.approved,
        recorded,
    )
    return replay, row, reference


def test_replay_rejects_changed_group_before_using_paid_prefix(
    probe: SourceProbe,
) -> None:
    assert probe.retained_scope and probe.retained_receipt
    rebuild, _, _ = _data(probe)
    packet, ticket = probe.packet, probe.ticket
    assert packet.comparison
    mark = rebuild.journal.checkpoints[0]
    mark.ticket, mark.prior = ticket.ticket, ticket.binding
    mark.kind, mark.position, mark.seq = "collection", 0, 1
    mark.head, mark.evidence = probe.head, rebuild.root.proof
    mark.content = mark.evidence.encode("ascii")
    journal = Mock(
        ticket=ticket,
        references=packet.comparison.operations,
        checkpoints=(mark,),
        steps=(),
        position=2,
        head=probe.head,
    )
    plan, lane = Mock(), Mock(registration=packet)
    plan.history.synthetic = True
    prefix = lane.prefix
    prefix.pin = packet.comparison
    prefix.trace = plan.comparison_trace
    prefix.history.data = Mock(spec=HistorySnapshot)
    prefix.store.data = Mock(spec=Projected)
    pages = prefix.reviews
    pages.data = Mock(spec=Projected)
    pages.slot, pages.sample = 54, uuid4()
    pages.captured = ticket.opens - timedelta(minutes=1)
    pages.pack.return_value = b"changed"
    retained = Mock(collection=probe.retained_scope)
    retained.report.receipt = retained.report.trace.key = probe.retained_receipt
    retained.report.trace.sample = pages.sample
    lane.sources.order.lanes = (Mock(), Mock(retained=retained))
    lane.sources.live = (Mock(), Mock())
    replay = RetainedReplay(lane, plan, journal, rebuild.root, Mock(synthetic=True))
    with pytest.raises(PermissionError, match="Changed comparison projection"):
        replay.verify(
            packet,
            ticket,
            probe.head,
            probe.baseline,
            digest("old checksum"),
            probe.retained_scope,
            probe.retained_receipt,
        )
    mark.check.assert_called_once()
    retained.verify.assert_called_once()
    lane.original.assert_not_called()
    plan.comparisons.assert_not_called()


def test_compare_before_sign_and_confirm_from_fresh_snapshot(
    probe: SourceProbe,
) -> None:
    rebuild, row, reference = _data(probe)
    reader = transfer._connection()
    p = probe.packet
    reader.execute.return_value.one_or_none.side_effect = (row, reference, row)
    request = uuid4()
    mark, generation, worker, lease = probe.retained_review(
        reader, request=request, until=probe.ticket.deadline, rebuild=rebuild
    )
    assert mark.first == mark.expected.checked and mark.until == lease
    assert mark.expected.scope != mark.retained_scope == probe.retained_scope
    probe.match(reader, mark, generation, worker, lease)
    query, args = reader.execute.call_args_list[1].args
    assert set(query.compile().params) == args.keys()
    assert args["previous"] == p.dispatch_retry
    assert "stored.slot=54" in str(query) and "stored.content" not in str(query)
    assert "join_collapse_limit','1'" in str(reader.exec_driver_sql.call_args.args[0])
    actor = digest("Operator")
    result = (*mark.expected.values(), mark.projections, mark.projections)
    for approved in (False, True):
        fresh = transfer._connection()
        ack = (request, actor, True, True, True) if approved else (None,) * 5
        fresh.execute.return_value.one_or_none.side_effect = (
            reference,
            (*result, *ack),
        )
        assert inspect(fresh, p, mark, actor) is approved
        if not approved:
            operator = transfer._connection()
            operator.execute.return_value.scalar_one_or_none.return_value = True
            operator.exec_driver_sql.return_value.scalar_one.return_value = (
                mark.observed
            )
            endorse(operator, p, mark, observed=mark.observed, audit_until=mark.until)
            operator.execute.assert_called_once()
            assert "join_collapse_limit','1'" in str(
                operator.exec_driver_sql.call_args_list[0].args[0]
            )
    with pytest.raises(PermissionError):
        replace(mark, retained_scope=None).parameters(p)
    with pytest.raises(PermissionError):
        replace(mark, first=mark.first - timedelta(seconds=1)).parameters(p)


def test_inconsistent_receipts_or_new_dispatch_must_stop(probe: SourceProbe) -> None:
    replay, row, reference = _data(probe)

    def refused(current: tuple[object, ...], previous: tuple[object, ...]) -> None:
        reader = transfer._connection()
        reader.execute.return_value.one_or_none.side_effect = (current, previous)
        with pytest.raises((PermissionError, TimeoutError)):
            probe.retained_review(
                reader, request=uuid4(), until=probe.ticket.deadline, rebuild=replay
            )

    for i, value in (
        (0, probe.generation),
        (1, probe.worker),
        (2, probe.baseline + timedelta(seconds=120)),
        (4, probe.retained_scope),
        (5, digest("other")),
        (6, digest("wrong review")),
        (7, digest("wrong proof")),
        (8, digest("wrong checksum")),
        (10, probe.baseline),
        (11, [54]),
        (12, [54]),
        (13, probe.baseline + timedelta(seconds=150)),
    ):
        refused((*row[:i], value, *row[i + 1 :]), reference)
    for i in range(len(reference)):
        refused(
            row,
            (*reference[:i], digest("different historical pin"), *reference[i + 1 :]),
        )
