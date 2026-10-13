"""B timing is immutable product data, not session or dispatch permission."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.research_reports.competition_product_budget import (
    CompetitionProductBudget,
)
from game_market_intel.research_reports.execution_wait_budget import (
    require_product_execution_budget,
)

if TYPE_CHECKING:
    from test_daily_product_usage import attempt
else:
    from tests.unit.test_daily_product_usage import attempt


@pytest.mark.parametrize(
    ("profiles", "histories", "report", "strategy"),
    [
        (0, 1, 1980, 720),
        (1, 0, 1980, 720),
        (1, 1, 2100, 840),
        (4, 1, 2400, 1140),
        (6, 6, 3180, 1920),
    ],
)
def test_versioned_budget_uses_finite_inventory(
    profiles: int,
    histories: int,
    report: int,
    strategy: int,
) -> None:
    budget = CompetitionProductBudget(
        authority_revision=1,
        profiles=profiles,
        histories=histories,
    )
    assert budget.lease_seconds("report") == report
    assert budget.lease_seconds("strategy") == strategy
    with pytest.raises(ValueError, match="translation"):
        budget.lease_seconds("translation")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("version", "competition-product-v2"),
        ("authority_revision", 0),
        ("authority_revision", True),
        ("authority_revision", 2_147_483_648),
        ("profiles", "1"),
        ("profiles", True),
        ("profiles", 7),
        ("histories", 0.0),
        ("histories", -1),
        ("lease_seconds", 9999),
    ],
)
def test_budget_rejects_forged_or_coerced_fields(field: str, value: Any) -> None:
    raw: dict[str, Any] = dict(
        version="competition-product-v1",
        authority_revision=1,
        profiles=1,
        histories=1,
    )
    raw[field] = value
    with pytest.raises(ValidationError):
        CompetitionProductBudget.model_validate(raw)


def test_old_products_keep_exact_json_and_thirty_minutes() -> None:
    old = attempt(expanded=True)
    assert "execution_budget" not in old.model_dump()
    wire = old.model_dump_json()
    read = ProductAttempt.model_validate_json(wire)
    assert read.model_dump_json() == wire
    assert read.expires_at == old.created_at + timedelta(minutes=30)
    with pytest.raises(ValueError, match="lease"):
        read.require_live(read.expires_at)


def test_b_deadline_survives_reopen_closure_and_does_not_grant_session() -> None:
    old = attempt(expanded=True)
    raw = old.model_dump()
    raw["execution_budget"] = CompetitionProductBudget(
        authority_revision=2,
        profiles=6,
        histories=6,
    )
    value = ProductAttempt.model_validate(raw)
    restored = ProductAttempt.model_validate_json(value.model_dump_json())
    assert restored == value
    assert value.expires_at == value.created_at + timedelta(minutes=53)
    value.require_live(value.created_at + timedelta(minutes=31))
    with pytest.raises(ValueError, match="lease"):
        value.require_live(value.expires_at)
    with pytest.raises(SessionAuthorizationRequired):
        require_product_execution_budget(value, "research", value.created_at, None)
    failed = value.expire_after_fencing(value.expires_at)
    assert failed.execution_budget == value.execution_budget
    assert failed.expires_at == value.expires_at
    assert all(s.state == "cancelled" for s in failed.stages)
    assert failed.result is None
    original_usage = DailyUsage.from_attempts(old.owner_user_id, old.window, [old])
    b_usage = DailyUsage.from_attempts(value.owner_user_id, value.window, [value])
    assert b_usage == original_usage


@pytest.mark.parametrize("kind", ["report", "translation"])
def test_b_budget_cannot_extend_a_product_without_strategic_stages(kind: Any) -> None:
    raw = attempt(kind=kind).model_dump()
    raw["execution_budget"] = CompetitionProductBudget(
        authority_revision=1,
        profiles=1,
        histories=0,
    )
    with pytest.raises(ValidationError, match="strategic product"):
        ProductAttempt.model_validate(raw)
