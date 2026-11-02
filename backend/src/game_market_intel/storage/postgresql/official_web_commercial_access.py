"""Inactive exact-version commercial SQL for official-web product plans.

Frozen predecessors remain unchanged. These adapters add no grants, installation,
dispatch rights, clocks or limits; the existing owner/session/fence/fee guards
still apply. Each new plan is paired with its own policy, quote and budget.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Closed code-owned predecessor anchors, never request-selected SQL.
# ruff: noqa: E501


def capture(previous: str) -> str:
    pairs = (
        (
            "        AND e.plan->>'version'='automatic-research-plan-v6'",
            """        AND e.plan->>'version' IN('automatic-research-plan-v6','automatic-research-plan-v7')""",
        ),
        (
            "        AND p.policy->>'version'='uniform-research-policy-v8'",
            """        AND p.policy->>'version'=CASE e.plan->>'version'
            WHEN 'automatic-research-plan-v7' THEN 'uniform-research-policy-v9'
            ELSE 'uniform-research-policy-v8' END""",
        ),
        (
            "        AND a.state#>>'{execution_budget,version}'='automatic-product-v5'",
            """        AND a.state#>>'{execution_budget,version}'=CASE e.plan->>'version'
            WHEN 'automatic-research-plan-v7' THEN 'automatic-product-v6'
            ELSE 'automatic-product-v5' END""",
        ),
        (
            "        AND v.quote->>'version'='product-job-quote-v3'",
            """        AND v.quote->>'version'=CASE e.plan->>'version'
            WHEN 'automatic-research-plan-v7' THEN 'product-job-quote-v4'
            ELSE 'product-job-quote-v3' END""",
        ),
        (
            "        AND v.checkpoint->>'version'='product-job-checkpoint-v2'",
            """        AND v.checkpoint->>'version'=CASE e.plan->>'version'
            WHEN 'automatic-research-plan-v7' THEN 'product-job-checkpoint-v3'
            ELSE 'product-job-checkpoint-v2' END""",
        ),
    )
    for old, new in pairs:
        previous = replace_once(previous, old, new)
    return previous


def _derivation(previous: str) -> str:
    return replace_once(
        previous,
        """    IF execution->>'version' IS DISTINCT FROM 'automatic-research-plan-v6'
       OR policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v8'""",
        """    IF COALESCE(execution->>'version','')
            NOT IN('automatic-research-plan-v6','automatic-research-plan-v7')
       OR policy->>'version' IS DISTINCT FROM (CASE execution->>'version'
            WHEN 'automatic-research-plan-v7' THEN 'uniform-research-policy-v9'
            ELSE 'uniform-research-policy-v8' END)""",
    )


def target(previous: str) -> str:
    return replace_once(
        _derivation(previous),
        "       OR checkpoint->>'plan_sha256' IS DISTINCT FROM execution_hash",
        """       OR checkpoint->>'version' IS DISTINCT FROM (CASE execution->>'version'
            WHEN 'automatic-research-plan-v7' THEN 'product-job-checkpoint-v3'
            ELSE 'product-job-checkpoint-v2' END)
       OR checkpoint->>'plan_sha256' IS DISTINCT FROM execution_hash""",
    )


def comparisons(previous: str) -> str:
    return replace_once(
        _derivation(previous),
        "       OR p_checkpoint->>'version' IS DISTINCT FROM 'product-job-checkpoint-v2'",
        """       OR p_checkpoint->>'version' IS DISTINCT FROM (CASE execution->>'version'
            WHEN 'automatic-research-plan-v7' THEN 'product-job-checkpoint-v3'
            ELSE 'product-job-checkpoint-v2' END)""",
    )


def _saved_policy(previous: str) -> str:
    return replace_once(
        previous,
        "       OR frozen.policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v8'",
        """       OR frozen.policy->>'version' IS DISTINCT FROM (CASE execution.plan->>'version'
            WHEN 'automatic-research-plan-v7' THEN 'uniform-research-policy-v9'
            ELSE 'uniform-research-policy-v8' END)""",
    )


def _saved_deadline(previous: str) -> str:
    # deadline_at is a Python property, not persisted plan JSON. Derive from
    # the stored attempt budget using the same versioned SQL duration rules.
    return replace_once(
        previous,
        "OR stamp>=(execution.plan->>'deadline_at')::timestamptz",
        """OR execution.created_at IS NULL OR NOT isfinite(execution.created_at)
               OR (execution.plan->>'created_at')::timestamptz
                    IS DISTINCT FROM execution.created_at
               OR attempt.created_at IS DISTINCT FROM execution.created_at
               OR attempt.state#>>'{execution_budget,version}' IS DISTINCT FROM
                    (CASE execution.plan->>'version' WHEN 'automatic-research-plan-v7'
                        THEN 'automatic-product-v6' ELSE 'automatic-product-v5' END)
               OR gmi.automatic_product_seconds(attempt.state->'execution_budget') IS NULL
               OR stamp>=execution.created_at+make_interval(secs=>
                    gmi.automatic_product_seconds(attempt.state->'execution_budget'))""",
    )


def report(previous: str) -> str:
    return replace_once(
        _saved_deadline(_saved_policy(previous)),
        "    IF execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v6'",
        """    IF COALESCE(execution.plan->>'version','')
            NOT IN('automatic-research-plan-v6','automatic-research-plan-v7')""",
    )


def strategy(previous: str) -> str:
    """Retain the complete saved-phase inventory and its original clocks."""
    return replace_once(
        _saved_deadline(_saved_policy(previous)),
        "       OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v6'",
        """       OR COALESCE(execution.plan->>'version','')
            NOT IN('automatic-research-plan-v6','automatic-research-plan-v7')""",
    )
