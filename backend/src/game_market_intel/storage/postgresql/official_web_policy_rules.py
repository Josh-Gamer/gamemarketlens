"""Exact inactive SC46 successors for web policy and finite plan validation.

Provider purpose never grants page rights. Versions, finite external permissions,
synthetic boundaries and all prior source/model protections remain explicit.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed literal predecessors; never substitute caller-controlled identifiers.
# ruff: noqa: E501


def _replace_count(previous: str, old: str, new: str, count: int) -> str:
    if previous.count(old) != count:
        raise ValueError("Official web policy predecessor differs.")
    return previous.replace(old, new)


def _continuing(previous: str, *, count: int) -> str:
    return _replace_count(
        previous,
        "('uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8')",
        "('uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9')",
        count,
    )


def _news(previous: str, *, count: int) -> str:
    return _replace_count(
        previous,
        "('uniform-research-policy-v7','uniform-research-policy-v8')",
        "('uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9')",
        count,
    )


def uniform_validator(previous: str) -> str:
    value = _news(_continuing(previous, count=3), count=3)
    for old, new in (
        (
            "'uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8')\n       OR jsonb_typeof",
            "'uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9')\n       OR jsonb_typeof",
        ),
        (
            "CASE WHEN p_policy->>'version'='uniform-research-policy-v8' THEN 17",
            "CASE WHEN p_policy->>'version'='uniform-research-policy-v9' THEN 18 WHEN p_policy->>'version'='uniform-research-policy-v8' THEN 17",
        ),
        (
            "'news','gamalytic','language_profile']<>'{}'::jsonb",
            "'news','gamalytic','language_profile','official_web']<>'{}'::jsonb\n       OR ((p_policy->>'version'='uniform-research-policy-v9') IS DISTINCT FROM (p_policy ? 'official_web'))",
        ),
        (
            "((p_policy->>'version'='uniform-research-policy-v8') IS DISTINCT FROM (p_policy ? 'gamalytic'))",
            "((p_policy->>'version' IN ('uniform-research-policy-v8','uniform-research-policy-v9')) IS DISTINCT FROM (p_policy ? 'gamalytic'))",
        ),
        (
            "IF p_policy->>'version'='uniform-research-policy-v8' THEN",
            "IF p_policy->>'version' IN ('uniform-research-policy-v8','uniform-research-policy-v9') THEN",
        ),
        (
            "    starts:=(p_policy->>'starts_at')::timestamptz;",
            "    IF p_policy->>'version'='uniform-research-policy-v9' THEN\n        PERFORM gmi.official_web_policy_reservations(p_policy->'official_web');\n    END IF;\n    starts:=(p_policy->>'starts_at')::timestamptz;",
        ),
        (
            "FOREACH field IN ARRAY (CASE WHEN p_policy->>'version'='uniform-research-policy-v8'",
            "FOREACH field IN ARRAY (CASE WHEN p_policy->>'version'='uniform-research-policy-v9' THEN ARRAY['profile_permission','history_permission','news','gamalytic','official_web'] || CASE WHEN p_policy->'official_web' ? 'page_permission' THEN ARRAY['official_web_pages'] ELSE ARRAY[]::text[] END WHEN p_policy->>'version'='uniform-research-policy-v8'",
        ),
        (
            "source_use:=CASE WHEN field IN ('news','gamalytic')",
            "source_use:=CASE WHEN field='official_web_pages' THEN p_policy#>'{official_web,page_permission}' WHEN field='official_web' THEN p_policy#>'{official_web,provider_permission}' WHEN field IN ('news','gamalytic')",
        ),
        (
            "IF field NOT IN ('news','gamalytic') AND source_use='null'::jsonb",
            "IF field NOT IN ('news','gamalytic','official_web','official_web_pages') AND source_use='null'::jsonb",
        ),
    ):
        value = replace_once(value, old, new)
    value = replace_once(
        value,
        "OR p_policy#>>'{news,cost,version}' IN ('strategic-core-gpt6-v3','strategic-core-synthetic-v2')",
        "OR (p_policy#>>'{news,cost,version}' IN ('strategic-core-gpt6-v3','strategic-core-synthetic-v2') "
        "AND COALESCE(p_policy#>>'{strategy_cost,version}','') NOT IN ('strategic-core-gpt6-v3','strategic-core-synthetic-v2'))",
    )
    return _replace_count(
        value,
        "p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v8'",
        "COALESCE(p_policy->>'version','') NOT IN ('uniform-research-policy-v8','uniform-research-policy-v9')",
        2,
    )


def strategy_plan(previous: str) -> str:
    value = _continuing(previous, count=1)
    value = replace_once(
        value,
        "('uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8')",
        "('uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9')",
    )
    return _replace_count(
        value,
        "p_policy->>'version'='uniform-research-policy-v8' AND",
        "p_policy->>'version' IN ('uniform-research-policy-v8','uniform-research-policy-v9') AND",
        3,
    )


def finite_plan(previous: str) -> str:
    value = _news(_continuing(previous, count=2), count=1)
    value = replace_once(
        value,
        "CASE WHEN p_policy->>'version'='uniform-research-policy-v8' THEN 'automatic-product-v5'",
        "CASE WHEN p_policy->>'version'='uniform-research-policy-v9' THEN 'automatic-product-v6' WHEN p_policy->>'version'='uniform-research-policy-v8' THEN 'automatic-product-v5'",
    )
    value = replace_once(
        value,
        "IF p_policy->>'version'='uniform-research-policy-v8' THEN",
        "IF p_policy->>'version' IN ('uniform-research-policy-v8','uniform-research-policy-v9') THEN",
    )
    return replace_once(
        value,
        "    deadline:=p_created+make_interval(secs=>gmi.automatic_product_seconds(budget));",
        """    IF p_policy->>'version'='uniform-research-policy-v9' THEN
        budget:=budget || jsonb_build_object('source_reservations',
            gmi.official_web_policy_reservations(p_policy->'official_web'));
    END IF;
    deadline:=p_created+make_interval(secs=>gmi.automatic_product_seconds(budget));""",
    )
