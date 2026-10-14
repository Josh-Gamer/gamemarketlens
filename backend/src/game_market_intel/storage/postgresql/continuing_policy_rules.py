"""Exact successor changes: continuing authority, finite immutable requests."""

from game_market_intel.storage.postgresql.continuing_policy_plan import (
    collection_binding,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed SQL transforms applied after report_retention_rules.
# ruff: noqa: E501


def uniform_validator(previous: str) -> str:
    value = replace_once(
        previous,
        "('uniform-research-policy-v1','uniform-research-policy-v2')",
        "('uniform-research-policy-v1','uniform-research-policy-v2','uniform-research-policy-v3')",
    )
    value = replace_once(
        value,
        """    IF starts IS NULL OR ends IS NULL OR NOT isfinite(starts) OR NOT isfinite(ends)
       OR starts>=ends OR ends<=statement_timestamp()""",
        """    IF starts IS NULL OR NOT isfinite(starts)
       OR (p_policy->>'version'='uniform-research-policy-v3' AND (
            p_policy->'expires_at' IS DISTINCT FROM 'null'::jsonb
            OR p_policy->>'audience' IS DISTINCT FROM 'all_admitted'))
       OR (p_policy->>'version'<>'uniform-research-policy-v3' AND (
            ends IS NULL OR NOT isfinite(ends) OR starts>=ends OR ends<=statement_timestamp()))""",
    )
    value = replace_once(
        value,
        "gmi.automatic_strategy_plan('00000000-0000-0000-0000-000000000001',p_policy)",
        "gmi.automatic_strategy_plan('00000000-0000-0000-0000-000000000001',p_policy,statement_timestamp())",
    )
    value = replace_once(
        value,
        "    IF (p_policy->>'version'='uniform-research-policy-v2') IS DISTINCT FROM",
        "    IF p_policy->>'version'<>'uniform-research-policy-v3' AND\n"
        "       (p_policy->>'version'='uniform-research-policy-v2') IS DISTINCT FROM",
    )
    return replace_once(
        value,
        "source_use->>'expires_at' IS NULL\n",
        """(p_policy->>'version'<>'uniform-research-policy-v3' AND source_use->>'expires_at' IS NULL)
           OR COALESCE(jsonb_typeof(source_use->'expires_at'),'') NOT IN ('string','null')
""",
    )


def bind_request(previous: str) -> str:
    value = replace_once(
        previous,
        "gmi.automatic_strategy_plan(p_owner,policy)",
        "gmi.automatic_strategy_plan(p_owner,policy,(plan->>'created_at')::timestamptz)",
    )
    for expression in ("value", "source_use"):
        value = replace_once(
            value,
            f"({expression}->>'expires_at')::timestamptz<=deadline",
            f"""(({expression}->>'expires_at')::timestamptz<deadline OR (
                policy->>'version'<>'uniform-research-policy-v3'
                AND ({expression}->>'expires_at')::timestamptz=deadline))""",
        )
    return value


def current_policy(previous: str, clock: str) -> str:
    return replace_once(
        previous,
        f"(p.policy->>'expires_at')::timestamptz>{clock}()",
        f"""((p.policy->>'expires_at')::timestamptz>{clock}()
                OR (p.policy->>'version'='uniform-research-policy-v3'
                    AND p.policy->'expires_at'='null'::jsonb))""",
    )


def original_permission(previous: str) -> str:
    return replace_once(
        previous,
        "(g->>'expires_at')::timestamptz>clock_timestamp()",
        """((g->>'expires_at')::timestamptz>clock_timestamp()
                                        OR (policy->>'version'='uniform-research-policy-v3'
                                            AND g->>'version'='strategic-source-permission-v2'
                                            AND g->'expires_at'='null'::jsonb))""",
    )


def collection_permission(previous: str, *, append: bool) -> str:
    anchor = (
        "    policy:=execution.plan->'policy'; stamp:=greatest(clock_timestamp(),item.updated_at);"
        if append
        else "    plan:=binding->'plan'; policy:=execution.plan->'policy';"
    )
    return replace_once(previous, anchor, anchor + collection_binding())
