"""Atomic queue-hold conversion; execution is still undispatched after this call.

Use the current server-compiled plan and a recent database timestamp. Personal
usage, plan binding, job clock and both journals commit together or not at all.
"""

# Fixed reviewed identifiers; callers cannot choose table, role or SQL fragments.
# ruff: noqa: E501
SIGNATURE = "start_product_job(uuid,uuid,uuid,bigint,timestamp with time zone,bytea)"

START = """
CREATE FUNCTION gmi.start_product_job(
    p_owner uuid,p_request uuid,p_worker uuid,p_fence bigint,p_started timestamptz,p_plan bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_start$
DECLARE job gmi.product_jobs%ROWTYPE; quote jsonb; command jsonb; plan jsonb;
    stamp timestamptz; risk bigint; reason text; policy text; budget jsonb;
    state_value jsonb; usage_value jsonb; window_value jsonb; usage_day date; bound text;
    saved_worker text; saved_fence text; original jsonb; parent jsonb;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL OR p_worker IS NULL OR p_fence IS NULL OR p_fence<1
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product start access unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    stamp:=clock_timestamp();
    IF job.request_id IS NULL OR job.state<>'processing' OR job.worker_id IS DISTINCT FROM p_worker
       OR job.fence IS DISTINCT FROM p_fence OR job.lease_expires_at<=stamp
       OR job.cancellation_requested_at IS NOT NULL
       OR COALESCE(job.execution_deadline,job.wait_deadline)<=stamp
       OR job.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR job.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR job.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
       OR job.session_deadline IS DISTINCT FROM NULLIF(current_setting('app.password_deadline',true),'')::timestamptz
    THEN RAISE EXCEPTION 'Product start requires its current execution lease.'; END IF;
    IF job.execution_started_at IS NOT NULL THEN
        SELECT state INTO state_value FROM gmi.daily_product_attempts
            WHERE owner_user_id=p_owner AND attempt_id=p_request;
        IF state_value IS NULL OR job.reservation_pending
           OR state_value->>'request_sha256' IS DISTINCT FROM job.request_sha256
           OR (state_value->>'created_at')::timestamptz IS DISTINCT FROM job.execution_started_at
        THEN RAISE EXCEPTION 'Started product requires recovery.'; END IF;
        RETURN jsonb_build_object('started',true,'replayed',true,'job',gmi.product_job_public(job),'attempt',state_value);
    END IF;
    IF gmi.product_job_authorization_state(job,true) IS DISTINCT FROM 'authorized'
       OR p_started IS NULL OR NOT isfinite(p_started) OR p_started>stamp
       OR p_started<stamp-interval '30 seconds' OR p_started<job.claimed_at
       OR (p_started AT TIME ZONE 'UTC')::date<>(stamp AT TIME ZONE 'UTC')::date
       OR NOT job.reservation_pending
       OR EXISTS(SELECT 1 FROM gmi.daily_product_attempts WHERE owner_user_id=p_owner AND attempt_id=p_request)
       OR EXISTS(SELECT 1 FROM gmi.daily_product_operations WHERE owner_user_id=p_owner AND attempt_id=p_request)
    THEN RAISE EXCEPTION 'Product start clock or unused reservation unavailable.'; END IF;
    quote:=convert_from(job.quote_content,'UTF8')::jsonb;
    command:=convert_from(job.command_content,'UTF8')::jsonb;
    -- Recheck current permission/cost/source inventory without rewriting the
    -- accepted quote, identity expiry, queue wait or an old finite license.
    risk:=gmi.product_job_validate_quote(p_owner,p_request,job.request_sha256,command,
        quote||jsonb_build_object('quoted_at',p_started));
    IF risk IS DISTINCT FROM job.reserved_units
    THEN RAISE EXCEPTION 'Product start risk differs from acceptance.'; END IF;
    reason:=gmi.product_job_allowance(p_owner,job.kind,risk,p_started,p_request);
    IF reason IS NOT NULL
    THEN RETURN jsonb_build_object('started',false,'reason',reason,'job',gmi.product_job_public(job)); END IF;
    SELECT active_version INTO policy FROM gmi.daily_product_control WHERE singleton=1;
    IF policy IS NULL THEN
        IF NOT gmi.designated_test_account(p_owner)
        THEN RAISE EXCEPTION 'Daily product policy unavailable.'; END IF;
        policy:='designated-personal-exemption-v1';
    END IF;
    IF job.kind='report' THEN
        IF p_plan IS NULL OR octet_length(p_plan) NOT BETWEEN 1 AND 65536
        THEN RAISE EXCEPTION 'Automatic start plan unavailable.'; END IF;
        plan:=convert_from(p_plan,'UTF8')::jsonb;
        IF plan->>'attempt_id' IS DISTINCT FROM p_request::text
           OR plan->>'request_sha256' IS DISTINCT FROM job.request_sha256
           OR plan->>'selected_object_sha256' IS DISTINCT FROM quote->>'selected_object_sha256'
           OR plan#>'{policy,revision}' IS DISTINCT FROM quote->'policy_revision'
           OR (plan->>'created_at')::timestamptz IS DISTINCT FROM p_started
        THEN RAISE EXCEPTION 'Automatic start plan differs from accepted task.'; END IF;
        bound:=gmi.bind_automatic_research_plan(p_owner,p_plan);
        budget:=jsonb_build_object('version',CASE WHEN plan#>>'{policy,version}' IN
                ('uniform-research-policy-v5','uniform-research-policy-v6') THEN 'automatic-product-v3'
                ELSE 'automatic-product-v1' END,
            'policy_revision',plan#>'{policy,revision}','plan_sha256',bound,
            'profiles',CASE WHEN plan#>>'{policy,profile_permission}' IS NULL THEN 0
                ELSE 1+(plan#>>'{policy,maximum_comparisons}')::integer END,
            'histories',CASE WHEN plan#>>'{policy,history_permission}' IS NULL THEN 0 ELSE 1 END);
    ELSE
        IF p_plan IS NOT NULL THEN RAISE EXCEPTION 'Extension cannot bind a report plan.'; END IF;
        budget:=quote->'collection_budget';
        parent:=CASE WHEN job.kind='translation' THEN command->'command'
            ELSE command#>'{command,request,selections,0}' END;
        original:=jsonb_build_object('report_id',parent->>'report_id',
            'content_sha256',parent->>'original_sha256',
            'bound_at',to_char(p_started AT TIME ZONE 'UTC',
                CASE WHEN date_trunc('second',p_started)=p_started THEN 'YYYY-MM-DD"T"HH24:MI:SS"Z"'
                     ELSE 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"' END));
    END IF;
    usage_day:=(p_started AT TIME ZONE 'UTC')::date;
    window_value:=jsonb_build_object('day',to_char(usage_day,'YYYY-MM-DD'),
        'starts_at',to_char(usage_day,'YYYY-MM-DD')||'T00:00:00Z',
        'resets_at',to_char(usage_day+1,'YYYY-MM-DD')||'T00:00:00Z');
    state_value:=jsonb_build_object('owner_user_id',p_owner,'attempt_id',p_request,
        'request_sha256',job.request_sha256,'policy_version',policy,'kind',job.kind,
        'window',window_value,'created_at',to_char(p_started AT TIME ZONE 'UTC',
            CASE WHEN date_trunc('second',p_started)=p_started THEN 'YYYY-MM-DD"T"HH24:MI:SS"Z"'
                 ELSE 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"' END),'stages',quote->'stages',
        'closed_at',NULL,'original',original,'result',NULL);
    IF budget IS NOT NULL AND budget<>'null'::jsonb THEN
        state_value:=state_value||jsonb_build_object('execution_budget',budget);
    END IF;
    IF gmi.daily_product_deadline(state_value) IS DISTINCT FROM
        p_started+make_interval(secs=>job.execution_seconds)
    THEN RAISE EXCEPTION 'Product start budget differs from acceptance.'; END IF;
    SELECT usage INTO usage_value FROM gmi.daily_product_days
        WHERE owner_user_id=p_owner AND day=usage_day FOR UPDATE;
    IF usage_value IS NULL THEN
        usage_value:=jsonb_build_object('owner_user_id',p_owner,'window',window_value,
            'successful_reports',0,'reserved_reports',0,'paid_attempts',0,
            'reserved_attempts',0,'spent_units',0,'held_units',0);
    END IF;
    usage_value:=usage_value||jsonb_build_object(
        'reserved_reports',(usage_value->>'reserved_reports')::bigint+CASE WHEN job.kind='report' THEN 1 ELSE 0 END,
        'reserved_attempts',(usage_value->>'reserved_attempts')::bigint+1,
        'held_units',(usage_value->>'held_units')::bigint+risk);
    saved_worker:=COALESCE(current_setting('app.product_job_worker',true),'');
    saved_fence:=COALESCE(current_setting('app.product_job_fence',true),'');
    PERFORM set_config('app.product_job_worker',p_worker::text,true);
    PERFORM set_config('app.product_job_fence',p_fence::text,true);
    UPDATE gmi.product_jobs SET revision=revision+1,reservation_pending=false,
        execution_started_at=p_started,execution_deadline=p_started+make_interval(secs=>execution_seconds),
        phase='preparation'
        WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO job;
    INSERT INTO gmi.daily_product_days(owner_user_id,day,usage) VALUES(p_owner,usage_day,usage_value)
        ON CONFLICT(owner_user_id,day) DO UPDATE SET usage=EXCLUDED.usage;
    INSERT INTO gmi.daily_product_attempts(owner_user_id,attempt_id,day,revision,state,created_at,updated_at)
        VALUES(p_owner,p_request,usage_day,1,state_value,p_started,p_started);
    INSERT INTO gmi.daily_product_events(owner_user_id,attempt_id,revision,action,state,occurred_at)
        VALUES(p_owner,p_request,1,'reserve',state_value,p_started);
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
        VALUES(gen_random_uuid(),p_owner,p_request,job.revision,stamp,'phase','processing','preparation','progress');
    PERFORM set_config('app.product_job_worker',saved_worker,true);
    PERFORM set_config('app.product_job_fence',saved_fence,true);
    RETURN jsonb_build_object('started',true,'replayed',false,'job',gmi.product_job_public(job),'attempt',state_value);
END;
$job_start$;
"""
