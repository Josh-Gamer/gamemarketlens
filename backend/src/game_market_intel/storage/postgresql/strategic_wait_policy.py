"""SC52: explicit role wait profile; no retrospective extension or new calls."""

from collections.abc import Callable

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Literal installed SQL keeps its exact whitespace.
# ruff: noqa: E501


def strategy_plan(previous: str) -> str:
    value = replace_once(
        previous,
        "'deadline_seconds',CASE WHEN p_policy->>'version' IN",
        "'deadline_seconds',CASE WHEN p_policy->'strategic_wait'='\"strategic-role-wait-v1\"'::jsonb THEN 960 WHEN p_policy->>'version' IN",
    )
    return replace_once(
        value,
        "THEN 4194304 ELSE 524288 END);",
        """THEN 4194304 ELSE 524288 END)
    || CASE WHEN p_policy ? 'strategic_wait'
        THEN jsonb_build_object('strategic_wait',p_policy->'strategic_wait')
        ELSE '{}'::jsonb END;""",
    )


def validate_strategy(previous: str) -> str:
    value = replace_once(
        previous,
        "'synthesis_input_bytes','review_input_bytes']<>'{}'::jsonb",
        "'synthesis_input_bytes','review_input_bytes','strategic_wait']<>'{}'::jsonb",
    )
    value = replace_once(
        value,
        "OR (SELECT count(*) FROM jsonb_object_keys(p_plan))<>14",
        """OR (SELECT count(*) FROM jsonb_object_keys(p_plan))<>(14+CASE WHEN p_plan ? 'strategic_wait' THEN 1 ELSE 0 END)
       OR (p_plan ? 'strategic_wait' AND (
            p_plan->'strategic_wait' IS DISTINCT FROM '"strategic-role-wait-v1"'::jsonb
            OR p_plan->>'version' IS DISTINCT FROM 'strategic-plan-v4'))""",
    )
    return replace_once(
        value,
        "p_plan->'deadline_seconds' IS DISTINCT FROM to_jsonb(CASE WHEN p_plan->>'version' IN",
        "p_plan->'deadline_seconds' IS DISTINCT FROM to_jsonb(CASE WHEN p_plan ? 'strategic_wait' THEN 960 WHEN p_plan->>'version' IN",
    )


def validate_policy(previous: str) -> str:
    value = replace_once(
        previous,
        "END + CASE WHEN p_policy ? 'language_profile' THEN 1 ELSE 0 END)",
        "END + CASE WHEN p_policy ? 'language_profile' THEN 1 ELSE 0 END + CASE WHEN p_policy ? 'strategic_wait' THEN 1 ELSE 0 END)",
    )
    value = replace_once(
        value,
        "'gamalytic','language_profile','official_web']<>'{}'::jsonb",
        "'gamalytic','language_profile','official_web','strategic_wait']<>'{}'::jsonb",
    )
    value = replace_once(
        value,
        "    starts:=(p_policy->>'starts_at')::timestamptz;",
        """    IF p_policy ? 'strategic_wait' AND (
        p_policy->'strategic_wait' IS DISTINCT FROM '"strategic-role-wait-v1"'::jsonb
        OR p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v9'
        OR COALESCE(p_policy#>>'{strategy_cost,version}','') NOT IN
            ('strategic-core-gpt6-v3','strategic-core-synthetic-v2'))
    THEN RAISE EXCEPTION 'Strategic wait selection unavailable.'; END IF;
    starts:=(p_policy->>'starts_at')::timestamptz;""",
    )
    return replace_once(
        value,
        "jsonb_set(p_policy,'{strategy_cost}',p_policy#>'{news,cost}')",
        "jsonb_set(p_policy-'strategic_wait','{strategy_cost}',p_policy#>'{news,cost}')",
    )


def product_seconds(previous: str) -> str:
    return replace_once(
        previous,
        "BEGIN\n    IF p_budget->>'version'='automatic-product-v6' THEN",
        """BEGIN
    IF p_budget ? 'strategic_wait' THEN
        IF p_budget->>'version' IS DISTINCT FROM 'automatic-product-v6'
           OR p_budget->'strategic_wait' IS DISTINCT FROM '"strategic-role-wait-v1"'::jsonb
        THEN RAISE EXCEPTION 'Strategic budget selection unavailable.'; END IF;
        -- Strip only the new field, retaining all historical shape checks.
        base_seconds:=gmi.automatic_product_seconds(p_budget-'strategic_wait');
        profiles:=(p_budget->>'profiles')::integer;
        histories:=(p_budget->>'histories')::integer;
        commercial_details:=CASE WHEN profiles+histories=0 THEN 1950
            ELSE profiles*114+histories*102+1980 END;
        -- Round the new total, not the delta; preserve closure headroom.
        RETURN base_seconds-((commercial_details+59)/60)*60
            +((commercial_details+690+59)/60)*60;
    END IF;
    IF p_budget->>'version'='automatic-product-v6' THEN""",
    )


TRANSFORMS: dict[str, Callable[[str], str]] = {
    "automatic_strategy_plan(uuid,jsonb)": strategy_plan,
    "validate_automatic_strategy(uuid,jsonb)": validate_strategy,
    "validate_uniform_research_policy(jsonb)": validate_policy,
    "automatic_product_seconds(jsonb)": product_seconds,
}
