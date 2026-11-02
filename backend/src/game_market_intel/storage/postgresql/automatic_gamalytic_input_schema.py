"""Inactive owned input capture shared by both commercial phases.

This read is a current execution check, not permission to dispatch. The successor
must also independently derive and compare the registered phase at every source
boundary. No installer, runtime grant or provider operation is added here.
"""

# Fixed reviewed SQL; never assemble identifiers from product input.
# ruff: noqa: E501

SIGNATURE = "read_automatic_gamalytic_input(uuid,uuid,text)"
CAPTURE_SIGNATURE = "capture_automatic_gamalytic_input(uuid,uuid,text,text)"
FUNCTION_SIGNATURES = (CAPTURE_SIGNATURE, SIGNATURE)
CAPTURE = """
CREATE FUNCTION gmi.capture_automatic_gamalytic_input(
    p_owner uuid,p_attempt uuid,p_execution text,p_phase text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_input_capture$
DECLARE result jsonb; stamp timestamptz;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_execution IS NULL OR p_phase IS NULL
       OR p_phase NOT IN('commercial_target','commercial_comparisons')
       OR p_attempt='00000000-0000-0000-0000-000000000000'::uuid
       OR p_execution !~ '^[0-9a-f]{64}$'
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.require_product_job_execution(p_owner,p_attempt,true) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Commercial input execution unavailable.'; END IF;
    -- The existing guard owns policy/fee/owner/job serialization and the current
    -- worker fence. One statement reads immutable command/quote/plan custody and
    -- the corresponding attempt/checkpoint; no new clock or supplier claim.
    stamp:=clock_timestamp();
    SELECT jsonb_build_object(
        'execution',encode(e.content,'hex'), 'execution_sha256',e.sha256,
        'attempt',a.state,
        'command',encode(j.command_content,'hex'), 'command_sha256',j.command_sha256,
        'quote',encode(j.quote_content,'hex'), 'quote_sha256',j.quote_sha256,
        'checkpoint',encode(j.execution_checkpoint_content,'hex'),
        'checkpoint_sha256',j.execution_checkpoint_sha256)
    INTO result
    FROM gmi.product_jobs j
    JOIN gmi.automatic_research_plans e ON e.owner_user_id=j.owner_user_id
        AND e.attempt_id=j.request_id
    JOIN gmi.daily_product_attempts a ON a.owner_user_id=e.owner_user_id
        AND a.attempt_id=e.attempt_id
    JOIN gmi.uniform_research_policies p ON p.revision=e.policy_revision
    JOIN gmi.uniform_research_control c ON c.singleton=1 AND c.enabled AND c.revision=p.revision
    CROSS JOIN LATERAL (SELECT convert_from(j.command_content,'UTF8')::jsonb AS command,
        convert_from(j.quote_content,'UTF8')::jsonb AS quote,
        convert_from(j.execution_checkpoint_content,'UTF8')::jsonb AS checkpoint) v
    WHERE j.owner_user_id=p_owner AND j.request_id=p_attempt AND e.sha256=p_execution
        AND j.kind='report' AND j.state='processing' AND j.closed_at IS NULL
        AND j.cancellation_requested_at IS NULL AND j.worker_id IS NOT NULL
        AND j.fence>0 AND j.lease_expires_at>stamp AND j.session_deadline>stamp
        AND j.execution_started_at<=stamp AND j.execution_deadline>stamp
        AND octet_length(j.command_content) BETWEEN 1 AND 295936
        AND octet_length(j.quote_content) BETWEEN 1 AND 32768
        AND octet_length(j.execution_checkpoint_content) BETWEEN 1 AND 16384
        AND j.command_sha256=encode(sha256(j.command_content),'hex')
        AND j.quote_sha256=encode(sha256(j.quote_content),'hex')
        AND j.execution_checkpoint_sha256=encode(sha256(j.execution_checkpoint_content),'hex')
        AND octet_length(e.content) BETWEEN 1 AND 65536
        AND e.sha256=encode(sha256(e.content),'hex')
        AND e.plan=convert_from(e.content,'UTF8')::jsonb
        AND e.plan->>'version'='automatic-research-plan-v6'
        AND e.plan->>'owner_user_id'=p_owner::text
        AND e.plan->>'attempt_id'=p_attempt::text
        AND e.plan->>'request_sha256'=j.request_sha256
        AND e.plan->>'selected_object_sha256'=e.selected_object_sha256
        AND e.request_sha256=j.request_sha256
        AND e.created_at=j.execution_started_at
        AND (e.plan->>'created_at')::timestamptz=j.execution_started_at
        AND e.plan->'policy'=p.policy AND p.policy=convert_from(p.content,'UTF8')::jsonb
        AND p.sha256=encode(sha256(p.content),'hex')
        AND p.policy->>'version'='uniform-research-policy-v8'
        AND (p.policy->>'starts_at')::timestamptz<=stamp
        AND p.policy ? 'expires_at'
        AND (p.policy->'expires_at'='null'::jsonb OR (p.policy->>'expires_at')::timestamptz>stamp)
        AND jsonb_typeof(p.policy->'gamalytic')='object'
        AND a.created_at=j.execution_started_at
        AND a.state->>'owner_user_id'=p_owner::text
        AND a.state->>'attempt_id'=p_attempt::text
        AND a.state->>'request_sha256'=j.request_sha256
        AND a.state->>'kind'='report'
        AND ((p_phase='commercial_target' AND a.state->'original'='null'::jsonb)
            OR (p_phase='commercial_comparisons' AND jsonb_typeof(a.state->'original')='object'))
        AND a.state->'result'='null'::jsonb
        AND a.state->'closed_at'='null'::jsonb
        AND a.state#>>'{execution_budget,version}'='automatic-product-v5'
        AND a.state#>>'{execution_budget,plan_sha256}'=e.sha256
        AND a.state#>'{execution_budget,policy_revision}'=to_jsonb(e.policy_revision)
        AND jsonb_typeof(a.state->'stages')='array'
        AND jsonb_array_length(a.state->'stages')>0
        AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(a.state->'stages') s
            WHERE s->>'state' IS DISTINCT FROM CASE
                WHEN p_phase='commercial_comparisons' AND s->>'stage' IN('extraction','synthesis')
                THEN 'settled' ELSE 'planned' END)
        AND v.command#>>'{command,kind}'='report' AND v.command#>'{command,parent}'='null'::jsonb
        AND v.quote->>'version'='product-job-quote-v3'
        AND v.quote->>'owner_user_id'=p_owner::text AND v.quote->>'request_id'=p_attempt::text
        AND v.quote->>'request_sha256'=j.request_sha256
        AND v.quote->>'kind'='report'
        AND v.quote->>'selected_object_sha256'=e.selected_object_sha256
        AND v.quote->>'policy_sha256'=p.sha256 AND v.quote->'policy_revision'=to_jsonb(p.revision)
        AND v.checkpoint->>'version'='product-job-checkpoint-v2'
        AND v.checkpoint->>'owner_user_id'=p_owner::text
        AND v.checkpoint->>'request_id'=p_attempt::text
        AND v.checkpoint->>'request_sha256'=j.request_sha256
        AND v.checkpoint->>'plan_sha256'=e.sha256 AND v.checkpoint->>'quote_sha256'=j.quote_sha256
        AND ((p_phase='commercial_target' AND v.checkpoint->'completed'='[]'::jsonb)
            OR (p_phase='commercial_comparisons'
                AND jsonb_typeof(v.checkpoint->'completed')='array'
                AND jsonb_array_length(v.checkpoint->'completed')=3
                AND v.checkpoint#>>'{completed,0,phase}'='commercial_target'
                AND v.checkpoint#>>'{completed,1,phase}'='research'
                AND v.checkpoint#>>'{completed,2,phase}'='competition_collection'))
        AND v.checkpoint#>>'{current,phase}'=p_phase
        AND (v.checkpoint->>'execution_started_at')::timestamptz=j.execution_started_at
        AND (v.checkpoint->>'execution_deadline')::timestamptz=j.execution_deadline
        AND (v.checkpoint#>>'{current,started_at}')::timestamptz>=j.execution_started_at
        AND (v.checkpoint#>>'{current,started_at}')::timestamptz<=stamp
        AND (v.checkpoint#>>'{current,deadline_at}')::timestamptz>stamp
        AND (v.checkpoint#>>'{current,deadline_at}')::timestamptz
            =(v.checkpoint#>>'{current,started_at}')::timestamptz+make_interval(secs=>
                CASE WHEN p_phase='commercial_target' THEN 150
                ELSE 120*(p.policy#>>'{gamalytic,maximum_comparison_details}')::integer+30 END)
        AND (v.checkpoint#>>'{current,deadline_at}')::timestamptz<=j.execution_deadline;
    IF result IS NULL THEN RAISE EXCEPTION 'Owned commercial input unavailable.'; END IF;
    -- The application checks complete typed/canonical input after closing SQL.
    -- This snapshot is neither a reusable dispatch permit nor an omission.
    RETURN result;
END;
$gamalytic_input_capture$;
"""

TARGET = """
CREATE FUNCTION gmi.read_automatic_gamalytic_input(p_owner uuid,p_attempt uuid,p_execution text)
RETURNS jsonb LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_input_read$
    SELECT gmi.capture_automatic_gamalytic_input(p_owner,p_attempt,p_execution,'commercial_target');
$gamalytic_input_read$;
"""

READ = CAPTURE + TARGET
