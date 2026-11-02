"""Exact commercial admission successors retain the established protection chain."""

from collections.abc import Callable

import pytest

from game_market_intel.storage.postgresql import automatic_research_commands as request
from game_market_intel.storage.postgresql import commercial_plan_rules as plan
from game_market_intel.storage.postgresql import commercial_policy_rules as policy
from game_market_intel.storage.postgresql import continuing_policy_plan as finite
from game_market_intel.storage.postgresql import continuing_policy_rules as continuing
from game_market_intel.storage.postgresql import news_execution_rules as news_request
from game_market_intel.storage.postgresql import news_policy_rules as news
from game_market_intel.storage.postgresql import news_quote_rules as news_quote
from game_market_intel.storage.postgresql import product_job_admission as admission
from game_market_intel.storage.postgresql import product_job_phase_coverage as coverage
from game_market_intel.storage.postgresql import report_retention_rules as retention
from game_market_intel.storage.postgresql import (
    semantic_validation_policy_rules as semantic,
)
from game_market_intel.storage.postgresql import strategy_timing_policy_rules as timing
from game_market_intel.storage.postgresql import uniform_research_authority as original

OLD_POLICY = news.uniform_validator(
    semantic.uniform_validator(
        timing.uniform_validator(
            continuing.uniform_validator(retention.uniform_validator(original.VALIDATE))
        )
    )
)
OLD_STRATEGY = news.strategy_plan(
    semantic.strategy_plan(timing.strategy_plan(original.STRATEGY))
)
OLD_FINITE = news.finite_plan(semantic.finite_plan(timing.finite_plan(finite.PLAN)))
OLD_BIND = coverage.bind(
    news_request.bind(
        semantic.bind_request(
            timing.bind_request(continuing.bind_request(request.BIND))
        )
    )
)
OLD_QUOTE = news_quote.quote(admission.QUOTE)
PREDECESSORS = (
    (policy.uniform_validator, OLD_POLICY),
    (policy.strategy_plan, OLD_STRATEGY),
    (policy.finite_plan, OLD_FINITE),
    (plan.bind, OLD_BIND),
    (plan.quote, OLD_QUOTE),
)


@pytest.mark.parametrize("transform,previous", PREDECESSORS)
def test_admission_requires_exact_predecessor(
    transform: Callable[[str], str], previous: str
) -> None:
    updated = transform(previous)
    assert updated != previous
    assert "uniform-research-policy-v7" in updated
    assert "uniform-research-policy-v8" in updated
    with pytest.raises(ValueError):
        transform(updated)
    with pytest.raises(ValueError):
        transform("SELECT true")


def test_request_keeps_claimed_worker_session_and_replay_guards() -> None:
    updated = plan.bind(OLD_BIND)
    for guard in (
        "gmi.lock_daily_product_execution(p_owner)",
        "gmi.password_business_guard(p_owner)",
        "prior.content IS DISTINCT FROM p_content",
        "prior.session_id IS DISTINCT FROM session_value",
        "plan->'policy' IS DISTINCT FROM policy",
        "j.worker_id=NULLIF(current_setting('app.product_job_worker',true),'')::uuid",
        "j.fence=NULLIF(current_setting('app.product_job_fence',true),'')::bigint",
        "j.cancellation_requested_at IS NULL",
        "gmi.product_job_session_coverage_until(j,true)",
        "session_end<required_until",
        "source_use->>'expires_at'",
    ):
        assert guard in updated
    assert "THEN 'product-job-quote-v3' ELSE 'product-job-quote-v2' END" in updated
    assert "THEN 'automatic-research-plan-v6'" in updated
    assert "UNION ALL SELECT policy#>'{gamalytic,permission}'" in updated


def test_quote_keeps_paid_inventory_and_bound_amount_checks() -> None:
    updated = plan.quote(OLD_QUOTE)
    inventory = (
        '["extraction","synthesis","news_research","news_review",'
        '"strategic_synthesis","strategic_review"]'
    )
    assert inventory in updated
    assert "charge->'reserved_units' IS DISTINCT FROM to_jsonb(amount)" in updated
    assert "charge->'cost_policy' IS DISTINCT FROM cost" in updated
    assert "p_quote->'phase_inventory' IS DISTINCT FROM" in updated
    assert "gmi.private_research_member(p_owner,m.trial_id)" in updated
    assert "Product identity is not current." in updated
    assert "Legacy product quote cannot add news phases." in updated
