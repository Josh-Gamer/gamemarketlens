"""Versioned C plus semantic A/B planning, with no runtime or SQL admission."""

from __future__ import annotations

import hashlib
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
    compile_research_plan,
)
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    from test_automatic_news_planning import news_policy
    from test_automatic_research_planning import compile, context, policy, target
    from test_continuing_research_policy import continuing
    from test_news_product_review import review
    from test_research_cost_policy import synthetic_policy
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_news_planning import news_policy
    from tests.unit.test_automatic_research_planning import (
        compile,
        context,
        policy,
        target,
    )
    from tests.unit.test_continuing_research_policy import continuing
    from tests.unit.test_news_product_review import review
    from tests.unit.test_research_cost_policy import synthetic_policy
    from tests.unit.test_strategy_core import NOW


# Captured at unchanged 89053581 before adding the successor. Each hash covers
# policy + execution + budget + target collection JSON, including finite dates.
LEGACY_BYTES = (
    "c16a90216c039eb78c3d6899422baa960b3b6ab20c284ed3bf59d84d63b19fef",
    "7a2c248ee2a36f8ecfd5cb0bf2853fa800bbb037f359bd591d36a26d04612305",
    "9aec09878029bea2e8658cdcdc2a496da3a9d1706f8f10156314c57dcff26388",
    "244b093c23c706d25b7e46f6469e05505444d37253b063c5f6082fb3ce680acb",
    "9d54fb4751878f37776c61959e66f3cceae6d1b46c6d47c76da8b4bb25f7dcd8",
    "e21c8819cc9aab1ec211dcbe94698bbed89abe4b20be5750a9110cfc2895e021",
)


def legacy_policy(version: int) -> UniformResearchPolicy:
    if version == 3:
        return continuing()
    if version == 4:
        return news_policy()
    data = policy(version=f"uniform-research-policy-v{version}").model_dump()
    return UniformResearchPolicy.model_validate(data)


@pytest.mark.parametrize("version", range(1, 7))
def test_existing_serialized_plans_keep_exact_bytes_and_bounds(version: int) -> None:
    if version == 2:
        data = policy().model_dump()
        data["version"] = "uniform-research-policy-v2"
        for key in ("profile_permission", "history_permission"):
            data[key]["retention_until"] = None
        previous = UniformResearchPolicy.model_validate(data)
    else:
        previous = legacy_policy(version)
    plan = compile(previous, translate=True)
    # Use the saved original that these six plans bound by its content digest.
    fixtures = Path(__file__).resolve().parents[3] / "frontend/src/test"
    collection = target(plan, (fixtures / "competition-original.json").read_bytes())
    encoded = "\n".join(
        (
            previous.model_dump_json(),
            plan.model_dump_json(),
            plan.budget.model_dump_json(),
            collection.model_dump_json(),
        )
    ).encode()
    assert hashlib.sha256(encoded).hexdigest() == LEGACY_BYTES[version - 1]
    assert plan.deadline_seconds == (2400, 2400, 2400, 3422, 2580, 2580)[version - 1]
    assert AutomaticResearchPlan.model_validate_json(plan.model_dump_json()) == plan
    assert (
        AutomaticProductBudget.model_validate_json(plan.budget.model_dump_json())
        == plan.budget
    )


@pytest.mark.parametrize("ongoing", [False, True])
@pytest.mark.parametrize("translate", [False, True])
def test_successor_matches_current_review_without_borrowing_a_b_time_or_cost(
    ongoing: bool, translate: bool
) -> None:
    selected = news_policy(ongoing=ongoing, version="uniform-research-policy-v7")
    base = compile(
        continuing(version="uniform-research-policy-v6")
        if ongoing
        else policy(version="uniform-research-policy-v6"),
        translate=translate,
    )
    planned = compile(selected, translate=translate)
    assert selected.news is not None
    reviewed = review(base=base, news_cost=selected.news.cost)
    assert planned.version == "automatic-research-plan-v5"
    assert planned.budget.version == "automatic-product-v4"
    assert planned.model_plan.version == "strategic-plan-v3"
    assert planned.model_plan.deadline_seconds == 270
    assert planned.budget.collection_seconds == base.budget.collection_seconds == 588
    assert planned.budget.news_seconds == reviewed.added_seconds == 1022
    assert planned.deadline_seconds == reviewed.required_product_seconds == 3602
    assert planned.model_calls == reviewed.model_calls == (7 if translate else 6)
    assert planned.reserved_usd_nano == reviewed.reservation_usd_nano
    assert planned.policy.maximum_source_calls == reviewed.extra_source_calls == 21
    assert planned.owner_user_id == base.owner_user_id
    assert planned.attempt_id == base.attempt_id
    assert planned.request_sha256 == base.request_sha256
    assert planned.stages[:2] == base.stages[:2]
    assert planned.stages[4:] == base.stages[2:]
    assert planned.model_plan.cost == base.model_plan.cost
    assert planned.translation_cost == base.translation_cost
    collection = target(planned).plan
    assert collection is not None
    assert collection.version == "strategic-competition-plan-v7"
    assert (
        collection.supports_collection_lifecycle and collection.supports_news_identity
    )
    assert "external_games" in collection.profile_query(collection.profiles[0].igdb_id)
    assert collection.source_calls == 5  # Four target identity calls plus one history.
    assert planned.budget.plan_sha256 == planned.sha256
    assert (
        AutomaticResearchPlan.model_validate_json(planned.model_dump_json()) == planned
    )
    if ongoing:
        assert planned.model_plan.expires_at == planned.deadline_at
        permission = planned.collection_permission("profile")
        assert permission is not None and permission.expires_at == planned.deadline_at
        assert selected.news.permission.expires_at is None


@pytest.mark.parametrize("version", [5, 6, 7])
def test_news_requires_its_explicit_successor_policy(version: int) -> None:
    data = news_policy().model_dump()
    data["version"] = f"uniform-research-policy-v{version}"
    if version == 7:
        data["news"] = None
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(data)


@pytest.mark.parametrize(
    "case", ["plan", "model", "collection", "budget", "missing-news"]
)
def test_successor_chain_rejects_cross_version_substitution(case: str) -> None:
    current = compile(news_policy(version="uniform-research-policy-v7"))
    with pytest.raises(ValidationError):
        if case == "plan":
            AutomaticResearchPlan.model_validate(
                {**current.model_dump(), "version": "automatic-research-plan-v2"}
            )
        elif case == "model":
            AutomaticResearchPlan.model_validate(
                {
                    **current.model_dump(),
                    "model_plan": compile(news_policy()).model_plan,
                }
            )
        elif case == "collection":
            collection = target(current).plan
            assert collection is not None
            CompetitionPlan.model_validate(
                {**collection.model_dump(), "version": "strategic-competition-plan-v4"}
            )
        else:
            budget = current.budget.model_dump()
            budget.update(
                {"version": "automatic-product-v3"}
                if case == "budget"
                else {"news_subjects": None}
            )
            AutomaticProductBudget.model_validate(budget)


@pytest.mark.parametrize("ongoing", [False, True])
def test_successor_uses_phase_session_and_full_external_permission_coverage(
    ongoing: bool,
) -> None:
    selected = news_policy(ongoing=ongoing, version="uniform-research-policy-v7")
    value = compile(selected, session_seconds=3602)
    first = ProductJobPhaseInventory.automatic(value).phases[0]
    assert first.phase == "research" and first.seconds < value.deadline_seconds
    assert compile(selected, session_seconds=first.seconds) == value
    with pytest.raises(SessionAuthorizationRequired):
        compile(selected, session_seconds=first.seconds - 1)
    original = JointReportExport.model_validate_json(originals(NOW)[0])
    proof = BusinessSessionAuthorization(
        UUID(int=1),
        UUID(int=701),
        b"s" * 32,
        NOW + timedelta(hours=4),
        V3,
        NOW + timedelta(seconds=3600),
    )
    assert (
        compile_research_plan(
            selected,
            context(),
            original.descriptor.scope.research_object,
            synthetic_policy(),
            translation_cost=None,
            authorization=proof,
            now=NOW,
        )
        == value
    )
    before = value.model_dump_json()
    value.require_bound(context(), selected, NOW + timedelta(seconds=3601))
    with pytest.raises(ValueError):
        value.require_bound(context(), selected, value.deadline_at)
    data = selected.model_dump()
    data["news"]["permission"]["expires_at"] = NOW + timedelta(seconds=3601)
    with pytest.raises(ValueError):
        compile(UniformResearchPolicy.model_validate(data))
    assert value.model_dump_json() == before
