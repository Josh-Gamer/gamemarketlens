"""Inactive web phase successors over the exact commercial definitions.

Keep version pairs, first-entry clocks, saved references and current execution
authority. No installer, runtime grant, recovery dispatch or production change.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Closed predecessor anchors, not request-selected SQL.
# ruff: noqa: E501


def model(previous: str) -> str:
    return replace_once(
        previous,
        """       AND state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v5'
    THEN RETURN true; END IF;""",
        """       AND state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v5'
       AND state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v6'
    THEN RETURN true; END IF;""",
    )


def collection_binding(previous: str) -> str:
    return replace_once(
        previous,
        "NOT IN('automatic-product-v4','automatic-product-v5')",
        "NOT IN('automatic-product-v4','automatic-product-v5','automatic-product-v6')",
    )


def source_operation(previous: str) -> str:
    return replace_once(
        previous,
        "IN('automatic-product-v4','automatic-product-v5')) THEN",
        "IN('automatic-product-v4','automatic-product-v5','automatic-product-v6')) THEN",
    )


def commercial_reference(previous: str) -> str:
    value = replace_once(
        previous,
        "       OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v6'",
        """       OR COALESCE(execution.plan->>'version','')
            NOT IN('automatic-research-plan-v6','automatic-research-plan-v7')""",
    )
    return replace_once(
        value,
        "       OR frozen.policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v8'",
        """       OR frozen.policy->>'version' IS DISTINCT FROM
            (CASE WHEN execution.plan->>'version'='automatic-research-plan-v7'
                THEN 'uniform-research-policy-v9' ELSE 'uniform-research-policy-v8' END)""",
    )


def commercial_handoff(previous: str) -> str:
    """The checkpoint validator already pairs the exact plan and policy versions."""
    return replace_once(
        previous,
        "    IF value->>'version' IS DISTINCT FROM 'product-job-checkpoint-v2'",
        """    IF COALESCE(value->>'version','')
        NOT IN('product-job-checkpoint-v2','product-job-checkpoint-v3')""",
    )
