"""Inactive checkpoint references to sealed commercial phase results.

This historical custody check does not grant execution, renew a source license or
claim complete product success. A handoff must separately enforce the live lease,
session and fees; report reading separately enforces display/export permission.
"""

# Fixed SQL; caller values never become identifiers.
# ruff: noqa: E501
SIGNATURE = (
    "product_job_commercial_reference(gmi.product_jobs,jsonb,timestamp with time zone)"
)

REFERENCE = """
CREATE FUNCTION gmi.product_job_commercial_reference(j gmi.product_jobs,p_clock jsonb,p_at timestamptz)
RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $job_commercial_reference$
DECLARE item gmi.gamalytic_collection_phases%ROWTYPE;
    execution gmi.automatic_research_plans%ROWTYPE;
    frozen gmi.uniform_research_policies%ROWTYPE;
    attempt gmi.daily_product_attempts%ROWTYPE;
    value jsonb; original jsonb; result jsonb; began timestamptz; ends timestamptz; finished timestamptz;
BEGIN
    IF j.owner_user_id IS NULL OR j.request_id IS NULL OR j.kind IS DISTINCT FROM 'report'
       OR j.owner_user_id IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_at IS NULL OR NOT isfinite(p_at)
       OR jsonb_typeof(p_clock) IS DISTINCT FROM 'object'
       OR NOT p_clock ?& ARRAY['phase','started_at','deadline_at']
       OR p_clock-ARRAY['phase','started_at','deadline_at']<>'{}'::jsonb
       OR jsonb_typeof(p_clock->'started_at') IS DISTINCT FROM 'string'
       OR jsonb_typeof(p_clock->'deadline_at') IS DISTINCT FROM 'string'
       OR COALESCE(p_clock->>'started_at','') !~ '(Z|[+]00:00)$'
       OR COALESCE(p_clock->>'deadline_at','') !~ '(Z|[+]00:00)$'
       OR COALESCE(p_clock->>'phase','') NOT IN('commercial_target','commercial_comparisons')
    THEN RAISE EXCEPTION 'Commercial checkpoint owner or clock unavailable.'; END IF;
    SELECT * INTO item FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id AND phase=p_clock->>'phase';
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id;
    SELECT * INTO frozen FROM gmi.uniform_research_policies WHERE revision=execution.policy_revision;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id;
    IF item.operation_id IS NULL OR execution.attempt_id IS NULL OR frozen.revision IS NULL
       OR attempt.attempt_id IS NULL OR item.result_content IS NULL OR item.result_sha256 IS NULL
       OR item.published_at IS NULL OR NOT isfinite(item.published_at)
       OR item.sha256 IS DISTINCT FROM encode(sha256(item.content),'hex')
       OR item.binding IS DISTINCT FROM convert_from(item.content,'UTF8')::jsonb
       OR item.result_sha256 IS DISTINCT FROM encode(sha256(item.result_content),'hex')
       OR execution.sha256 IS DISTINCT FROM encode(sha256(execution.content),'hex')
       OR execution.plan IS DISTINCT FROM convert_from(execution.content,'UTF8')::jsonb
       OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v6'
       OR execution.request_sha256 IS DISTINCT FROM j.request_sha256
       OR frozen.sha256 IS DISTINCT FROM encode(sha256(frozen.content),'hex')
       OR frozen.policy IS DISTINCT FROM convert_from(frozen.content,'UTF8')::jsonb
       OR frozen.policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v8'
       OR execution.plan->'policy' IS DISTINCT FROM frozen.policy
       OR item.binding->>'request_sha256' IS DISTINCT FROM j.request_sha256
       OR item.binding->>'execution_sha256' IS DISTINCT FROM execution.sha256
       OR item.binding->>'policy_sha256' IS DISTINCT FROM frozen.sha256
       OR item.binding#>>'{preview,phase,phase}' IS DISTINCT FROM p_clock->>'phase'
       OR (item.binding#>>'{preview,phase,started_at}')::timestamptz
            IS DISTINCT FROM (p_clock->>'started_at')::timestamptz
       OR (item.binding#>>'{preview,phase,deadline_at}')::timestamptz
            IS DISTINCT FROM (p_clock->>'deadline_at')::timestamptz
       OR item.binding#>>'{preview,operation_id}' IS DISTINCT FROM item.operation_id::text
    THEN RAISE EXCEPTION 'Commercial checkpoint saved binding differs.'; END IF;
    -- The publisher checked each terminal journal and supplier allowance before
    -- sealing these immutable bytes. A HTTP response alone is never a seal.
    value:=convert_from(item.result_content,'UTF8')::jsonb;
    IF jsonb_typeof(value) IS DISTINCT FROM 'object'
       OR NOT value ?& ARRAY['version','binding','records','completed_at']
       OR value-ARRAY['version','binding','records','completed_at']<>'{}'::jsonb
       OR COALESCE(value->>'version','') NOT IN(
            'gamalytic-phase-result-v1','gamalytic-phase-result-v2','gamalytic-phase-result-v3')
       OR value->'binding' IS DISTINCT FROM item.binding
       OR jsonb_typeof(value->'completed_at') IS DISTINCT FROM 'string'
       OR COALESCE(value->>'completed_at','') !~ '(Z|[+]00:00)$'
       OR jsonb_typeof(value->'records') IS DISTINCT FROM 'array'
    THEN RAISE EXCEPTION 'Commercial checkpoint result seal differs.'; END IF;
    began:=(p_clock->>'started_at')::timestamptz;
    ends:=(p_clock->>'deadline_at')::timestamptz;
    finished:=(value->>'completed_at')::timestamptz;
    IF NOT isfinite(began) OR NOT isfinite(ends) OR NOT isfinite(finished)
       OR j.execution_started_at IS NULL OR j.execution_deadline IS NULL
       OR began<j.execution_started_at OR ends>j.execution_deadline
       OR ends<=began OR item.registered_at<began
       OR finished<item.registered_at OR finished>=j.execution_deadline
       OR item.published_at<finished OR p_at<item.published_at OR p_at>=j.execution_deadline
       OR (value->>'version'='gamalytic-phase-result-v3' AND finished<ends)
       OR (value->>'version'<>'gamalytic-phase-result-v3' AND (finished>=ends OR p_at>=ends))
    THEN RAISE EXCEPTION 'Commercial checkpoint completion clock differs.'; END IF;
    result:=jsonb_build_object('kind',item.phase,'operation_id',item.operation_id,
        'content_sha256',item.result_sha256);
    IF item.phase='commercial_comparisons' THEN
        original:=attempt.state->'original';
        IF jsonb_typeof(original) IS DISTINCT FROM 'object'
           OR COALESCE(j.report_id,'') !~ '^report-[0-9a-f]{12}$'
           OR j.report_id IS DISTINCT FROM original->>'report_id'
           OR item.binding#>>'{preview,original_sha256}' IS DISTINCT FROM original->>'content_sha256'
           OR NOT EXISTS(SELECT 1 FROM gmi.automatic_reports r
                JOIN gmi.automatic_report_artifacts a USING(owner_user_id,report_id)
                WHERE r.owner_user_id=j.owner_user_id AND r.report_id=j.report_id
                    AND a.artifact_kind='json' AND a.sha256=original->>'content_sha256'
                    AND a.sha256=encode(sha256(a.content),'hex'))
        THEN RAISE EXCEPTION 'Commercial checkpoint original unavailable.'; END IF;
        result:=result || jsonb_build_object('report_id',j.report_id);
    END IF;
    RETURN result;
END;
$job_commercial_reference$;
"""
