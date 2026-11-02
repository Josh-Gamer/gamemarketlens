"""Inactive web checkpoint successors; no runtime installer or recovery grant.

The accepted quote, daily source holds and journal custody stay bound to the
same request. Old checkpoints retain their exact versions and original clocks.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed predecessor anchors only; never caller-controlled SQL.
# ruff: noqa: E501


def validation(previous: str) -> str:
    changes = (
        (
            "allowed text[]; commercial boolean;",
            "allowed text[]; commercial boolean; web boolean;",
        ),
        (
            "    commercial:=value->>'version'='product-job-checkpoint-v2';",
            """    web:=value->>'version'='product-job-checkpoint-v3';
    commercial:=value->>'version' IN ('product-job-checkpoint-v2','product-job-checkpoint-v3');""",
        ),
        (
            "NOT IN('product-job-checkpoint-v1','product-job-checkpoint-v2')",
            "NOT IN('product-job-checkpoint-v1','product-job-checkpoint-v2','product-job-checkpoint-v3')",
        ),
        (
            "(CASE WHEN commercial\n            THEN 'automatic-research-plan-v6'",
            "(CASE WHEN web THEN 'automatic-research-plan-v7' WHEN commercial\n            THEN 'automatic-research-plan-v6'",
        ),
        (
            "(CASE WHEN commercial\n            THEN 'uniform-research-policy-v8'",
            "(CASE WHEN web THEN 'uniform-research-policy-v9' WHEN commercial\n            THEN 'uniform-research-policy-v8'",
        ),
        (
            "    expected_names:=",
            """    IF web THEN
        budget:=budget || jsonb_build_object('version','automatic-product-v6',
            'source_reservations',gmi.official_web_policy_reservations(frozen.policy->'official_web'));
        total_risk:=gmi.official_web_reservation_risk(budget->'source_reservations');
    END IF;
    PERFORM gmi.validate_official_web_product_sources(attempt.state);
    expected_names:=""",
        ),
        (
            "        quote:=convert_from(j.quote_content,'UTF8')::jsonb;",
            """        quote:=convert_from(j.quote_content,'UTF8')::jsonb;
        IF (web AND quote->'source_reservations' IS DISTINCT FROM budget->'source_reservations')
           OR (NOT web AND quote ? 'source_reservations')
        THEN RAISE EXCEPTION 'Checkpoint source quote differs from frozen holds.'; END IF;""",
        ),
        (
            "'selected_object_sha256','collection_budget']<>'{}'::jsonb",
            "'selected_object_sha256','collection_budget','source_reservations']<>'{}'::jsonb",
        ),
        (
            "(CASE WHEN commercial\n                THEN 'product-job-quote-v3'",
            "(CASE WHEN web THEN 'product-job-quote-v4' WHEN commercial\n                THEN 'product-job-quote-v3'",
        ),
    )
    for old, new in changes:
        previous = replace_once(previous, old, new)
    return previous


def initialize(previous: str) -> str:
    changes = (
        (
            "NOT IN('automatic-research-plan-v5','automatic-research-plan-v6')",
            "NOT IN('automatic-research-plan-v5','automatic-research-plan-v6','automatic-research-plan-v7')",
        ),
        (
            "(CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'\n                THEN 'uniform-research-policy-v8'",
            "(CASE WHEN execution.plan->>'version'='automatic-research-plan-v7' THEN 'uniform-research-policy-v9' WHEN execution.plan->>'version'='automatic-research-plan-v6'\n                THEN 'uniform-research-policy-v8'",
        ),
        (
            "    IF job.execution_checkpoint_sha256 IS NOT NULL",
            """    IF EXISTS(SELECT 1 FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=p_request)
       OR EXISTS(SELECT 1 FROM gmi.daily_product_attempts a,
            jsonb_array_elements(a.state->'source_charges') c
            WHERE a.owner_user_id=p_owner AND a.attempt_id=p_request
                AND (c->'receipt' IS DISTINCT FROM 'null'::jsonb
                    OR c->'cancelled_at' IS DISTINCT FROM 'null'::jsonb))
    THEN RAISE EXCEPTION 'Checkpoint must precede web source work.'; END IF;
    IF job.execution_checkpoint_sha256 IS NOT NULL""",
        ),
        (
            "jsonb_build_object('version',CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'",
            "jsonb_build_object('version',CASE WHEN execution.plan->>'version'='automatic-research-plan-v7' THEN 'product-job-checkpoint-v3' WHEN execution.plan->>'version'='automatic-research-plan-v6'",
        ),
    )
    for old, new in changes:
        previous = replace_once(previous, old, new)
    return previous
