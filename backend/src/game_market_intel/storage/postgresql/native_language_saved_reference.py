"""Inactive original-language custody; no model attempt or invented zero charge."""

# Fixed successor SQL. The owned reader validates language provenance before the
# immutable daily receipt; this function independently checks its saved binding.
# ruff: noqa: E501
SIGNATURE = (
    "product_job_native_language_reference(gmi.product_jobs,timestamp with time zone)"
)
REFERENCE = """
CREATE FUNCTION gmi.product_job_native_language_reference(j gmi.product_jobs,p_at timestamptz)
RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $native_language_reference$
DECLARE execution gmi.automatic_research_plans%ROWTYPE; original gmi.automatic_report_artifacts%ROWTYPE;
    state jsonb; language_stage jsonb; receipt jsonb; language text; verified timestamptz;
BEGIN
    IF j.kind IS DISTINCT FROM 'report' OR j.owner_user_id IS NULL OR j.request_id IS NULL
       OR j.execution_started_at IS NULL OR j.report_id IS NULL
       OR p_at IS NULL OR NOT isfinite(p_at)
       OR EXISTS(SELECT 1 FROM gmi.daily_product_operations
            WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id AND kind='translation')
    THEN RAISE EXCEPTION 'Native language product binding unavailable.'; END IF;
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
       OR execution.plan->'translation_cost' IS NULL OR execution.plan->'translation_cost'='null'::jsonb
       OR (SELECT count(*) FROM jsonb_array_elements(state->'stages') s WHERE s->>'stage'='language')<>1
    THEN RAISE EXCEPTION 'Native language frozen plan differs.'; END IF;
    SELECT s INTO language_stage FROM jsonb_array_elements(state->'stages') s WHERE s->>'stage'='language';
    receipt:=language_stage->'native_language';
    IF language_stage->>'state' IS DISTINCT FROM 'native_language'
       OR language_stage->'cost_policy' IS DISTINCT FROM execution.plan->'translation_cost'
       OR jsonb_typeof(receipt) IS DISTINCT FROM 'object'
       OR receipt->'original' IS DISTINCT FROM state->'original'
       OR NOT receipt ?& ARRAY['original','language','verified_at']
       OR receipt-ARRAY['original','language','verified_at']<>'{}'::jsonb
       OR EXISTS(SELECT 1 FROM jsonb_each(language_stage) field
            WHERE field.key IN('execution','claimed_at','dispatched_at','settled_at','actual_units',
                'reconciled_at','late_invocation_observed_at','abandonment') AND field.value<>'null'::jsonb)
       OR jsonb_typeof(receipt->'verified_at') IS DISTINCT FROM 'string'
    THEN RAISE EXCEPTION 'Native language receipt differs from unused stage.'; END IF;
    verified:=(receipt->>'verified_at')::timestamptz;
    IF NOT isfinite(verified) OR verified<j.execution_started_at OR verified>p_at
       OR verified<(state#>>'{original,bound_at}')::timestamptz
    THEN RAISE EXCEPTION 'Native language receipt time differs.'; END IF;
    SELECT a.* INTO original FROM gmi.automatic_report_artifacts a
        JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
        WHERE a.owner_user_id=j.owner_user_id AND a.report_id=j.report_id
            AND a.artifact_kind='json' AND r.lifecycle_state='active';
    IF original.report_id IS NULL
       OR original.sha256 IS DISTINCT FROM state#>>'{original,content_sha256}'
       OR original.sha256 IS DISTINCT FROM encode(sha256(original.content),'hex')
       OR original.byte_count IS DISTINCT FROM octet_length(original.content)
    THEN RAISE EXCEPTION 'Native language original bytes differ.'; END IF;
    language:=convert_from(original.content,'UTF8')::jsonb#>>'{descriptor,report_language}';
    IF language IS NULL OR language NOT IN('en','zh-CN','zh-TW')
       OR receipt->>'language' IS DISTINCT FROM language
    THEN RAISE EXCEPTION 'Native language requested language differs.'; END IF;
    RETURN jsonb_build_object('kind','translation','report_id',j.report_id,
        'content_sha256',original.sha256,'operation_id',NULL);
END;
$native_language_reference$;
"""
