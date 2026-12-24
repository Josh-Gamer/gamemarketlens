"""Exercise the exact retained handoff without a network, client or model."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from sqlalchemy.exc import OperationalError

from game_market_intel.research_reports.quality_pair.experiment_admission import (
    RETAINED_SEAL_SECONDS,
)
from game_market_intel.services import experiment_seal_handoff as seals
from game_market_intel.services.experiment_bridge import Bridge, Worker
from game_market_intel.services.experiment_source_review import Witness
from game_market_intel.services.experiment_successor import claim_worker
from game_market_intel.services.experiment_timing import Timing


def test_long_poll_keeps_first_error_overflow_and_total_wait() -> None:
    timer = Timing(1)
    timer.record("seal_wait", 1100, "timeout")
    for _ in range(150):
        timer.record("seal_refresh", 20, "ok")
    timer.record("seal_wait", 100000, "ok")
    assert timer.samples[0] == (1, "seal_wait", 1100, "timeout")
    assert timer.samples[-1] == (1, "seal_wait", 100000, "ok")
    assert sum(s[1] == "timing_overflow" for s in timer.samples) == 1


@pytest.fixture
def ready(monkeypatch: pytest.MonkeyPatch) -> Mock:
    case = Mock()
    run, lane, fresh = case.run, case.lane, case.fresh
    base = Bridge(Mock(), Mock(), Mock(), Mock(), Mock(), Mock(), Mock())
    lane.study.bridge = base
    b = replace(base, reference_gate=case.gate)
    case.gate.expected = run.sources.evidence.observed
    run.worker = Worker(b, Mock(), Mock(), Mock())
    worker = run.worker
    journal = run.sources.journal
    reg = worker.bridge.registration
    reg.seal_retry = "b" * 64
    reg.effective_path.return_value = ()
    reg.acquisition_seconds = 180
    reg.comparison_seal_seconds = RETAINED_SEAL_SECONDS
    journal.ticket = worker.ticket
    journal.ticket.lane = 2
    lane.plan.ticket = worker.ticket.ticket
    checked = datetime(2026, 1, 1, tzinfo=UTC)
    reg.order.closes = checked + timedelta(hours=1)
    pin = run.sources.evidence.observed
    pin.expires = worker.ticket.deadline = reg.order.closes
    worker.lease.until = checked + timedelta(seconds=158)
    journal.position = 2
    journal.head = worker.lease.head = "c" * 64
    journal.steps = ()
    journal.checkpoints = (Mock(),)
    case.proposed = Witness(
        prior=journal.head,
        checked=checked,
        proposed=checked + timedelta(seconds=10),
        approved=None,
        scope="a" * 64,
        receipt="b" * 64,
        review="d" * 64,
        proof="e" * 64,
        inventory="f" * 64,
    )
    case.signed = case.proposed.model_copy(
        update={"approved": checked + timedelta(seconds=94.529)}
    )
    case.t = 100.622
    case.lane.study.bridge.clock.side_effect = lambda: (
        checked + timedelta(seconds=case.t)
    )

    def elapse(seconds: float) -> None:
        case.t += seconds

    monkeypatch.setattr(seals, "sleep", elapse)
    monkeypatch.setattr(seals, "monotonic", lambda: float(case.t))
    monkeypatch.setattr(Witness, "read", case.read)
    case.read.side_effect = (case.proposed, case.signed)
    state = lane.position.return_value
    state.journal = journal
    state.snapshot = run.snapshot
    state.trace.receipts = ()
    state.gate.expected = pin
    state.vote = state.second = None
    lane.claim.return_value = fresh
    fresh.sources.journal = journal
    fresh.sources.evidence.observed = pin
    fresh.sources.approved.return_value = case.signed
    fresh.sources.until = checked + timedelta(seconds=190)
    fresh.worker.lease.until = checked + timedelta(seconds=280)
    fresh.seal_comparison.return_value = "wait"
    return case


def test_only_the_original_mark_can_follow_the_independent_readback(
    ready: Mock,
) -> None:
    c = ready
    outcome = seals.finish(c.lane, c.run, c.proposed)
    assert c.read.call_count == 2
    c.lane.claim.assert_called_once_with(
        c.lane.position.return_value,
        replace(c.run.worker, bridge=c.lane.study.bridge),
        c.run.resources,
        c.run.client,
    )
    c.fresh.sources.admit.assert_called_once_with(c.fresh.worker)
    c.fresh.seal_comparison.assert_called_once_with(c.signed)
    c.fresh.step.assert_not_called()
    c.run.step.assert_not_called()
    assert not c.run.client.mock_calls
    assert outcome is c.fresh


@pytest.mark.parametrize(
    "fault",
    ["withdrawn", "epoch", "journal", "fees", "surface", "changed", "slow", "lost"],
)
def test_no_mark_on_unverified_handoff(ready: Mock, fault: str) -> None:
    c = ready
    state = c.lane.position.return_value
    if fault == "withdrawn":
        c.fresh.sources.admit.side_effect = PermissionError
    elif fault == "epoch":
        c.lane.claim.side_effect = PermissionError
    elif fault == "journal":
        state.journal = Mock()
    elif fault == "fees":
        state.snapshot = Mock()
    elif fault == "surface":
        state.trace.receipts = (Mock(),)
    elif fault == "changed":
        c.read.side_effect = (c.signed.model_copy(update={"proof": "0" * 64}),)
    elif fault == "slow":
        c.fresh.sources.until = c.signed.checked + timedelta(seconds=151)
    elif fault == "lost":
        c.read.side_effect = (c.proposed, None)
    with pytest.raises((TimeoutError, PermissionError)):
        seals.finish(c.lane, c.run, c.proposed)
    c.fresh.seal_comparison.assert_not_called()
    c.fresh.step.assert_not_called()
    c.run.step.assert_not_called()


def test_held_worker_crosses_root_then_rotates_after_ack(
    ready: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = ready
    base = c.lane.study.bridge
    current = replace(c.run.worker, bridge=base, lease=Mock(head="a" * 64))
    state = c.lane.position.return_value
    renewed: list[str] = []

    def renew(worker: Worker, head: str) -> Worker:
        renewed.append(head)
        return replace(worker, lease=c.run.worker.lease)

    monkeypatch.setattr(Worker, "renew", renew)
    advance = claim_worker(base, c.gate, state.journal, current, state.trace)
    c.read.assert_not_called()
    assert advance == c.run.worker
    c.read.side_effect = (c.signed, c.signed)
    seals.finish(c.lane, c.run, c.signed)
    held = c.lane.claim.call_args.args[1]
    assert held.bridge is base
    with pytest.raises(PermissionError, match="Foreign lease"):
        claim_worker(base, state.gate, state.journal, advance, state.trace)
    final = claim_worker(base, state.gate, state.journal, held, state.trace)
    assert final.bridge.reference_gate is state.gate
    assert renewed == [state.journal.head] * 2


@pytest.mark.parametrize("code", ["55P03", "42501", "P0002", None])
def test_only_bounded_metadata_contention_can_resume(
    ready: Mock, code: str | None
) -> None:
    c = ready
    cause = Exception()
    setattr(cause, "sqlstate", code)
    error = OperationalError(None, None, cause)
    c.read.side_effect = (error, c.signed)
    remember = Mock()
    if code == "55P03":
        seals.finish(c.lane, c.run, c.proposed, remember=remember)
        c.fresh.seal_comparison.assert_called_once()
        remember.assert_called_with(c.fresh.worker)
        c.read.side_effect = (error,) * 4
    with pytest.raises(OperationalError):
        seals.finish(c.lane, c.run, c.proposed, remember=remember)
    assert c.read.call_count == (6 if code == "55P03" else 1)
    remember.assert_called_with(c.run.worker)


def test_late_readback_is_gated_by_time_and_not_a_fixed_poll_count(
    ready: Mock,
) -> None:
    c = ready
    c.t = 4.0
    c.run.worker.lease.until = c.proposed.checked + timedelta(seconds=170)
    c.fresh.sources.until = c.proposed.checked + timedelta(seconds=229)
    c.read.side_effect = [c.proposed] * 70 + [c.signed]
    seals.finish(c.lane, c.run, c.proposed)
    assert c.t == 144 and c.read.call_count == 71
    c.fresh.seal_comparison.assert_called_once()


def test_5274_same_origin_preserves_earlier_deadlines(ready: Mock) -> None:
    start = ready.signed.checked
    request = ready.signed.approved + timedelta(seconds=41.535)
    returned = request + timedelta(seconds=seals.LAST_SEAL_SECONDS)
    assert returned - start == timedelta(seconds=182.129)
    for ceiling, lease, acceptable in (
        (180, 280, False),
        (240, 180, False),
        (240, 189, False),
        (240, 280, True),
    ):
        end = start + timedelta(seconds=min(ceiling, lease))
        if acceptable:
            seals.require_time(request, end, observation=1.0)
        else:
            with pytest.raises(TimeoutError):
                seals.require_time(request, end, observation=1.0)
    # Despite a fresh lease a very late handoff remains bound to checked.
    with pytest.raises(TimeoutError):
        seals.require_time(
            start + timedelta(seconds=186),
            start + timedelta(seconds=RETAINED_SEAL_SECONDS),
            observation=1.0,
        )
