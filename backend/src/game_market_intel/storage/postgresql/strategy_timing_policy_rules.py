"""Versioned A/B timing; preserve the immutable SC36 policy and request bytes.

These pure transforms require the exact predecessor. They do not configure a
policy, grant permission, extend a saved request or install a runtime catalog.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed exact SQL fragments, not runtime string construction from input.
# ruff: noqa: E501


def continuing(expression: str) -> str:
    return (
        f"({expression}->>'version'='uniform-research-policy-v3' OR "
        f"({expression}->>'version'='uniform-research-policy-v5' "
        f"AND {expression}->'expires_at'='null'::jsonb))"
    )


def budget_version(expression: str) -> str:
    return (
        f"CASE WHEN {expression}->>'version'='uniform-research-policy-v5' "
        "THEN 'automatic-product-v3' ELSE 'automatic-product-v1' END"
    )


def strategy_plan(previous: str) -> str:
    value = replace_once(
        previous,
        "'version','strategic-plan-v1','owner_user_id'",
        "'version',CASE WHEN p_policy->>'version'='uniform-research-policy-v5' "
        "THEN 'strategic-plan-v2' ELSE 'strategic-plan-v1' END,'owner_user_id'",
    )
    return replace_once(
        value,
        "'deadline_seconds',120",
        "'deadline_seconds',CASE WHEN p_policy->>'version'='uniform-research-policy-v5' "
        "THEN 270 ELSE 120 END",
    )


def strategy_validator(previous: str) -> str:
    value = replace_once(
        previous,
        "p_plan->>'version' IS DISTINCT FROM 'strategic-plan-v1'",
        "COALESCE(p_plan->>'version','') NOT IN ('strategic-plan-v1','strategic-plan-v2')",
    )
    return replace_once(
        value,
        "p_plan->'deadline_seconds' IS DISTINCT FROM '120'::jsonb",
        "p_plan->'deadline_seconds' IS DISTINCT FROM to_jsonb(CASE "
        "WHEN p_plan->>'version'='strategic-plan-v2' THEN 270 ELSE 120 END)",
    )


def seconds(previous: str) -> str:
    value = replace_once(
        previous,
        "p_budget->>'version' IS DISTINCT FROM 'automatic-product-v1'",
        "COALESCE(p_budget->>'version','') NOT IN ('automatic-product-v1','automatic-product-v3')",
    )
    value = replace_once(
        value,
        "IF profiles+histories=0 THEN RETURN 1800; END IF;",
        "IF profiles+histories=0 THEN RETURN CASE WHEN p_budget->>'version'="
        "'automatic-product-v3' THEN 1980 ELSE 1800 END; END IF;",
    )
    return replace_once(
        value,
        "RETURN ((profiles*114+histories*102+1830+59)/60)*60;",
        "RETURN ((profiles*114+histories*102+1830+59+CASE WHEN p_budget->>'version'="
        "'automatic-product-v3' THEN 150 ELSE 0 END)/60)*60;",
    )


def finite_plan(previous: str) -> str:
    value = replace_once(
        previous,
        "p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v3'",
        "NOT " + continuing("p_policy"),
    )
    return replace_once(
        value,
        "jsonb_build_object('version','automatic-product-v1',",
        "jsonb_build_object('version'," + budget_version("p_policy") + ",",
    )


def uniform_validator(previous: str) -> str:
    value = replace_once(
        previous,
        "('uniform-research-policy-v1','uniform-research-policy-v2','uniform-research-policy-v3')",
        "('uniform-research-policy-v1','uniform-research-policy-v2','uniform-research-policy-v3','uniform-research-policy-v5')",
    )
    value = replace_once(
        value,
        "p_policy->>'version'='uniform-research-policy-v3' AND (",
        continuing("p_policy") + " AND (",
    )
    value = replace_once(
        value,
        "p_policy->>'version'<>'uniform-research-policy-v3' AND (",
        "NOT " + continuing("p_policy") + " AND (",
    )
    value = replace_once(
        value,
        "IF p_policy->>'version'<>'uniform-research-policy-v3' AND",
        "IF p_policy->>'version' IN ('uniform-research-policy-v1','uniform-research-policy-v2') AND",
    )
    return replace_once(
        value,
        "p_policy->>'version'<>'uniform-research-policy-v3' AND source_use",
        "NOT " + continuing("p_policy") + " AND source_use",
    )


def bind_request(previous: str) -> str:
    value = replace_once(
        previous,
        "plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v1'",
        "plan->>'version' IS DISTINCT FROM (CASE WHEN plan#>>'{policy,version}'="
        "'uniform-research-policy-v5' THEN 'automatic-research-plan-v3' "
        "ELSE 'automatic-research-plan-v1' END)",
    )
    value = replace_once(
        value,
        "jsonb_build_object('version','automatic-product-v1','policy_revision',policy->'revision'",
        "jsonb_build_object('version',"
        + budget_version("policy")
        + ",'policy_revision',policy->'revision'",
    )
    old = "policy->>'version'<>'uniform-research-policy-v3'"
    if value.count(old) != 2:
        raise ValueError("Request source expiry predecessor differs.")
    return value.replace(old, "NOT " + continuing("policy"))


def state(previous: str) -> str:
    return replace_once(
        previous,
        "jsonb_build_object('version','automatic-product-v1','policy_revision',item.policy_revision",
        "jsonb_build_object('version',"
        + budget_version("(item.plan->'policy')")
        + ",'policy_revision',item.policy_revision",
    )


def budget_branch(previous: str) -> str:
    return replace_once(
        previous,
        "budget->>'version'='automatic-product-v1'",
        "budget->>'version' IN ('automatic-product-v1','automatic-product-v3')",
    )


def current_policy(previous: str, expression: str) -> str:
    return replace_once(
        previous,
        expression + "->>'version'='uniform-research-policy-v3'",
        continuing(expression),
    )


def strategy_command(previous: str) -> str:
    old = "stamp>item.created_at+interval '120 seconds'"
    if previous.count(old) != 2:
        raise ValueError("Strategic dispatch/publication predecessor differs.")
    # Only dispatch/publication use this predicate. Late known settlement,
    # failure and recovery retain their original guards and fee bindings.
    return previous.replace(
        old,
        "stamp>item.created_at+make_interval(secs=>(item.plan->>'deadline_seconds')::integer)",
    )
