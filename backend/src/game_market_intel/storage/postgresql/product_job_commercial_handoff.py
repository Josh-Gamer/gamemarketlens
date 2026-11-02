"""Inactive atomic commercial phase handoff under the original execution lease.

A terminal source result may contain failures or no eligible calls. That is a
phase outcome, never evidence of a successful report or a new dispatch license.
"""

# Fixed SQL; phase names are a closed two-value set, not caller-built identifiers.
# ruff: noqa: E501
SIGNATURE = "handoff_product_job_commercial(uuid,uuid,text)"

HANDOFF = """
CREATE FUNCTION gmi.handoff_product_job_commercial(p_owner uuid,p_request uuid,p_phase text)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $handoff_job_commercial$
DECLARE job gmi.product_jobs%ROWTYPE; attempt gmi.daily_product_attempts%ROWTYPE;
    value jsonb; reference jsonb; finished jsonb; next_phase jsonb; content bytea;
    stamp timestamptz; sealed_at timestamptz; session_until timestamptz; paused boolean; completed integer; remaining integer;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL OR p_phase IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_phase NOT IN('commercial_target','commercial_comparisons')
       OR gmi.require_product_job_execution(p_owner,p_request,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Commercial handoff execution unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF job.execution_checkpoint_content IS NULL
       OR job.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(job.execution_checkpoint_content),'hex')
    THEN RAISE EXCEPTION 'Commercial handoff checkpoint unavailable.'; END IF;
    value:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    IF value->>'version' IS DISTINCT FROM 'product-job-checkpoint-v2'
    THEN RAISE EXCEPTION 'Commercial handoff requires its frozen successor.'; END IF;
    completed:=jsonb_array_length(value->'completed');
    IF completed>0 AND value#>>'{completed,-1,phase}'=p_phase THEN
        -- Exact replay keeps the already committed next clock and event count.
        RETURN job.execution_checkpoint_content;
    END IF;
    IF value#>>'{current,phase}' IS DISTINCT FROM p_phase
    THEN RAISE EXCEPTION 'Commercial phase was not entered.'; END IF;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_request;
    IF attempt.state->>'closed_at' IS NOT NULL OR attempt.state->>'result' IS NOT NULL
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(attempt.state->'stages') s
            WHERE s->>'state' IS DISTINCT FROM (CASE WHEN p_phase='commercial_comparisons'
                AND s->>'stage' IN('extraction','synthesis') THEN 'settled' ELSE 'planned' END))
       OR (p_phase='commercial_target' AND (
            attempt.state->>'original' IS NOT NULL OR job.report_id IS NOT NULL
            OR EXISTS(SELECT 1 FROM gmi.daily_product_operations
                WHERE owner_user_id=p_owner AND attempt_id=p_request)))
    THEN RAISE EXCEPTION 'Commercial handoff contradicts the product journal.'; END IF;
    stamp:=clock_timestamp();
    -- Phase completion is the independently stored publication, not this later
    -- worker handoff. Never manufacture a timestamp or reopen source collection.
    SELECT published_at INTO sealed_at FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=p_owner AND attempt_id=p_request AND phase=p_phase;
    IF sealed_at IS NULL OR sealed_at>stamp
    THEN RAISE EXCEPTION 'Commercial handoff has no prior sealed result.'; END IF;
    reference:=gmi.product_job_commercial_reference(job,value->'current',sealed_at);
    next_phase:=value#>'{inventory,phases}'->(completed+1);
    IF next_phase IS NULL
    THEN RAISE EXCEPTION 'Commercial handoff has no next phase.'; END IF;
    SELECT sum((item->>'seconds')::integer) INTO remaining
        FROM jsonb_array_elements(value#>'{inventory,phases}') WITH ORDINALITY s(item,ordinal)
        WHERE ordinal>completed+1;
    remaining:=remaining+(value#>>'{inventory,protected_headroom_seconds}')::integer;
    IF stamp+make_interval(secs=>remaining)>job.execution_deadline
    THEN RAISE EXCEPTION 'Remaining phases no longer fit the product deadline.'; END IF;
    SELECT least(job.session_deadline,idle_expires_at,absolute_expires_at) INTO session_until
        FROM gmi.application_sessions WHERE session_id=job.session_id AND user_id=p_owner;
    paused:=session_until IS NULL OR session_until<stamp+make_interval(secs=>(next_phase->>'seconds')::integer);
    finished:=(value->'current') || jsonb_build_object(
        'completed_at',gmi.news_binding_time(sealed_at),'reference',reference);
    value:=value || jsonb_build_object('completed',(value->'completed') || jsonb_build_array(finished),'current',
        CASE WHEN paused THEN 'null'::jsonb ELSE jsonb_build_object(
            'phase',next_phase->'phase','started_at',gmi.news_binding_time(stamp),
            'deadline_at',gmi.news_binding_time(stamp+make_interval(secs=>(next_phase->>'seconds')::integer))) END);
    content:=convert_to(value::text,'UTF8');
    PERFORM gmi.validate_product_job_checkpoint(job,content);
    UPDATE gmi.product_jobs SET revision=revision+1,
        execution_checkpoint_content=content,execution_checkpoint_sha256=encode(sha256(content),'hex'),
        state=CASE WHEN paused THEN 'awaiting_auth' ELSE state END,
        fence=CASE WHEN paused THEN fence+1 ELSE fence END,
        worker_id=CASE WHEN paused THEN NULL ELSE worker_id END,
        claimed_at=CASE WHEN paused THEN NULL ELSE claimed_at END,
        lease_expires_at=CASE WHEN paused THEN NULL ELSE lease_expires_at END
        WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO job;
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
        VALUES(gen_random_uuid(),p_owner,p_request,job.revision,stamp,
            CASE WHEN paused THEN 'awaiting_auth' ELSE 'phase' END,job.state,job.phase,
            CASE WHEN paused THEN 'authentication' ELSE 'progress' END);
    RETURN content;
END;
$handoff_job_commercial$;
"""
