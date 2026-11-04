"""Bounded delayed-log claims and acknowledgements, no source/model permission.

Claims commit before a single external read. Lost claims consume an ordinal;
expiry never manufactures a fee result or repeats a read on the same ordinal.
"""

# Fixed SQL; inactive until complete catalog/install/behavioral acceptance.
# ruff: noqa: E501
CLAIM_SIGNATURE = "claim_official_web_accounting_lookup(uuid)"
CLAIM = """
CREATE FUNCTION gmi.claim_official_web_accounting_lookup(p_worker uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_claim$
DECLARE candidate record; w gmi.official_web_accounting_waits%ROWTYPE;
    j gmi.product_jobs%ROWTYPE; l gmi.official_web_accounting_lookups%ROWTYPE;
    ordinal_value integer; due timestamptz; stamp timestamptz; journals jsonb; ref jsonb;
BEGIN
    IF p_worker IS NULL OR p_worker='00000000-0000-0000-0000-000000000000'::uuid
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Web lookup worker unavailable.'; END IF;
    PERFORM gmi.password_policy_lock();
    IF NOT EXISTS(SELECT 1 FROM gmi.product_queue_control WHERE singleton=1 AND claiming)
       OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE singleton=1 AND enabled)
    THEN RETURN NULL; END IF;
    IF EXISTS(SELECT 1 FROM gmi.official_web_accounting_lookups
        WHERE worker_id=p_worker AND finished_at IS NULL)
    THEN RAISE EXCEPTION 'Web lookup worker already has a claim.'; END IF;
    -- No money lock: this creates one bounded read receipt, not another fee
    -- reservation or product/model execution slot. Owner then job then wait
    -- serializes concurrent claims and cancellation without network I/O.
    FOR candidate IN SELECT owner_user_id,request_id FROM gmi.official_web_accounting_waits
        WHERE closed_at IS NULL AND deadline_at>clock_timestamp()
        ORDER BY opened_at,owner_user_id,request_id
        LIMIT (SELECT recovery_batch FROM gmi.product_queue_control WHERE singleton=1)
    LOOP
        PERFORM user_id FROM gmi.users WHERE user_id=candidate.owner_user_id FOR UPDATE SKIP LOCKED;
        IF NOT FOUND THEN CONTINUE; END IF;
        SELECT * INTO j FROM gmi.product_jobs WHERE owner_user_id=candidate.owner_user_id
            AND request_id=candidate.request_id FOR UPDATE;
        SELECT * INTO w FROM gmi.official_web_accounting_waits
            WHERE owner_user_id=candidate.owner_user_id AND request_id=candidate.request_id FOR UPDATE;
        stamp:=clock_timestamp();
        IF j.closed_at IS NULL AND j.cancellation_requested_at IS NULL
           AND j.state='recovering' AND j.worker_id IS NULL AND w.closed_at IS NULL
           AND w.deadline_at>stamp
           AND gmi.product_job_authorization_state(j,false) IS DISTINCT FROM 'authorized' THEN
            UPDATE gmi.product_jobs SET revision=revision+1,state='awaiting_auth'
                WHERE owner_user_id=w.owner_user_id AND request_id=w.request_id RETURNING * INTO j;
            INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
            VALUES(gen_random_uuid(),w.owner_user_id,w.request_id,j.revision,stamp,'awaiting_auth','awaiting_auth',j.phase,'authentication');
            CONTINUE;
        END IF;
        IF gmi.official_web_wait_lookup_current_internal(j) IS DISTINCT FROM true
        THEN CONTINUE; END IF;
        SELECT * INTO l FROM gmi.official_web_accounting_lookups
            WHERE owner_user_id=w.owner_user_id AND request_id=w.request_id ORDER BY ordinal DESC LIMIT 1;
        ordinal_value:=COALESCE(l.ordinal,0)+1;
        IF ordinal_value>4 OR (l.lookup_id IS NOT NULL AND l.finished_at IS NULL)
        THEN CONTINUE; END IF;
        due:=w.opened_at+make_interval(secs=>(ARRAY[0,300,900,1500])[ordinal_value]);
        IF l.lookup_id IS NOT NULL THEN due:=greatest(due,l.finished_at+interval '300 seconds'); END IF;
        IF due>stamp OR stamp+interval '10 seconds'>=w.deadline_at THEN CONTINUE; END IF;
        journals:='[]'::jsonb;
        FOR ref IN SELECT value FROM jsonb_array_elements(w.scope->'sources') LOOP
            PERFORM gmi.require_official_web_wait_reference_internal(w.owner_user_id,w.request_id,(ref->>'operation_id')::uuid);
            journals:=journals||jsonb_build_array((SELECT record FROM gmi.official_web_collection_records
                WHERE owner_user_id=w.owner_user_id AND operation_id=(ref->>'operation_id')::uuid));
        END LOOP;
        INSERT INTO gmi.official_web_accounting_lookups(
            owner_user_id,request_id,ordinal,lookup_id,worker_id,claimed_at,lease_expires_at)
        VALUES(w.owner_user_id,w.request_id,ordinal_value,gen_random_uuid(),p_worker,stamp,
            least(stamp+interval '120 seconds',w.deadline_at));
        RETURN gmi.news_binding_canonical(jsonb_build_object(
            'wait',convert_from(gmi.read_official_web_accounting_wait_internal(w.owner_user_id,w.request_id),'UTF8')::jsonb,
            'journals',journals),0);
    END LOOP;
    RETURN NULL;
END;
$web_wait_claim$;
"""

FINISH_SIGNATURE = (
    "finish_official_web_accounting_lookup(uuid,uuid,uuid,text,text,uuid[])"
)
FINISH = """
CREATE FUNCTION gmi.finish_official_web_accounting_lookup(
    p_owner uuid,p_lookup uuid,p_worker uuid,p_outcome text,p_response text,p_matched uuid[])
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_finish$
DECLARE l gmi.official_web_accounting_lookups%ROWTYPE; w gmi.official_web_accounting_waits%ROWTYPE;
    operation uuid;
BEGIN
    IF p_owner IS NULL OR p_lookup IS NULL OR p_worker IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR current_setting('transaction_isolation')<>'read committed'
       OR p_outcome IS NULL OR p_outcome NOT IN('matched','missing','unavailable')
       OR p_matched IS NULL OR cardinality(p_matched)>2 OR array_position(p_matched,NULL) IS NOT NULL
       OR ((p_outcome='matched') IS DISTINCT FROM (p_response IS NOT NULL AND cardinality(p_matched)>0))
       OR (p_outcome<>'matched' AND (p_response IS NOT NULL OR cardinality(p_matched)>0))
    THEN RAISE EXCEPTION 'Web lookup outcome unavailable.'; END IF;
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    SELECT * INTO l FROM gmi.official_web_accounting_lookups
        WHERE owner_user_id=p_owner AND lookup_id=p_lookup AND worker_id=p_worker;
    IF l.lookup_id IS NULL THEN RAISE EXCEPTION 'Web lookup claim differs.'; END IF;
    SELECT * INTO w FROM gmi.official_web_accounting_waits
        WHERE owner_user_id=p_owner AND request_id=l.request_id FOR UPDATE;
    IF l.finished_at IS NOT NULL THEN
        IF l.outcome IS DISTINCT FROM p_outcome OR l.log_response_sha256 IS DISTINCT FROM p_response
           OR l.matched_operations IS DISTINCT FROM p_matched
        THEN RAISE EXCEPTION 'Web lookup acknowledgement differs.'; END IF;
        RETURN gmi.read_official_web_accounting_wait_internal(p_owner,l.request_id);
    END IF;
    -- Completion acknowledges only this unfinished original claim. The lease
    -- limits dispatch, not posting or acknowledging a receipt already obtained.
    -- Owner serialization with recovery prevents overwriting an abandoned claim.
    IF w.closed_at IS NOT NULL
    THEN RAISE EXCEPTION 'Web lookup acknowledgement wait closed.'; END IF;
    FOREACH operation IN ARRAY p_matched LOOP
        PERFORM gmi.require_official_web_wait_reference_internal(p_owner,l.request_id,operation);
        IF NOT EXISTS(SELECT 1 FROM gmi.official_web_collection_records r
            WHERE r.owner_user_id=p_owner AND r.operation_id=operation AND r.record->>'credits' IS NOT NULL)
        THEN RAISE EXCEPTION 'Matched web usage has not been durably posted.'; END IF;
    END LOOP;
    UPDATE gmi.official_web_accounting_lookups SET finished_at=clock_timestamp(),outcome=p_outcome,
        log_response_sha256=p_response,matched_operations=p_matched
        WHERE owner_user_id=p_owner AND lookup_id=p_lookup;
    RETURN gmi.read_official_web_accounting_wait_internal(p_owner,l.request_id);
END;
$web_wait_finish$;
"""

CHECK_SIGNATURE = "check_official_web_accounting_lookup(uuid,uuid,uuid)"
CHECK = """
CREATE FUNCTION gmi.check_official_web_accounting_lookup(p_owner uuid,p_lookup uuid,p_worker uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_check$
DECLARE ref jsonb; request uuid; found_reference boolean:=false;
BEGIN
    SELECT request_id INTO request FROM gmi.official_web_accounting_lookups
        WHERE owner_user_id=p_owner AND lookup_id=p_lookup AND worker_id=p_worker;
    FOR ref IN SELECT s FROM gmi.official_web_accounting_waits w,
        jsonb_array_elements(w.scope->'sources') s
        WHERE w.owner_user_id=p_owner AND w.request_id=request
    LOOP
        found_reference:=true;
        PERFORM gmi.require_official_web_wait_lookup_internal(p_owner,p_lookup,p_worker,(ref->>'operation_id')::uuid,true);
    END LOOP;
    IF NOT found_reference THEN RAISE EXCEPTION 'Web lookup references unavailable.'; END IF;
    RETURN true;
END;
$web_wait_check$;
"""
FUNCTIONS = (
    (CLAIM_SIGNATURE, CLAIM),
    (CHECK_SIGNATURE, CHECK),
    (FINISH_SIGNATURE, FINISH),
)
RUNTIME_SIGNATURES = tuple(signature for signature, _ in FUNCTIONS)
