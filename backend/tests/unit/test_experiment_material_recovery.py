"""Recover the same fresh target and comparison after the source clock closes."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.joint_contract import JointScope, JointStop
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Checkpoint,
)
from game_market_intel.services import experiment_material_recovery as restore
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_native_capacity import Report
from game_market_intel.services.experiment_native_reader import Reader, SealedReader
from game_market_intel.services.experiment_native_replay import FreshLane, bind
from game_market_intel.services.experiment_native_root import Grants
from game_market_intel.services.experiment_native_strategy import (
    Inspection,
    Lineage,
    Result,
)
from game_market_intel.services.experiment_prefix_decision import SourceReview
from game_market_intel.storage.postgresql.evaluation_store import Method

if TYPE_CHECKING:
    from test_experiment_progress import POLICY, Storage
else:
    from tests.unit.test_experiment_progress import POLICY, Storage


def registered(patch: pytest.MonkeyPatch, reader: Reader, old: Report) -> Reader:
    """Use the signed successor binding throughout the in-memory source store."""
    prior = (digest("independently checked closed pair"),)
    r = reader.route
    w = reader.worker
    opens = old.checked + timedelta(seconds=1)
    reg = w.bridge.registration
    seal = bind(
        reg, prior, (old,), SourceReview(r.allocation, r.inventory, r.ledger), opens
    )
    ticket = w.ticket.model_copy(
        update=dict(
            binding=seal,
            opens=opens,
            deadline=min(
                reg.order.closes, opens + timedelta(seconds=reg.order.rules.max_seconds)
            ),
        )
    )
    backend = Bridge.apply

    def apply(self: Bridge, method: Method, *args: object) -> object:
        assert args[:2] == (ticket.ticket, seal)
        return backend(self, method, *w.target, *args[2:])

    patch.setattr(Bridge, "apply", apply)
    worker = replace(w, ticket=ticket, lease=w.lease.model_copy(update={"head": seal}))
    return replace(reader, run=replace(reader.run, worker=worker, head=seal))


def restart(
    patch: pytest.MonkeyPatch,
    root: Reader,
    reader: Reader,
    steam: JointScope,
    comparison: JointScope,
    data: Collection,
    original: JointReportExport,
    grants: Grants,
    audit: Inspection,
    result: Result,
    old: Report,
    lane: FreshLane,
    store: Storage,
) -> None:
    assert store.ticket == reader.worker.ticket and store.tip == reader.parent
    pin = result.pin(reader, data, original)
    step = lane.decide(
        store.recover(),
        POLICY,
        root=store.entries[0].evidence,
        result=result,
        strategy=pin,
    )
    assert isinstance(step, Checkpoint)
    store.now = result.strategy.at
    store.mark(step)
    j = store.recover()
    current = reader.worker
    trace = current.native_receipts()
    groups = []
    path = reader.route.allocation.lanes[1].path
    for earlier, slots in ((root, (42, 43, 47)), (reader, (52, 53, 54))):
        rows = []
        for slot in slots:
            scope = trace.receipts[path.index(slot)].scope
            blob = current.bridge.apply(
                "source_read", *current.args(earlier.parent), slot, scope
            )
            assert isinstance(blob, bytes)
            rows.append((slot, blob))
        groups.append(tuple(rows))
    later = store.now + timedelta(seconds=181)
    until = later + timedelta(seconds=45)
    factory = MagicMock()
    query = factory.return_value.__enter__.return_value.evaluation.sealed_sources
    evidence = Mock()
    evidence.sources = SourceReview(
        root.route.allocation, root.route.inventory, root.route.ledger
    )
    evidence.current.suffix.target = lane.registration
    evidence.current.sample = data.sample
    evidence.current.prior.now = later
    evidence.current.prior.until = until
    evidence.observed.seal = lane.registration.seal
    evidence.observed.expires = until
    gate = Mock(expected=evidence.observed, approval=evidence.observed.key)
    next_worker = replace(
        current,
        agent=uuid4(),
        lease=current.lease.model_copy(
            update=dict(
                head=j.head, until=until, permit=uuid4(), fence=current.lease.fence + 1
            )
        ),
        bridge=replace(
            current.bridge,
            factory=factory,
            clock=lambda: later,
            permit=Mock(),
            reference_gate=gate,
        ),
    )
    patch.setattr(Bridge, "current", Mock())
    assert next_worker.bridge.policy.synthetic
    valid = Mock(return_value=True)
    first, second = (
        SealedReader(next_worker, src.route, mark, j.head, until, valid)
        for src, mark in zip((root, reader), j.checkpoints, strict=True)
    )
    query.return_value = groups[0]
    rebuilt = restore.fresh(first, j, evidence, steam, grants, lane.previous, (old,))
    assert rebuilt == lane
    before = query.call_count
    denied = replace(first, current=lambda w, h, r, i, p: i != 43)
    with pytest.raises(JointStop):
        restore.fresh(denied, j, evidence, steam, grants, lane.previous, (old,))
    assert query.call_count == before
    with pytest.raises(PermissionError):
        restore.fresh(
            first,
            j,
            evidence,
            steam,
            replace(grants, price=uuid4()),
            lane.previous,
            (old,),
        )
    query.return_value = groups[1]
    lineage = Lineage((old,), None)

    def replay(r: SealedReader, inspection: Inspection) -> Result:
        return restore.comparison(
            r, j, evidence, rebuilt.data, original, (comparison,), inspection, lineage
        )

    before = query.call_count
    with pytest.raises(JointStop):
        replay(replace(second, current=lambda w, h, r, i, p: i != 54), audit)
    assert query.call_count == before
    recovered = replay(second, audit)
    assert recovered == result and recovered.pin(second, data, original) == pin
    assert recovered.strategy.key == result.strategy.key
    assert lane.decide(
        j, POLICY, root=j.checkpoints[0].evidence, result=result, strategy=pin
    ) == rebuilt.decide(
        j, POLICY, root=j.checkpoints[0].evidence, result=recovered, strategy=pin
    )
    with pytest.raises((PermissionError, ValueError)):
        replay(second, replace(audit, at=later))
    with pytest.raises(PermissionError):
        replay(replace(second, tip=first.parent), audit)
    n = query.call_count
    with pytest.raises(JointStop):
        replay(replace(second, current=lambda *args: False), audit)
    assert query.call_count == n
    query.return_value = groups[1][:-1]
    with pytest.raises(PermissionError):
        replay(second, audit)
