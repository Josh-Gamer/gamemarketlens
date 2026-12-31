"""SC154 source observation. Synthetic grants, time and Owner rows only."""

from dataclasses import replace
from datetime import datetime, timedelta
from threading import Event
from unittest.mock import Mock
from uuid import uuid4

import pytest
import test_experiment_citation_transfer as transfer
from sqlalchemy import Connection
from test_experiment_bound_timing import SETUP, _bound

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.storage.postgresql import comparison_resume_catalog
from game_market_intel.storage.postgresql.citation_handoff import EFFECTIVE
from game_market_intel.storage.postgresql.citation_recovery_catalog import CONTRACT
from tools.experiment_source_probe import SourceProbe, fence_lease_seconds
from tools.experiment_source_review import inspect
from tools.experiment_source_timing import SourceInvitation

pair = transfer.pair
candidates = transfer.candidates
OLD = comparison_resume_catalog.CONTRACT


def _probe(
    case: transfer.Candidates, *, recovery: bool, comparison: bool
) -> SourceProbe:
    old, previous, current, fresh = case
    packet, grant = (current, fresh) if recovery else (old, previous)
    opens = packet.order.opens
    ticket = Ticket(
        lane=2,
        ticket=uuid4(),
        opens=opens,
        deadline=min(packet.order.closes, opens + timedelta(minutes=9)),
        binding=digest("second ticket"),
        stopped=None,
    )
    return SourceProbe(
        packet,
        grant,
        ticket,
        "strategy" if comparison else "collection",
        digest("collection head") if comparison else ticket.binding,
        2 if comparison else 0,
        digest("previous worker") if comparison else None,
        opens + timedelta(seconds=5),
        lookup_lease=True,
        catalog=CONTRACT if recovery else OLD,
    )


@pytest.mark.parametrize("comparison", [False, True])
def test_measured_profile_cannot_cross_phase_or_catalog(
    candidates: transfer.Candidates, comparison: bool
) -> None:
    probe = _probe(candidates, recovery=True, comparison=comparison)
    old = _probe(candidates, recovery=False, comparison=comparison)
    observer = replace(_bound(comparison), scope=probe.scope)
    normal = replace(observer, cold=None, receipt_seconds=None, cited_only=False)
    assert probe.preflight(observer, catalog=CONTRACT) is probe
    assert old.preflight(replace(normal, scope=old.scope), catalog=OLD) is old
    for invalid in (
        normal,
        replace(observer, cold=None),
        replace(observer, receipt_seconds=None),
        replace(observer, cited_only=comparison),
        replace(observer, reviews_only=not comparison),
        replace(observer, lookup_lease=False),
    ):
        with pytest.raises(PermissionError):
            probe.preflight(invalid, catalog=CONTRACT)
    with pytest.raises(PermissionError):
        old.preflight(replace(observer, scope=old.scope), catalog=OLD)
    with pytest.raises(PermissionError):
        replace(probe, catalog=OLD)
    with pytest.raises(PermissionError):
        replace(old, catalog=CONTRACT)
    count = 2 if comparison else 0
    limit = fence_lease_seconds(probe=probe, lane=2, count=count, catalog=CONTRACT)
    assert limit == observer.worker_seconds == 180
    assert fence_lease_seconds(probe=None, lane=2, count=3, catalog=CONTRACT) == 60
    with pytest.raises(PermissionError):
        fence_lease_seconds(probe=probe, lane=2, count=count, catalog=OLD)


@pytest.mark.parametrize("recovery,generation", [(False, 1), (True, 1), (True, 2)])
def test_poll_match_and_readback_resolve_the_same_citation(
    candidates: transfer.Candidates, recovery: bool, generation: int
) -> None:
    probe = _probe(candidates, recovery=recovery, comparison=False)
    item = probe.packet.citation
    assert item
    reader = Mock(spec=Connection)
    reader.in_transaction.return_value = True
    reader.in_nested_transaction.return_value = False
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    result = reader.execute.return_value.one_or_none
    result.return_value = None
    assert probe.observe(reader) is None
    poll, params = reader.execute.call_args.args
    assert (EFFECTIVE in str(poll)) is recovery
    assert ("u.generation<>l.fence" in str(poll)) is recovery
    assert set(poll.compile().params) == params.keys()
    assert "NOT EXISTS (SELECT FROM gmi.evaluation_source_calls" in str(poll)

    closed = (
        item.prior,
        item.checked,
        item.scope,
        item.receipt,
        item.review,
        item.proof,
        item.inventory,
        list(item.checksums),
    )
    checked = probe.baseline + timedelta(seconds=10 + 190 * (generation - 1))
    observed = checked + timedelta(seconds=2)
    lease = checked + timedelta(seconds=177)
    worker = digest(["worker", generation])
    active: tuple[object, ...] = (
        generation,
        worker,
        lease,
        checked,
        *closed[2:7],
        checked,
        checked,
        [],
        [],
        observed,
    )
    result.side_effect = [closed, active, active]
    review, epoch, agent, stop = probe.cited_review(
        reader, request=uuid4(), until=probe.ticket.deadline
    )
    assert review.first == review.expected.checked == checked
    assert (epoch, agent, stop) == (generation, worker, lease)
    probe.match(reader, review, epoch, agent, stop)
    assert reader.execute.call_args.args[0] is poll
    actor = digest("operator")
    record = (
        *review.expected.values(),
        item.inventory,
        item.inventory,
        review.request,
        actor,
        True,
        True,
        True,
    )
    result.side_effect = [closed, record]
    assert inspect(reader, probe.packet, review, actor)
    sql, args = reader.execute.call_args.args
    assert (EFFECTIVE in str(sql)) is recovery
    assert ("l.fence=u.generation" in str(sql)) is recovery
    assert ("y.prior IS NOT NULL OR NOT EXISTS" in str(sql)) is recovery
    assert ("evaluation_citation_checks WHERE request=:request" in str(sql)) is recovery
    assert args["request"] == review.request
    assert args["first"] == checked and args["cited"] == item.inventory
    assert all(".content" not in str(c.args[0]) for c in reader.execute.call_args_list)
    for stale in (None, (checked - timedelta(seconds=190), *record[1:])):
        result.side_effect = [closed, stale]
        with pytest.raises(PermissionError, match="Different proposed"):
            inspect(reader, probe.packet, review, actor)


@pytest.mark.parametrize("tag", [-8, 8])
def test_comparison_pickup_uses_the_measured_four_page_invitation(
    candidates: transfer.Candidates, tag: int
) -> None:
    probe = _probe(candidates, recovery=True, comparison=True)
    observer = replace(_bound(True), scope=probe.scope)
    probe.preflight(observer, catalog=CONTRACT)
    now = probe.baseline + timedelta(seconds=33)
    timing = observer.schedule(
        tick=SETUP,
        now=now,
        deadline=probe.ticket.deadline,
        authorized_until=now + timedelta(seconds=99.5 - SETUP),
    )
    invitation = SourceInvitation(
        probe.scope, tag, timing, Event(), lambda: None, SETUP
    )
    invitation.claim(probe.scope)
    operator = Mock(spec=Connection)
    operator.in_nested_transaction.return_value = False
    info = operator.connection.driver_connection.info
    info.backend_pid = -tag
    operator.execute.return_value.one.return_value = (8, now)
    operator.execute.return_value.scalar_one.return_value = now
    operator.scalar.return_value = True
    until = now + timedelta(seconds=9)
    with pytest.raises(PermissionError):
        probe.signal_pickup(
            operator,
            invitation,
            accepted_generation=probe.generation,
            checked_until=until,
        )
    operator.scalar.assert_not_called()

    def pickup() -> datetime:
        return probe.signal_pickup(
            operator,
            invitation,
            accepted_generation=probe.generation + 1,
            checked_until=until,
        )

    for invalid in (tag, 0, True, None, 1 << 31):
        info.backend_pid = invalid
        with pytest.raises(PermissionError, match="independent Operator connection"):
            pickup()
    # The SQL PID may equal the observer's driver tag. The two tags must differ.
    info.backend_pid = -tag
    operator.execute.return_value.one.return_value = (-8, now)
    with pytest.raises(PermissionError, match="Operator clock"):
        pickup()
    operator.scalar.assert_not_called()
    operator.execute.return_value.one.return_value = (8, now)
    stop = pickup()
    assert stop == min(until, timing.trigger_before)
    operator.scalar.assert_called_once()
    params = operator.scalar.call_args.args[1]
    assert params["trigger"] == stop and params["task"] == probe.ticket.ticket
    assert params["generation"] == probe.generation + 1

    reader = Mock(spec=Connection)
    reader.in_nested_transaction.return_value = False
    reader.execute.return_value.one_or_none.return_value = None
    assert probe.observe(reader) is None
    query, args = reader.execute.call_args.args
    assert args["cursor"] == params["request"] and args["positions"] == 0
    assert "a.resume_epoch=l.fence AND d.generation=l.fence-1" in str(query)
    assert EFFECTIVE not in str(query)
