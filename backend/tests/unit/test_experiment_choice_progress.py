"""R6 synthetic service pickup across inherited skips, votes and arbitration."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from copy import copy
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch
from uuid import UUID

import pytest

from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_progress import Action
from game_market_intel.services import experiment_panel as panel
from game_market_intel.services.experiment_panel_worker import drive
from game_market_intel.services.experiment_successor import Position
from game_market_intel.services.experiment_supervisor import Status

if TYPE_CHECKING:
    import test_experiment_choice_observation as observed
    from test_experiment_panel_service import _Port
    from test_experiment_progress import POLICY
else:
    from tests.unit import test_experiment_choice_observation as observed
    from tests.unit.test_experiment_panel_service import _Port
    from tests.unit.test_experiment_progress import POLICY

ballots = observed.ballots


def _fork(first: observed._Ballot) -> _Port:
    """Independent synthetic journal at the three-reference checkpoint."""
    port = copy(first.before)
    assert port.position == 3 and not port.events and not port.spent
    port.entries = port.entries.copy()
    port.rows = port.rows.copy()
    port.checks = port.checks.copy()
    port.events = []
    port.timeline = []
    port.wire = Mock()
    return port


def test_one_pickup_lost_settlement_ack_and_arbitration(
    ballots: tuple[observed._Ballot, ...],
) -> None:
    port = _fork(ballots[0])
    # Start this branch at acceptance. drive itself must commit all three skips.
    (mark,) = port.read().checkpoints
    assert mark.head == port.start.checkpoint
    port.entries, port.rows = [mark], []
    port.tip, port.now = mark.head, port.start.accepted
    port.wire.create.side_effect = [case.raw for case in ballots]

    def read() -> Position:
        # Reuse the exact synthetic wire identities. Reconstruct each request
        # from the current journal, including both votes before arbitration.
        if 3 <= port.position < 6:
            nonce = ballots[port.position - 3].call.ask.nonce
            with patch.object(panel, "token_hex", return_value=nonce):
                frame = port.frame()
        else:
            frame = port.frame()
        assert frame.vote and isinstance(frame.vote.step, Action)
        step = frame.vote.step
        pos = step.proposal.position
        # The earlier synthetic port stops after two positions. This test
        # authorizes the inherited cell and exactly one additional cell.
        if pos <= 3:
            assert step.kind == "skip" and step.proposal.request is None
            return replace(frame, gate=Mock())
        if pos == 7:
            return replace(frame, gate=None)
        assert step.proposal == ballots[pos - 4].step.proposal
        return frame

    def advance(frame: Position) -> Status:
        assert frame.vote and isinstance(frame.vote.step, Action)
        if frame.vote.step.kind == "skip":
            port.record(frame.vote.step)
            return "recorded"
        return port.execute(frame)

    complete = port.complete

    def lose_first_ack(action: Action, key: UUID, bill: Row, document: bytes) -> str:
        head = complete(action, key, bill, document)
        if port.position == 4:
            raise ConnectionError("Synthetic post-commit disconnect.")
        return head

    args = port.start, POLICY, port.clock, port.current, read, advance
    with patch.object(port, "complete", side_effect=lose_first_ack):
        with ThreadPoolExecutor(max_workers=1) as worker:
            result = worker.submit(drive, *args).result()
    assert result.status == "blocked" and result.finding
    assert result.finding.stage == "answered"
    final = port.read()
    assert final.position == 6 and port.panel.inherited
    pins = tuple(s.ledger.pin for s in final.steps[:3])
    assert pins == port.panel.inherited.references
    for step in final.steps[:3]:
        assert step.ledger.state == "skipped" and not step.ledger.postings
        assert step.sent is None and step.reply is None
    for step in final.steps[3:]:
        assert step.ledger.reconcile(POLICY) == (0, 15000)
        assert step.reply and step.reply.review_seal
    assert drive(*args) == result and port.read() == final
    assert [c.args[0] for c in port.wire.create.call_args_list] == [
        case.step.proposal.operation for case in ballots
    ]
    port.wire.retrieve.assert_not_called()
    assert port.timeline.count("settle") == 3 and port.spent == 45000
    assert port.timeline.count("read_settlement") == 2


@pytest.mark.parametrize("revoked", (True, False), ids=("revoked", "unknown"))
def test_reserved_pickup_cannot_repeat_or_bypass_a_stop(
    ballots: tuple[observed._Ballot, ...], revoked: bool
) -> None:
    first = ballots[0]
    port = _fork(first)
    port.reserve(first.step)
    reserved = port.read()
    assert reserved.steps[-1].state == "reserved"
    if revoked:
        read = Mock(wraps=port.frame)

        def current() -> None:
            port.current()
            if read.called:
                raise PermissionError("Revoked after readback.")

        with pytest.raises(PermissionError, match="Revoked"):
            drive(port.start, POLICY, port.clock, current, read, port.execute)
        assert port.read() == reserved and not port.events
        port.wire.create.assert_not_called()
    else:
        port.wire.create.side_effect = TimeoutError
        args = port.start, POLICY, port.clock, port.current, port.frame, port.execute
        stopped = drive(*args)
        assert stopped.status == "reconcile" and stopped.finding
        assert stopped.finding.stage == "checked" and stopped.finding.spent is None
        assert drive(*args) == stopped
        port.wire.create.assert_called_once()
    latest = port.read()
    assert latest.position == 4 and latest.steps[-1].reply is None
    assert latest.steps[-1].ledger.reconcile(POLICY) == (first.call.reserved, 0)
    assert not port.spent and "settle" not in port.timeline
    port.wire.retrieve.assert_not_called()
