"""Extend the exact SC43 atomic start for the commercial budget/checkpoint."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed reviewed SQL, never caller-controlled text.
# ruff: noqa: E501


def start(previous: str) -> str:
    value = replace_once(
        previous,
        "jsonb_build_object('version',CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v7' THEN 'automatic-product-v4'",
        "jsonb_build_object('version',CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v8' THEN 'automatic-product-v5' WHEN plan#>>'{policy,version}'='uniform-research-policy-v7' THEN 'automatic-product-v4'",
    )
    value = replace_once(
        value,
        "IF plan#>>'{policy,version}'='uniform-research-policy-v7' THEN",
        "IF plan#>>'{policy,version}' IN ('uniform-research-policy-v7','uniform-research-policy-v8') THEN",
    )
    value = replace_once(
        value,
        """    ELSE
        IF p_plan IS NOT NULL THEN RAISE EXCEPTION 'Extension cannot bind a report plan.'; END IF;""",
        """        IF plan#>>'{policy,version}'='uniform-research-policy-v8' THEN
            budget:=budget || jsonb_build_object('gamalytic_details',
                1+(plan#>>'{policy,gamalytic,maximum_comparison_details}')::integer);
        END IF;
    ELSE
        IF p_plan IS NOT NULL THEN RAISE EXCEPTION 'Extension cannot bind a report plan.'; END IF;""",
    )
    value = replace_once(
        value,
        "IF job.kind='report' AND plan#>>'{policy,version}'='uniform-research-policy-v7' THEN",
        "IF job.kind='report' AND plan#>>'{policy,version}' IN ('uniform-research-policy-v7','uniform-research-policy-v8') THEN",
    )
    return replace_once(
        value,
        "IF state_value#>>'{execution_budget,version}'='automatic-product-v4' THEN",
        "IF state_value#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5') THEN",
    )
