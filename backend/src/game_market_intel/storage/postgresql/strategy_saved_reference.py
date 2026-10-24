"""Inactive saved strategy proof for a C product phase checkpoint.

This read-only internal helper proves bytes, original/C custody and settled
fees. A saved partial artifact is valid custody, not a complete-success receipt.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed successor SQL; no installer, runtime grant or execution permission.
# ruff: noqa: E501
SIGNATURE = "product_job_strategy_reference(gmi.product_jobs,timestamp with time zone)"
REFERENCE = """
CREATE FUNCTION gmi.product_job_strategy_reference(j gmi.product_jobs,p_at timestamptz)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $strategy_reference$
DECLARE model gmi.strategy_attempts%ROWTYPE; saved gmi.strategy_artifacts%ROWTYPE;
    execution gmi.automatic_research_plans%ROWTYPE; news gmi.saved_news_outcomes%ROWTYPE;
    original gmi.automatic_strategy_originals%ROWTYPE; state jsonb; document jsonb;
    base jsonb; root jsonb; reference jsonb; strategy_operation uuid;
BEGIN
    IF j.kind IS DISTINCT FROM 'report' OR j.owner_user_id IS NULL OR j.request_id IS NULL
       OR j.execution_started_at IS NULL OR j.report_id IS NULL
       OR p_at IS NULL OR NOT isfinite(p_at)
       OR (SELECT count(*) FROM gmi.daily_product_operations
            WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id AND kind='strategy')<>1
    THEN RAISE EXCEPTION 'Strategy reference product binding unavailable.'; END IF;
    SELECT operation_id INTO strategy_operation FROM gmi.daily_product_operations
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id AND kind='strategy';
    SELECT * INTO model FROM gmi.strategy_attempts WHERE owner_user_id=j.owner_user_id AND run_id=strategy_operation;
    SELECT * INTO saved FROM gmi.strategy_artifacts WHERE owner_user_id=j.owner_user_id AND run_id=strategy_operation;
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id;
    SELECT a.state INTO state FROM gmi.daily_product_attempts a
        WHERE a.owner_user_id=j.owner_user_id AND a.attempt_id=j.request_id;
    IF execution.attempt_id IS NULL OR execution.sha256 IS DISTINCT FROM encode(sha256(execution.content),'hex')
       OR execution.plan IS DISTINCT FROM convert_from(execution.content,'UTF8')::jsonb
       OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v5'
       OR execution.request_sha256 IS DISTINCT FROM j.request_sha256
       OR execution.created_at IS DISTINCT FROM j.execution_started_at
       OR state->>'owner_user_id' IS DISTINCT FROM j.owner_user_id::text
       OR state->>'attempt_id' IS DISTINCT FROM j.request_id::text
       OR state->>'request_sha256' IS DISTINCT FROM j.request_sha256
       OR state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v4'
       OR state#>>'{execution_budget,plan_sha256}' IS DISTINCT FROM execution.sha256
       OR state#>>'{original,report_id}' IS DISTINCT FROM j.report_id
       OR model.run_id IS NULL OR model.report_id IS DISTINCT FROM j.report_id
       OR model.plan IS DISTINCT FROM execution.plan->'model_plan'
       OR model.state IS DISTINCT FROM 'completed' OR model.slot_released IS DISTINCT FROM true
       OR model.synthesis_state IS DISTINCT FROM 'settled' OR model.review_state IS DISTINCT FROM 'settled'
       OR model.created_at<j.execution_started_at OR model.updated_at>p_at
       OR saved.run_id IS NULL OR model.artifact_sha256 IS DISTINCT FROM saved.sha256
       OR saved.sha256 IS DISTINCT FROM encode(sha256(saved.content),'hex')
    THEN RAISE EXCEPTION 'Strategy reference lacks saved completion.'; END IF;
    IF (SELECT count(*) FROM jsonb_array_elements(state->'stages') s
        WHERE s->>'stage' IN('strategic_synthesis','strategic_review') AND s->>'state'='settled'
            AND s#>>'{execution,kind}'='strategy'
            AND s#>>'{execution,request,operation_id}'=strategy_operation::text
            AND s->'cost_policy'=model.plan->'cost'
            AND (s->>'actual_units')::bigint=CASE s->>'stage'
                WHEN 'strategic_synthesis' THEN model.synthesis_spent ELSE model.review_spent END)<>2
    THEN RAISE EXCEPTION 'Strategy reference differs from settled fees.'; END IF;
    reference:=gmi.product_job_news_reference(j,p_at);
    SELECT * INTO news FROM gmi.saved_news_outcomes
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id;
    document:=convert_from(saved.content,'UTF8')::jsonb;
    base:=document#>'{artifact,bundle,base}';
    IF document->>'schema_version' IS DISTINCT FROM 'saved_strategic_research_v4'
       OR document#>>'{artifact,schema_version}' IS DISTINCT FROM 'strategic_research_v4'
       OR document#>>'{artifact,analysis_id}' IS DISTINCT FROM 'strategy-'||replace(strategy_operation::text,'-','')
       OR document#>>'{artifact,bundle,schema_version}' IS DISTINCT FROM 'strategy_evidence_v4'
       OR document#>'{artifact,bundle,news}' IS DISTINCT FROM convert_from(news.content,'UTF8')::jsonb
       OR news.sha256 IS DISTINCT FROM reference->>'content_sha256'
       OR news.completed_at>model.updated_at
    THEN RAISE EXCEPTION 'Strategy reference differs from saved C evidence.'; END IF;
    IF execution.plan#>'{policy,profile_permission}'='null'::jsonb
       AND execution.plan#>'{policy,history_permission}'='null'::jsonb THEN
        SELECT * INTO original FROM gmi.automatic_strategy_originals
            WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id AND run_id=strategy_operation;
        IF original.run_id IS NULL OR original.sha256 IS DISTINCT FROM encode(sha256(original.content),'hex')
           OR original.binding IS DISTINCT FROM convert_from(original.content,'UTF8')::jsonb
           OR original.sha256 IS DISTINCT FROM model.binding_sha256
           OR original.binding->>'execution_sha256' IS DISTINCT FROM execution.sha256
           OR original.binding->>'original_report_id' IS DISTINCT FROM j.report_id
           OR original.binding->>'original_sha256' IS DISTINCT FROM state#>>'{original,content_sha256}'
           OR original.bundle_digest IS DISTINCT FROM encode(sha256(convert_to(base::text,'UTF8')),'hex')
        THEN RAISE EXCEPTION 'Strategy reference original-only custody differs.'; END IF;
        root:=base;
    ELSE
        reference:=gmi.product_job_collection_reference(j,p_at);
        IF reference->>'operation_id' IS DISTINCT FROM strategy_operation::text
           OR NOT EXISTS(SELECT 1 FROM gmi.competition_collection_runs r
                JOIN gmi.competition_collection_artifacts b USING(owner_user_id,run_id)
                WHERE r.owner_user_id=j.owner_user_id AND r.run_id=strategy_operation
                    AND r.binding_sha256=model.binding_sha256
                    AND b.sha256=reference->>'content_sha256'
                    AND convert_from(b.content,'UTF8')::jsonb=base)
        THEN RAISE EXCEPTION 'Strategy reference collection custody differs.'; END IF;
        root:=base->'base';
    END IF;
    IF jsonb_typeof(root#>'{scope,subjects}') IS DISTINCT FROM 'array'
       OR jsonb_array_length(root#>'{scope,subjects}')<>1
       OR root#>>'{scope,subjects,0,original_report_id}' IS DISTINCT FROM j.report_id
       OR root#>>'{scope,subjects,0,original_sha256}' IS DISTINCT FROM state#>>'{original,content_sha256}'
       OR root->'synthetic' IS DISTINCT FROM model.plan#>'{cost,synthetic}'
       OR (SELECT count(*) FROM gmi.strategy_inputs WHERE owner_user_id=j.owner_user_id AND run_id=strategy_operation)<>1
       OR NOT EXISTS(SELECT 1 FROM gmi.strategy_inputs i
            JOIN gmi.automatic_reports r ON r.owner_user_id=i.owner_user_id AND r.report_id=i.report_id
            JOIN gmi.automatic_report_artifacts a ON a.owner_user_id=i.owner_user_id
                AND a.report_id=i.report_id AND a.artifact_kind='json'
            WHERE i.owner_user_id=j.owner_user_id AND i.run_id=strategy_operation AND i.report_id=j.report_id
                AND i.original_sha256=state#>>'{original,content_sha256}' AND r.lifecycle_state='active'
                AND a.sha256=i.original_sha256 AND a.sha256=encode(sha256(a.content),'hex')
                AND a.byte_count=octet_length(a.content))
    THEN RAISE EXCEPTION 'Strategy reference original bytes differ.'; END IF;
    -- No new authority, lease, fee mutation, successful count or partial filter.
    RETURN jsonb_build_object('kind','strategy','report_id',j.report_id,
        'content_sha256',saved.sha256,'operation_id',strategy_operation);
END;
$strategy_reference$;
"""


def validation(previous: str) -> str:
    return replace_once(
        previous,
        "        preceding:=finished;\n",
        """        IF expected_kind='strategy' AND reference IS DISTINCT FROM gmi.product_job_strategy_reference(j,finished)
        THEN RAISE EXCEPTION 'Product checkpoint strategy reference differs.'; END IF;
        preceding:=finished;
""",
    )
