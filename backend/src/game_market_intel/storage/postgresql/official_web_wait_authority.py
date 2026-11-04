"""Narrow delayed-receipt authority, independent of a released product lease.

Only a previously sealed, claimed lookup can inspect or settle its source calls.
It never impersonates the original session/worker or authorizes new collection.
Inactive until the complete successor, catalog and native acceptance are installed.
"""

# Fixed SQL; no caller-selected identifiers or original credential restoration.
# ruff: noqa: E501
REFERENCE_SIGNATURE = "require_official_web_wait_reference_internal(uuid,uuid,uuid)"
REFERENCE = """
CREATE FUNCTION gmi.require_official_web_wait_reference_internal(p_owner uuid,p_request uuid,p_operation uuid)
RETURNS boolean LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_reference$
DECLARE w gmi.official_web_accounting_waits%ROWTYPE;
    r gmi.official_web_collection_records%ROWTYPE; ref jsonb; seal text;
BEGIN
    SELECT * INTO w FROM gmi.official_web_accounting_waits
        WHERE owner_user_id=p_owner AND request_id=p_request;
    SELECT * INTO r FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=p_request AND operation_id=p_operation;
    SELECT s INTO ref FROM jsonb_array_elements(w.scope->'sources') s
        WHERE s->>'operation_id'=p_operation::text;
    IF w.request_id IS NULL OR r.operation_id IS NULL OR ref IS NULL
       OR w.scope_content IS DISTINCT FROM gmi.news_binding_canonical(w.scope,0)
       OR w.scope_sha256 IS DISTINCT FROM encode(sha256(w.scope_content),'hex')
       OR r.record IS DISTINCT FROM convert_from(r.content,'UTF8')::jsonb
       OR r.binding_sha256 IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(r.record->'binding',0)),'hex')
       OR r.binding_sha256 IS DISTINCT FROM ref->>'binding_sha256'
       OR r.record#>>'{binding,request_sha256}' IS DISTINCT FROM w.scope->>'request_sha256'
       OR r.record#>>'{binding,parent_execution_sha256}' IS DISTINCT FROM w.scope->>'plan_sha256'
       OR r.record->>'state' IS DISTINCT FROM 'finished'
       OR r.record#>>'{observation,receipt,request_id_status}' IS DISTINCT FROM 'reported'
       OR r.record#>>'{observation,receipt,request_id}' IS NULL
       OR ref->>'endpoint' IS DISTINCT FROM (CASE r.record#>>'{binding,request,version}'
            WHEN 'official-web-search-v1' THEN 'search'
            WHEN 'official-web-extract-v1' THEN 'extract' END)
       OR NOT EXISTS(SELECT 1 FROM gmi.official_web_completion_authority a
            WHERE a.owner_user_id=p_owner AND a.operation_id=p_operation
                AND a.binding_sha256=r.binding_sha256
                AND a.session_id::text=r.record#>>'{binding,session_id}'
                AND a.worker_id=w.original_worker_id AND a.fence=w.original_fence
                AND a.worker_id::text=r.record#>>'{binding,worker_id}'
                AND a.fence::text=r.record#>>'{binding,fence}')
    THEN RAISE EXCEPTION 'Web wait original reference unavailable.'; END IF;
    PERFORM gmi.validate_official_web_journal_internal(r.record);
    IF r.record->'snapshot'='null'::jsonb THEN
        seal:=encode(sha256(gmi.news_binding_canonical(jsonb_build_array(
            r.binding_sha256,r.record->'state',
            replace(gmi.news_binding_time((r.record->>'completed_at')::timestamptz),'Z','+00:00'),
            r.record->'failure',r.record->'release_reason'),0)),'hex');
    ELSE
        seal:=encode(sha256(gmi.news_binding_canonical(jsonb_build_array(r.binding_sha256,r.record->'snapshot'),0)),'hex');
    END IF;
    IF seal IS DISTINCT FROM ref->>'content_sha256'
    THEN RAISE EXCEPTION 'Web wait collected content differs.'; END IF;
    RETURN true;
END;
$web_wait_reference$;
"""

CHECKPOINT_SIGNATURE = "official_web_wait_checkpoint_internal(gmi.product_jobs)"
CHECKPOINT = """
CREATE FUNCTION gmi.official_web_wait_checkpoint_internal(j gmi.product_jobs)
RETURNS text LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_checkpoint$
DECLARE checkpoint jsonb; owner_context text;
BEGIN
    IF j.execution_checkpoint_content IS NULL OR j.execution_checkpoint_sha256
        IS DISTINCT FROM encode(sha256(j.execution_checkpoint_content),'hex')
    THEN RAISE EXCEPTION 'Web wait checkpoint bytes differ.'; END IF;
    -- Scope only the existing RLS-protected retained-byte read to the immutable
    -- task owner. This is not a session/credential/worker execution grant.
    owner_context:=COALESCE(current_setting('app.current_user_id',true),'');
    PERFORM set_config('app.current_user_id',j.owner_user_id::text,true);
    BEGIN
        checkpoint:=gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content);
    EXCEPTION WHEN OTHERS THEN
        PERFORM set_config('app.current_user_id',owner_context,true);
        RAISE;
    END;
    PERFORM set_config('app.current_user_id',owner_context,true);
    -- Match the typed source-custody seal without rewriting its original bytes.
    checkpoint:=checkpoint||jsonb_build_object('completed',(
        SELECT COALESCE(jsonb_agg(item||jsonb_build_object('reference',
            (item->'reference')||jsonb_build_object('operation_id',item#>'{reference,operation_id}'))
            ORDER BY ord),'[]'::jsonb)
        FROM jsonb_array_elements(checkpoint->'completed') WITH ORDINALITY completed(item,ord)));
    RETURN encode(sha256(gmi.news_binding_canonical(checkpoint,0)),'hex');
END;
$web_wait_checkpoint$;
"""

CURRENT_SIGNATURE = "official_web_wait_lookup_current_internal(gmi.product_jobs)"
CURRENT = """
CREATE FUNCTION gmi.official_web_wait_lookup_current_internal(j gmi.product_jobs)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_current$
DECLARE w gmi.official_web_accounting_waits%ROWTYPE; p jsonb; stamp timestamptz:=clock_timestamp();
BEGIN
    SELECT * INTO w FROM gmi.official_web_accounting_waits
        WHERE owner_user_id=j.owner_user_id AND request_id=j.request_id;
    SELECT e.plan->'policy' INTO p FROM gmi.automatic_research_plans e
        JOIN gmi.uniform_research_policies original ON original.sha256=encode(sha256(gmi.news_binding_canonical(e.plan->'policy',0)),'hex')
        JOIN gmi.uniform_research_control c ON c.singleton=1 AND c.enabled AND c.revision=original.revision
        WHERE e.owner_user_id=j.owner_user_id AND e.attempt_id=j.request_id
            AND e.sha256=w.scope->>'plan_sha256' AND e.sha256=encode(sha256(e.content),'hex')
            AND e.plan=convert_from(e.content,'UTF8')::jsonb
            AND original.policy=e.plan->'policy' AND original.policy=convert_from(original.content,'UTF8')::jsonb
            AND original.sha256=encode(sha256(original.content),'hex');
    RETURN COALESCE(w.closed_at IS NULL AND w.deadline_at>stamp
        AND j.closed_at IS NULL AND j.cancellation_requested_at IS NULL
        AND j.execution_started_at IS NOT NULL AND j.execution_deadline>w.deadline_at
        AND j.worker_id IS NULL AND j.state='recovering'
        AND j.request_sha256=w.scope->>'request_sha256'
        AND gmi.official_web_wait_checkpoint_internal(j)=w.scope->>'checkpoint_sha256'
        AND p#>>'{official_web,accounting_wait}'='official-web-accounting-wait-v1'
        AND (p->>'starts_at')::timestamptz<=stamp
        AND (p->'expires_at'='null'::jsonb OR (p->>'expires_at')::timestamptz>stamp)
        AND (p#>'{official_web,provider_permission,expires_at}'='null'::jsonb
            OR (p#>>'{official_web,provider_permission,expires_at}')::timestamptz>stamp)
        AND EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE singleton=1 AND enabled)
        AND EXISTS(SELECT 1 FROM gmi.product_queue_control WHERE singleton=1 AND claiming)
        AND EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE owner_user_id=j.owner_user_id AND eligible)
        AND EXISTS(SELECT 1 FROM gmi.private_research_members m WHERE m.owner_user_id=j.owner_user_id
            AND gmi.private_research_member(m.owner_user_id,m.trial_id))
        AND gmi.product_job_authorization_state(j,false)='authorized',false);
END;
$web_wait_current$;
"""

REQUIRE_SIGNATURE = (
    "require_official_web_wait_lookup_internal(uuid,uuid,uuid,uuid,boolean)"
)
REQUIRE = """
CREATE FUNCTION gmi.require_official_web_wait_lookup_internal(
    p_owner uuid,p_lookup uuid,p_worker uuid,p_operation uuid,p_dispatch boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_lookup_authority$
DECLARE l gmi.official_web_accounting_lookups%ROWTYPE; j gmi.product_jobs%ROWTYPE;
BEGIN
    IF p_owner IS NULL OR p_lookup IS NULL OR p_worker IS NULL OR p_operation IS NULL OR p_dispatch IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Web lookup authority unavailable.'; END IF;
    SELECT * INTO l FROM gmi.official_web_accounting_lookups
        WHERE owner_user_id=p_owner AND lookup_id=p_lookup AND worker_id=p_worker;
    IF l.lookup_id IS NULL
    THEN RAISE EXCEPTION 'Web lookup claim unavailable.'; END IF;
    PERFORM gmi.require_official_web_wait_reference_internal(p_owner,l.request_id,p_operation);
    -- Completion binds to this immutable lookup, not a forged old execution.
    -- Dispatch additionally requires the live wait, current owner/session/policy
    -- and finite lease. A later cancellation never grants another HTTP request.
    IF p_dispatch THEN
        PERFORM gmi.password_policy_lock();
        PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
        SELECT * INTO j FROM gmi.product_jobs
            WHERE owner_user_id=p_owner AND request_id=l.request_id FOR SHARE;
        IF l.finished_at IS NOT NULL OR l.lease_expires_at<=clock_timestamp()
           OR gmi.official_web_wait_lookup_current_internal(j) IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Web lookup dispatch authority ended.'; END IF;
    END IF;
    RETURN true;
END;
$web_wait_lookup_authority$;
"""

FUNCTIONS = (
    (REFERENCE_SIGNATURE, REFERENCE),
    (CHECKPOINT_SIGNATURE, CHECKPOINT),
    (CURRENT_SIGNATURE, CURRENT),
    (REQUIRE_SIGNATURE, REQUIRE),
)
