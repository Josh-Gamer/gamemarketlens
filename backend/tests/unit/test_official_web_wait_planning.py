"""Explicit receipt waiting does not rewrite old requests or increase charges."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)

if TYPE_CHECKING:
    from test_automatic_official_web_planning import product, web_policy
    from test_automatic_research_planning import compile, context
    from test_continuing_research_policy import compile_at
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_official_web_planning import product, web_policy
    from tests.unit.test_automatic_research_planning import compile, context
    from tests.unit.test_continuing_research_policy import compile_at
    from tests.unit.test_strategy_core import NOW


def waiting_policy(
    *, comparisons: int = 3, ongoing: bool = False
) -> UniformResearchPolicy:
    raw = web_policy(comparisons=comparisons, ongoing=ongoing).model_dump()
    raw["official_web"]["accounting_wait"] = "official-web-accounting-wait-v1"
    return UniformResearchPolicy.model_validate(raw)


@pytest.mark.parametrize("comparisons", [0, 3, 5])
@pytest.mark.parametrize("translate", [False, True])
def test_new_wait_budget_preserves_calls_risk_attempts_and_collection_caps(
    comparisons: int, translate: bool
) -> None:
    old = compile(web_policy(comparisons=comparisons), translate=translate)
    plan = compile(waiting_policy(comparisons=comparisons), translate=translate)
    old_phases, phases = (
        ProductJobPhaseInventory.automatic(value) for value in (old, plan)
    )
    assert plan.deadline_seconds == old.deadline_seconds + 1800
    assert phases.execution_seconds == plan.deadline_seconds
    assert phases.protected_headroom_seconds == old_phases.protected_headroom_seconds
    assert plan.budget.official_web_seconds == old.budget.official_web_seconds == 270
    assert plan.budget.news_seconds == old.budget.news_seconds
    assert (
        plan.budget.strategy_model_seconds == old.budget.strategy_model_seconds == 270
    )
    for row, previous in zip(phases.phases, old_phases.phases, strict=True):
        assert row.phase == previous.phase
        assert row.seconds == previous.seconds + (1800 if row.phase == "news" else 0)
    assert plan.policy.maximum_source_calls == old.policy.maximum_source_calls
    assert plan.model_calls == old.model_calls
    assert plan.stages == old.stages
    assert plan.source_charges == old.source_charges
    assert plan.reserved_usd_nano == old.reserved_usd_nano
    assert product(plan).held_units == product(old).held_units
    assert not product(plan).successful_report
    assert plan.sha256 != old.sha256
    with pytest.raises(ValueError, match="differs from its admission quote"):
        ProductJobQuote.automatic(old).require_same_plan(
            ProductJobQuote.automatic(plan)
        )


def test_saved_old_request_does_not_gain_waiting_or_new_expiry() -> None:
    old = compile(web_policy(ongoing=True), translate=True)
    old_bytes, old_hash = old.model_dump_json(), old.sha256
    updated = waiting_policy(ongoing=True)
    new = compile(updated, translate=True)
    reopened = AutomaticResearchPlan.model_validate_json(old_bytes)
    assert reopened.model_dump_json() == old_bytes
    assert reopened.sha256 == old_hash
    assert reopened.deadline_at == old.deadline_at
    assert reopened.budget.official_web_accounting_seconds == 0
    assert reopened.policy.official_web is not None
    assert "accounting_wait" not in reopened.policy.official_web.model_dump()
    assert "official_web_accounting_wait" not in reopened.budget.model_dump()
    assert new.budget.official_web_accounting_seconds == 1800
    assert new.budget.plan_sha256 == new.sha256
    assert new.model_plan.expires_at == new.deadline_at
    with pytest.raises(ValueError):
        reopened.require_bound(context(), updated, NOW)


@pytest.mark.parametrize("owner", [1, 2, 10000])
def test_continuing_policy_new_wait_is_finite_and_owner_bound(owner: int) -> None:
    policy = waiting_policy(ongoing=True)
    first = compile_at(policy, NOW, owner)
    later = compile_at(policy, NOW + timedelta(days=30), owner)
    for plan in (first, later):
        assert plan.model_plan.expires_at == plan.deadline_at
        assert (
            plan.budget.official_web_accounting_wait
            == "official-web-accounting-wait-v1"
        )
        assert plan.budget.official_web_accounting_seconds == 1800
        plan.require_bound(context(owner), policy, plan.created_at)
        with pytest.raises(ValueError):
            plan.require_bound(context(owner + 1), policy, plan.created_at)
    assert first.deadline_seconds == later.deadline_seconds
    assert first.sha256 != later.sha256
    assert policy.expires_at is None


@pytest.mark.parametrize(
    "bad", [True, 1800, "1800", "official-web-accounting-wait-v2", {}]
)
def test_wait_cannot_be_an_unversioned_or_caller_selected_duration(bad: Any) -> None:
    raw = web_policy().model_dump()
    raw["official_web"]["accounting_wait"] = bad
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(raw)
    budget = compile(web_policy()).budget.model_dump()
    budget["official_web_accounting_wait"] = bad
    with pytest.raises(ValidationError):
        AutomaticProductBudget.model_validate(budget)


def test_wait_cannot_be_injected_into_a_legacy_budget() -> None:
    with pytest.raises(ValidationError, match="complete web budget"):
        AutomaticProductBudget(
            policy_revision=1,
            plan_sha256="a" * 64,
            profiles=1,
            histories=1,
            official_web_accounting_wait="official-web-accounting-wait-v1",
        )


def test_new_wait_does_not_extend_external_permission() -> None:
    original = web_policy(ongoing=True)
    old = compile(original)
    raw = original.model_dump()
    raw["official_web"]["provider_permission"]["expires_at"] = (
        old.deadline_at + timedelta(seconds=1)
    )
    finite = UniformResearchPolicy.model_validate(raw)
    compile(finite)
    raw["official_web"]["accounting_wait"] = "official-web-accounting-wait-v1"
    longer = UniformResearchPolicy.model_validate(raw)
    with pytest.raises(ValidationError):
        compile(longer)
    assert longer.official_web is not None
    assert (
        longer.official_web.provider_permission.expires_at
        == old.deadline_at + timedelta(seconds=1)
    )
