"""Inactive C policy/time owners; exact SC42 predecessors, no activation.

Only the new v7/v4 pair gains news. Historical policies and derived clocks keep
original semantics. Request binding, admission and phase execution remain separate
current-authority gates; installing these components alone cannot dispatch C.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed SQL fragments, never interpolated from user input.
# ruff: noqa: E501


def include_news(previous: str, expression: str, *, count: int = 1) -> str:
    old = (
        expression
        + "->>'version' IN ('uniform-research-policy-v5','uniform-research-policy-v6')"
    )
    new = (
        expression
        + "->>'version' IN ('uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7')"
    )
    if previous.count(old) != count:
        raise ValueError("News policy predecessor differs.")
    return previous.replace(old, new)


def strategy_plan(previous: str) -> str:
    value = replace_once(
        previous,
        "WHEN p_policy->>'version'='uniform-research-policy-v6' THEN 'strategic-plan-v3'",
        "WHEN p_policy->>'version' IN ('uniform-research-policy-v6','uniform-research-policy-v7') THEN 'strategic-plan-v3'",
    )
    return include_news(value, "p_policy")


def finite_plan(previous: str) -> str:
    value = include_news(previous, "p_policy", count=2)
    value = replace_once(
        value,
        "jsonb_build_object('version',CASE WHEN",
        "jsonb_build_object('version',CASE WHEN p_policy->>'version'='uniform-research-policy-v7' THEN 'automatic-product-v4' WHEN",
    )
    return replace_once(
        value,
        "    deadline:=p_created+make_interval(secs=>gmi.automatic_product_seconds(budget));",
        """    IF p_policy->>'version'='uniform-research-policy-v7' THEN
        budget:=budget || jsonb_build_object('news_subjects',p_policy#>'{news,maximum_subjects}');
    END IF;
    deadline:=p_created+make_interval(secs=>gmi.automatic_product_seconds(budget));""",
    )


def seconds(previous: str) -> str:
    value = replace_once(
        previous,
        "DECLARE profiles integer; histories integer;",
        "DECLARE profiles integer; histories integer; base_seconds integer; news_subjects integer;",
    )
    return replace_once(
        value,
        "BEGIN\n    IF jsonb_typeof(p_budget) IS DISTINCT FROM 'object'",
        """BEGIN
    IF p_budget->>'version'='automatic-product-v4' THEN
        IF jsonb_typeof(p_budget) IS DISTINCT FROM 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(p_budget))<>6
           OR p_budget-ARRAY['version','policy_revision','plan_sha256','profiles','histories','news_subjects']<>'{}'::jsonb
           OR jsonb_typeof(p_budget->'news_subjects') IS DISTINCT FROM 'number'
           OR COALESCE(p_budget->>'news_subjects','') !~ '^[1-6]$'
        THEN RAISE EXCEPTION 'Automatic news budget unavailable.'; END IF;
        -- Reuse the complete old budget checks; exactly one bounded recursion.
        base_seconds:=gmi.automatic_product_seconds((p_budget-'news_subjects')
            || jsonb_build_object('version','automatic-product-v3'));
        news_subjects:=(p_budget->>'news_subjects')::integer;
        IF news_subjects>greatest(1,(p_budget->>'profiles')::integer)
        THEN RAISE EXCEPTION 'Automatic news subjects exceed profiles.'; END IF;
        RETURN base_seconds+news_subjects*98+630;
    END IF;
    IF jsonb_typeof(p_budget) IS DISTINCT FROM 'object'""",
    )


_NEWS_SHAPE = """    IF p_policy->>'version'='uniform-research-policy-v7' THEN
        IF jsonb_typeof(p_policy->'news') IS DISTINCT FROM 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(p_policy->'news'))<>7
           OR (p_policy->'news')-ARRAY['permission','cost','source_charge','feed_names',
                'maximum_subjects','maximum_items','lookback_days']<>'{}'::jsonb
           OR p_policy#>>'{news,source_charge}' IS DISTINCT FROM 'explicitly-included-no-incremental-charge'
           OR jsonb_typeof(p_policy#>'{news,maximum_subjects}') IS DISTINCT FROM 'number'
           OR COALESCE(p_policy#>>'{news,maximum_subjects}','') !~ '^[1-6]$'
           OR jsonb_typeof(p_policy#>'{news,maximum_items}') IS DISTINCT FROM 'number'
           OR COALESCE(p_policy#>>'{news,maximum_items}','') !~ '^([1-9]|1[0-9]|20)$'
           OR jsonb_typeof(p_policy#>'{news,lookback_days}') IS DISTINCT FROM 'number'
           OR COALESCE(p_policy#>>'{news,lookback_days}','') !~ '^[1-9][0-9]{0,2}$'
           OR (p_policy#>>'{news,lookback_days}')::integer>365
           OR (p_policy#>>'{news,maximum_items}')::integer<(p_policy#>>'{news,maximum_subjects}')::integer
           OR (p_policy#>>'{news,maximum_subjects}')::integer>(CASE
                WHEN p_policy->'profile_permission'='null'::jsonb THEN 1
                ELSE 1+(p_policy->>'maximum_comparisons')::integer END)
           OR jsonb_typeof(p_policy#>'{news,feed_names}') IS DISTINCT FROM 'array'
           OR jsonb_array_length(p_policy#>'{news,feed_names}') NOT BETWEEN 1 AND 20
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_policy#>'{news,feed_names}') f
                WHERE jsonb_typeof(f) IS DISTINCT FROM 'string'
                    OR char_length(f#>>'{}') NOT BETWEEN 1 AND 160
                    OR (f#>>'{}') !~ '[^[:space:]]')
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_policy#>'{news,feed_names}') f
                GROUP BY f HAVING count(*)>1)
           OR p_policy#>'{news,permission,model_text}' IS DISTINCT FROM 'true'::jsonb
           OR p_policy#>'{news,permission,model_metrics}' IS DISTINCT FROM 'false'::jsonb
        THEN RAISE EXCEPTION 'Uniform news inventory unavailable.'; END IF;
    END IF;
"""


def uniform_validator(previous: str) -> str:
    value = include_news(previous, "p_policy", count=3)
    value = replace_once(
        value,
        "('uniform-research-policy-v1','uniform-research-policy-v2','uniform-research-policy-v3','uniform-research-policy-v5','uniform-research-policy-v6')",
        "('uniform-research-policy-v1','uniform-research-policy-v2','uniform-research-policy-v3','uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7')",
    )
    value = replace_once(
        value,
        "(SELECT count(*) FROM jsonb_object_keys(p_policy))<>15",
        "(SELECT count(*) FROM jsonb_object_keys(p_policy))<>(CASE WHEN p_policy->>'version'='uniform-research-policy-v7' THEN 16 ELSE 15 END)",
    )
    value = replace_once(
        value,
        "'maximum_comparisons','history_days','baseline_lookback_days']<>'{}'::jsonb",
        """'maximum_comparisons','history_days','baseline_lookback_days','news']<>'{}'::jsonb
       OR ((p_policy->>'version'='uniform-research-policy-v7') IS DISTINCT FROM (p_policy ? 'news'))""",
    )
    value = replace_once(
        value,
        "    starts:=(p_policy->>'starts_at')::timestamptz;",
        _NEWS_SHAPE + "    starts:=(p_policy->>'starts_at')::timestamptz;",
    )
    value = replace_once(
        value,
        "    FOREACH field IN ARRAY ARRAY['profile_permission','history_permission'] LOOP\n        source_use:=p_policy->field;",
        """    IF p_policy->>'version'='uniform-research-policy-v7' THEN
        -- Reuse the current model/rate/output allowlist without configuring it.
        PERFORM gmi.validate_automatic_strategy('00000000-0000-0000-0000-000000000001',
            jsonb_set(gmi.automatic_strategy_plan('00000000-0000-0000-0000-000000000001',
                p_policy,statement_timestamp()),'{cost}',p_policy#>'{news,cost}'));
    END IF;
    FOREACH field IN ARRAY (CASE WHEN p_policy->>'version'='uniform-research-policy-v7'
        THEN ARRAY['profile_permission','history_permission','news']
        ELSE ARRAY['profile_permission','history_permission'] END) LOOP
        source_use:=CASE WHEN field='news' THEN p_policy#>'{news,permission}' ELSE p_policy->field END;""",
    )
    # Missing/null news permission cannot use the optional B permission branch.
    return replace_once(
        value,
        "IF source_use='null'::jsonb THEN CONTINUE; END IF;",
        "IF field<>'news' AND source_use='null'::jsonb THEN CONTINUE; END IF;",
    )
