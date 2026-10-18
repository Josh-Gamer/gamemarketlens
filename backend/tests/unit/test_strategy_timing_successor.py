"""Versioned timing repair; synthetic clocks, no provider or database access."""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.cost_provider import MODEL_OPERATION_SECONDS
from game_market_intel.research_reports.execution_wait_budget import (
    remaining_execution_seconds,
    require_product_execution_budget,
)
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_plan import StrategyPlan

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, policy, target
    from test_continuing_research_policy import compile_at, continuing
    from test_daily_product_usage import attempt
    from test_execution_wait_budget import proof
    from test_strategy_core import NOW, bundle
    from test_strategy_provider import execute, plan
else:
    from tests.unit.test_automatic_research_planning import compile, policy, target
    from tests.unit.test_continuing_research_policy import compile_at, continuing
    from tests.unit.test_daily_product_usage import attempt
    from tests.unit.test_execution_wait_budget import proof
    from tests.unit.test_strategy_core import NOW, bundle
    from tests.unit.test_strategy_provider import execute, plan


def revised_strategy() -> StrategyPlan:
    return StrategyPlan.model_validate(
        {**plan().model_dump(), "version": "strategic-plan-v2", "deadline_seconds": 270}
    )


@pytest.mark.parametrize(
    ("synthesis_seconds", "parent_seconds", "allowed"),
    [
        (104.358, 270, True),
        (239.999, 270, True),
        (240.0, 270, True),
        (240.001, 270, False),
        (104.358, 120, False),
    ],
)
def test_slow_synthesis_can_reach_review_without_lowering_dispatch_floor(
    monkeypatch: pytest.MonkeyPatch,
    synthesis_seconds: float,
    parent_seconds: int,
    allowed: bool,
) -> None:
    clock = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    revised = revised_strategy()
    assert revised.deadline_seconds == MODEL_OPERATION_SECONDS
    client, transport, ledger = execute(
        selected_plan=revised, execution_deadline=clock[0] + parent_seconds
    )
    create = transport.create

    def delayed_create(**request: Any) -> dict[str, Any]:
        result = create(**request)
        if request["text"]["format"]["name"] == "StrategySynthesisContent":
            clock[0] += synthesis_seconds
        return result

    monkeypatch.setattr(transport, "create", delayed_create)

    def generate() -> None:
        generate_strategy(
            bundle(),
            client=client,
            model="synthetic-model",
            run_id=UUID(int=152),
            clock=lambda: NOW,
            check=lambda: None,
        )

    if allowed:
        generate()
        assert client.failure is None
    else:
        with pytest.raises(ProviderExecutionError):
            generate()
        assert isinstance(client.failure, ResearchCostUnavailable)
    assert len(transport.requests) == (2 if allowed else 1)
    assert ledger.spent == (880 if allowed else 440)
    assert ledger.states["extraction"] == "settled"
    assert ledger.states["synthesis"] == ("settled" if allowed else "reserved")
    assert revised.reservation_usd_nano == plan().reservation_usd_nano


@pytest.mark.parametrize(
    "version,seconds", [("strategic-plan-v1", 270), ("strategic-plan-v2", 120)]
)
def test_old_authority_cannot_silently_inherit_new_timing(
    version: str, seconds: int
) -> None:
    with pytest.raises(ValidationError):
        StrategyPlan.model_validate(
            {**plan().model_dump(), "version": version, "deadline_seconds": seconds}
        )
    old = plan()
    assert StrategyPlan.model_validate_json(old.model_dump_json()).sha256 == old.sha256
    assert old.deadline_seconds == 120


@pytest.mark.parametrize("owner,game", [(1, 0), (2, 1), (3, 0), (1000, 1)])
@pytest.mark.parametrize("semantic", [False, True])
def test_current_and_future_accounts_receive_coordinated_bounded_plan(
    owner: int, game: int, semantic: bool
) -> None:
    old = compile_at(continuing(), NOW, owner, game)
    revised = compile_at(
        continuing(
            version="uniform-research-policy-v6"
            if semantic
            else "uniform-research-policy-v5"
        ),
        NOW,
        owner,
        game,
    )
    assert old.deadline_seconds == 2400
    assert old.model_plan.deadline_seconds == 120
    assert revised.version == (
        "automatic-research-plan-v4" if semantic else "automatic-research-plan-v3"
    )
    assert revised.model_plan.version == (
        "strategic-plan-v3" if semantic else "strategic-plan-v2"
    )
    assert revised.budget.version == "automatic-product-v3"
    assert revised.model_plan.deadline_seconds == 270
    assert revised.deadline_seconds == 2580
    assert revised.model_plan.expires_at == revised.deadline_at
    assert revised.reserved_usd_nano == old.reserved_usd_nano
    assert revised.policy.maximum_source_calls == old.policy.maximum_source_calls
    assert all(
        grant.expires_at == revised.deadline_at
        for grant in revised.model_plan.source_grants
    )
    assert (
        AutomaticResearchPlan.model_validate_json(revised.model_dump_json()) == revised
    )
    assert AutomaticResearchPlan.model_validate_json(old.model_dump_json()) == old


@pytest.mark.parametrize("semantic", [False, True])
def test_collection_version_and_total_budget_cannot_be_mixed(semantic: bool) -> None:
    revised = compile_at(
        continuing(
            version="uniform-research-policy-v6"
            if semantic
            else "uniform-research-policy-v5"
        ),
        NOW,
    )
    bound = target(revised).plan
    assert bound is not None
    assert bound.version == (
        "strategic-competition-plan-v6" if semantic else "strategic-competition-plan-v5"
    )
    # One profile114 + history102 + close30 + model630.
    assert bound.deadline_seconds == 876
    old = target(compile_at(continuing(), NOW)).plan
    assert old is not None
    assert old.deadline_seconds == 726
    # Longer execution grants change request hashes, not the collection inventory.
    assert [
        (c.call_id, c.stage, c.timeout_seconds, c.response_bytes) for c in bound.calls
    ] == [(c.call_id, c.stage, c.timeout_seconds, c.response_bytes) for c in old.calls]
    assert bound.profile_query(bound.profiles[0].igdb_id) == old.profile_query(
        old.profiles[0].igdb_id
    )
    for version in (
        "strategic-competition-plan-v3",
        "strategic-competition-plan-v4",
        "strategic-competition-plan-v5"
        if semantic
        else "strategic-competition-plan-v6",
    ):
        with pytest.raises(ValidationError):
            CompetitionPlan.model_validate({**bound.model_dump(), "version": version})
    with pytest.raises(ValidationError):
        AutomaticResearchPlan.model_validate(
            {**revised.model_dump(), "version": "automatic-research-plan-v1"}
        )


@pytest.mark.parametrize(
    "version", ["uniform-research-policy-v5", "uniform-research-policy-v6"]
)
def test_new_budget_requires_enough_session_and_product_time(version: str) -> None:
    revised_policy = policy(version=version)
    with pytest.raises(SessionAuthorizationRequired):
        compile(revised_policy, session_seconds=2400)
    revised = compile(revised_policy, session_seconds=2580)
    value = ProductAttempt.model_validate(
        {**attempt(expanded=True).model_dump(), "execution_budget": revised.budget}
    )
    assert remaining_execution_seconds(value, "research") == 1560
    assert remaining_execution_seconds(value, "strategy") == 930
    assert remaining_execution_seconds(value, "translation") == 300
    now = value.expires_at - timedelta(seconds=930)
    authorization = replace(
        proof(), deadline=value.expires_at, idle_deadline=value.expires_at
    )
    require_product_execution_budget(value, "strategy", now, authorization)
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            value, "strategy", now + timedelta(microseconds=1), authorization
        )
    with pytest.raises(SessionAuthorizationRequired):
        require_product_execution_budget(
            value,
            "strategy",
            now,
            replace(
                authorization,
                idle_deadline=value.expires_at - timedelta(microseconds=1),
            ),
        )


@pytest.mark.parametrize(
    "version", ["uniform-research-policy-v5", "uniform-research-policy-v6"]
)
def test_timing_successor_does_not_renew_external_source_permission(
    version: str,
) -> None:
    value = continuing(version=version).model_dump()
    value["source_grants"][0]["expires_at"] = NOW + timedelta(seconds=2400)
    with pytest.raises(ValueError, match="External authority"):
        compile_at(continuing(**value), NOW)
