"""One fresh independent contact review, with the original lease and citation."""

from dataclasses import replace
from datetime import datetime, timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
from test_experiment_reference_reader import setup_reader

from game_market_intel.services.experiment_reference_gate import REFERENCE_TTL, Gate


def test_contact_handoff_cannot_reopen_old_review(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.research_reports.quality_pair.experiment_journal import (
        Journal,
    )

    reader, evaluator, observed = setup_reader(monkeypatch)
    gate = reader.gate()
    initial = reader.read()
    view = initial.current.prior
    start = observed.observed
    end = start + timedelta(seconds=30)
    snapshot = reader.bridge.snapshot()
    ticket = snapshot.slices[0].ticket
    row = Mock(operation=uuid4(), sample=uuid4(), slot=4, request="2" * 64)
    step = Mock(ledger=row, state="reserved")
    journal = Journal(
        ticket=ticket,
        head="5" * 64,
        checkpoints=(),
        steps=(step,),
        references=(uuid4(), uuid4(), uuid4()),
    )
    worker = Mock(ticket=ticket)
    worker.lease.head = journal.head
    worker.lease.until = start + timedelta(seconds=45)
    b = worker.bridge
    b.reference_gate = gate
    b.policy.synthetic = False
    b.clock.return_value = start + timedelta(seconds=20)
    b.snapshot.return_value = snapshot
    later = replace(view, now=b.clock(), until=b.clock() + REFERENCE_TTL)
    fresh = replace(initial, current=replace(initial.current, prior=later))
    inspect = Mock(return_value=(Mock(), fresh))
    permission = Mock()
    monkeypatch.setattr(Gate, "_inspect", inspect)
    monkeypatch.setattr(Gate, "_books", Mock(return_value=journal))
    monkeypatch.setattr(Gate, "_permission", permission)

    def handoff() -> tuple[datetime, datetime]:
        return gate.dispatch_review(worker, initial, snapshot, journal, end)

    assert handoff() == (later.now, worker.lease.until)
    permission.assert_called_once()
    for ttl in (timedelta(seconds=60), timedelta(seconds=60, microseconds=1)):
        shorter = replace(later, until=later.now + ttl)
        changed = replace(initial.current, prior=shorter)
        inspect.return_value = (Mock(), replace(initial, current=changed))
        assert handoff() == (later.now, worker.lease.until)
    for other in (
        replace(fresh, current=replace(fresh.current, used=fresh.current.used + 1)),
        initial,
        replace(
            fresh,
            current=replace(
                fresh.current,
                prior=replace(later, until=later.until + timedelta(microseconds=1)),
            ),
        ),
        replace(fresh, observed=Mock(), current=initial.current),
        replace(fresh, sources=Mock()),
    ):
        inspect.return_value = (Mock(), other)
        with pytest.raises(PermissionError, match="Changed independent"):
            handoff()
    inspect.return_value = (Mock(), fresh)
    b.snapshot.return_value = replace(snapshot, events=(Mock(),))
    with pytest.raises(PermissionError, match="Changed journal"):
        handoff()
    b.snapshot.return_value = snapshot
    step.state = "unknown"
    with pytest.raises(PermissionError, match="prior contact"):
        handoff()
    step.state = "reserved"
    permission.side_effect = PermissionError("withdrawn")
    with pytest.raises(PermissionError, match="withdrawn"):
        handoff()
    permission.side_effect = None
    b.clock.side_effect = [later.now, later.now, later.now, end]
    with pytest.raises(PermissionError, match="Expired contact handoff"):
        handoff()
    b.clock.side_effect = None
    b.clock.return_value = end
    inspect.reset_mock()
    with pytest.raises(PermissionError, match="Inactive material"):
        handoff()
    inspect.assert_not_called()
    evaluator.cited.assert_not_called()
    evaluator.apply.assert_not_called()
