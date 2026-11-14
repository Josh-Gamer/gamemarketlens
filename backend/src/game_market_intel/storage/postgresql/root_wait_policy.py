"""SC55 explicit root budget selection; legacy policy bytes remain valid."""

from collections.abc import Callable
from functools import partial

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Literal installed SQL retains exact whitespace.
# ruff: noqa: E501


def validate_policy(previous: str) -> str:
    value = replace_once(
        previous,
        "CASE WHEN p_policy ? 'strategic_wait' THEN 1 ELSE 0 END)",
        "CASE WHEN p_policy ? 'strategic_wait' THEN 1 ELSE 0 END + CASE WHEN p_policy ? 'root_wait' THEN 1 ELSE 0 END)",
    )
    value = replace_once(
        value,
        "'official_web','strategic_wait']<>'{}'::jsonb",
        "'official_web','strategic_wait','root_wait']<>'{}'::jsonb",
    )
    return replace_once(
        value,
        "    starts:=(p_policy->>'starts_at')::timestamptz;",
        """    IF p_policy ? 'root_wait' AND (
        p_policy->'root_wait' IS DISTINCT FROM '"root-role-wait-v1"'::jsonb
        OR p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v9')
    THEN RAISE EXCEPTION 'Root wait selection unavailable.'; END IF;
    starts:=(p_policy->>'starts_at')::timestamptz;""",
    )


def product_seconds(previous: str) -> str:
    return replace_once(
        previous,
        "BEGIN\n    IF p_budget ? 'strategic_wait' THEN",
        """BEGIN
    IF p_budget ? 'root_wait' THEN
        IF p_budget->>'version' IS DISTINCT FROM 'automatic-product-v6'
           OR p_budget->'root_wait' IS DISTINCT FROM '"root-role-wait-v1"'::jsonb
        THEN RAISE EXCEPTION 'Root budget selection unavailable.'; END IF;
        -- The 840-second difference is already a whole-minute budget.
        RETURN gmi.automatic_product_seconds(p_budget-'root_wait')+840;
    END IF;
    IF p_budget ? 'strategic_wait' THEN""",
    )


def carry_budget(
    previous: str, *, anchor: str, policy: str, target: str = "budget"
) -> str:
    return replace_once(
        previous,
        anchor,
        anchor
        + f"""
        IF {policy} ? 'root_wait' THEN
            {target}:={target} || jsonb_build_object('root_wait',{policy}->'root_wait');
        END IF;""",
    )


def phase_inventory(previous: str) -> str:
    value = replace_once(
        previous,
        "strategic_extra integer:=0;",
        "strategic_extra integer:=0; root_extra integer:=0;",
    )
    value = replace_once(
        value,
        "    profiles:=CASE WHEN p_policy->'profile_permission'='null'::jsonb THEN 0",
        """    IF p_policy ? 'root_wait' THEN
        IF p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v9'
           OR p_policy->'root_wait' IS DISTINCT FROM '"root-role-wait-v1"'::jsonb
        THEN RAISE EXCEPTION 'Root phase selection unavailable.'; END IF;
        root_extra:=840;
    END IF;
    profiles:=CASE WHEN p_policy->'profile_permission'='null'::jsonb THEN 0""",
    )
    value = replace_once(
        value,
        "END+news_seconds+commercial_seconds;",
        "END+news_seconds+commercial_seconds+root_extra;",
    )
    value = replace_once(
        value,
        "jsonb_build_object('phase','research','seconds',630)",
        "jsonb_build_object('phase','research','seconds',630+root_extra)",
    )
    return replace_once(
        value,
        "occupied:=1260+strategic_extra+collection_seconds",
        "occupied:=1260+strategic_extra+root_extra+collection_seconds",
    )


TRANSFORMS: dict[str, Callable[[str], str]] = {
    "validate_uniform_research_policy(jsonb)": validate_policy,
    "automatic_product_seconds(jsonb)": product_seconds,
    "product_job_phase_inventory(jsonb,boolean)": phase_inventory,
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
    "validate_product_job_checkpoint(gmi.product_jobs,bytea)": partial(
        carry_budget,
        anchor="            budget || jsonb_build_object('version','automatic-product-v6'),frozen.policy->'official_web');",
        policy="frozen.policy",
    ),
}
