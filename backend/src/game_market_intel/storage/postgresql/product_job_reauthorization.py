"""Rebind a paused owned task to current authentication without renewing its clocks."""

# Fixed reviewed SQL identifiers; no caller-supplied session or owner impersonation.
# ruff: noqa: E501
SIGNATURE = "reauthorize_product_job(uuid,uuid)"
REFRESH_SIGNATURE = "resume_verified_product_job(uuid,uuid,integer)"

REAUTHORIZE = """
CREATE FUNCTION gmi.reauthorize_product_job(p_owner uuid,p_request uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_reauthorize$
DECLARE job gmi.product_jobs%ROWTYPE; candidate gmi.product_jobs%ROWTYPE;
    stamp timestamptz; deadline timestamptz; chosen text;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL
       OR p_request='00000000-0000-0000-0000-000000000000'::uuid
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product reauthorization access unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF job.request_id IS NULL THEN RETURN NULL; END IF;
    -- Repeated clicks cannot replace a live claim or append repeated receipts.
    IF job.state<>'awaiting_auth' OR job.cancellation_requested_at IS NOT NULL
    THEN RETURN gmi.product_job_public(job); END IF;
    stamp:=clock_timestamp();
    IF job.execution_started_at IS NULL AND job.wait_deadline<=stamp THEN
        IF EXISTS(SELECT 1 FROM gmi.daily_product_attempts
                WHERE owner_user_id=p_owner AND attempt_id=p_request)
           OR EXISTS(SELECT 1 FROM gmi.daily_product_operations
                WHERE owner_user_id=p_owner AND attempt_id=p_request)
        THEN RAISE EXCEPTION 'Pending product requires recovery.'; END IF;
        UPDATE gmi.product_jobs SET revision=revision+1,state='expired',closed_at=stamp,
            reservation_pending=false,command_content=NULL,quote_content=NULL,credential_digest=NULL
            WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO candidate;
        INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,reason)
            VALUES(gen_random_uuid(),p_owner,p_request,candidate.revision,stamp,'expired','expired','wait_expired');
        RETURN gmi.product_job_public(candidate);
    END IF;
    IF job.execution_deadline<=stamp
    THEN RAISE EXCEPTION 'Expired product execution requires recovery.'; END IF;
    IF NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE owner_user_id=p_owner AND eligible)
       OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
            WHERE m.owner_user_id=p_owner AND gmi.private_research_member(p_owner,m.trial_id))
    THEN RAISE EXCEPTION 'Product research authority unavailable.'; END IF;
    candidate:=job;
    candidate.session_id:=NULLIF(current_setting('app.password_session_id',true),'')::uuid;
    candidate.credential_digest:=decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex');
    candidate.session_policy:=NULLIF(current_setting('app.password_policy_version',true),'');
    candidate.session_deadline:=NULLIF(current_setting('app.password_deadline',true),'')::timestamptz;
    SELECT least(candidate.session_deadline,idle_expires_at,absolute_expires_at) INTO deadline
        FROM gmi.application_sessions WHERE session_id=candidate.session_id AND user_id=p_owner;
    IF gmi.product_job_authorization_state(candidate,job.execution_started_at IS NULL) IS DISTINCT FROM 'authorized'
       OR (job.execution_started_at IS NOT NULL AND deadline<job.execution_deadline)
    THEN RAISE EXCEPTION 'Current authentication does not cover remaining execution.'; END IF;
    chosen:=CASE WHEN job.execution_started_at IS NULL THEN 'queued' ELSE 'recovering' END;
    UPDATE gmi.product_jobs SET revision=revision+1,state=chosen,
        session_id=candidate.session_id,credential_digest=candidate.credential_digest,
        session_policy=candidate.session_policy,session_deadline=candidate.session_deadline
        WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO candidate;
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,reason)
        VALUES(gen_random_uuid(),p_owner,p_request,candidate.revision,stamp,'reauthorized',chosen,'authentication');
    RETURN gmi.product_job_public(candidate);
END;
$job_reauthorize$;
"""

REFRESH = """
CREATE FUNCTION gmi.resume_verified_product_job(p_owner uuid,p_request uuid,p_revision integer)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_refresh$
DECLARE job gmi.product_jobs%ROWTYPE;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL OR p_revision IS NULL OR p_revision<1
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product verification access unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    -- A late refresh may not overwrite cancellation, reauthentication, another
    -- claim or newer proof. This path cannot rebind or extend any session clock.
    IF job.request_id IS NULL OR job.state<>'awaiting_auth'
       OR job.revision IS DISTINCT FROM p_revision
       OR job.cancellation_requested_at IS NOT NULL
       OR job.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR job.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR job.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
       OR job.session_deadline IS DISTINCT FROM NULLIF(current_setting('app.password_deadline',true),'')::timestamptz
    THEN RETURN NULL; END IF;
    RETURN gmi.reauthorize_product_job(p_owner,p_request);
END;
$job_refresh$;
"""
