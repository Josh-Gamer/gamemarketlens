"""Inactive commercial policy admission from the exact SC43 predecessor.

V8 adds explicit source purposes and finite request time, not a model role,
supplier allowance, account grant or activation. A complete successor installer
must admit these definitions together with its source and publication guards.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed SQL fragments only; no caller-controlled identifiers.
# ruff: noqa: E501


def include_commercial(previous: str, expression: str, *, count: int = 1) -> str:
    old = (
        expression
        + "->>'version' IN ('uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7')"
    )
    new = (
        expression
        + "->>'version' IN ('uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8')"
    )
    if previous.count(old) != count:
        raise ValueError("Commercial continuing-policy predecessor differs.")
    return previous.replace(old, new)


def strategy_plan(previous: str) -> str:
    value = include_commercial(previous, "p_policy")
    return replace_once(
        value,
        "p_policy->>'version' IN ('uniform-research-policy-v6','uniform-research-policy-v7')",
        "p_policy->>'version' IN ('uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8')",
    )


def finite_plan(previous: str) -> str:
    value = include_commercial(previous, "p_policy", count=2)
    value = replace_once(
        value,
        "jsonb_build_object('version',CASE WHEN p_policy->>'version'='uniform-research-policy-v7'",
        "jsonb_build_object('version',CASE WHEN p_policy->>'version'='uniform-research-policy-v8' THEN 'automatic-product-v5' WHEN p_policy->>'version'='uniform-research-policy-v7'",
    )
    value = replace_once(
        value,
        "IF p_policy->>'version'='uniform-research-policy-v7' THEN",
        "IF p_policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8') THEN",
    )
    return replace_once(
        value,
        "    deadline:=p_created+make_interval(secs=>gmi.automatic_product_seconds(budget));",
        """    IF p_policy->>'version'='uniform-research-policy-v8' THEN
        budget:=budget || jsonb_build_object('gamalytic_details',
            1+(p_policy#>>'{gamalytic,maximum_comparison_details}')::integer);
    END IF;
    deadline:=p_created+make_interval(secs=>gmi.automatic_product_seconds(budget));""",
    )


_COMMERCIAL_SHAPE = """    IF p_policy->>'version'='uniform-research-policy-v8' THEN
        IF jsonb_typeof(p_policy->'gamalytic') IS DISTINCT FROM 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(p_policy->'gamalytic'))<>5
           OR (p_policy->'gamalytic')-ARRAY['permission','supplier_allowance_sha256',
                'source_charge','maximum_comparison_details','detail_contract']<>'{}'::jsonb
           OR p_policy#>>'{gamalytic,source_charge}' IS DISTINCT FROM 'explicitly-included-no-incremental-charge'
           OR COALESCE(p_policy#>>'{gamalytic,detail_contract}','') NOT IN('gamalytic-detail-v1','gamalytic-detail-v2')
           OR jsonb_typeof(p_policy#>'{gamalytic,supplier_allowance_sha256}') IS DISTINCT FROM 'string'
           OR COALESCE(p_policy#>>'{gamalytic,supplier_allowance_sha256}','') !~ '^[0-9a-f]{64}$'
           OR jsonb_typeof(p_policy#>'{gamalytic,maximum_comparison_details}') IS DISTINCT FROM 'number'
           OR COALESCE(p_policy#>>'{gamalytic,maximum_comparison_details}','') !~ '^[0-5]$'
           OR (p_policy#>>'{gamalytic,maximum_comparison_details}')::integer>(p_policy->>'maximum_comparisons')::integer
           OR EXISTS(SELECT 1 FROM unnest(ARRAY['model_text','model_metrics','display','export']) purpose
                WHERE p_policy#>ARRAY['gamalytic','permission',purpose] IS DISTINCT FROM 'true'::jsonb)
        THEN RAISE EXCEPTION 'Uniform commercial inventory unavailable.'; END IF;
    END IF;
"""


def uniform_validator(previous: str) -> str:
    value = include_commercial(previous, "p_policy", count=3)
    value = replace_once(
        value,
        "('uniform-research-policy-v1','uniform-research-policy-v2','uniform-research-policy-v3','uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7')",
        "('uniform-research-policy-v1','uniform-research-policy-v2','uniform-research-policy-v3','uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8')",
    )
    value = replace_once(
        value,
        "(CASE WHEN p_policy->>'version'='uniform-research-policy-v7' THEN 16 ELSE 15 END)",
        "(CASE WHEN p_policy->>'version'='uniform-research-policy-v8' THEN 17 WHEN p_policy->>'version'='uniform-research-policy-v7' THEN 16 ELSE 15 END)",
    )
    value = replace_once(
        value,
        "'maximum_comparisons','history_days','baseline_lookback_days','news']<>'{}'::jsonb\n       OR ((p_policy->>'version'='uniform-research-policy-v7') IS DISTINCT FROM (p_policy ? 'news'))",
        """'maximum_comparisons','history_days','baseline_lookback_days','news','gamalytic']<>'{}'::jsonb
       OR ((p_policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8')) IS DISTINCT FROM (p_policy ? 'news'))
       OR ((p_policy->>'version'='uniform-research-policy-v8') IS DISTINCT FROM (p_policy ? 'gamalytic'))""",
    )
    # Only the news shape and model-cost validation conditionals share this text.
    old = "IF p_policy->>'version'='uniform-research-policy-v7' THEN"
    if value.count(old) != 2:
        raise ValueError("Commercial news-policy predecessor differs.")
    value = value.replace(
        old,
        "IF p_policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8') THEN",
    )
    value = replace_once(
        value,
        "    starts:=(p_policy->>'starts_at')::timestamptz;",
        _COMMERCIAL_SHAPE + "    starts:=(p_policy->>'starts_at')::timestamptz;",
    )
    value = replace_once(
        value,
        "FOREACH field IN ARRAY (CASE WHEN p_policy->>'version'='uniform-research-policy-v7'",
        "FOREACH field IN ARRAY (CASE WHEN p_policy->>'version'='uniform-research-policy-v8' THEN ARRAY['profile_permission','history_permission','news','gamalytic'] WHEN p_policy->>'version'='uniform-research-policy-v7'",
    )
    value = replace_once(
        value,
        "source_use:=CASE WHEN field='news' THEN p_policy#>'{news,permission}' ELSE p_policy->field END;",
        "source_use:=CASE WHEN field IN ('news','gamalytic') THEN p_policy#>ARRAY[field,'permission'] ELSE p_policy->field END;",
    )
    return replace_once(
        value,
        "IF field<>'news' AND source_use='null'::jsonb THEN CONTINUE; END IF;",
        "IF field NOT IN ('news','gamalytic') AND source_use='null'::jsonb THEN CONTINUE; END IF;",
    )
