"""Inactive commercial request/quote wiring; preserved account and fee binding.

Only V8/V6/V3/V5 pairs can claim the additional source phases. Existing paid
stages remain unchanged, with finite session coverage and the original worker,
fence, selected-game, frozen-policy and replay checks.
"""

from game_market_intel.storage.postgresql.commercial_policy_rules import (
    include_commercial,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed literal successors, never caller-controlled SQL.
# ruff: noqa: E501
DDL = """
ALTER TABLE gmi.daily_product_attempts DROP CONSTRAINT daily_product_attempts_state_check2;
ALTER TABLE gmi.daily_product_attempts ADD CONSTRAINT daily_product_attempts_state_check2
    CHECK(jsonb_typeof(state->'stages')='array' AND jsonb_array_length(state->'stages') BETWEEN 1 AND
        (CASE WHEN state#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5') THEN 7 ELSE 5 END));
"""


def bind(previous: str) -> str:
    value = include_commercial(previous, "policy", count=3)
    value = replace_once(
        value,
        "(CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v7'",
        "(CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v8' THEN 'automatic-research-plan-v6' WHEN plan#>>'{policy,version}'='uniform-research-policy-v7'",
    )
    value = replace_once(
        value,
        "jsonb_build_object('version',CASE WHEN policy->>'version'='uniform-research-policy-v7'",
        "jsonb_build_object('version',CASE WHEN policy->>'version'='uniform-research-policy-v8' THEN 'automatic-product-v5' WHEN policy->>'version'='uniform-research-policy-v7'",
    )
    value = replace_once(
        value,
        "IF policy->>'version'='uniform-research-policy-v7' THEN",
        "IF policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8') THEN",
    )
    value = replace_once(
        value,
        "AND (convert_from(j.quote_content,'UTF8')::jsonb)->>'version'='product-job-quote-v2')",
        """AND (convert_from(j.quote_content,'UTF8')::jsonb)->>'version'=
                    (CASE WHEN policy->>'version'='uniform-research-policy-v8'
                        THEN 'product-job-quote-v3' ELSE 'product-job-quote-v2' END))""",
    )
    value = replace_once(
        value,
        "    created:=(plan->>'created_at')::timestamptz;",
        """    IF policy->>'version'='uniform-research-policy-v8' THEN
        budget:=budget || jsonb_build_object('gamalytic_details',
            1+(policy#>>'{gamalytic,maximum_comparison_details}')::integer);
    END IF;
    created:=(plan->>'created_at')::timestamptz;""",
    )
    value = replace_once(
        value,
        "IF plan->>'version'='automatic-research-plan-v5' THEN",
        "IF plan->>'version' IN ('automatic-research-plan-v5','automatic-research-plan-v6') THEN",
    )
    return replace_once(
        value,
        "UNION ALL SELECT policy#>'{news,permission}' LOOP",
        "UNION ALL SELECT policy#>'{news,permission}' UNION ALL SELECT policy#>'{gamalytic,permission}' LOOP",
    )


def quote(previous: str) -> str:
    old = "IF policy->>'version'='uniform-research-policy-v7' THEN"
    if previous.count(old) != 2:
        raise ValueError("Commercial quote predecessor differs.")
    value = previous.replace(
        old,
        "IF policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8') THEN",
    )
    value = replace_once(
        value,
        "IF p_quote->>'version' IS DISTINCT FROM 'product-job-quote-v2'",
        """IF p_quote->>'version' IS DISTINCT FROM
                (CASE WHEN policy->>'version'='uniform-research-policy-v8'
                    THEN 'product-job-quote-v3' ELSE 'product-job-quote-v2' END)""",
    )
    value = replace_once(
        value,
        "budget:=jsonb_build_object('version',CASE WHEN policy->>'version'='uniform-research-policy-v7'",
        "budget:=jsonb_build_object('version',CASE WHEN policy->>'version'='uniform-research-policy-v8' THEN 'automatic-product-v5' WHEN policy->>'version'='uniform-research-policy-v7'",
    )
    return replace_once(
        value,
        "        seconds:=gmi.automatic_product_seconds(budget);",
        """        IF policy->>'version'='uniform-research-policy-v8' THEN
            budget:=budget || jsonb_build_object('gamalytic_details',
                1+(policy#>>'{gamalytic,maximum_comparison_details}')::integer);
        END IF;
        seconds:=gmi.automatic_product_seconds(budget);""",
    )
