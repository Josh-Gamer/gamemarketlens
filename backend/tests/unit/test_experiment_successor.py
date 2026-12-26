"""Exercise the handoff without storage, a credential or external traffic."""

from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.services import experiment_successor as follow
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_control import Command, Control, View
from game_market_intel.services.experiment_reference_gate import Gate
from game_market_intel.services.experiment_reference_reader import Reader

if TYPE_CHECKING:
    from test_experiment_fresh_run import setup
else:
    from tests.unit.test_experiment_fresh_run import setup


def test_new_permission_recovery_and_withdrawal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, slots, wires = setup(monkeypatch)
    w, s = run.worker, run.sources
    first, second = run.snapshot.slices
    ticket = w.ticket
    b = replace(
        w.bridge,
        reference_gate=None,
        custody=None,
        policy=calibrated_cost_policy(),
        clock=lambda: ticket.opens,
    )
    reg = b.registration
    seal = reg.seal
    study = Mock(bridge=b, roster=Mock(synthetic=False, registration=seal), panel=None)
    lane = follow.Successor(study, Mock(following=s.plan), s.plan, s.evidence.sources)
    pin = "c" * 64
    observed = s.evidence.observed
    assert isinstance(observed, Mock)
    observed.key = pin
    prior = follow.Prior(first.head, s.earlier[0], pin, Mock())
    before = replace(run.snapshot, slices=(first,))
    read = Mock(return_value=before)
    permit = uuid4()
    trace = w.trace()
    change = Mock()
    monkeypatch.setattr(Bridge, "snapshot", read)
    monkeypatch.setattr(Bridge, "apply", change)
    monkeypatch.setattr(follow, "closed", Mock(return_value=prior))
    checks = Mock()
    monkeypatch.setattr(follow, "independent", checks)
    monkeypatch.setattr(Reader, "read", Mock(return_value=s.evidence))
    monkeypatch.setattr(Gate, "_books", Mock(return_value=s.journal))
    monkeypatch.setattr(Bridge, "source_trace", Mock(return_value=trace))
    control = Control()
    client = Mock()

    def apply(cmd: Command) -> View | str:
        return control.follow(lane, cmd, run.resources, client)

    def command() -> Command:
        return Command(
            experiment="controlled-pair-v1", action="read", registration=seal
        )

    view = apply(command())
    assert isinstance(view, View) and view.phase == "enter" and view.lane == 2
    assert view.planned == ticket.ticket
    enter = Command(
        experiment="controlled-pair-v1",
        action="enter",
        lane="2",
        ticket=ticket.ticket,
        permission=permit,
        registration=seal,
        expected=view.cursor,
    )
    for invalid in (
        {"ticket": first.ticket.ticket},
        {"lane": "1"},
        {"expected": "0" * 64},
        {"registration": "a" * 64},
    ):
        with pytest.raises(PermissionError):
            apply(enter.model_copy(update=invalid))
    change.assert_not_called()
    read.side_effect = [before, run.snapshot]
    change.side_effect = [ticket.deadline, True]
    assert apply(enter) == "recorded"
    assert change.call_args_list[0].args == (
        "enter",
        ticket.ticket,
        ticket.binding,
        permit,
        ticket.opens,
    )
    assert change.call_count == 2
    read.side_effect = None
    read.return_value = run.snapshot
    change.side_effect = None
    change.return_value = True
    control = Control()
    resumed = apply(command())
    assert isinstance(resumed, View) and resumed.phase == "advance"
    assert resumed.ticket == ticket.ticket
    with pytest.raises(PermissionError):
        apply(enter)
    assert all(c.args[0] == "authorized" for c in change.call_args_list[1:])
    real = second.ticket.model_copy(update={"binding": "d" * 64})
    read.return_value = replace(
        run.snapshot, slices=(first, replace(second, ticket=real))
    )
    with pytest.raises(PermissionError, match="prior pair"):
        apply(command())
    read.return_value = run.snapshot
    change.return_value = False
    with pytest.raises(PermissionError, match="Inactive"):
        apply(command())
    assert checks.call_count >= 5
    assert not slots and not wires
    client.assert_not_called()
