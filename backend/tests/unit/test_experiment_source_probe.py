"""Two independent reads must describe the same work, even at equal expiry."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy import Connection

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    TURNS,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.services.experiment_source_review import Phase, Proposal
from game_market_intel.storage.postgresql.source_lease_catalog import CONTRACT
from tools.experiment_reference_operator import Evidence
from tools.experiment_source_probe import SourceProbe
from tools.experiment_source_review import Review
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
    with pytest.raises(PermissionError):
        probe.observe(reader)
