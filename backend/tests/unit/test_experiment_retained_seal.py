"""Retained comparison handoff. No network, provider, database or model."""

import asyncio
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Literal
from unittest.mock import Mock

import pytest

from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Checkpoint,
)
from game_market_intel.services import experiment_fresh_run as runner
from game_market_intel.services.experiment_fresh_sources import Sources
from game_market_intel.services.experiment_source_review import Witness
from game_market_intel.services.experiment_timing import monitor
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.sources.failure_diagnostics import source_failure_trace


@pytest.fixture
def case(monkeypatch: pytest.MonkeyPatch) -> Mock:
    c = Mock()
    s, w = c.sources, c.worker
    j, b = s.journal, w.bridge
    reg = b.registration
    reg.dispatch_retry = "b" * 64
    reg.seal_retry = "c" * 64
    reg.third = None
    reg.effective_path.return_value = ()
    reg.acquisition_seconds = 180
    reg.comparison_seal_seconds = 240
    c.lane.registration = reg
    j.checkpoints, j.steps, j.position = (Mock(),), (), 2
    j.ticket = w.ticket
    w.ticket.lane = 2
    j.head = w.lease.head = "a" * 64
    w.trace.return_value.receipts = ()
    b.policy.synthetic = c.resources.synthetic = True
    b.custody = c.resources.igdb_credentials = None
    w.ticket.opens = checked = datetime(2026, 1, 1, tzinfo=UTC)
    b.clock.return_value = checked + timedelta(seconds=108)
    w.lease.until = w.ticket.deadline = checked + timedelta(seconds=240)
    s.until = s.evidence.current.prior.until = w.lease.until
    s.evidence.observed.expires = s.until
    previous = Mock(head="e" * 64)
    previous.ticket.lane, previous.ticket.stopped = 1, checked
    s.previous = (previous.head,)
    c.snapshot.slices = (previous, Mock(ticket=w.ticket, head=j.head))

    proof = "d" * 64
    c.read.return_value = Mock(
        prior=j.head,
        checked=checked,
        approved=checked + timedelta(seconds=94),
        proof=proof,
    )
    monkeypatch.setattr(Witness, "read", c.read)

    def restrict(limit: datetime) -> Mock:
        c.scoped.until = min(s.until, limit)
        c.scoped.approved.side_effect = partial(Sources.approved, s)
        c.scoped.target.return_value = (c.lane, c.root)
        assert isinstance(c.scoped, Mock)
        return c.scoped

    s._seal_scope.side_effect = restrict
    s.approved.side_effect = partial(Sources.approved, s)
    s.target.return_value = (c.lane, c.root)
    mark = Checkpoint("strategy", j.head, proof, proof.encode("ascii"))
    c.lane.decide.return_value = mark

    def seal(head: str, phase: Literal["strategy"], current: Mock) -> str:
        assert current is s
        step, until = Sources.propose(current, w, head, phase)
        assert step == mark and until == checked + timedelta(
            seconds=reg.comparison_seal_seconds
        )
        c.write()
        return "f" * 64

    w.seal_fresh.side_effect = seal
    c.confirmed.return_value.checkpoints = (
        *j.checkpoints,
        Mock(kind="strategy", prior=j.head, evidence=proof, content=mark.payload),
    )
    monkeypatch.setattr(runner, "confirmed", c.confirmed)
    c.inherit.return_value = "wait"
    monkeypatch.setattr(runner.Run, "_inherit", c.inherit)
    for name in ("_advance", "_collect", "_compare"):
        monkeypatch.setattr(runner.Run, name, Mock(side_effect=AssertionError(name)))
    c.run = runner.Run(
        s, w, c.snapshot, InlineResearchReportExecutor(), c.resources, c.client
    )
    return c


@pytest.mark.parametrize(("flag", "status"), [("c" * 64, "wait"), (None, "recorded")])
def test_only_rebuild_in_final_seal(case: Mock, flag: str | None, status: str) -> None:
    case.worker.bridge.registration.seal_retry = flag
    case.worker.bridge.registration.comparison_seal_seconds = 240 if flag else 180
    with monitor(Mock(side_effect=RuntimeError)):
        assert asyncio.run(case.run.step()) == status
        if flag:
            assert case.run.pending_seal is case.read.return_value
            case.write.assert_not_called()
            assert case.run.seal_comparison(case.run.pending_seal) == "wait"
    case.sources.target.assert_not_called()
    case.sources.strategy.assert_not_called()
    case.scoped.target.assert_called_once_with(case.worker)
    case.scoped.strategy.assert_called_once_with(case.worker, case.lane, case.root)
    case.lane.decide.assert_called_once()
    assert case.read.call_count == 3
    case.write.assert_called_once()
    case.confirmed.assert_called_once_with(case.worker, "f" * 64)
    case.inherit.assert_not_called()
    assert not case.client.mock_calls


@pytest.mark.parametrize("fault", ["before", "lost", "readback", "foreign", "changed"])
def test_lost_seal_receipt_never_replays(case: Mock, fault: str) -> None:
    w = case.worker
    original = case.sources.journal
    saved = case.confirmed.return_value
    saved.head = "f" * 64
    saved.steps, saved.references = original.steps, original.references
    entry = saved.checkpoints[-1]
    entry.worker = Mock() if fault == "foreign" else w.agent
    entry.generation = w.lease.fence
    w.read.return_value = original if fault == "before" else saved
    if fault == "readback":
        case.confirmed.side_effect = (ConnectionError(), saved)
    else:
        w.seal_fresh.side_effect = ConnectionError()
    if fault == "changed":
        case.confirmed.return_value = Mock()
    assert asyncio.run(case.run.step()) == "wait"
    if fault in ("lost", "readback"):
        assert case.run.seal_comparison(case.run.pending_seal) == "wait"
    else:
        with pytest.raises(ConnectionError):
            case.run.seal_comparison(case.run.pending_seal)
    w.seal_fresh.assert_called_once()
    w.read.assert_called_once()
    assert not case.client.mock_calls


@pytest.mark.parametrize("missing", [True, False])
def test_no_signature_never_seals(case: Mock, missing: bool) -> None:
    if missing:
        case.read.return_value = None
    else:
        case.read.return_value.approved = None
    assert asyncio.run(case.run.step()) == "wait"
    assert case.sources.target.call_count == int(missing)
    case.read.assert_called_once()
    assert case.inherit.call_count == int(missing)
    case.worker.seal_fresh.assert_not_called()


def test_legacy_checks_target_before_approval(case: Mock) -> None:
    case.worker.bridge.registration.dispatch_retry = None
    case.sources.target.side_effect = PermissionError
    with pytest.raises(PermissionError):
        asyncio.run(case.run.step(require_witness=True))
    case.sources.target.assert_called_once()
    case.read.assert_not_called()


def test_revoked_or_lost_approval_cannot_reach_write(case: Mock) -> None:
    case.sources.admit.side_effect = PermissionError
    with pytest.raises(PermissionError):
        asyncio.run(case.run.step())
    case.read.assert_not_called()
    case.sources.admit.side_effect = None
    case.read.side_effect = (case.read.return_value, None)
    assert asyncio.run(case.run.step()) == "wait"
    with pytest.raises(PermissionError, match="Independent endorsement"):
        case.run.seal_comparison(case.run.pending_seal)
    case.sources.strategy.assert_not_called()
    case.write.assert_not_called()


@pytest.mark.parametrize(("start", "end"), [(180, 181), (136.064, 182.128)])
def test_original_deadline(case: Mock, start: float, end: float) -> None:
    case.worker.bridge.registration.seal_retry = None
    case.worker.bridge.registration.comparison_seal_seconds = 180
    checked = case.read.return_value.checked
    case.worker.bridge.clock.side_effect = [
        checked + timedelta(seconds=offset) for offset in (start, end)
    ]
    sink = Mock()
    with monitor(sink), pytest.raises(PermissionError, match="Expired") as failure:
        asyncio.run(case.run.step())
    samples = sink.call_args.args[0]
    assert (52, "source_parent", 0, "timeout") in samples
    assert any(p == "source_lease" and ms > 0 for _, p, ms, _ in samples)
    frames = {name for name, _ in source_failure_trace(failure.value)}
    assert "services.experiment_fresh_run" in frames
    assert "services.experiment_fresh_sources" in frames
    assert case.sources.journal.head not in repr(samples)
    assert case.scoped.target.call_count == int(start < 180)
    assert case.scoped.strategy.call_count == int(start < 180)
    case.write.assert_not_called()
    case.confirmed.assert_not_called()


@pytest.mark.parametrize("reader", ["target", "strategy"])
def test_reconstruction_keeps_first_error_and_reports_margin(
    case: Mock, reader: str
) -> None:
    first = PermissionError("Synthetic late reader")
    getattr(case.scoped, reader).side_effect = first
    checked = case.read.return_value.checked
    case.worker.bridge.clock.side_effect = [
        checked + timedelta(seconds=offset) for offset in (136, 241)
    ]
    sink = Mock()
    with monitor(sink), pytest.raises(PermissionError) as failure:
        assert asyncio.run(case.run.step()) == "wait"
        case.run.seal_comparison(case.run.pending_seal)
    assert failure.value is first
    assert (52, "source_parent", 0, "timeout") in sink.call_args.args[0]
    case.write.assert_not_called()
    case.confirmed.assert_not_called()


def test_bounded_readers_cannot_extend_or_change_source_scope(case: Mock) -> None:
    c = case.sources
    parent = Sources(c.plan, c.evidence, c.journal, c.previous, (), c.until)
    stop = c.until - timedelta(seconds=60)
    current = parent._seal_scope(stop)
    assert current.until == stop < parent.until
    assert current._seal_scope(parent.until) == current
    assert current.journal is parent.journal
    assert current.evidence is parent.evidence


def test_unconfirmed_checkpoint_does_not_report_handoff(case: Mock) -> None:
    case.confirmed.return_value.checkpoints[-1].evidence = "0" * 64
    assert asyncio.run(case.run.step()) == "wait"
    with pytest.raises(PermissionError, match="Unconfirmed source mark"):
        case.run.seal_comparison(case.run.pending_seal)
    case.write.assert_called_once()
    case.confirmed.assert_called_once()
    assert not case.client.mock_calls
