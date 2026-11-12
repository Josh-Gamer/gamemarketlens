"""New strategic timing is explicit, request-bound and independent of fees/news."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.strategy_capacity import (
    C_SYNTHETIC_COST_VERSION,
    C_WIRE_BYTES,
)
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)

if TYPE_CHECKING:
    from test_automatic_official_web_planning import web_policy
    from test_automatic_research_planning import compile, context, target
    from test_strategy_core import NOW
    from test_strategy_role_wait import role_plan
else:
    from tests.unit.test_automatic_official_web_planning import web_policy
    from tests.unit.test_automatic_research_planning import compile, context, target
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_role_wait import role_plan

from tools.verification.strategy_fixtures import originals


def policy(comparisons: int, *, selected: bool, ongoing: bool) -> UniformResearchPolicy:
    values = web_policy(comparisons=comparisons, ongoing=ongoing).model_dump()
    values["strategy_cost"].update(
        version=C_SYNTHETIC_COST_VERSION, request_bytes=C_WIRE_BYTES
    )
    if selected:
        values["strategic_wait"] = "strategic-role-wait-v1"
    return UniformResearchPolicy.model_validate(values)


@pytest.mark.parametrize("comparisons", [0, 3, 5])
@pytest.mark.parametrize("ongoing", [False, True])
@pytest.mark.parametrize("translate", [False, True])
def test_timing_preserves_calls_cost_and_unrelated_phase_bounds(
    comparisons: int, ongoing: bool, translate: bool
) -> None:
    old = compile(
        policy(comparisons, selected=False, ongoing=ongoing), translate=translate
    )
    new = compile(
        policy(comparisons, selected=True, ongoing=ongoing), translate=translate
    )
    assert old.model_plan.deadline_seconds == 270
    assert new.model_plan.deadline_seconds == new.budget.strategy_model_seconds == 960
    for record in (old.policy, old.model_plan, old.budget):
        assert "strategic_wait" not in record.model_dump(mode="json")
    for record in (new.policy, new.model_plan, new.budget):
        assert (
            record.model_dump(mode="json")["strategic_wait"] == "strategic-role-wait-v1"
        )
    assert new.stages == old.stages
    assert new.source_charges == old.source_charges
    assert new.model_calls == old.model_calls
    assert new.reserved_usd_nano == old.reserved_usd_nano
    assert new.policy.maximum_source_calls == old.policy.maximum_source_calls
    assert new.attempt_id == old.attempt_id
    assert new.request_sha256 == old.request_sha256
    assert new.sha256 != old.sha256
    assert AutomaticResearchPlan.model_validate_json(old.model_dump_json()) == old
    assert AutomaticResearchPlan.model_validate_json(new.model_dump_json()) == new
    before, after = (
        ProductJobPhaseInventory.automatic(old),
        ProductJobPhaseInventory.automatic(new),
    )
    for a, b in zip(before.phases, after.phases, strict=True):
        assert b.phase == a.phase
        assert b.seconds == a.seconds + (690 if a.phase == "strategy" else 0)
    assert after.protected_headroom_seconds >= 60
    assert after.execution_seconds == new.deadline_seconds
    assert (new.deadline_at - old.deadline_at).total_seconds() in (660, 720)
    assert (
        ProductJobQuote.automatic(new).risk_units
        == ProductJobQuote.automatic(old).risk_units
    )
    new.require_bound(context(), new.policy, NOW)
    with pytest.raises(ValueError):
        new.require_bound(context(), old.policy, NOW)
    if ongoing:
        assert new.model_plan.expires_at == new.deadline_at
        assert all(
            g.expires_at == new.deadline_at for g in new.model_plan.source_grants
        )
    binding = target(new, originals(NOW)[0])
    if binding.plan is not None:
        assert binding.plan.model_plan == new.model_plan
        assert binding.plan.deadline_seconds == (
            len(binding.plan.profiles) * 114 + len(binding.plan.histories) * 102 + 1350
        )


@pytest.mark.parametrize("bad", [None, "strategic-role-wait-v2", True, 960])
def test_changed_profile_or_mismatched_deadline_is_rejected(bad: object) -> None:
    value = role_plan().model_dump()
    value["strategic_wait"] = bad
    with pytest.raises(ValueError):
        StrategyPlan.model_validate(value)


def test_unbound_extended_deadline_and_legacy_budget_rejected() -> None:
    old = role_plan(selected=False).model_dump()
    old["deadline_seconds"] = 960
    with pytest.raises(ValueError):
        StrategyPlan.model_validate(old)
    budget = compile(policy(3, selected=True, ongoing=True)).budget.model_dump()
    budget["version"] = "automatic-product-v5"
    budget.pop("source_reservations")
    with pytest.raises(ValueError):
        AutomaticProductBudget.model_validate(budget)


def test_finite_source_permission_is_not_silently_extended() -> None:
    values = policy(3, selected=False, ongoing=True).model_dump()
    old = compile(UniformResearchPolicy.model_validate(values))
    values["source_grants"][0]["expires_at"] = old.deadline_at + timedelta(seconds=1)
    values["strategic_wait"] = "strategic-role-wait-v1"
    selected = UniformResearchPolicy.model_validate(values)
    with pytest.raises(ValueError, match="External authority"):
        compile(selected)
