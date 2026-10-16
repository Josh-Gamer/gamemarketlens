"""Carry explicit A/B timing through existing collection and saved-read guards."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.strategy_timing_policy_rules import (
    current_policy,
)

# Exact reviewed SQL fragments; no source request, retention or fee expansion.
# ruff: noqa: E501

VERSIONS = "('strategic-competition-plan-v2','strategic-competition-plan-v3','strategic-competition-plan-v5')"


def model_delta(expression: str) -> str:
    return (
        f"CASE WHEN {expression}->>'version'='strategic-competition-plan-v5' "
        "THEN 150 ELSE 0 END"
    )


def plan_version(previous: str) -> str:
    return replace_once(
        previous,
        "('strategic-competition-plan-v2','strategic-competition-plan-v3')",
        VERSIONS,
    )


def validator(previous: str) -> str:
    value = plan_version(previous)
    value = replace_once(
        value,
        "+jsonb_array_length(p_plan->'histories')*102+510)",
        "+jsonb_array_length(p_plan->'histories')*102+510+"
        + model_delta("p_plan")
        + ")",
    )
    value = replace_once(
        value,
        "    IF (p_plan->>'version'='strategic-competition-plan-v3') IS DISTINCT FROM",
        """    IF p_plan#>>'{model_plan,version}' IS DISTINCT FROM (CASE
        WHEN p_plan->>'version'='strategic-competition-plan-v5'
        THEN 'strategic-plan-v2' ELSE 'strategic-plan-v1' END)
       OR p_plan#>'{model_plan,deadline_seconds}' IS DISTINCT FROM to_jsonb(CASE
        WHEN p_plan->>'version'='strategic-competition-plan-v5' THEN 270 ELSE 120 END)
    THEN RAISE EXCEPTION 'Competitive model timing version differs.'; END IF;
    IF p_plan->>'version'<>'strategic-competition-plan-v5' AND
        (p_plan->>'version'='strategic-competition-plan-v3') IS DISTINCT FROM""",
    )
    return value


def target(previous: str) -> str:
    value = current_policy(plan_version(previous), "policy")
    return replace_once(
        value,
        "OR plan->'model_plan' IS DISTINCT FROM execution.plan->'model_plan'",
        """OR (plan->>'version'='strategic-competition-plan-v5') IS DISTINCT FROM
            (policy->>'version'='uniform-research-policy-v5')
       OR plan->'model_plan' IS DISTINCT FROM execution.plan->'model_plan'""",
    )


def append(previous: str) -> str:
    value = current_policy(previous, "policy")
    return replace_once(
        value,
        "jsonb_array_length(item.plan->'histories')*102+510))",
        "jsonb_array_length(item.plan->'histories')*102+510+"
        + model_delta("item.plan")
        + "))",
    )


def registration(previous: str) -> str:
    value = replace_once(
        previous,
        "parent.state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v1'",
        "COALESCE(parent.state#>>'{execution_budget,version}','') NOT IN "
        "('automatic-product-v1','automatic-product-v3')",
    )
    value = replace_once(
        value,
        "parent.state#>>'{execution_budget,version}'='automatic-product-v1'",
        "parent.state#>>'{execution_budget,version}' IN ('automatic-product-v1','automatic-product-v3')",
    )
    return replace_once(
        value,
        "source_seconds+510+CASE WHEN p_translation",
        "source_seconds+510+" + model_delta("p_plan") + "+CASE WHEN p_translation",
    )


def model_guard(previous: str) -> str:
    value = replace_once(
        previous,
        "parent.state#>>'{execution_budget,version}'='automatic-product-v1'",
        "parent.state#>>'{execution_budget,version}' IN ('automatic-product-v1','automatic-product-v3')",
    )
    return replace_once(
        value,
        "(parent.state#>>'{execution_budget,histories}')::integer*102+510))",
        "(parent.state#>>'{execution_budget,histories}')::integer*102+510"
        "+CASE WHEN parent.state#>>'{execution_budget,version}'='automatic-product-v3' "
        "THEN 150 ELSE 0 END))",
    )


def manual_retention(
    previous: str, expression: str, *, positive: int, negative: int = 0
) -> str:
    """Allow the new version to carry existing manual custody, never renew it."""
    old = expression + "->>'version'='strategic-competition-plan-v3'"
    denied = (
        expression + "->>'version' IS DISTINCT FROM 'strategic-competition-plan-v3'"
    )
    if previous.count(old) != positive or previous.count(denied) != negative:
        raise ValueError("Collection manual-retention predecessor differs.")
    # Timing is independent of custody: finite-only V5 uses retain the legacy
    # finite publication deadline, including when every optional source fails.
    manual = (
        f"COALESCE(({expression}->>'version'='strategic-competition-plan-v3' OR "
        f"({expression}->>'version'='strategic-competition-plan-v5' AND EXISTS("
        "SELECT 1 FROM (SELECT value FROM jsonb_array_elements("
        f"{expression}->'profiles') UNION ALL SELECT value->'use' FROM "
        f"jsonb_array_elements({expression}->'histories')) AS custody_uses "
        "WHERE value->'retention_until'='null'::jsonb))),false)"
    )
    return previous.replace(old, manual).replace(denied, "NOT " + manual)
