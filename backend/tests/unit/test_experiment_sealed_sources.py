"""Committed native projections must never reopen the source acquisition."""

import asyncio
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Literal
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.quality_pair.experiment_journal import Entry
from game_market_intel.services.experiment_sealed_sources import read, unpack
from game_market_intel.services.experiment_steps import Document, verify_checkpoint

if TYPE_CHECKING:
    from test_experiment_native_reader import fixture
else:
    from tests.unit.test_experiment_native_reader import fixture


@pytest.mark.parametrize("lane", [1, 2])
def test_original_time_and_lease_are_separate(
    monkeypatch: pytest.MonkeyPatch,
    lane: int,
) -> None:
    reader, scope, request, use, slots, wires = fixture(monkeypatch, lane)
    strategy = lane == 1
    expected: object
    if strategy:
        history, _ = asyncio.run(reader.comparisons(request, use, (scope,)))
        expected = history
        firsts = (52, 53, 54)
    else:
        _, quote = asyncio.run(reader.root(scope))
        expected = quote
        firsts = (42, 43, 47)
    w = reader.run.worker
    trace = w.trace(strategy=strategy)
    before = (tuple(slots), tuple(wires))
    rows = []
    for slot in firsts:
        binding = trace.receipts[slots.index(slot)].scope
        raw = w.bridge.apply("source_read", *w.args(w.lease.head), slot, binding)
        assert isinstance(raw, bytes)
        rows.append((slot, raw))
    evidence = sha256(b"approved only in fixture").hexdigest()
    content = evidence.encode("ascii")
    checksum = sha256(content).hexdigest()
    position = 2 if strategy else 0
    kind: Literal["strategy", "collection"] = "strategy" if strategy else "collection"
    prior = w.lease.head
    seq = position + 1
    stamp = (
        f"paired-entry-v1/{w.ticket.ticket}/{seq}/{prior}/{kind}/{position}/"
        f"{evidence}/{checksum}/{w.agent}/{w.lease.fence}"
    )
    at = w.bridge.clock()
    entry = Entry(
        ticket=w.ticket.ticket,
        seq=seq,
        kind=kind,
        position=position,
        prior=prior,
        evidence=evidence,
        checksum=checksum,
        head=sha256(stamp.encode()).hexdigest(),
        recorded=at,
        worker=w.agent,
        generation=w.lease.fence,
        content=content,
    )
    later = at + timedelta(seconds=165)
    acquired = Document.model_validate_json(rows[0][1])
    with pytest.raises(JointStop):
        verify_checkpoint(w, acquired, trace, later)
    successor = replace(
        w,
        agent=uuid4(),
        bridge=replace(w.bridge, clock=lambda: later),
        lease=w.lease.model_copy(
            update=dict(
                head=entry.head,
                until=later + timedelta(seconds=20),
                permit=uuid4(),
                fence=w.lease.fence + 1,
            )
        ),
    )
    docs = unpack(successor, entry, trace, tuple(rows))
    assert docs[0 if strategy else -1].data == expected
    assert tuple(d.slot for d in docs) == firsts
    assert unpack(successor, entry, trace, tuple(rows)) == docs
    with pytest.raises(JointStop):
        unpack(
            successor,
            entry.model_copy(
                update={"recorded": trace.receipts[0].issued + timedelta(seconds=120)}
            ),
            trace,
            tuple(rows),
        )
    for corrupt in [
        rows[:-1],
        rows[::-1],
        rows + [rows[0]],
        [(firsts[0], b"bad"), *rows[1:]],
        [(firsts[0], rows[0][1] + b" "), *rows[1:]],
    ]:
        with pytest.raises(PermissionError):
            unpack(successor, entry, trace, tuple(corrupt))
    for change in (
        {"ticket": uuid4()},
        {"prior": entry.head},
        {"context": "0" * 64},
        {"binding": "0" * 64},
    ):
        other = acquired.model_copy(update=change).pack()
        with pytest.raises(JointStop):
            unpack(successor, entry, trace, ((firsts[0], other), *rows[1:]))
    # The service reads a new transaction, then checks the current authority
    # again. Nothing in this path can enter the source collector.
    b = successor.bridge
    factory = MagicMock()
    txn = factory.return_value.__enter__.return_value
    query = txn.evaluation.sealed_sources
    query.return_value = tuple(rows)
    view = Mock()
    view.current.suffix.target = b.registration
    view.current.prior.now = later
    until = view.current.prior.until = successor.lease.until
    view.current.sample = trace.sample
    view.observed.seal = b.registration.seal
    view.observed.expires = until
    gate = Mock(expected=view.observed, approval=view.observed.key)
    journal = Mock(
        ticket=successor.ticket,
        head=entry.head,
        checkpoints=(Mock(), entry) if strategy else (entry,),
    )
    active = replace(
        successor,
        bridge=replace(b, reference_gate=gate, permit=Mock(), factory=factory),
    )
    with monkeypatch.context() as patch:
        check = Mock()
        patch.setattr(type(b), "current", check)
        assert read(active, journal, view, strategy=strategy, until=until) == docs
        query.assert_called_once_with(
            b.approval.scope,
            (
                *active.args(entry.head),
                entry.head,
                evidence,
                view.observed.rights,
                until,
            ),
        )
        txn.commit.assert_not_called()
        query.reset_mock()
        check.side_effect = [None, None, PermissionError("withdrawn")]
        with pytest.raises(PermissionError, match="withdrawn"):
            read(active, journal, view, strategy=strategy, until=until)
        query.assert_not_called()
        check.side_effect = None
        query.side_effect = TimeoutError("no receipt")
        with pytest.raises(TimeoutError):
            read(active, journal, view, strategy=strategy, until=until)
        query.assert_called_once()
        query.reset_mock()
        view.current.sample = uuid4()
        with pytest.raises(PermissionError):
            read(active, journal, view, strategy=strategy, until=until)
        query.assert_not_called()
    assert (tuple(slots), tuple(wires)) == before
