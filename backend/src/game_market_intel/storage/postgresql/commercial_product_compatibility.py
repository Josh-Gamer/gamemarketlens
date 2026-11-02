"""SC44 successors for retained A/B/C custody and seven-stage accounting.

Only the reviewed version branches change. Existing ownership, saved hashes,
lease, phase, session, fee and unknown-cost fences remain in the same functions.
Historical migration definitions and installed production state are untouched.
"""

from collections.abc import Callable

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed predecessor literals; no caller-selected identifiers or versions.
# ruff: noqa: E501


def continuing(previous: str) -> str:
    return replace_once(
        previous,
        "IN ('uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7')",
        "IN ('uniform-research-policy-v5','uniform-research-policy-v6','uniform-research-policy-v7','uniform-research-policy-v8')",
    )


def phased_plan(previous: str) -> str:
    return replace_once(
        previous,
        "execution.plan->>'version'='automatic-research-plan-v5'",
        "execution.plan->>'version' IN ('automatic-research-plan-v5','automatic-research-plan-v6')",
    )


def original_registration(previous: str) -> str:
    return continuing(phased_plan(previous))


def collection_target(previous: str) -> str:
    return replace_once(
        continuing(previous),
        "(policy->>'version'='uniform-research-policy-v7')",
        "(policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8'))",
    )


def collection_registration(previous: str) -> str:
    value = replace_once(
        previous,
        "(COALESCE(parent.state#>>'{execution_budget,version}','')='automatic-product-v4')",
        "(COALESCE(parent.state#>>'{execution_budget,version}','') IN ('automatic-product-v4','automatic-product-v5'))",
    )
    old = "parent.state#>>'{execution_budget,version}'='automatic-product-v4'"
    if value.count(old) != 2:
        raise ValueError("Commercial collection phase predecessor differs.")
    value = value.replace(
        old,
        "parent.state#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5')",
    )
    for old, new in (
        (
            "NOT IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4')",
            "NOT IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4','automatic-product-v5')",
        ),
        (
            "IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4') THEN",
            "IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4','automatic-product-v5') THEN",
        ),
    ):
        value = replace_once(value, old, new)
    return value


def original_binding(previous: str) -> str:
    return replace_once(
        previous,
        "attempt.state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v4'",
        "COALESCE(attempt.state#>>'{execution_budget,version}','') NOT IN ('automatic-product-v4','automatic-product-v5')",
    )


def news_binding(previous: str) -> str:
    return replace_once(
        previous,
        "execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v5'",
        """COALESCE(execution.plan->>'version','') NOT IN ('automatic-research-plan-v5','automatic-research-plan-v6')
       OR execution.plan#>>'{policy,version}' IS DISTINCT FROM
            (CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'
                THEN 'uniform-research-policy-v8' ELSE 'uniform-research-policy-v7' END)""",
    )


def news_permission(previous: str) -> str:
    return replace_once(
        previous,
        "policy->>'version'='uniform-research-policy-v7' AND policy->>'expires_at' IS NULL",
        "policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8') AND policy->>'expires_at' IS NULL",
    )


def translation_reference(previous: str) -> str:
    return replace_once(
        news_binding(previous),
        "state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v4'",
        """state#>>'{execution_budget,version}' IS DISTINCT FROM
            (CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'
                THEN 'automatic-product-v5' ELSE 'automatic-product-v4' END)""",
    )


def journal(previous: str) -> str:
    return replace_once(
        previous,
        "attempt.state#>>'{execution_budget,version}'='automatic-product-v4'",
        "attempt.state#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5')",
    )


TRANSFORMS: dict[str, Callable[[str], str]] = {
    "register_automatic_original(uuid,uuid,uuid,bytea,bytea,jsonb)": original_registration,
    "automatic_original_allowed(uuid,text,uuid,jsonb)": continuing,
    "register_automatic_collection(uuid,uuid,uuid,bytea,jsonb,bytea,bytea)": collection_target,
    "automatic_collection_allowed(uuid,uuid,uuid,jsonb)": continuing,
    "append_automatic_candidates(uuid,uuid,text,bytea,jsonb,jsonb,bytea,bytea,bytea[])": original_registration,
    "register_competition_collection(uuid,text,uuid,uuid,text,text,text,jsonb,boolean)": collection_registration,
    "bind_product_job_original(uuid,uuid,text,uuid,boolean)": original_binding,
    "require_automatic_news_binding(uuid,uuid,uuid,bytea)": news_binding,
    "require_known_news_binding(uuid,uuid,uuid,bytea)": news_binding,
    "require_running_news_binding(uuid,uuid,uuid,bytea)": news_binding,
    "require_completed_news_binding(uuid,uuid,uuid,bytea)": news_binding,
    "derive_automatic_news_binding(jsonb,timestamp with time zone,timestamp with time zone)": news_permission,
    "product_job_native_language_reference(gmi.product_jobs,timestamp with time zone)": translation_reference,
    "product_job_translation_reference(gmi.product_jobs,timestamp with time zone)": translation_reference,
    "synchronize_closed_daily_product(uuid,uuid)": journal,
    "record_bound_daily_product(uuid,uuid,text,text,uuid,text,jsonb,bigint)": journal,
    "daily_product_operation(uuid,uuid,text,text,uuid,boolean)": journal,
}
