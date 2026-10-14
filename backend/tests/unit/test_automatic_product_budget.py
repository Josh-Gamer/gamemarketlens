"""Request-scoped automatic budgets preserve existing accounting and history."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, policy
    from test_daily_product_usage import attempt
else:
    from tests.unit.test_automatic_research_planning import compile, policy
    from tests.unit.test_daily_product_usage import attempt


@pytest.mark.parametrize(
    ("profiles", "histories", "seconds"),
    [
        (0, 0, 1800),
        (0, 1, 1980),
        (1, 1, 2100),
        (1, 0, 1980),
        (4, 1, 2400),
        (6, 1, 2640),
    ],
)
def test_finite_source_inventory_sets_total_budget(
    profiles: int, histories: int, seconds: int
) -> None:
    value = AutomaticProductBudget(
        policy_revision=1, plan_sha256="a" * 64, profiles=profiles, histories=histories
    )
    assert value.lease_seconds("report") == seconds
    expected_collection = (
        profiles * 114 + histories * 102 + (30 if profiles + histories else 0)
    )
    assert value.collection_seconds == expected_collection
    for kind in ("strategy", "translation"):
        with pytest.raises(ValueError, match="new report"):
            value.lease_seconds(kind)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("policy_revision", True),
        ("policy_revision", 0),
        ("policy_revision", 2_147_483_648),
        ("plan_sha256", "A" * 64),
        ("plan_sha256", ""),
        ("profiles", 7),
        ("profiles", "1"),
        ("histories", 2),
        ("histories", False),
        ("seconds", 99999),
    ],
)
def test_wire_budget_rejects_coercion_and_unbounded_inventory(
    field: str, value: Any
) -> None:
    raw = dict(policy_revision=1, plan_sha256="a" * 64, profiles=1, histories=1)
    with pytest.raises(ValidationError):
        AutomaticProductBudget.model_validate({**raw, field: value})


def test_execution_hash_and_revision_survive_reopen_without_changing_usage() -> None:
    plan = compile(policy())
    original = attempt(expanded=True)
    bound = ProductAttempt.model_validate(
        {**original.model_dump(), "execution_budget": plan.budget}
    )
    read = ProductAttempt.model_validate_json(bound.model_dump_json())
    assert read.execution_budget == plan.budget
    assert plan.budget.plan_sha256 == plan.sha256
    assert plan.budget.policy_revision == plan.policy.revision
    assert read.expires_at == read.created_at + timedelta(seconds=2400)
    assert DailyUsage.from_attempts(read.owner_user_id, read.window, [read]) == (
        DailyUsage.from_attempts(original.owner_user_id, original.window, [original])
    )
    expired = read.expire_after_fencing(read.expires_at)
    assert expired.execution_budget == read.execution_budget
    assert expired.expires_at == read.expires_at
    assert expired.result is None
    assert all(stage.state == "cancelled" for stage in expired.stages)
    other_game = compile(policy(), game=1)
    assert other_game.budget.plan_sha256 != plan.budget.plan_sha256
    assert other_game.deadline_seconds == plan.deadline_seconds


def test_automatic_budget_cannot_extend_translation_or_standalone_strategy() -> None:
    value = compile(policy()).budget
    for kind in ("translation", "strategy"):
        with pytest.raises(ValidationError):
            ProductAttempt.model_validate(
                {
                    **attempt(kind=kind, expanded=kind == "strategy").model_dump(),
                    "execution_budget": value,
                }
            )
