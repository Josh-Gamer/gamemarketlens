"""Bounded background claims; no model/source dispatch or daily-hold conversion.

Private input is returned only for one selected current lease. These definitions
are not installed in production and expose no public HTTP background endpoint.
"""

# Fixed reviewed SQL identifiers, never request-built SQL.
# ruff: noqa: E501
AUTH_SIGNATURE = "product_job_authorization_state(gmi.product_jobs,boolean)"
CLAIM_SIGNATURE = "claim_product_job(uuid)"
RENEW_SIGNATURE = "renew_product_job(uuid,uuid,uuid,bigint)"
REJECT_SIGNATURE = "reject_unstarted_product_job(uuid,uuid,uuid,bigint,text)"

REJECT = """
CREATE FUNCTION gmi.reject_unstarted_product_job(
    p_owner uuid,p_request uuid,p_worker uuid,p_fence bigint,p_reason text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_reject$
DECLARE job gmi.product_jobs%ROWTYPE; stamp timestamptz; chosen text; reason text;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL OR p_worker IS NULL OR p_fence IS NULL
       OR p_fence<1 OR p_reason IS NULL
       OR p_reason NOT IN('plan_changed','input_unavailable','permission','failed')
    THEN RAISE EXCEPTION 'Product rejection identity or reason unavailable.'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    stamp:=clock_timestamp();
    IF job.request_id IS NULL OR job.state<>'processing'
       OR job.worker_id IS DISTINCT FROM p_worker OR job.fence IS DISTINCT FROM p_fence
       OR job.lease_expires_at<=stamp OR job.cancellation_requested_at IS NOT NULL
       OR job.execution_started_at IS NOT NULL
    THEN RETURN NULL; END IF;
    -- Only a proven unused hold may leave the queue without fee reconciliation.
    -- A failed/unknown start commit must never be treated as unused work.
    IF NOT job.reservation_pending OR job.execution_deadline IS NOT NULL
       OR job.phase IS NOT NULL OR job.report_id IS NOT NULL
       OR EXISTS(SELECT 1 FROM gmi.daily_product_attempts
            WHERE owner_user_id=p_owner AND attempt_id=p_request)
       OR EXISTS(SELECT 1 FROM gmi.daily_product_operations
            WHERE owner_user_id=p_owner AND attempt_id=p_request)
       OR EXISTS(SELECT 1 FROM gmi.automatic_research_plans
            WHERE owner_user_id=p_owner AND attempt_id=p_request)
    THEN RAISE EXCEPTION 'Product rejection requires recovery.'; END IF;
    chosen:='failed'; reason:=p_reason;
    IF job.wait_deadline<=stamp THEN chosen:='expired'; reason:='wait_expired';
    ELSIF NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners
            WHERE owner_user_id=p_owner AND eligible)
        OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
            WHERE m.owner_user_id=p_owner AND gmi.private_research_member(m.owner_user_id,m.trial_id))
    THEN reason:='permission';
    ELSIF gmi.product_job_authorization_state(job,true) IS DISTINCT FROM 'authorized'
    THEN chosen:='awaiting_auth'; reason:='authentication'; END IF;
    UPDATE gmi.product_jobs SET revision=revision+1,state=chosen,fence=fence+1,
        closed_at=CASE WHEN chosen='awaiting_auth' THEN NULL ELSE stamp END,
        reservation_pending=(chosen='awaiting_auth'),
        command_content=CASE WHEN chosen='awaiting_auth' THEN command_content ELSE NULL END,
        quote_content=CASE WHEN chosen='awaiting_auth' THEN quote_content ELSE NULL END,
        credential_digest=CASE WHEN chosen='awaiting_auth' THEN credential_digest ELSE NULL END,
        worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL
        WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO job;
    INSERT INTO gmi.product_job_events(
        event_id,owner_user_id,request_id,revision,occurred_at,action,state,reason)
        VALUES(gen_random_uuid(),p_owner,p_request,job.revision,stamp,chosen,chosen,reason);
    RETURN gmi.product_job_public(job);
END;
$job_reject$;
"""

AUTH = """
CREATE FUNCTION gmi.product_job_authorization_state(j gmi.product_jobs,p_start boolean)
RETURNS text LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $job_auth$
DECLARE names text[]:=ARRAY['app.current_user_id','app.password_session_id',
    'app.password_credential_digest','app.password_policy_version','app.password_deadline'];
    saved text[]; idx integer; valid boolean; deadline timestamptz; outcome text;
BEGIN
    -- Temporary context is scoped to the selected immutable row, not caller
    -- supplied owner/session data. Restore all caller context before returning.
    SELECT array_agg(COALESCE(current_setting(n,true),'') ORDER BY ord) INTO saved
        FROM unnest(names) WITH ORDINALITY AS fields(n,ord);
    PERFORM set_config(names[1],j.owner_user_id::text,true);
    PERFORM set_config(names[2],j.session_id::text,true);
    PERFORM set_config(names[3],encode(j.credential_digest,'hex'),true);
    PERFORM set_config(names[4],j.session_policy,true);
    PERFORM set_config(names[5],j.session_deadline::text,true);
    BEGIN
        valid:=gmi.password_business_guard(j.owner_user_id);
        outcome:=CASE WHEN valid IS TRUE THEN 'authorized' ELSE 'authentication' END;
    EXCEPTION WHEN no_data_found THEN
        -- This exact guard outcome follows a valid session-basis check. It is
        -- neither permission to execute nor proof that the session was revoked.
        IF SQLERRM IS DISTINCT FROM 'Password safety verification unavailable.'
        THEN RAISE; END IF;
        outcome:='verification_required';
    END;
    SELECT least(j.session_deadline,idle_expires_at,absolute_expires_at) INTO deadline
        FROM gmi.application_sessions WHERE session_id=j.session_id AND user_id=j.owner_user_id;
    IF deadline IS NULL OR deadline<=clock_timestamp()
       OR (p_start AND deadline<clock_timestamp()+make_interval(secs=>j.execution_seconds))
    THEN outcome:='authentication'; END IF;
    FOR idx IN 1..array_length(names,1) LOOP
        PERFORM set_config(names[idx],saved[idx],true);
    END LOOP;
    RETURN outcome;
END;
$job_auth$;
"""

CLAIM = """
CREATE FUNCTION gmi.claim_product_job(p_worker uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_claim$
DECLARE control gmi.product_queue_control%ROWTYPE; job gmi.product_jobs%ROWTYPE;
    updated gmi.product_jobs%ROWTYPE; stamp timestamptz; chosen text; reason text; auth text;
BEGIN
    IF p_worker IS NULL OR p_worker='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Product worker identity unavailable.'; END IF;
    PERFORM gmi.password_policy_lock();
    -- An idle/full queue poll cannot change capacity or fees. Avoid competing
    -- with publication merely to discover there is no claimable work. These
    -- hints grant no lease; all authority and capacity are rechecked below.
    SELECT * INTO control FROM gmi.product_queue_control WHERE singleton=1;
    IF NOT control.claiming OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_control
            WHERE singleton=1 AND enabled)
    THEN RETURN NULL; END IF;
    IF EXISTS(SELECT 1 FROM gmi.product_jobs WHERE worker_id=p_worker)
    THEN RAISE EXCEPTION 'Product worker claim already exists.'; END IF;
    IF (SELECT count(*) FROM gmi.product_jobs WHERE state='processing')>=control.maximum_progress
       OR NOT EXISTS(SELECT 1 FROM gmi.product_jobs WHERE state='queued'
            OR (state='recovering' AND gmi.product_job_resumable(product_jobs)))
    THEN RETURN NULL; END IF;
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO control FROM gmi.product_queue_control WHERE singleton=1 FOR UPDATE;
    IF NOT control.claiming OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_control
            WHERE singleton=1 AND enabled)
    THEN RETURN NULL; END IF;
    IF EXISTS(SELECT 1 FROM gmi.product_jobs WHERE worker_id=p_worker)
    THEN RAISE EXCEPTION 'Product worker claim already exists.'; END IF;
    IF (SELECT count(*) FROM gmi.product_jobs WHERE state='processing')>=control.maximum_progress
    THEN RETURN NULL; END IF;
    -- Process bounded ineligible heads, preserving accepted order. A later poll
    -- continues beyond this batch without a catch-up burst of provider work.
    FOR job IN SELECT * FROM gmi.product_jobs WHERE state='queued'
        OR (state='recovering' AND gmi.product_job_resumable(product_jobs))
        ORDER BY accepted_at,owner_user_id,request_id LIMIT control.recovery_batch
    LOOP
        PERFORM user_id FROM gmi.users WHERE user_id=job.owner_user_id FOR UPDATE;
        SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=job.owner_user_id
            AND request_id=job.request_id FOR UPDATE;
        stamp:=clock_timestamp(); chosen:=NULL; reason:=NULL; auth:=NULL;
        IF job.execution_started_at IS NOT NULL THEN
            IF NOT gmi.product_job_resumable(job) THEN CONTINUE; END IF;
            auth:=gmi.product_job_authorization_state(job,false);
        ELSIF job.wait_deadline<=stamp THEN chosen:='expired'; reason:='wait_expired';
        ELSIF NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE owner_user_id=job.owner_user_id AND eligible)
            OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
                WHERE m.owner_user_id=job.owner_user_id AND gmi.private_research_member(m.owner_user_id,m.trial_id))
        THEN chosen:='failed'; reason:='permission';
        ELSE auth:=gmi.product_job_authorization_state(job,true); END IF;
        IF chosen IS NULL AND auth IS DISTINCT FROM 'authorized'
        THEN chosen:='awaiting_auth'; reason:='authentication'; END IF;
        IF chosen IS NOT NULL THEN
            UPDATE gmi.product_jobs SET revision=revision+1,state=chosen,
                closed_at=CASE WHEN chosen='awaiting_auth' THEN NULL ELSE stamp END,
                reservation_pending=(chosen='awaiting_auth' AND execution_started_at IS NULL),
                command_content=CASE WHEN chosen='awaiting_auth' THEN command_content ELSE NULL END,
                quote_content=CASE WHEN chosen='awaiting_auth' THEN quote_content ELSE NULL END,
                credential_digest=CASE WHEN chosen='awaiting_auth' THEN credential_digest ELSE NULL END
                WHERE owner_user_id=job.owner_user_id AND request_id=job.request_id RETURNING * INTO updated;
            INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,reason)
                VALUES(gen_random_uuid(),job.owner_user_id,job.request_id,updated.revision,stamp,chosen,chosen,reason);
            IF auth='verification_required' THEN
                -- No command, quote, execution lease or dispatch permission.
                -- The paused revision prevents repeated refresh claims. A failed
                -- refresh stays paused; other accounts remain selectable.
                RETURN jsonb_build_object('verification_required',true,
                    'owner_user_id',updated.owner_user_id,'request_id',updated.request_id,
                    'revision',updated.revision,'session_id',updated.session_id,
                    'credential_digest',encode(updated.credential_digest,'hex'),
                    'session_policy',updated.session_policy,'session_deadline',updated.session_deadline,
                    'session_idle_deadline',(SELECT idle_expires_at FROM gmi.application_sessions
                        WHERE user_id=updated.owner_user_id AND session_id=updated.session_id));
            END IF;
            CONTINUE;
        END IF;
        UPDATE gmi.product_jobs SET revision=revision+1,state='processing',fence=fence+1,
            worker_id=p_worker,claimed_at=stamp,
            lease_expires_at=least(stamp+make_interval(secs=>control.lease_seconds),
                COALESCE(execution_deadline,wait_deadline))
            WHERE owner_user_id=job.owner_user_id AND request_id=job.request_id RETURNING * INTO updated;
        INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,reason)
            VALUES(gen_random_uuid(),job.owner_user_id,job.request_id,updated.revision,stamp,'claimed','processing','eligible');
        RETURN jsonb_build_object('owner_user_id',updated.owner_user_id,'request_id',updated.request_id,
            'request_sha256',updated.request_sha256,'command_sha256',updated.command_sha256,
            'quote_sha256',updated.quote_sha256,'worker_id',updated.worker_id,'fence',updated.fence,
            'claimed_at',updated.claimed_at,'expires_at',updated.lease_expires_at,
            'command_hex',encode(updated.command_content,'hex'),'quote_hex',encode(updated.quote_content,'hex'),
            'session_id',updated.session_id,'credential_digest',encode(updated.credential_digest,'hex'),
            'session_policy',updated.session_policy,'session_deadline',updated.session_deadline,
            'session_idle_deadline',(SELECT idle_expires_at FROM gmi.application_sessions
                WHERE user_id=updated.owner_user_id AND session_id=updated.session_id));
    END LOOP;
    RETURN NULL;
END;
$job_claim$;
"""

RENEW = """
CREATE FUNCTION gmi.renew_product_job(p_owner uuid,p_request uuid,p_worker uuid,p_fence bigint)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_renew$
DECLARE job gmi.product_jobs%ROWTYPE; control gmi.product_queue_control%ROWTYPE; stamp timestamptz;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL OR p_worker IS NULL OR p_fence IS NULL OR p_fence<1
    THEN RAISE EXCEPTION 'Product renewal identity unavailable.'; END IF;
    PERFORM gmi.password_policy_lock();
    -- Renewal changes only this lease, not capacity, reservations or charges.
    -- Retain policy/owner/job/session serialization without the global cost mutex.
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    stamp:=clock_timestamp();
    IF job.request_id IS NULL OR job.state<>'processing' OR job.worker_id IS DISTINCT FROM p_worker
       OR job.fence IS DISTINCT FROM p_fence OR job.lease_expires_at<=stamp
       OR job.cancellation_requested_at IS NOT NULL
       OR COALESCE(job.execution_deadline,job.wait_deadline)<=stamp
       OR gmi.product_job_authorization_state(job,false) IS DISTINCT FROM 'authorized'
    THEN RETURN NULL; END IF;
    -- Read one committed configuration snapshot. Do not take a control-row lock
    -- after the owner: admission and claiming acquire those rows in different
    -- orders under the cost mutex. A concurrent configuration affects a later
    -- heartbeat; it cannot shorten this lease or extend its fixed deadlines.
    SELECT * INTO control FROM gmi.product_queue_control WHERE singleton=1;
    -- Closing new claims allows existing work to drain. A heartbeat neither
    -- extends wait/execution/session deadlines nor appends an unbounded event.
    UPDATE gmi.product_jobs SET revision=revision+1,
        lease_expires_at=greatest(lease_expires_at,least(
            stamp+make_interval(secs=>control.lease_seconds),
            COALESCE(execution_deadline,wait_deadline)))
        WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO job;
    RETURN jsonb_build_object('owner_user_id',job.owner_user_id,'request_id',job.request_id,
        'request_sha256',job.request_sha256,'worker_id',job.worker_id,'fence',job.fence,
        'claimed_at',job.claimed_at,'expires_at',job.lease_expires_at);
END;
$job_renew$;
"""
