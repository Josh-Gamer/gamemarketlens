"""Bounded commercial planning stays within one owned product request.

These are offline contract checks, not source/model dispatch or cost acceptance.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import DailyUsage, VerifiedProductResult
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformGamalyticPolicy,
    UniformResearchPolicy,
)

if TYPE_CHECKING:
    from test_automatic_news_planning import (
        attempt,
        news_policy,
        root_finished,
        usage,
    )
    from test_automatic_research_planning import compile, context, policy
    from test_continuing_research_policy import compile_at, continuing
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_news_planning import (
        attempt,
        news_policy,
        root_finished,
        usage,
    )
    from tests.unit.test_automatic_research_planning import compile, context, policy
    from tests.unit.test_continuing_research_policy import compile_at, continuing
    from tests.unit.test_strategy_core import NOW


def gamalytic_policy(
    *, comparisons: int = 3, ongoing: bool = False, **changes: Any
) -> UniformResearchPolicy:
    data = news_policy(
        ongoing=ongoing, version="uniform-research-policy-v7"
    ).model_dump()
    data["maximum_comparisons"] = comparisons
    data["news"]["maximum_subjects"] = 1 + comparisons
    data.update(
        version="uniform-research-policy-v8",
        gamalytic={
            "permission": {
                **data["profile_permission"],
                "authorization_reference": "synthetic-gamalytic-detail-use",
            },
            "supplier_allowance_sha256": "d" * 64,
            "source_charge": "explicitly-included-no-incremental-charge",
            "maximum_comparison_details": comparisons,
        },
    )
    data.update(changes)
    return UniformResearchPolicy.model_validate(data)


def news_predecessor(current: UniformResearchPolicy) -> UniformResearchPolicy:
    data = current.model_dump()
    data.pop("gamalytic")
    data["version"] = "uniform-research-policy-v7"
    return UniformResearchPolicy.model_validate(data)


@pytest.mark.parametrize("comparisons", [0, 3, 5])
@pytest.mark.parametrize("translate", [False, True])
def test_explicit_detail_inventory_adds_source_time_not_model_roles(
    comparisons: int, translate: bool
) -> None:
    current = gamalytic_policy(comparisons=comparisons)
    selected = compile(current, translate=translate)
    previous = compile(news_predecessor(current), translate=translate)
    details = 1 + comparisons
    comparison_seconds = comparisons * 120 + 30 if comparisons else 0

    assert current.gamalytic is not None
    assert current.gamalytic.maximum_details == details
    assert current.gamalytic.detail_contract == "gamalytic-detail-v1"
    assert current.gamalytic.permission != current.profile_permission
    assert selected.version == "automatic-research-plan-v6"
    assert selected.budget.version == "automatic-product-v5"
    assert selected.budget.gamalytic_details == details
    assert selected.budget.gamalytic_target_seconds == 150
    assert selected.budget.gamalytic_comparison_seconds == comparison_seconds
    assert selected.deadline_seconds == (
        previous.deadline_seconds + 150 + comparison_seconds
    )
    assert current.maximum_source_calls == (
        previous.policy.maximum_source_calls + details
    )
    assert selected.model_calls == previous.model_calls == (7 if translate else 6)
    assert selected.stages == previous.stages
    # Same fixture costs prove inventory preservation, not real token adequacy.
    assert selected.reserved_usd_nano == previous.reserved_usd_nano
    assert selected.budget.plan_sha256 == selected.sha256
    assert selected.model_plan.version == "strategic-plan-v3"
    assert selected.selected_object_sha256 == previous.selected_object_sha256
    assert selected.sha256 != previous.sha256
    assert AutomaticResearchPlan.model_validate_json(selected.model_dump_json()) == (
        selected
    )


@pytest.mark.parametrize("owner,game", [(1, 0), (2, 1), (100000, 0)])
def test_commercial_plan_keeps_owner_request_and_selected_game_binding(
    owner: int, game: int
) -> None:
    current = gamalytic_policy()
    selected = compile(current, owner=owner, game=game)
    assert selected.owner_user_id == UUID(int=owner)
    assert selected.attempt_id == context(owner).attempt_id
    assert selected.request_sha256 == context(owner).request_sha256
    assert selected.policy.acceptance_owners == ()
    assert selected.model_plan.owner_user_id == selected.owner_user_id
    selected.require_bound(context(owner), current, NOW)
    assert selected.sha256 != compile(current, owner=owner + 1, game=game).sha256
    assert selected.sha256 != compile(current, owner=owner, game=1 - game).sha256
    for wrong in (
        context(owner + 1),
        context(owner, attempt=101),
        ProductExecutionContext(UUID(int=owner), UUID(int=100), "b" * 64),
    ):
        with pytest.raises(ValueError):
            selected.require_bound(wrong, current, NOW)


@pytest.mark.parametrize(
    "field", ["model_text", "model_metrics", "display", "export", "synthetic"]
)
def test_commercial_purpose_and_synthetic_authority_are_independent(field: str) -> None:
    data = gamalytic_policy().model_dump()
    data["gamalytic"]["permission"][field] = False
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(data)


@pytest.mark.parametrize(
    "field",
    [
        "permission",
        "supplier_allowance_sha256",
        "source_charge",
        "maximum_comparison_details",
    ],
)
def test_commercial_policy_requires_explicit_permission_and_inventory(
    field: str,
) -> None:
    data = gamalytic_policy().model_dump()["gamalytic"]
    data.pop(field)
    with pytest.raises(ValidationError):
        UniformGamalyticPolicy.model_validate(data)


@pytest.mark.parametrize(
    "field,value",
    [
        ("supplier_allowance_sha256", ""),
        ("supplier_allowance_sha256", "d" * 63),
        ("supplier_allowance_sha256", "G" * 64),
        ("source_charge", "assumed-free"),
        ("detail_contract", "gamalytic-detail-v99"),
        ("maximum_comparison_details", -1),
        ("maximum_comparison_details", 6),
        ("maximum_comparison_details", True),
    ],
)
def test_commercial_policy_rejects_unbounded_or_unqualified_fields(
    field: str, value: object
) -> None:
    data = gamalytic_policy().model_dump()["gamalytic"]
    data[field] = value
    with pytest.raises(ValidationError):
        UniformGamalyticPolicy.model_validate(data)


def test_commercial_comparison_inventory_cannot_exceed_b_selection_bound() -> None:
    data = gamalytic_policy(comparisons=3).model_dump()
    data["gamalytic"]["maximum_comparison_details"] = 4
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(data)
    data["gamalytic"]["maximum_comparison_details"] = 1
    selected = compile(UniformResearchPolicy.model_validate(data))
    assert selected.budget.profiles == 4
    assert selected.budget.gamalytic_details == 2


@pytest.mark.parametrize("field", ["news", "gamalytic"])
@pytest.mark.parametrize("missing", [False, True])
def test_v8_requires_both_c_inventories(field: str, missing: bool) -> None:
    data = gamalytic_policy().model_dump()
    if missing:
        data.pop(field)
    else:
        data[field] = None
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(data)


@pytest.mark.parametrize("version", [4, 7])
def test_previous_news_policy_cannot_authorize_commercial_details(version: int) -> None:
    data = news_policy(version=f"uniform-research-policy-v{version}").model_dump()
    data["gamalytic"] = gamalytic_policy().model_dump()["gamalytic"]
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(data)


@pytest.mark.parametrize("version", [1, 2, 3, 4, 5])
def test_commercial_policy_cannot_use_an_older_automatic_plan(version: int) -> None:
    data = compile(gamalytic_policy()).model_dump()
    data["version"] = f"automatic-research-plan-v{version}"
    with pytest.raises(ValidationError):
        AutomaticResearchPlan.model_validate(data)


@pytest.mark.parametrize("version", [1, 2, 3, 4])
def test_commercial_details_cannot_enter_an_older_budget(version: int) -> None:
    data = compile(gamalytic_policy()).budget.model_dump()
    data["version"] = f"automatic-product-v{version}"
    if version in {1, 3}:
        data.pop("news_subjects")
    with pytest.raises(ValidationError):
        AutomaticProductBudget.model_validate(data)


@pytest.mark.parametrize("details", [None, 0, 7, True])
def test_commercial_budget_requires_a_bounded_detail_count(details: object) -> None:
    data = compile(gamalytic_policy()).budget.model_dump()
    data["gamalytic_details"] = details
    with pytest.raises(ValidationError):
        AutomaticProductBudget.model_validate(data)


def test_commercial_budget_rejects_missing_or_excess_subject_counts() -> None:
    data = compile(gamalytic_policy()).budget.model_dump()
    for field in ("gamalytic_details", "news_subjects"):
        missing = {key: value for key, value in data.items() if key != field}
        with pytest.raises(ValidationError):
            AutomaticProductBudget.model_validate(missing)
    with pytest.raises(ValidationError):
        AutomaticProductBudget.model_validate({**data, "gamalytic_details": 5})
    target_only = compile(gamalytic_policy(comparisons=0)).budget.model_dump()
    target_only.update(profiles=0, histories=0)
    assert AutomaticProductBudget.model_validate(target_only).gamalytic_details == 1


@pytest.mark.parametrize("ongoing", [False, True])
def test_first_phase_session_coverage_does_not_shorten_source_permission(
    ongoing: bool,
) -> None:
    current = gamalytic_policy(ongoing=ongoing)
    selected = compile(current, session_seconds=150)
    before = selected.model_dump_json()
    with pytest.raises(SessionAuthorizationRequired):
        compile(current, session_seconds=149)
    data = current.model_dump()
    data["gamalytic"]["permission"]["expires_at"] = selected.deadline_at - timedelta(
        microseconds=1
    )
    with pytest.raises(ValueError):
        compile(UniformResearchPolicy.model_validate(data), session_seconds=150)
    data["gamalytic"]["permission"]["expires_at"] = selected.deadline_at
    if ongoing:
        compile(UniformResearchPolicy.model_validate(data), session_seconds=150)
    else:
        with pytest.raises(ValueError):
            compile(UniformResearchPolicy.model_validate(data), session_seconds=150)
        data["gamalytic"]["permission"]["expires_at"] = (
            selected.deadline_at + timedelta(microseconds=1)
        )
        compile(UniformResearchPolicy.model_validate(data), session_seconds=150)
    selected.require_bound(
        context(), current, selected.deadline_at - timedelta(microseconds=1)
    )
    with pytest.raises(ValueError):
        selected.require_bound(context(), current, selected.deadline_at)
    assert selected.model_dump_json() == before


@pytest.mark.parametrize("ongoing", [False, True])
def test_restored_commercial_permission_keeps_its_own_original_authority(
    ongoing: bool,
) -> None:
    current = gamalytic_policy(ongoing=ongoing)
    selected = compile(current)
    permission = selected.collection_permission("gamalytic")
    assert current.gamalytic is not None and permission is not None
    assert permission.authorization_reference == "synthetic-gamalytic-detail-use"
    assert permission != selected.collection_permission("profile")
    expected_expiry = (
        selected.deadline_at if ongoing else current.gamalytic.permission.expires_at
    )
    assert permission.expires_at == expected_expiry
    restored = AutomaticResearchPlan.model_validate_json(selected.model_dump_json())
    restored.require_bound(context(), current, NOW + timedelta(seconds=60))
    assert restored.collection_permission("gamalytic") == permission
    assert restored.deadline_at == selected.deadline_at
    with pytest.raises(ValueError):
        restored.require_bound(context(), current, selected.deadline_at)
    expired_permission = restored.collection_permission("gamalytic")
    assert expired_permission is not None
    assert expired_permission.expires_at == expected_expiry
    assert compile(news_predecessor(current)).collection_permission("gamalytic") is None


def test_continuing_commercial_permission_keeps_original_finite_execution() -> None:
    current = gamalytic_policy(ongoing=True)
    later = NOW + timedelta(days=3650)
    selected = compile_at(current, later)
    assert current.expires_at is None
    assert current.gamalytic is not None
    assert current.gamalytic.permission.expires_at is None
    assert current.gamalytic.permission.retention_until is None
    assert selected.deadline_at == later + timedelta(seconds=selected.deadline_seconds)
    assert selected.model_plan.expires_at == selected.deadline_at
    data = current.model_dump()
    data["gamalytic"]["permission"]["expires_at"] = NOW + timedelta(hours=2)
    finite = UniformResearchPolicy.model_validate(data)
    compile(finite)
    with pytest.raises(ValueError):
        compile_at(finite, later)


def test_commercial_plan_cannot_change_cost_synthetic_binding() -> None:
    data = compile(gamalytic_policy()).model_dump()
    data["root_cost"]["synthetic"] = False
    with pytest.raises(ValidationError):
        AutomaticResearchPlan.model_validate(data)


def test_model_stages_still_count_as_one_product_attempt() -> None:
    selected = compile(gamalytic_policy(), translate=True)
    reserved = attempt(selected)
    assert usage(reserved).reserved_attempts == 1
    assert usage(reserved).held_units == selected.reserved_usd_nano
    value = root_finished(reserved)
    for stage in value.stages[2:]:
        value = value.dispatch(stage.stage, NOW).settle(stage.stage, 1, NOW)
    result = VerifiedProductResult(
        owner_user_id=value.owner_user_id,
        attempt_id=value.attempt_id,
        report_id="report-000000000001",
        content_sha256="b" * 64,
        verified_at=NOW,
    )
    value = value.complete(result, NOW)
    assert (usage(value).paid_attempts, usage(value).successful_reports) == (1, 1)
    assert (usage(value).held_units, usage(value).spent_units) == (0, 7)
    assert value.complete(result, NOW) == value
    with pytest.raises(ValueError):
        DailyUsage.from_attempts(UUID(int=2), value.window, (value,))


def test_saved_root_without_finished_later_roles_is_not_full_success() -> None:
    value = root_finished(attempt(compile(gamalytic_policy())))
    closed = value.fail_after_fencing(NOW + timedelta(seconds=1))
    assert closed.original == value.original
    assert closed.result is None
    assert (usage(closed).paid_attempts, usage(closed).successful_reports) == (1, 0)
    assert usage(closed).spent_units == 2
    assert usage(closed).held_units == 0


def test_legacy_policy_plan_and_budget_bytes_do_not_gain_commercial_fields() -> None:
    examples = (
        (policy(), "automatic-research-plan-v1", 2400, 4),
        (continuing(), "automatic-research-plan-v1", 2400, 4),
        (news_policy(), "automatic-research-plan-v2", 3422, 6),
        (
            news_policy(version="uniform-research-policy-v7"),
            "automatic-research-plan-v5",
            3602,
            6,
        ),
    )
    for current, version, seconds, calls in examples:
        selected = compile(current)
        policy_bytes = current.model_dump_json()
        plan_bytes = selected.model_dump_json()
        budget_bytes = selected.budget.model_dump_json()
        assert "gamalytic" not in current.model_dump()
        assert "gamalytic_details" not in selected.budget.model_dump()
        assert selected.version == version
        assert selected.deadline_seconds == seconds
        assert selected.model_calls == calls
        assert selected.budget.gamalytic_target_seconds == 0
        assert selected.budget.gamalytic_comparison_seconds == 0
        explicit_none = UniformResearchPolicy.model_validate(
            {**current.model_dump(), "gamalytic": None}
        )
        assert explicit_none.model_dump_json() == policy_bytes
        restored_policy = UniformResearchPolicy.model_validate_json(policy_bytes)
        restored_plan = AutomaticResearchPlan.model_validate_json(plan_bytes)
        assert restored_policy.model_dump_json() == policy_bytes
        assert restored_plan.model_dump_json() == plan_bytes
        restored = AutomaticProductBudget.model_validate(
            {**selected.budget.model_dump(), "gamalytic_details": None}
        )
        assert restored.model_dump_json() == budget_bytes
