"""Versioned C bytes preserve normal account/request/cost planning and old plans."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.strategy_capacity import (
    C_REVIEW_BYTES,
    C_SAVED_BYTES,
    C_SYNTHESIS_BYTES,
    C_SYNTHETIC_COST_VERSION,
    C_WIRE_BYTES,
    LEGACY_REVIEW_BYTES,
    LEGACY_SYNTHESIS_BYTES,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_planning import gamalytic_policy
    from test_automatic_research_planning import compile, context, target
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_gamalytic_planning import gamalytic_policy
    from tests.unit.test_automatic_research_planning import (
        compile,
        context,
        target,
    )
    from tests.unit.test_strategy_core import NOW

from tools.verification.strategy_fixtures import originals


def expanded_policy(
    *, language: bool = False, ongoing: bool = False
) -> UniformResearchPolicy:
    values = gamalytic_policy(ongoing=ongoing).model_dump()
    values["strategy_cost"].update(
        version=C_SYNTHETIC_COST_VERSION, request_bytes=C_WIRE_BYTES
    )
    if language:
        values["language_profile"] = "igdb-language-profile-request-v1"
    return UniformResearchPolicy.model_validate(values)


@pytest.mark.parametrize("owner", [1, 2, 100001])
@pytest.mark.parametrize("language", [False, True])
@pytest.mark.parametrize("ongoing", [False, True])
def test_expanded_automatic_plan_keeps_account_fees_calls_and_clock(
    owner: int, language: bool, ongoing: bool
) -> None:
    policy = expanded_policy(language=language, ongoing=ongoing)
    legacy_values = policy.model_dump()
    legacy_values["strategy_cost"].update(
        version="strategic-core-synthetic-v1", request_bytes=1048576
    )
    legacy_policy = UniformResearchPolicy.model_validate(legacy_values)
    selected, legacy = compile(policy, owner=owner), compile(legacy_policy, owner=owner)
    model = selected.model_plan
    assert model.version == "strategic-plan-v4"
    assert model.owner_user_id == selected.owner_user_id == UUID(int=owner)
    assert model.synthesis_input_bytes == C_SYNTHESIS_BYTES
    assert model.review_input_bytes == C_REVIEW_BYTES
    assert model.cost.request_bytes == C_WIRE_BYTES
    assert model.saved_artifact_bytes == C_SAVED_BYTES
    assert selected.model_calls == legacy.model_calls
    assert selected.reserved_usd_nano == legacy.reserved_usd_nano
    assert [(row.stage, row.reserved_units, row.state) for row in selected.stages] == [
        (row.stage, row.reserved_units, row.state) for row in legacy.stages
    ]
    assert selected.stages[:4] == legacy.stages[:4]
    assert selected.deadline_at == legacy.deadline_at
    assert selected.model_plan.source_grants == legacy.model_plan.source_grants
    assert selected.policy.maximum_source_calls == legacy.policy.maximum_source_calls
    assert selected.selected_object_sha256 == legacy.selected_object_sha256
    assert selected.attempt_id == legacy.attempt_id == context(owner).attempt_id
    assert selected.request_sha256 == legacy.request_sha256
    assert selected.sha256 != legacy.sha256
    selected.require_bound(context(owner), policy, NOW)
    with pytest.raises(ValueError):
        selected.require_bound(context(owner + 1), policy, NOW)
    reopened = AutomaticResearchPlan.model_validate_json(selected.model_dump_json())
    assert reopened == selected
    binding = target(selected, originals(NOW)[0])
    assert binding.plan is not None
    assert binding.plan.version == (
        "strategic-competition-plan-v8" if language else "strategic-competition-plan-v7"
    )
    assert binding.plan.model_plan == model
    assert legacy.model_plan.version == "strategic-plan-v3"
    assert legacy.model_plan.synthesis_input_bytes == LEGACY_SYNTHESIS_BYTES
    assert legacy.model_plan.review_input_bytes == LEGACY_REVIEW_BYTES
    assert AutomaticResearchPlan.model_validate_json(legacy.model_dump_json()) == legacy


def test_expanded_bytes_require_matching_policy_and_saved_capacity() -> None:
    values = expanded_policy().model_dump()
    values["version"] = "uniform-research-policy-v7"
    values.pop("gamalytic")
    with pytest.raises(ValueError, match="authority"):
        UniformResearchPolicy.model_validate(values)
    values = expanded_policy().model_dump()
    values["news"]["cost"] = dict(values["strategy_cost"])
    values["strategy_cost"].update(
        version="strategic-core-synthetic-v1", request_bytes=1048576
    )
    with pytest.raises(ValueError, match="authority"):
        UniformResearchPolicy.model_validate(values)


def test_mixed_automatic_and_collection_versions_are_refused() -> None:
    selected = compile(expanded_policy())
    binding = target(selected, originals(NOW)[0])
    assert binding.plan is not None
    values = binding.plan.model_dump()
    values["version"] = "strategic-competition-plan-v6"
    with pytest.raises(ValueError, match="authority"):
        CompetitionPlan.model_validate(values)
    values = selected.model_dump()
    values["model_plan"] = compile(gamalytic_policy()).model_plan.model_dump()
    with pytest.raises(ValueError, match="inventory"):
        AutomaticResearchPlan.model_validate(values)
