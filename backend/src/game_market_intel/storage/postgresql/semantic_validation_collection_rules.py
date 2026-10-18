"""Preserve source, custody and timing bounds while selecting semantic output."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.semantic_validation_policy_rules import (
    current_policy,
)
from game_market_intel.storage.postgresql.strategy_timing_collection_rules import (
    VERSIONS,
)

# Reviewed frozen predecessor fragments, not dynamic request SQL.
# ruff: noqa: E501

SEMANTIC_VERSIONS = "('strategic-competition-plan-v2','strategic-competition-plan-v3','strategic-competition-plan-v5','strategic-competition-plan-v6')"


def include_semantic(previous: str, expression: str, *, count: int) -> str:
    old = expression + "->>'version'='strategic-competition-plan-v5'"
    new = (
        expression
        + "->>'version' IN ('strategic-competition-plan-v5','strategic-competition-plan-v6')"
    )
    if previous.count(old) != count:
        raise ValueError("Semantic collection predecessor differs.")
    return previous.replace(old, new)


def validator(previous: str) -> str:
    value = replace_once(previous, VERSIONS, SEMANTIC_VERSIONS)
    value = replace_once(
        value,
        "WHEN p_plan->>'version'='strategic-competition-plan-v5'\n        THEN 'strategic-plan-v2' ELSE 'strategic-plan-v1' END)",
        "WHEN p_plan->>'version'='strategic-competition-plan-v6' THEN 'strategic-plan-v3'\n        WHEN p_plan->>'version'='strategic-competition-plan-v5'\n        THEN 'strategic-plan-v2' ELSE 'strategic-plan-v1' END)",
    )
    # Timing expressions change, while the exact model-version branch stays distinct.
    value = replace_once(
        value,
        "CASE WHEN p_plan->>'version'='strategic-competition-plan-v5' THEN 150 ELSE 0 END",
        "CASE WHEN p_plan->>'version' IN ('strategic-competition-plan-v5','strategic-competition-plan-v6') THEN 150 ELSE 0 END",
    )
    value = replace_once(
        value,
        "WHEN p_plan->>'version'='strategic-competition-plan-v5' THEN 270 ELSE 120 END",
        "WHEN p_plan->>'version' IN ('strategic-competition-plan-v5','strategic-competition-plan-v6') THEN 270 ELSE 120 END",
    )
    return replace_once(
        value,
        "IF p_plan->>'version'<>'strategic-competition-plan-v5' AND",
        "IF p_plan->>'version' NOT IN ('strategic-competition-plan-v5','strategic-competition-plan-v6') AND",
    )


def target(previous: str) -> str:
    value = current_policy(
        replace_once(previous, VERSIONS, SEMANTIC_VERSIONS), "policy"
    )
    return replace_once(
        value,
        "OR (plan->>'version'='strategic-competition-plan-v5') IS DISTINCT FROM\n            (policy->>'version'='uniform-research-policy-v5')",
        "OR (plan->>'version'='strategic-competition-plan-v5') IS DISTINCT FROM\n            (policy->>'version'='uniform-research-policy-v5')\n       OR (plan->>'version'='strategic-competition-plan-v6') IS DISTINCT FROM\n            (policy->>'version'='uniform-research-policy-v6')",
    )


def append(previous: str) -> str:
    return include_semantic(current_policy(previous, "policy"), "item.plan", count=1)


def model_guard(previous: str) -> str:
    return replace_once(
        previous,
        "document->>'schema_version' IS DISTINCT FROM 'saved_strategic_research_v2'",
        "document->>'schema_version' IS DISTINCT FROM (CASE "
        "WHEN p_plan->>'version'='strategic-plan-v3' "
        "THEN 'saved_strategic_research_v3' ELSE 'saved_strategic_research_v2' END)",
    )


def strategy_command(previous: str) -> str:
    return replace_once(
        previous,
        "document->>'schema_version' IS DISTINCT FROM (CASE WHEN competition\n"
        "                THEN 'saved_strategic_research_v2'\n"
        "                ELSE 'saved_strategic_research_v1' END)",
        "document->>'schema_version' IS DISTINCT FROM (CASE\n"
        "                WHEN p_plan->>'version'='strategic-plan-v3' THEN 'saved_strategic_research_v3'\n"
        "                WHEN competition THEN 'saved_strategic_research_v2'\n"
        "                ELSE 'saved_strategic_research_v1' END)",
    )
