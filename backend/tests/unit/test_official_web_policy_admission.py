"""Exact successor guards plus native PostgreSQL parity in the offline tool.

These unit checks prevent accidental replacement of a different installed body;
the SQL/Python value, cost, expiry and refusal assertions execute in the tool.
"""

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest

from game_market_intel.storage.postgresql import automatic_research_commands as request
from game_market_intel.storage.postgresql import commercial_product_definitions as prior
from game_market_intel.storage.postgresql import news_policy_rules as news
from game_market_intel.storage.postgresql import official_web_plan_rules as plans
from game_market_intel.storage.postgresql import official_web_plan_values as values
from game_market_intel.storage.postgresql import official_web_policy_rules as policy
from game_market_intel.storage.postgresql import strategy_timing_policy_rules as timing

if TYPE_CHECKING:
    from test_commercial_policy_admission import (
        OLD_FINITE,
        OLD_POLICY,
        OLD_QUOTE,
        OLD_STRATEGY,
    )
else:
    from tests.unit.test_commercial_policy_admission import (
        OLD_FINITE,
        OLD_POLICY,
        OLD_QUOTE,
        OLD_STRATEGY,
    )

PREDECESSORS = (
    (
        policy.uniform_validator,
        prior.TRANSFORMS["validate_uniform_research_policy(jsonb)"](OLD_POLICY),
    ),
    (
        policy.strategy_plan,
        prior.TRANSFORMS["automatic_strategy_plan(uuid,jsonb)"](OLD_STRATEGY),
    ),
    (
        policy.finite_plan,
        prior.TRANSFORMS[
            "automatic_strategy_plan(uuid,jsonb,timestamp with time zone)"
        ](OLD_FINITE),
    ),
    (
        plans.quote,
        prior.TRANSFORMS["product_job_validate_quote(uuid,uuid,text,jsonb,jsonb)"](
            OLD_QUOTE
        ),
    ),
    (
        plans.seconds,
        prior.TRANSFORMS["automatic_product_seconds(jsonb)"](
            news.seconds(timing.seconds(request.SECONDS))
        ),
    ),
)


@pytest.mark.parametrize("transform,previous", PREDECESSORS)
def test_successor_refuses_wrong_or_already_extended_definition(
    transform: Callable[[str], str],
    previous: str,
) -> None:
    updated = transform(previous)
    assert updated != previous
    with pytest.raises(ValueError):
        transform(updated)
    with pytest.raises(ValueError):
        transform("SELECT true")


def test_queue_keeps_existing_account_identity_and_cost_checks() -> None:
    updated = PREDECESSORS[3][0](PREDECESSORS[3][1])
    for guard in (
        "gmi.private_research_member(p_owner,m.trial_id)",
        "Product identity is not current.",
        "p_quote->>'policy_sha256' IS DISTINCT FROM policy_hash",
        "charge->'reserved_units' IS DISTINCT FROM to_jsonb(amount)",
        "charge->'cost_policy' IS DISTINCT FROM cost",
        "Product risk bound exceeded.",
        "p_quote->'phase_inventory' IS DISTINCT FROM",
    ):
        assert guard in updated
    assert len(values.FUNCTIONS) == 2
    assert all("SECURITY INVOKER" in body for _, body in values.FUNCTIONS)
