"""SC37 successor candidates for source-bound semantic wording.

Version selection changes only; existing finite timing, fees and authority stay.
No current policy or historical execution bytes are rewritten.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.strategy_timing_policy_rules import (
    budget_version,
    continuing,
)

# Exact predecessor SQL, never constructed from user input.
# ruff: noqa: E501


def include_semantic(previous: str, expression: str, *, count: int = 1) -> str:
    old = expression + "->>'version'='uniform-research-policy-v5'"
    new = (
        expression
        + "->>'version' IN ('uniform-research-policy-v5','uniform-research-policy-v6')"
    )
    if previous.count(old) != count:
        raise ValueError("Semantic policy predecessor differs.")
    return previous.replace(old, new)


def current_policy(previous: str, expression: str, *, count: int = 1) -> str:
    old = continuing(expression)
    new = include_semantic(old, expression)
    if previous.count(old) != count:
        raise ValueError("Semantic continuing-policy predecessor differs.")
    return previous.replace(old, new)


def strategy_plan(previous: str) -> str:
    value = replace_once(
        previous,
        "'version',CASE WHEN p_policy->>'version'='uniform-research-policy-v5' "
        "THEN 'strategic-plan-v2' ELSE 'strategic-plan-v1' END,'owner_user_id'",
        "'version',CASE WHEN p_policy->>'version'='uniform-research-policy-v6' "
        "THEN 'strategic-plan-v3' WHEN p_policy->>'version'='uniform-research-policy-v5' "
        "THEN 'strategic-plan-v2' ELSE 'strategic-plan-v1' END,'owner_user_id'",
    )
    return replace_once(
        value,
        "'deadline_seconds',CASE WHEN p_policy->>'version'='uniform-research-policy-v5' THEN 270 ELSE 120 END",
        "'deadline_seconds',CASE WHEN p_policy->>'version' IN ('uniform-research-policy-v5','uniform-research-policy-v6') THEN 270 ELSE 120 END",
    )


def strategy_validator(previous: str) -> str:
    value = replace_once(
        previous,
        "('strategic-plan-v1','strategic-plan-v2')",
        "('strategic-plan-v1','strategic-plan-v2','strategic-plan-v3')",
    )
    return replace_once(
        value,
        "WHEN p_plan->>'version'='strategic-plan-v2' THEN 270 ELSE 120 END",
        "WHEN p_plan->>'version' IN ('strategic-plan-v2','strategic-plan-v3') THEN 270 ELSE 120 END",
    )


def finite_plan(previous: str) -> str:
    return include_semantic(current_policy(previous, "p_policy"), "p_policy")


def uniform_validator(previous: str) -> str:
    value = replace_once(
        previous,
        "('uniform-research-policy-v1','uniform-research-policy-v2','uniform-research-policy-v3','uniform-research-policy-v5')",
        "('uniform-research-policy-v1','uniform-research-policy-v2','uniform-research-policy-v3','uniform-research-policy-v5','uniform-research-policy-v6')",
    )
    return current_policy(value, "p_policy", count=3)


def bind_request(previous: str) -> str:
    value = replace_once(
        previous,
        "(CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v5' THEN 'automatic-research-plan-v3' ELSE 'automatic-research-plan-v1' END)",
        "(CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v6' THEN 'automatic-research-plan-v4' WHEN plan#>>'{policy,version}'='uniform-research-policy-v5' THEN 'automatic-research-plan-v3' ELSE 'automatic-research-plan-v1' END)",
    )
    value = current_policy(value, "policy", count=2)
    return include_semantic(value, "policy")


def state(previous: str) -> str:
    return replace_once(
        previous,
        budget_version("(item.plan->'policy')"),
        include_semantic(
            budget_version("(item.plan->'policy')"), "(item.plan->'policy')"
        ),
    )
