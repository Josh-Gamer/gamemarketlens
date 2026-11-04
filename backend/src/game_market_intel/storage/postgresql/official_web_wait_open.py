"""Atomic collected-source handoff; inactive until the full wait successor.

Only the current product worker can open one wait. Independent SQL recapture
binds the source bytes; releasing the worker never clears fees or completes C.
"""

from game_market_intel.storage.postgresql import official_web_wait_schema as schema

# Fixed SQL, no caller-selected phases or clocks beyond a freshly checked seal.
# ruff: noqa: E501
SIGNATURE = "open_official_web_accounting_wait(uuid,uuid,bytea)"
OPEN = """
CREATE FUNCTION gmi.open_official_web_accounting_wait(p_owner uuid,p_request uuid,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_open$
DECLARE job gmi.product_jobs%ROWTYPE; existing gmi.official_web_accounting_waits%ROWTYPE;
    journal gmi.news_collection_runs%ROWTYPE; v jsonb; captured jsonb; expected jsonb;
    r gmi.official_web_collection_records%ROWTYPE; refs jsonb:='[]'::jsonb; seal text;
    stamp timestamptz; opened timestamptz; deadline timestamptz;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 4096
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Web wait identity or content unavailable.'; END IF;
    -- Lock order matches product execution and accounting; no I/O occurs here.
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    SELECT * INTO existing FROM gmi.official_web_accounting_waits
        WHERE owner_user_id=p_owner AND request_id=p_request;
    IF existing.request_id IS NOT NULL THEN
        -- A lost handoff response may reread the exact original receipt. It
        -- cannot acquire authority, change the wait or release a newer worker.
        IF existing.scope_content IS DISTINCT FROM p_content
           OR existing.original_worker_id IS DISTINCT FROM NULLIF(current_setting('app.product_job_worker',true),'')::uuid
           OR existing.original_fence IS DISTINCT FROM NULLIF(current_setting('app.product_job_fence',true),'')::bigint
           OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Web wait replay differs.'; END IF;
        RETURN gmi.read_official_web_accounting_wait_internal(p_owner,p_request);
    END IF;
    IF job.request_id IS NULL OR gmi.require_product_job_lease(job,true) IS DISTINCT FROM true
       OR job.kind<>'report' OR job.closed_at IS NOT NULL OR job.cancellation_requested_at IS NOT NULL
       OR gmi.require_product_job_execution(p_owner,p_request,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Web wait current execution unavailable.'; END IF;
    captured:=convert_from(gmi.read_event_accounting_input_internal(p_owner,p_request,630),'UTF8')::jsonb;
    SELECT * INTO journal FROM gmi.news_collection_runs
        WHERE owner_user_id=p_owner AND attempt_id=p_request;
    IF journal.run_id IS NULL OR journal.state<>'known' OR journal.closed_at IS NULL
       OR NOT EXISTS(SELECT 1 FROM gmi.automatic_research_plans
            WHERE owner_user_id=p_owner AND attempt_id=p_request
                AND plan#>>'{policy,official_web,accounting_wait}'='official-web-accounting-wait-v1')
    THEN RAISE EXCEPTION 'Web wait collected phase unavailable.'; END IF;
    stamp:=clock_timestamp(); v:=convert_from(p_content,'UTF8')::jsonb;
    IF jsonb_typeof(v) IS DISTINCT FROM 'object' OR p_content<>gmi.news_binding_canonical(v,0)
       OR NOT v ?& ARRAY['version','owner_user_id','request_id','request_sha256','plan_sha256',
            'checkpoint_sha256','news_run_id','news_collection_sha256','sources','opened_at',
            'deadline_at','lookups','closed_at','close_reason']
       OR v-ARRAY['version','owner_user_id','request_id','request_sha256','plan_sha256',
            'checkpoint_sha256','news_run_id','news_collection_sha256','sources','opened_at',
            'deadline_at','lookups','closed_at','close_reason']<>'{}'::jsonb
       OR v->>'version' IS DISTINCT FROM 'official-web-accounting-wait-v1'
       OR v->'lookups' IS DISTINCT FROM '[]'::jsonb
       OR v->'closed_at' IS DISTINCT FROM 'null'::jsonb OR v->'close_reason' IS DISTINCT FROM 'null'::jsonb
       OR jsonb_typeof(v->'opened_at') IS DISTINCT FROM 'string'
       OR jsonb_typeof(v->'deadline_at') IS DISTINCT FROM 'string'
       OR COALESCE(v->>'opened_at','') !~ '(Z|[+]00:00)$'
       OR COALESCE(v->>'deadline_at','') !~ '(Z|[+]00:00)$'
    THEN RAISE EXCEPTION 'Web wait initial shape differs.'; END IF;
    opened:=(v->>'opened_at')::timestamptz; deadline:=(v->>'deadline_at')::timestamptz;
    IF NOT isfinite(opened) OR NOT isfinite(deadline) OR opened<stamp-interval '30 seconds' OR opened>stamp
       OR opened<journal.closed_at OR deadline<=stamp
       OR deadline IS DISTINCT FROM least(opened+interval '1800 seconds',
            (captured#>>'{scope,phase_deadline_at}')::timestamptz-interval '630 seconds')
    THEN RAISE EXCEPTION 'Web wait cannot replace original phase or model headroom.'; END IF;
    FOR r IN SELECT * FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=p_request
            AND record->>'state'='finished' AND record->>'money' IS NULL
            AND NOT record ? 'budget_assessment'
        ORDER BY CASE record#>>'{binding,request,version}' WHEN 'official-web-search-v1' THEN 0 ELSE 1 END
    LOOP
        IF r.record#>>'{observation,receipt,request_id}' IS NULL
           OR r.record#>>'{observation,receipt,request_id_status}' IS DISTINCT FROM 'reported'
           OR NOT EXISTS(SELECT 1 FROM gmi.official_web_completion_authority a
                WHERE a.operation_id=r.operation_id AND a.owner_user_id=p_owner
                    AND a.binding_sha256=r.binding_sha256 AND a.session_id=job.session_id
                    AND a.worker_id=job.worker_id AND a.fence=job.fence)
        THEN RAISE EXCEPTION 'Web wait requires identifiable original calls.'; END IF;
        IF r.record->'snapshot'='null'::jsonb THEN
            seal:=encode(sha256(gmi.news_binding_canonical(jsonb_build_array(
                r.binding_sha256,r.record->'state',
                replace(gmi.news_binding_time((r.record->>'completed_at')::timestamptz),'Z','+00:00'),
                r.record->'failure',r.record->'release_reason'),0)),'hex');
        ELSE
            seal:=encode(sha256(gmi.news_binding_canonical(jsonb_build_array(r.binding_sha256,r.record->'snapshot'),0)),'hex');
        END IF;
        refs:=refs||jsonb_build_array(jsonb_build_object('operation_id',r.operation_id,
            'binding_sha256',r.binding_sha256,'content_sha256',seal,'endpoint',
            CASE r.record#>>'{binding,request,version}' WHEN 'official-web-search-v1' THEN 'search' ELSE 'extract' END));
    END LOOP;
    IF jsonb_array_length(refs) NOT BETWEEN 1 AND 2
    THEN RAISE EXCEPTION 'Web wait has no bounded unresolved call.'; END IF;
    expected:=jsonb_build_object('version','official-web-accounting-wait-v1',
        'owner_user_id',p_owner,'request_id',p_request,'request_sha256',job.request_sha256,
        'plan_sha256',captured#>'{scope,parent_execution_sha256}',
        'checkpoint_sha256',captured#>'{scope,checkpoint_sha256}','news_run_id',journal.run_id,
        'news_collection_sha256',captured#>'{scope,news_collection_sha256}',
        'sources',refs,'opened_at',v->'opened_at','deadline_at',v->'deadline_at',
        'lookups','[]'::jsonb,'closed_at',NULL,'close_reason',NULL);
    IF v IS DISTINCT FROM expected
    THEN RAISE EXCEPTION 'Web wait differs from independently captured sources.'; END IF;
    INSERT INTO gmi.official_web_accounting_waits(owner_user_id,request_id,
        scope_content,scope_sha256,scope,original_worker_id,original_fence,opened_at,deadline_at)
    VALUES(p_owner,p_request,p_content,encode(sha256(p_content),'hex'),v,
        job.worker_id,job.fence,opened,deadline);
    UPDATE gmi.product_jobs SET revision=revision+1,state='recovering',fence=fence+1,
        worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL
        WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO job;
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
    VALUES(gen_random_uuid(),p_owner,p_request,job.revision,stamp,'recovering','recovering',job.phase,'progress');
    RETURN gmi.read_official_web_accounting_wait_internal(p_owner,p_request);
END;
$web_wait_open$;
"""

FUNCTIONS = ((SIGNATURE, OPEN),)
# Not a grant statement. The complete installer must explicitly approve this
# wrapper along with schema, claim, completion, recovery and catalog protection.
RUNTIME_SIGNATURES = (SIGNATURE,)
TABLES = schema.TABLES
