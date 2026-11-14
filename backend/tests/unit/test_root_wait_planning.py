"""Root timing is explicit; later phases, calls, fees and old budgets are retained."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.root_wait_budget import (
    ROOT_AFTER_SYNTHESIS_SECONDS,
    ROOT_BETWEEN_ROLES_SECONDS,
    ROOT_EXTRACTION_SECONDS,
    ROOT_OPERATION_SECONDS,
    ROOT_PERMIT_SECONDS,
    ROOT_SOURCE_HANDOFF_SECONDS,
    ROOT_SOURCE_SECONDS,
    ROOT_SYNTHESIS_SECONDS,
    RootExecutionWindow,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, context
    from test_strategy_core import NOW
    from test_strategy_wait_planning import policy
else:
    from tests.unit.test_automatic_research_planning import compile, context
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_wait_planning import policy


@pytest.mark.parametrize("comparisons", [0, 3, 5])
@pytest.mark.parametrize("ongoing", [False, True])
@pytest.mark.parametrize("translate", [False, True])
@pytest.mark.parametrize("strategic", [False, True])
def test_root_wait_changes_only_its_phase_and_preserves_old_bytes(
    comparisons: int, ongoing: bool, translate: bool, strategic: bool
) -> None:
    prior_policy = policy(comparisons, selected=strategic, ongoing=ongoing)
    old = compile(prior_policy, translate=translate)
    values = prior_policy.model_dump()
    values["root_wait"] = "root-role-wait-v1"
    current_policy = UniformResearchPolicy.model_validate(values)
    new = compile(current_policy, translate=translate)
    assert "root_wait" not in old.policy.model_dump(mode="json")
    assert "root_wait" not in old.budget.model_dump(mode="json")
    assert new.policy.root_wait == new.budget.root_wait == "root-role-wait-v1"
    assert old.budget.root_operation_seconds == 270
    assert new.budget.root_operation_seconds == 1110
    assert new.deadline_seconds == old.deadline_seconds + 840
    assert new.stages == old.stages
    assert new.source_charges == old.source_charges
    assert new.model_calls == old.model_calls
    assert new.reserved_usd_nano == old.reserved_usd_nano
    assert new.policy.maximum_source_calls == old.policy.maximum_source_calls
    assert new.request_sha256 == old.request_sha256
    assert new.attempt_id == old.attempt_id
    assert new.sha256 != old.sha256
    assert new.model_plan.deadline_seconds == old.model_plan.deadline_seconds
    before, after = (
        ProductJobPhaseInventory.automatic(old),
        ProductJobPhaseInventory.automatic(new),
    )
    for a, b in zip(before.phases, after.phases, strict=True):
        assert a.phase == b.phase
        assert b.seconds == a.seconds + (840 if a.phase == "research" else 0)
    assert after.execution_seconds == new.deadline_seconds
    assert after.protected_headroom_seconds == before.protected_headroom_seconds
    assert after.protected_headroom_seconds >= 60
    assert (
        ProductJobQuote.automatic(new).risk_units
        == ProductJobQuote.automatic(old).risk_units
    )
    for plan in (old, new):
        assert AutomaticResearchPlan.model_validate_json(plan.model_dump_json()) == plan
    new.require_bound(context(), current_policy, NOW)
    with pytest.raises(ValueError):
        new.require_bound(context(), prior_policy, NOW)


def test_root_timing_cannot_borrow_later_role_or_closure_time() -> None:
    assert ROOT_OPERATION_SECONDS == (
        ROOT_SOURCE_SECONDS
        + ROOT_SOURCE_HANDOFF_SECONDS
        + ROOT_EXTRACTION_SECONDS
        + ROOT_BETWEEN_ROLES_SECONDS
        + ROOT_SYNTHESIS_SECONDS
        + ROOT_AFTER_SYNTHESIS_SECONDS
    )
    assert ROOT_PERMIT_SECONDS == ROOT_OPERATION_SECONDS + 30


def test_finite_source_permission_cannot_be_extended_by_new_root_budget() -> None:
    values = policy(3, selected=True, ongoing=True).model_dump()
    old = compile(UniformResearchPolicy.model_validate(values))
    values["source_grants"][0]["expires_at"] = old.deadline_at + timedelta(seconds=1)
    values["root_wait"] = "root-role-wait-v1"
    with pytest.raises(ValueError, match="External authority"):
        compile(UniformResearchPolicy.model_validate(values))


@pytest.mark.parametrize("bad", ["root-role-wait-v2", True, 1110])
def test_unknown_root_profile_rejected(bad: object) -> None:
    values = policy(3, selected=True, ongoing=True).model_dump()
    values["root_wait"] = bad
    with pytest.raises(ValueError):
        UniformResearchPolicy.model_validate(values)


def test_root_profile_rejected_on_legacy_budget() -> None:
    budget = compile(policy(3, selected=True, ongoing=True)).budget.model_dump()
    budget.update(version="automatic-product-v5", root_wait="root-role-wait-v1")
    budget.pop("source_reservations")
    with pytest.raises(ValueError):
        AutomaticProductBudget.model_validate(budget)


def window() -> RootExecutionWindow:
    return RootExecutionWindow(
        profile="root-role-wait-v1",
        owner_user_id=UUID(int=1),
        request_id=UUID(int=2),
        request_sha256="a" * 64,
        operation_id=UUID(int=3),
        plan_sha256="b" * 64,
        started_at=NOW,
        deadline_at=NOW + timedelta(seconds=1110),
    )


@pytest.mark.parametrize("delta", [-1, 1, 840])
def test_fixed_root_clock_cannot_be_renewed_or_shortened(delta: int) -> None:
    values = window().model_dump()
    values["deadline_at"] += timedelta(seconds=delta)
    with pytest.raises(ValueError):
        RootExecutionWindow.model_validate(values)


def test_root_clock_roundtrip_and_nonzero_bindings() -> None:
    exact = window()
    assert RootExecutionWindow.model_validate_json(exact.model_dump_json()) == exact
    for field in ("owner_user_id", "request_id", "operation_id"):
        values = exact.model_dump()
        values[field] = UUID(int=0)
        with pytest.raises(ValueError):
            RootExecutionWindow.model_validate(values)
