"""SC46 coordinated C byte limits; old plans, tokens and fee guards stay exact."""

from game_market_intel.research_reports.strategy_capacity import (
    C_COST_VERSION,
    C_REVIEW_BYTES,
    C_SAVED_BYTES,
    C_SYNTHESIS_BYTES,
    C_SYNTHETIC_COST_VERSION,
    C_WIRE_BYTES,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed reviewed SQL only; no caller-selected identifiers or fragments.
# ruff: noqa: E501
_COSTS = f"('{C_COST_VERSION}','{C_SYNTHETIC_COST_VERSION}')"
_EXPANDED_POLICY = (
    "p_policy->>'version'='uniform-research-policy-v8' AND "
    "p_policy#>>'{strategy_cost,version}' IN " + _COSTS
)
_EXPANDED_PLAN = "p_plan->>'version'='strategic-plan-v4'"
DDL = f"""
ALTER TABLE gmi.strategy_artifacts DROP CONSTRAINT strategy_artifacts_content_check;
ALTER TABLE gmi.strategy_artifacts ADD CONSTRAINT strategy_artifacts_content_check
    CHECK(octet_length(content) BETWEEN 1 AND {C_SAVED_BYTES});
"""


def strategy_plan(previous: str) -> str:
    value = replace_once(
        previous,
        "'version',CASE WHEN p_policy->>'version' IN ('uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8')",
        "'version',CASE WHEN " + _EXPANDED_POLICY + " THEN 'strategic-plan-v4' "
        "WHEN p_policy->>'version' IN ('uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8')",
    )
    return replace_once(
        value,
        "'synthesis_input_bytes',262144,'review_input_bytes',524288",
        f"'synthesis_input_bytes',CASE WHEN {_EXPANDED_POLICY} THEN {C_SYNTHESIS_BYTES} ELSE 262144 END,"
        f"'review_input_bytes',CASE WHEN {_EXPANDED_POLICY} THEN {C_REVIEW_BYTES} ELSE 524288 END",
    )


def strategy_validator(previous: str) -> str:
    value = replace_once(
        previous,
        "('strategic-plan-v1','strategic-plan-v2','strategic-plan-v3')",
        "('strategic-plan-v1','strategic-plan-v2','strategic-plan-v3','strategic-plan-v4')",
    )
    value = replace_once(
        value,
        "WHEN p_plan->>'version' IN ('strategic-plan-v2','strategic-plan-v3') THEN 270",
        "WHEN p_plan->>'version' IN ('strategic-plan-v2','strategic-plan-v3','strategic-plan-v4') THEN 270",
    )
    for expression, old, new in (
        ("p_plan->'synthesis_input_bytes'", 262144, C_SYNTHESIS_BYTES),
        ("p_plan->'review_input_bytes'", 524288, C_REVIEW_BYTES),
        ("cost->'request_bytes'", 1048576, C_WIRE_BYTES),
    ):
        value = replace_once(
            value,
            f"{expression} IS DISTINCT FROM '{old}'::jsonb",
            f"{expression} IS DISTINCT FROM to_jsonb(CASE WHEN {_EXPANDED_PLAN} THEN {new} ELSE {old} END)",
        )
    value = replace_once(
        value,
        "(cost->>'version'='strategic-core-gpt6-v1'\n",
        "(cost->>'version'='strategic-core-gpt6-v1' AND p_plan->>'version'<>'strategic-plan-v4'\n",
    )
    for old_version, new_version in (
        ("strategic-core-gpt6-v2", C_COST_VERSION),
        ("strategic-core-synthetic-v1", C_SYNTHETIC_COST_VERSION),
    ):
        value = replace_once(
            value,
            f"cost->>'version'='{old_version}'",
            f"cost->>'version'=(CASE WHEN {_EXPANDED_PLAN} THEN '{new_version}' ELSE '{old_version}' END)",
        )
    return value


def uniform_validator(previous: str) -> str:
    value = replace_once(
        previous,
        "    starts:=(p_policy->>'starts_at')::timestamptz;",
        f"""    IF (p_policy#>>'{{strategy_cost,version}}' IN {_COSTS}
            AND p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v8')
        OR p_policy#>>'{{news,cost,version}}' IN {_COSTS}
    THEN RAISE EXCEPTION 'Expanded strategy requires its commercial policy.'; END IF;
    starts:=(p_policy->>'starts_at')::timestamptz;""",
    )
    # News keeps its own old byte envelope. Derive its matching plan from its
    # cost instead of injecting old news cost into an already-expanded plan.
    return replace_once(
        value,
        """            jsonb_set(gmi.automatic_strategy_plan('00000000-0000-0000-0000-000000000001',
                p_policy,statement_timestamp()),'{cost}',p_policy#>'{news,cost}'));""",
        """            gmi.automatic_strategy_plan('00000000-0000-0000-0000-000000000001',
                jsonb_set(p_policy,'{strategy_cost}',p_policy#>'{news,cost}'),
                statement_timestamp()));""",
    )


def collection_validator(previous: str) -> str:
    if "'strategic-plan-v4'" in previous:
        raise ValueError("Expanded collection predecessor differs.")
    value = replace_once(
        previous,
        "WHEN p_plan->>'version' IN ('strategic-competition-plan-v6','strategic-competition-plan-v7','strategic-competition-plan-v8','strategic-competition-plan-v9') THEN 'strategic-plan-v3'",
        """WHEN p_plan->>'version' IN ('strategic-competition-plan-v7','strategic-competition-plan-v8','strategic-competition-plan-v9')
            AND p_plan#>>'{model_plan,version}'='strategic-plan-v4' THEN 'strategic-plan-v4'
        WHEN p_plan->>'version' IN ('strategic-competition-plan-v6','strategic-competition-plan-v7','strategic-competition-plan-v8','strategic-competition-plan-v9') THEN 'strategic-plan-v3'""",
    )
    return value


def checkpoint(previous: str) -> str:
    return replace_once(
        previous,
        "OR plan#>>'{model_plan,version}' IS DISTINCT FROM 'strategic-plan-v3'",
        "OR plan->'model_plan' IS DISTINCT FROM gmi.automatic_strategy_plan("
        "j.owner_user_id,frozen.policy,j.execution_started_at)",
    )


def payload_bounds(previous: str, *, count: int) -> str:
    old = "octet_length(p_payload) NOT BETWEEN 1 AND 1048576"
    if previous.count(old) != count:
        raise ValueError("Strategic publication byte predecessor differs.")
    return previous.replace(
        old,
        f"octet_length(p_payload) NOT BETWEEN 1 AND (CASE WHEN {_EXPANDED_PLAN} THEN {C_SAVED_BYTES} ELSE 1048576 END)",
    )


def competition(previous: str) -> str:
    value = payload_bounds(previous, count=1)
    return replace_once(
        value,
        "    IF p_action='complete' THEN\n",
        """    IF p_plan->>'version'='strategic-plan-v4'
        AND parent.state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v5'
    THEN RAISE EXCEPTION 'Expanded strategy requires its commercial parent.'; END IF;
    IF p_action='complete' THEN
""",
    )


def command(previous: str) -> str:
    value = payload_bounds(previous, count=2)
    value = replace_once(
        value,
        "OR p_plan->>'version' IS DISTINCT FROM 'strategic-plan-v3'",
        "OR COALESCE(p_plan->>'version','') NOT IN ('strategic-plan-v3','strategic-plan-v4')",
    )
    return replace_once(
        value,
        "    stamp:=clock_timestamp();\n    IF p_action='reserve' THEN",
        """    IF p_action IN ('reserve','dispatch','complete')
        AND p_plan->>'version'='strategic-plan-v4' AND commercial_value IS NULL
    THEN RAISE EXCEPTION 'Expanded strategy requires saved commercial custody.'; END IF;
    stamp:=clock_timestamp();
    IF p_action='reserve' THEN""",
    )
