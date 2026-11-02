"""Inactive commercial budget successor; preserve all admitted historical clocks.

These transforms extend exact SC43 bodies. They do not activate policy, extend
saved requests, grant source quota or authorize models. A successor installer
must admit the complete catalog before runtime use.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed SQL literals, never constructed from caller-controlled identifiers.
# ruff: noqa: E501


def seconds(previous: str) -> str:
    value = replace_once(
        previous,
        "base_seconds integer; news_subjects integer;",
        "base_seconds integer; news_subjects integer; commercial_details integer;",
    )
    return replace_once(
        value,
        "BEGIN\n    IF p_budget->>'version'='automatic-product-v4' THEN",
        """BEGIN
    IF p_budget->>'version'='automatic-product-v5' THEN
        IF jsonb_typeof(p_budget) IS DISTINCT FROM 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(p_budget))<>7
           OR p_budget-ARRAY['version','policy_revision','plan_sha256','profiles',
                'histories','news_subjects','gamalytic_details']<>'{}'::jsonb
           OR jsonb_typeof(p_budget->'plan_sha256') IS DISTINCT FROM 'string'
           OR jsonb_typeof(p_budget->'gamalytic_details') IS DISTINCT FROM 'number'
           OR COALESCE(p_budget->>'gamalytic_details','') !~ '^[1-6]$'
        THEN RAISE EXCEPTION 'Automatic commercial budget unavailable.'; END IF;
        -- V5 -> V4 -> V3 is bounded; reuse every historical shape/value check.
        base_seconds:=gmi.automatic_product_seconds((p_budget-'gamalytic_details')
            || jsonb_build_object('version','automatic-product-v4'));
        commercial_details:=(p_budget->>'gamalytic_details')::integer;
        IF commercial_details>greatest(1,(p_budget->>'profiles')::integer)
        THEN RAISE EXCEPTION 'Commercial details exceed profiles.'; END IF;
        RETURN base_seconds+150+CASE WHEN commercial_details=1 THEN 0
            ELSE (commercial_details-1)*120+30 END;
    END IF;
    IF p_budget->>'version'='automatic-product-v4' THEN""",
    )


def budget_branch(previous: str) -> str:
    return replace_once(
        previous,
        "budget->>'version' IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4')",
        "budget->>'version' IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4','automatic-product-v5')",
    )


def state(previous: str) -> str:
    value = replace_once(
        previous,
        "jsonb_build_object('version',CASE WHEN item.plan#>>'{policy,version}'='uniform-research-policy-v7' THEN 'automatic-product-v4'",
        "jsonb_build_object('version',CASE WHEN item.plan#>>'{policy,version}'='uniform-research-policy-v8' THEN 'automatic-product-v5' WHEN item.plan#>>'{policy,version}'='uniform-research-policy-v7' THEN 'automatic-product-v4'",
    )
    # Both news-subject and paid-stage selections remain active in V8. Commercial
    # source phases are not model stages and add no paid attempts or fees.
    old = "IF item.plan#>>'{policy,version}'='uniform-research-policy-v7' THEN"
    if value.count(old) != 2:
        raise ValueError("Commercial state predecessor differs.")
    value = value.replace(
        old,
        "IF item.plan#>>'{policy,version}' IN ('uniform-research-policy-v7','uniform-research-policy-v8') THEN",
    )
    return replace_once(
        value,
        "    IF budget IS DISTINCT FROM expected",
        """    IF item.plan#>>'{policy,version}'='uniform-research-policy-v8' THEN
        expected:=expected || jsonb_build_object('gamalytic_details',
            1+(item.plan#>>'{policy,gamalytic,maximum_comparison_details}')::integer);
    END IF;
    IF budget IS DISTINCT FROM expected""",
    )
