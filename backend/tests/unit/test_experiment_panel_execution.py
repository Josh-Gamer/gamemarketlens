"""Check admission and recovery against independently reconstructed R6 bindings."""

from dataclasses import replace
from datetime import datetime, timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_markers import (
    markers,
)
from game_market_intel.services import experiment_panel_admission as admission
from game_market_intel.services.experiment_panel_cell import verify_cell
from game_market_intel.services.experiment_successor import Successor
from tools.verification import citation_panel_fixture as probe


@pytest.mark.parametrize("inline", [False, True])
def test_open_and_recover_same_independent_execution(
    monkeypatch: pytest.MonkeyPatch,
    inline: bool,
) -> None:
    """Use real panel construction, journal verification and entry readback."""
    from test_experiment_panel_cell import _history
    from test_experiment_progress import POLICY

    original = probe._original(uuid4(), uuid4())
    old = probe._projection(
        original, uuid4(), original.batch.closes + timedelta(hours=1), ORDERED
    ).build()
    history, frames = _history(old, probe.ordered_rows(old, uuid4(), history="b" * 64))
    plan = probe._projection(
        original, uuid4(), old.batch.closes + timedelta(hours=1), CHOICE
    )
    reg = plan.registration
    assert reg.continuation is not None
    bridge = Mock(registration=reg, policy=POLICY)
    bridge.approval.reviewers = original.reviewers
    bridge.clock.return_value = plan.opened
    grant = Mock(
        inline=inline,
        blocks=False,
        execution=digest("distinct preregistration"),
        projection=plan.pin,
        lanes=plan.lanes,
        ticket=uuid4(),
        preview=None,
        deadline=reg.order.closes,
    )
    study = Mock(bridge=bridge, panel=grant)
    review = Mock()
    review.order.key = reg.continuation.allocation
    review.order.lanes = (Mock(),)
    lane = Successor(study, Mock(), Mock(), review)
    refs = tuple(Mock(ticket=t, head=t.binding) for t in markers(reg))
    first = Mock(slices=refs, events=())
    bridge.snapshot.return_value = first
    stamp = Mock(heads=plan.heads, signatures=plan.signatures, withdrawn=plan.withdrawn)
    monkeypatch.setattr(
        admission, "_authority", Mock(return_value=(plan.opened, grant.deadline))
    )
    monkeypatch.setattr(admission, "_read", Mock(return_value=()))
    monkeypatch.setattr(admission, "_fingerprint", Mock(return_value=digest("test")))
    monkeypatch.setattr(admission, "verify_history", Mock())
    monkeypatch.setattr(admission, "independent", Mock())
    monkeypatch.setattr(
        admission, "_history", Mock(return_value=(stamp, Mock(), Mock(), original))
    )
    monkeypatch.setattr(admission, "Confirmations", Mock())
    monkeypatch.setattr(
        admission,
        "inherit",
        lambda _, panel, *args: replace(
            panel, inherited=verify_cell(old, panel, history, frames, POLICY)
        ),
    )
    before = lane.position()
    expected = replace(plan.build(), execution=grant.execution, inline=inline)
    permission = uuid4()

    def enter(
        kind: str, ticket: object, binding: str, decision: object, at: object
    ) -> datetime:
        assert (kind, ticket, binding, decision, at) == (
            "enter",
            grant.ticket,
            expected.key,
            permission,
            plan.opened,
        )
        receipt = Ticket(
            ticket=grant.ticket,
            lane=0,
            binding=binding,
            opens=plan.opened,
            deadline=grant.deadline,
            stopped=None,
        )
        row = Mock(ticket=receipt, head=binding, entries=(), records=())
        bridge.snapshot.return_value = Mock(slices=(*refs, row), events=())
        return reg.order.closes

    bridge.apply.side_effect = enter
    lane.open_panel(before, permission, grant.ticket)
    after = lane.position()
    assert after.vote is not None and after.vote.panel.key == expected.key
    grant.inline = not inline
    with pytest.raises((ValueError, PermissionError)):
        lane.position()
    grant.inline = inline
    grant.blocks = True
    with pytest.raises((ValueError, PermissionError)):
        lane.position()
    grant.blocks = False
    grant.execution = digest("replacement after admission")
    with pytest.raises((ValueError, PermissionError)):
        lane.position()
    bridge.apply.assert_called_once()
