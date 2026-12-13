"""An offline declaration can request only the next independently approved window."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_preparation import Need
from game_market_intel.research_reports.quality_pair.experiment_target import Lookup
from game_market_intel.services.experiment_sequence import (
    Admission,
    Blocked,
    Slice,
    State,
    Statement,
    reconstruct,
)
from tools.verification.experiment_admission_probe import registration

NOW = datetime(2026, 11, 9, 23, 59, 51, tzinfo=UTC)
REG = registration(NOW)
POLICY = calibrated_cost_policy(synthetic=True)
PINS = Statement(
    REG.seal,
    REG.budget.key,
    REG.budget.daily.receipt if REG.budget.daily else None,
    {},
    (),
)


def restore(*lanes: Slice, withdrawn: bool = False, terms: Statement = PINS) -> State:
    return reconstruct(
        REG, lanes, terms, POLICY, ("a" * 64, "b" * 64, "c" * 64), withdrawn=withdrawn
    )


def first() -> Slice:
    state = restore()
    assert state.next_step == Admission(1)
    assert not state.totals.complete and state.totals.spent == state.totals.held == 0
    head = state.binding(NOW)
    ticket = Ticket(
        ticket=uuid4(),
        binding=head,
        lane=1,
        opens=NOW,
        deadline=NOW + timedelta(hours=3),
        stopped=None,
    )
    return Slice(ticket, (), (), head)


def test_resumption_does_not_supply_missing_inputs_or_open_another_lane() -> None:
    lane = first()
    result = restore(lane)
    step = result.next_step
    assert isinstance(step, Need) and step.kind == "collection"
    assert isinstance(step.source, Lookup)
    assert step.source.key == step.head == lane.ticket.binding
    assert step.source.target == REG.targets[0].key
    assert step.source.evidence_rights == REG.order.selections[0].evidence_rights
    assert not result.cases and not result.selections and not result.panel
    with pytest.raises(ValueError):
        result.binding(NOW)
    with pytest.raises(ValueError):
        restore(lane, lane)
    with pytest.raises(ValueError):
        restore(
            lane,
            replace(
                lane,
                ticket=lane.ticket.model_copy(update={"ticket": uuid4(), "lane": 2}),
            ),
        )
    for change in (
        {"lane": 2},
        {"lane": 0},
        {"opens": NOW + timedelta(seconds=1)},
        {"deadline": NOW + timedelta(hours=2)},
    ):
        with pytest.raises(ValueError):
            restore(replace(lane, ticket=lane.ticket.model_copy(update=change)))
    with pytest.raises(ValueError):
        restore().binding(REG.order.closes)


def test_independent_budget_scope_and_withdrawal() -> None:
    lane = first()
    for wrong in (
        replace(PINS, registration="d" * 64),
        replace(PINS, day=None),
        replace(PINS, budget="e" * 64),
        replace(PINS, receipts=("f" * 64,)),
    ):
        with pytest.raises(ValueError):
            restore(lane, terms=wrong)
    stopped = replace(lane, ticket=lane.ticket.model_copy(update={"stopped": NOW}))
    for state in (
        restore(withdrawn=True),
        restore(lane, withdrawn=True),
        restore(stopped),
    ):
        assert isinstance(state.next_step, Blocked)
        with pytest.raises(ValueError):
            state.binding(NOW)
