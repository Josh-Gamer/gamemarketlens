"""Two independent reads must describe the same work, even at equal expiry."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest
import test_experiment_pair_operator as prior
from sqlalchemy import Connection
from test_experiment_lookup_operator import _successor
from test_experiment_lookup_retry import _retry
from test_experiment_observer_retry import _observer

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    ProjectionCitation,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    TURNS,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.services.experiment_source_review import Phase, Proposal
from game_market_intel.storage.postgresql import observer_retry_catalog
from game_market_intel.storage.postgresql.source_lease_catalog import CONTRACT
from tools.experiment_reference_operator import Evidence
from tools.experiment_source_probe import SourceProbe
from tools.experiment_source_review import Review, cited_inventory, endorse, inspect
from tools.experiment_source_timing import SourceObserver
from tools.experiment_transfer import Transfer

if TYPE_CHECKING:
    from test_experiment_prefix_decision import _case, _decision
else:
    from tests.unit.test_experiment_prefix_decision import _case, _decision


def baseline(patch: pytest.MonkeyPatch, phase: Phase) -> SourceProbe:
    case = _case(patch)
    pin = _decision(case, uuid4())
    original = case[2].suffix.target
    link = original.continuation
    assert link is not None
    packet = original.model_copy(
        update={"continuation": link.model_copy(update={"acquisition_seconds": 180})}
    )
    pin = pin.model_copy(update={"seal": packet.seal})
    authority = Evidence(
        pin, pin.key, packet.trial, Transfer(uuid4(), digest("prior history"))
    )
    ticket = Ticket(
        lane=2,
        ticket=uuid4(),
        opens=packet.order.opens,
        deadline=packet.order.opens + timedelta(hours=1),
        binding=digest("new"),
        stopped=None,
    )
    initial = phase == "collection"
    return SourceProbe(
        packet,
        authority,
        ticket,
        phase,
        ticket.binding if initial else digest("response two"),
        0 if initial else 7,
        None if initial else digest("previous worker"),
        ticket.opens + timedelta(seconds=1 if initial else 301),
    )


@pytest.mark.parametrize("phase", ["collection", "strategy"])
def test_new_connection_matches_rebuilt_proposal(
    monkeypatch: pytest.MonkeyPatch, phase: Phase
) -> None:
    probe = baseline(monkeypatch, phase)
    # Neither an earlier 180s acquisition clock nor an explicit version
    # alone is a new lookup lease. Retain all earlier metadata checks.
    with pytest.raises(PermissionError):
        replace(probe, lookup_lease=True, catalog=CONTRACT)
    with pytest.raises(PermissionError):
        replace(probe, catalog=CONTRACT)
    with pytest.raises(PermissionError):
        replace(probe, lookup_lease=True)
    link = probe.packet.continuation
    assert link is not None
    path = [i for i in link.paths[1] if (i < HISTORY) == (phase == "collection")]
    docs = [i for i, _, _ in TURNS if i in path]
    worker = digest("worker")
    start = probe.baseline + timedelta(seconds=12)
    checked = start + timedelta(seconds=23)
    lease = checked + timedelta(seconds=113)
    read = checked + timedelta(seconds=5)
    generation = probe.generation + len(docs) + 1
    offer = Proposal(
        prior=probe.head,
        checked=checked,
        scope=digest("source approval"),
        receipt=digest("all observed positions"),
        review=digest("review"),
        proof=digest("proof"),
    )
    inventory = digest("this phase only")
    reviewed = Review(
        probe.authority,
        probe.ticket,
        phase,
        uuid4(),
        offer,
        inventory,
        start,
        read,
        lease,
    )
    reader = Mock(spec=Connection)
    reader.in_nested_transaction.return_value = False
    result = reader.execute.return_value.one_or_none
    result.return_value = None
    assert probe.observe(reader) is None
    row = (
        generation,
        worker,
        lease,
        *offer.values(),
        inventory,
        checked,
        start,
        path,
        docs,
        read,
    )
    result.return_value = row
    first = probe.observe(reader)
    assert first
    result.return_value = (*row[:-1], read + timedelta(seconds=3))
    second = probe.observe(reader)
    assert second and first.binding == second.binding
    assert second.point.observed > first.point.observed
    probe.match(reader, reviewed, generation, worker, lease)
    for index, change in (
        (0, generation + 1),
        (1, digest("replacement worker")),
        (2, lease + timedelta(seconds=1)),
        (3, checked - timedelta(seconds=1)),
        (4, digest("another scope")),
        (5, digest("another receipt")),
        (6, digest("another review")),
        (7, digest("another proof")),
        (8, digest("old inventory")),
        (10, start - timedelta(seconds=1)),
        (11, path[:-1]),
        (12, docs[::-1]),
        (13, lease),
    ):
        result.return_value = (*row[:index], change, *row[index + 1 :])
        with pytest.raises(PermissionError):
            probe.match(reader, reviewed, generation, worker, lease)
    result.return_value = row
    with pytest.raises(PermissionError):
        replace(probe, phase="strategy" if phase == "collection" else "collection")
    with pytest.raises(PermissionError):
        replace(probe, ticket=probe.ticket.model_copy(update={"stopped": read}))
    with pytest.raises(PermissionError):
        probe.match(reader, replace(reviewed, first=read), generation, worker, lease)
    reader.in_nested_transaction.return_value = True
    with pytest.raises(PermissionError, match="Missing independent"):
        probe.observe(reader)


pair = prior.pair


def _citation(pair: prior.Example) -> SourceProbe:
    permits = tuple(uuid4() for _ in range(22))
    lookup = _retry(permits[:14])
    previous, approval = _successor(pair, lookup)
    retry = _observer(lookup, permits, previous.seal, previous.targets[1].sample)
    old = retry.observer
    assert old
    pins = digest("store"), digest("reviews"), digest("price")
    raw = f"42/{pins[0]},43/{pins[1]},47/{pins[2]}"
    item = ProjectionCitation(
        version="closed-projection-v1",
        scope=digest("closed scope"),
        receipt=digest("eight prior calls"),
        review=digest("closed review"),
        proof=old.proposal,
        inventory=sha256(raw.encode("ascii")).hexdigest(),
        prior=digest("closed binding"),
        check=digest("independent inspection"),
        checksums=pins,
        checked=previous.order.opens - timedelta(hours=1),
        cutoff=previous.order.opens - timedelta(hours=1, seconds=1),
        until=previous.order.closes,
    )
    old = old.model_copy(update={"citation": item})
    packet, authority = _successor(
        pair,
        retry.model_copy(update={"observer": old}),
        lookup_approval=approval.approval,
    )
    ticket = Ticket(
        lane=2,
        ticket=uuid4(),
        opens=packet.order.opens,
        deadline=min(packet.order.closes, packet.order.opens + timedelta(minutes=9)),
        binding=digest("fresh ticket"),
        stopped=None,
    )
    return SourceProbe(
        packet,
        authority,
        ticket,
        "collection",
        ticket.binding,
        0,
        None,
        ticket.opens + timedelta(seconds=1),
        lookup_lease=True,
        catalog=observer_retry_catalog.CONTRACT,
    )


def test_citation_rechecks_each_digest_on_current_lease(pair: prior.Example) -> None:
    probe = _citation(pair)
    packet = probe.packet
    item = packet.citation
    assert item and packet.effective_path(2) == tuple(range(52, 58))
    observer = SourceObserver(
        0, 0.319, probe.scope, lambda _: None, lookup_retry=True, lookup_lease=True
    )
    probe.preflight(observer, catalog=observer_retry_catalog.CONTRACT)
    with pytest.raises(PermissionError):
        probe.preflight(
            replace(observer, lookup_lease=False),
            catalog=observer_retry_catalog.CONTRACT,
        )
    stamp = probe.baseline + timedelta(seconds=20)
    observed = stamp + timedelta(seconds=2)
    lease = probe.baseline + timedelta(seconds=182)
    worker = digest("new worker")
    old = (
        item.prior,
        item.checked,
        item.scope,
        item.receipt,
        item.review,
        item.proof,
        item.inventory,
        list(item.checksums),
    )
    row: tuple[object, ...] = (
        1,
        worker,
        lease,
        stamp,
        *old[2:7],
        stamp,
        stamp,
        [],
        [],
        observed,
    )
    reader = Mock(spec=Connection)
    reader.in_transaction.return_value = True
    reader.in_nested_transaction.return_value = False
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    query = reader.execute.return_value.one_or_none
    query.side_effect = [row, old, row, row]
    point = probe.observe(reader)
    assert point and point.point.first == stamp
    request = uuid4()
    review, generation, agent, expires = probe.cited_review(
        reader, request=request, until=probe.ticket.deadline
    )
    assert review.expected.prior == probe.head != item.prior
    assert review.expected.checked == review.first == stamp > item.checked
    assert review.until == expires == lease
    assert (generation, agent) == (1, worker)
    probe.match(reader, review, generation, agent, expires)
    closed_sql, args = reader.execute.call_args_list[1].args
    assert set(closed_sql.compile().params) == args.keys()
    assert args["cutoff"] == item.cutoff
    assert "array_agg(d.slot ORDER BY d.slot)=ARRAY[42,43,47]" in str(closed_sql)
    assert "transaction_read_only" in str(closed_sql)

    actor = digest("operator")
    unsigned = (*review.expected.values(), item.inventory, item.inventory)
    query.side_effect = [old, (*unsigned, None, None, None, None, None)]
    assert not inspect(reader, packet, review, actor)
    operator = Mock(spec=Connection)
    operator.execute.return_value.scalar_one_or_none.return_value = True
    operator.exec_driver_sql.return_value.scalar_one.return_value = observed
    endorse(operator, packet, review, observed=observed, audit_until=expires)
    operator.execute.assert_called_once()
    current = operator.execute.call_args.args[1]
    assert current["checked"] == stamp
    assert current["rights"] == review.authority.expected.rights
    assert current["inventory"] == item.inventory and current["prior"] == probe.head
    query.side_effect = [old, (*unsigned, request, actor, True, True, True)]
    assert inspect(reader, packet, review, actor)
    for call in reader.execute.call_args_list:
        assert ".content" not in str(call.args[0])
    query.side_effect = None
    for index, change in (
        (0, digest("wrong head")),
        (1, stamp),
        (2, digest("wrong scope")),
        (3, digest("wrong receipt")),
        (4, digest("wrong review")),
        (5, digest("wrong proof")),
        (6, digest("wrong aggregate")),
        (7, list(reversed(item.checksums))),
    ):
        query.return_value = (*old[:index], change, *old[index + 1 :])
        with pytest.raises(PermissionError):
            cited_inventory(reader, packet)
    for index, alteration in (
        (0, 2),
        (1, digest("renewed worker")),
        (2, probe.baseline + timedelta(seconds=120)),
        (2, observed + timedelta(seconds=181)),
        (2, observed),
        (3, item.checked),
        (6, digest("wrong review")),
        (8, digest("wrong aggregate")),
        (10, stamp - timedelta(seconds=1)),
        (11, [42]),
        (12, [47]),
    ):
        query.return_value = (*row[:index], alteration, *row[index + 1 :])
        with pytest.raises(PermissionError):
            probe.match(reader, review, generation, agent, expires)
    for altered in (
        replace(review, first=item.checked),
        replace(review, first=stamp - timedelta(seconds=1)),
        replace(review, projections=digest("different")),
        replace(review, until=stamp + timedelta(seconds=181)),
        replace(review, authority=replace(probe.authority, approval=digest("revoked"))),
    ):
        with pytest.raises(PermissionError):
            altered.parameters(packet)
    reader.in_transaction.return_value = False
    with pytest.raises(PermissionError):
        cited_inventory(reader, packet)
