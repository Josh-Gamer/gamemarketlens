"""SC52 exact budget propagation, phase clocks and model queue fencing."""

from collections.abc import Callable
from functools import partial

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.strategic_wait_policy import (
    TRANSFORMS as POLICY_TRANSFORMS,
)

# Literal installed SQL keeps its exact whitespace.
# ruff: noqa: E501


def carry_budget(
    previous: str, *, anchor: str, policy: str, target: str = "budget"
) -> str:
    """Carry the selected profile alongside the frozen policy, never infer it."""
    return replace_once(
        previous,
        anchor,
        anchor
        + f"""
        IF {policy} ? 'strategic_wait' THEN
            {target}:={target} || jsonb_build_object('strategic_wait',{policy}->'strategic_wait');
        END IF;""",
    )


def checkpoint(previous: str) -> str:
    value = carry_budget(
        previous,
        anchor="            budget || jsonb_build_object('version','automatic-product-v6'),frozen.policy->'official_web');",
        policy="frozen.policy",
    )
    return replace_once(
        value,
        "plan#>'{model_plan,deadline_seconds}' IS DISTINCT FROM '270'::jsonb",
        "plan#>'{model_plan,deadline_seconds}' IS DISTINCT FROM to_jsonb(CASE WHEN frozen.policy ? 'strategic_wait' THEN 960 ELSE 270 END)",
    )


def phase_inventory(previous: str) -> str:
    value = replace_once(
        previous,
        "web_seconds integer:=0;",
        "web_seconds integer:=0; strategic_extra integer:=0;",
    )
    value = replace_once(
        value,
        "    profiles:=CASE WHEN p_policy->'profile_permission'='null'::jsonb THEN 0",
        """    IF p_policy ? 'strategic_wait' THEN
        IF p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v9'
           OR p_policy->'strategic_wait' IS DISTINCT FROM '"strategic-role-wait-v1"'::jsonb
           OR COALESCE(p_policy#>>'{strategy_cost,version}','') NOT IN
                ('strategic-core-gpt6-v3','strategic-core-synthetic-v2')
        THEN RAISE EXCEPTION 'Strategic phase selection unavailable.'; END IF;
        strategic_extra:=690;
    END IF;
    profiles:=CASE WHEN p_policy->'profile_permission'='null'::jsonb THEN 0""",
    )
    value = replace_once(
        value,
        """total_seconds:=CASE WHEN profiles+histories=0 THEN 1980
        ELSE ((profiles*114+histories*102+1980+59)/60)*60 END""",
        """total_seconds:=CASE WHEN profiles+histories=0 THEN ((1950+strategic_extra+59)/60)*60
        ELSE ((profiles*114+histories*102+1980+strategic_extra+59)/60)*60 END""",
    )
    value = replace_once(
        value,
        "jsonb_build_object('phase','strategy','seconds',630));",
        "jsonb_build_object('phase','strategy','seconds',630+strategic_extra));",
    )
    return replace_once(
        value,
        "occupied:=1260+collection_seconds",
        "occupied:=1260+strategic_extra+collection_seconds",
    )


def competition(previous: str) -> str:
    value = replace_once(
        previous,
        "    IF p_plan->'deadline_seconds' IS DISTINCT FROM to_jsonb(",
        """    IF (p_plan->'model_plan') ? 'strategic_wait' AND (
        p_plan#>'{model_plan,strategic_wait}' IS DISTINCT FROM '"strategic-role-wait-v1"'::jsonb
        OR p_plan#>>'{model_plan,version}' IS DISTINCT FROM 'strategic-plan-v4'
        OR p_plan->>'version' NOT IN ('strategic-competition-plan-v7',
            'strategic-competition-plan-v8','strategic-competition-plan-v9'))
    THEN RAISE EXCEPTION 'Competitive strategic wait selection differs.'; END IF;
    IF p_plan->'deadline_seconds' IS DISTINCT FROM to_jsonb(""",
    )
    value = replace_once(
        value,
        "+jsonb_array_length(p_plan->'histories')*102+510+CASE WHEN p_plan->>'version' IN",
        "+jsonb_array_length(p_plan->'histories')*102+510+CASE WHEN (p_plan->'model_plan') ? 'strategic_wait' THEN 690 ELSE 0 END+CASE WHEN p_plan->>'version' IN",
    )
    return replace_once(
        value,
        "p_plan#>'{model_plan,deadline_seconds}' IS DISTINCT FROM to_jsonb(CASE\n        WHEN p_plan->>'version' IN",
        "p_plan#>'{model_plan,deadline_seconds}' IS DISTINCT FROM to_jsonb(CASE\n        WHEN (p_plan->'model_plan') ? 'strategic_wait' THEN 960\n        WHEN p_plan->>'version' IN",
    )


def model_queue(previous: str) -> str:
    return replace_once(
        previous,
        "        IF selected_kind='news' THEN",
        """        IF selected_kind='strategy' AND (item->'plan') ? 'strategic_wait' THEN
            IF item#>'{plan,strategic_wait}' IS DISTINCT FROM '"strategic-role-wait-v1"'::jsonb
               OR item#>>'{plan,version}' IS DISTINCT FROM 'strategic-plan-v4'
               OR item#>'{plan,deadline_seconds}' IS DISTINCT FROM '960'::jsonb
               OR NULLIF(item->>'created_at','') IS NULL
               OR NOT isfinite((item->>'created_at')::timestamptz)
            THEN RAISE EXCEPTION 'Strategic queue timing unavailable.'; END IF;
            -- Use the persisted operation start, never renew on a status read.
            UPDATE gmi.model_queue SET deadline=(item->>'created_at')::timestamptz+interval '990 seconds'
                WHERE kind=selected_kind AND operation_id=identifier;
        END IF;
        IF selected_kind='news' THEN""",
    )


TRANSFORMS: dict[str, Callable[[str], str]] = {
    **POLICY_TRANSFORMS,
    "automatic_strategy_plan(uuid,jsonb,timestamp with time zone)": partial(
        carry_budget,
        anchor="        budget:=gmi.official_web_accounting_budget(budget,p_policy->'official_web');",
        policy="p_policy",
    ),
    "bind_automatic_research_plan(uuid,bytea)": partial(
        carry_budget,
        anchor="        budget:=gmi.official_web_accounting_budget(budget,policy->'official_web');",
        policy="policy",
    ),
    "product_job_validate_quote(uuid,uuid,text,jsonb,jsonb)": partial(
        carry_budget,
        anchor="            budget:=gmi.official_web_accounting_budget(budget,policy->'official_web');",
        policy="policy",
    ),
    "start_product_job(uuid,uuid,uuid,bigint,timestamp with time zone,bytea)": partial(
        carry_budget,
        anchor="            budget:=gmi.official_web_accounting_budget(budget,plan#>'{policy,official_web}');",
        policy="(plan->'policy')",
    ),
    "validate_automatic_product_state(jsonb)": partial(
        carry_budget,
        anchor="        expected:=gmi.official_web_accounting_budget(expected,item.plan#>'{policy,official_web}');",
        policy="(item.plan->'policy')",
        target="expected",
    ),
    "validate_product_job_checkpoint(gmi.product_jobs,bytea)": checkpoint,
    "product_job_phase_inventory(jsonb,boolean)": phase_inventory,
    "validate_competition_plan(jsonb)": competition,
    "append_automatic_candidates(uuid,uuid,text,bytea,jsonb,jsonb,bytea,bytea,bytea[])": partial(
        replace_once,
        old="jsonb_array_length(item.plan->'histories')*102+510+CASE WHEN item.plan->>'version' IN",
        new="jsonb_array_length(item.plan->'histories')*102+510+CASE WHEN (item.plan->'model_plan') ? 'strategic_wait' THEN 690 ELSE 0 END+CASE WHEN item.plan->>'version' IN",
    ),
    "guard_model_queue()": model_queue,
}
