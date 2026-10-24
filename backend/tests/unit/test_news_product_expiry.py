"""C product expiry preserves saved evidence and distinguishes unpaid/unknown work.

These are deterministic domain and owned-reader tests with UoW doubles. They do
not prove SQL fencing or natural whole-worker deadline expiry.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    ProductExecutionBinding,
)
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.services.owned_news import NewsView, OwnedNewsService

if TYPE_CHECKING:
    from test_automatic_news_planning import usage
    from test_news_snapshot import capture
    from test_owned_news import unit
    from test_saved_news import fixture
else:
    from tests.unit.test_automatic_news_planning import usage
    from tests.unit.test_news_snapshot import capture
    from tests.unit.test_owned_news import unit
    from tests.unit.test_saved_news import fixture


@pytest.mark.parametrize("kind", ["reviewed", "empty", "identity"])
@pytest.mark.parametrize("disposition", ["planned", "claimed", "dispatched"])
def test_expired_product_keeps_saved_c_and_exact_remaining_risk(
    kind: Literal["reviewed", "empty", "identity"],
    disposition: Literal["planned", "claimed", "dispatched"],
) -> None:
    case = fixture(kind, ongoing=True, source_failure=kind == "reviewed")
    plan = case.evidence.execution
    current = case.evidence.after
    original_c = current.stages[:4]
    frozen_payload, frozen_root = case.value.to_bytes(), case.canonical
    next_stage = next(s for s in current.stages if s.stage == "strategic_synthesis")
    assert next_stage.state == "planned" and next_stage.cost_policy is not None
    binding = ProductExecutionBinding(
        kind="strategy",
        request=ModelRequestBinding(
            operation_id=UUID(int=1860),
            stage="extraction",
            model=next_stage.cost_policy.model,
            request_sha256="9" * 64,
        ),
    )
    now = case.value.completed_at + timedelta(seconds=1)
    if disposition != "planned":
        current = current.claim_bound(binding, now)
        if disposition == "dispatched":
            current = current.confirm_invocation(binding, now + timedelta(seconds=1))
    before = usage(current)
    deadline = current.expires_at
    assert deadline == plan.deadline_at
    current.require_live(deadline - timedelta(microseconds=1))
    with pytest.raises(ValueError, match="not ended"):
        current.expire_after_fencing(deadline - timedelta(microseconds=1))
    with pytest.raises(ValueError, match="lease"):
        current.require_live(deadline)
    with pytest.raises(ValueError, match="lease"):
        current.claim_bound(binding, deadline)
    with pytest.raises(ValueError, match="lease"):
        current.dispatch("strategic_synthesis", deadline)

    # This domain API requires an independently fenced worker. Calling it here
    # does not claim that an actual SQL worker lease was fenced by the test.
    closed = current.expire_after_fencing(deadline)
    assert closed.closed_at == deadline and closed.result is None
    assert closed.original == current.original
    assert closed.news_absence == current.news_absence
    assert closed.execution_budget == current.execution_budget == plan.budget
    assert closed.expires_at == deadline
    assert closed.stages[:4] == original_c
    selected = next(s for s in closed.stages if s.stage == "strategic_synthesis")
    assert (
        selected.state
        == {
            "planned": "cancelled",
            "claimed": "unconfirmed",
            "dispatched": "uncertain",
        }[disposition]
    )
    assert selected.actual_units is None
    assert selected.execution == (None if disposition == "planned" else binding)
    for earlier, later in zip(current.stages, closed.stages, strict=True):
        if earlier.state == "planned":
            assert later.state == "cancelled" and later.actual_units is None
        elif earlier.state in {"settled", "no_evidence"}:
            assert later == earlier
    totals = usage(closed)
    assert totals.paid_attempts == before.paid_attempts == 1
    assert totals.successful_reports == before.successful_reports == 0
    assert totals.reserved_reports == totals.reserved_attempts == 0
    assert totals.spent_units == before.spent_units == closed.spent_units
    retained = next_stage.reserved_units if disposition != "planned" else 0
    assert totals.held_units == closed.held_units == retained
    released = sum(s.reserved_units for s in current.stages if s.state == "planned")
    assert before.held_units - totals.held_units == released
    assert closed.expire_after_fencing(deadline + timedelta(days=1)) == closed
    serialized = closed.model_dump_json()
    stored = closed.model_dump(mode="json")
    assert "successful_report" not in stored and "expires_at" not in stored
    assert ProductAttempt.model_validate_json(serialized) == closed

    # Read against the CLOSED authoritative journal, not a stale open fixture.
    snapshot = replace(capture(case), attempt=closed)
    reopened_at = deadline + timedelta(days=30)
    assert snapshot.validate(frozen_root, now=reopened_at) == case.value
    uow = unit(case)
    uow.news_outcomes.read_report.return_value = snapshot
    factory = Mock(return_value=uow)
    service = OwnedNewsService(factory, clock=lambda: reopened_at)
    assert service.read(case.value.owner_user_id, case.value.original.report_id) == (
        NewsView(frozen_root, case.value)
    )
    factory.assert_called_once_with(case.value.owner_user_id)
    uow.commit.assert_not_called()
    uow.strategy.command.assert_not_called()
    assert case.value.to_bytes() == frozen_payload and case.canonical == frozen_root
    assert snapshot.attempt.model_dump_json() == serialized
