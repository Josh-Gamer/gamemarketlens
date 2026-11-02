"""Exact SC46 parent/close successors used by the full SC47 worker.

Only the explicitly named C parent versions gain the existing phased behavior.
Ownership, original hashes, source grants, model-stage ceilings, fences and fee
reconciliation remain in the predecessor functions. Historical SQL is unchanged.
"""

from collections.abc import Callable

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed reviewed SQL literals, not caller input.
# ruff: noqa: E501


def continuing(previous: str) -> str:
    return replace_once(
        previous,
        "IN ('uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8')",
        "IN ('uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9')",
    )


def original_registration(previous: str) -> str:
    return replace_once(
        continuing(previous),
        "execution.plan->>'version' IN ('automatic-research-plan-v5','automatic-research-plan-v6')",
        "execution.plan->>'version' IN ('automatic-research-plan-v5','automatic-research-plan-v6','automatic-research-plan-v7')",
    )


def collection_target(previous: str) -> str:
    return replace_once(
        continuing(previous),
        "(policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8'))",
        "(policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9'))",
    )


def collection_registration(previous: str) -> str:
    # Three reviewed uses: phased-plan parity, phase clock, and final admission.
    old = "IN ('automatic-product-v4','automatic-product-v5')"
    if previous.count(old) != 3:
        raise ValueError("Web collection parent predecessor differs.")
    value = previous.replace(
        old, "IN ('automatic-product-v4','automatic-product-v5','automatic-product-v6')"
    )
    for old, new in (
        (
            "NOT IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4','automatic-product-v5')",
            "NOT IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4','automatic-product-v5','automatic-product-v6')",
        ),
        (
            "IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4','automatic-product-v5') THEN",
            "IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4','automatic-product-v5','automatic-product-v6') THEN",
        ),
    ):
        value = replace_once(value, old, new)
    return value


def original_binding(previous: str) -> str:
    return replace_once(
        previous,
        "COALESCE(attempt.state#>>'{execution_budget,version}','') NOT IN ('automatic-product-v4','automatic-product-v5')",
        "COALESCE(attempt.state#>>'{execution_budget,version}','') NOT IN ('automatic-product-v4','automatic-product-v5','automatic-product-v6')",
    )


def translation_reference(previous: str) -> str:
    value = replace_once(
        previous,
        "COALESCE(execution.plan->>'version','') NOT IN ('automatic-research-plan-v5','automatic-research-plan-v6')",
        "COALESCE(execution.plan->>'version','') NOT IN ('automatic-research-plan-v5','automatic-research-plan-v6','automatic-research-plan-v7')",
    )
    for old, new in (
        (
            "(CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'\n                THEN 'uniform-research-policy-v8'",
            "(CASE WHEN execution.plan->>'version'='automatic-research-plan-v7' THEN 'uniform-research-policy-v9' WHEN execution.plan->>'version'='automatic-research-plan-v6'\n                THEN 'uniform-research-policy-v8'",
        ),
        (
            "(CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'\n                THEN 'automatic-product-v5'",
            "(CASE WHEN execution.plan->>'version'='automatic-research-plan-v7' THEN 'automatic-product-v6' WHEN execution.plan->>'version'='automatic-research-plan-v6'\n                THEN 'automatic-product-v5'",
        ),
    ):
        value = replace_once(value, old, new)
    return value


def collection_reference(previous: str) -> str:
    return replace_once(
        previous,
        """                AND e.plan#>>'{policy,version}'='uniform-research-policy-v8'))""",
        """                AND e.plan#>>'{policy,version}'='uniform-research-policy-v8')
            OR (e.plan->>'version'='automatic-research-plan-v7'
                AND e.plan#>>'{policy,version}'='uniform-research-policy-v9'))""",
    )


def journal(previous: str) -> str:
    return replace_once(
        previous,
        "attempt.state#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5')",
        "attempt.state#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5','automatic-product-v6')",
    )


TRANSFORMS: dict[str, Callable[[str], str]] = {
    "register_automatic_original(uuid,uuid,uuid,bytea,bytea,jsonb)": original_registration,
    "automatic_original_allowed(uuid,text,uuid,jsonb)": continuing,
    "register_automatic_collection(uuid,uuid,uuid,bytea,jsonb,bytea,bytea)": collection_target,
    "automatic_collection_allowed(uuid,uuid,uuid,jsonb)": continuing,
    "append_automatic_candidates(uuid,uuid,text,bytea,jsonb,jsonb,bytea,bytea,bytea[])": original_registration,
    "register_competition_collection(uuid,text,uuid,uuid,text,text,text,jsonb,boolean)": collection_registration,
    "bind_product_job_original(uuid,uuid,text,uuid,boolean)": original_binding,
    "product_job_collection_reference(gmi.product_jobs,timestamp with time zone)": collection_reference,
    "product_job_native_language_reference(gmi.product_jobs,timestamp with time zone)": translation_reference,
    "product_job_translation_reference(gmi.product_jobs,timestamp with time zone)": translation_reference,
    "synchronize_closed_daily_product(uuid,uuid)": journal,
    "record_bound_daily_product(uuid,uuid,text,text,uuid,text,jsonb,bigint)": journal,
    "daily_product_operation(uuid,uuid,text,text,uuid,boolean)": journal,
}
