"""Fresh web registration from current saved C authority; inactive successor.

The owned transaction recaptures custody, original clocks and unused source
reservations. No installer, HTTP call, retry or permission inference is added.
"""
# Fixed reviewed SQL; no request-selected identifiers.
# ruff: noqa: E501

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

REQUIRE_SIGNATURE = "require_official_web_registration_internal(uuid,bytea)"
REGISTER_SIGNATURE = "register_official_web_collection(uuid,integer,bytea,bytea,bytea)"


def news_derivation(previous: str) -> str:
    """Keep saved B validation and real permission expiry in the shared reader."""
    return replace_once(
        previous,
        "policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8') AND policy->>'expires_at' IS NULL",
        "policy->>'version' IN ('uniform-research-policy-v7','uniform-research-policy-v8','uniform-research-policy-v9') AND policy->>'expires_at' IS NULL",
    )


REQUIRE = """
CREATE FUNCTION gmi.require_official_web_registration_internal(p_owner uuid,p_content bytea)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_registration_guard$
DECLARE job gmi.product_jobs%ROWTYPE; execution gmi.automatic_research_plans%ROWTYPE;
    attempt gmi.daily_product_attempts%ROWTYPE; saved gmi.official_web_collection_records%ROWTYPE;
    v jsonb; b jsonb; checkpoint jsonb; input jsonb; reference jsonb; search jsonb;
    policy jsonb; web jsonb; request jsonb; expected jsonb; provider jsonb; page_grant jsonb;
    selected jsonb; row jsonb; permissions jsonb:='[]'; saved_binding jsonb;
    started timestamptz; deadline timestamptz; stamp timestamptz; is_search boolean;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR current_setting('transaction_isolation') IS DISTINCT FROM 'read committed'
       OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 262144
    THEN RAISE EXCEPTION 'Web fresh registration unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb; b:=v->'binding';
    PERFORM gmi.validate_official_web_journal_internal(v);
    IF p_content IS DISTINCT FROM gmi.news_binding_canonical(v,0)
       OR v->>'state' IS DISTINCT FROM 'reserved' OR v->>'revision' IS DISTINCT FROM '1'
       OR v->>'updated_at' IS DISTINCT FROM b->>'created_at'
       OR b->>'owner_user_id' IS DISTINCT FROM p_owner::text
    THEN RAISE EXCEPTION 'Web fresh record differs.'; END IF;
    -- Acquire policy -> global risk -> owner -> job before reading mutable
    -- custody. Registration, cancellation and current source guards share it.
    PERFORM gmi.password_policy_lock();
    PERFORM gmi.lock_official_web_money_internal(p_owner);
    IF gmi.require_product_job_execution(p_owner,(b->>'attempt_id')::uuid,true) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Web current execution unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=(b->>'attempt_id')::uuid;
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=(b->>'attempt_id')::uuid;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=(b->>'attempt_id')::uuid;
    stamp:=clock_timestamp();
    IF job.request_id IS NULL OR execution.attempt_id IS NULL OR attempt.attempt_id IS NULL
       OR execution.plan IS DISTINCT FROM convert_from(execution.content,'UTF8')::jsonb
       OR execution.sha256 IS DISTINCT FROM encode(sha256(execution.content),'hex')
       OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v7'
       OR execution.plan#>>'{policy,version}' IS DISTINCT FROM 'uniform-research-policy-v9'
       OR execution.request_sha256 IS DISTINCT FROM job.request_sha256
       OR attempt.state->>'closed_at' IS NOT NULL
       OR attempt.state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v6'
       OR gmi.require_product_job_source_phase(job,'news') IS DISTINCT FROM true
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(attempt.state->'stages') s
            WHERE s->>'state' IS DISTINCT FROM CASE WHEN s->>'stage' IN('extraction','synthesis')
                THEN 'settled' ELSE 'planned' END)
       OR NOT EXISTS(SELECT 1 FROM gmi.uniform_research_control c
            JOIN gmi.uniform_research_policies p ON p.revision=c.revision
            WHERE c.singleton=1 AND c.enabled AND p.revision=execution.policy_revision
                AND p.policy=execution.plan->'policy' AND p.policy=convert_from(p.content,'UTF8')::jsonb
                AND p.sha256=encode(sha256(p.content),'hex')
                AND p.sha256=encode(sha256(gmi.news_binding_canonical(p.policy,0)),'hex')
                AND (p.policy->>'starts_at')::timestamptz<=stamp
                AND (p.policy->>'expires_at' IS NULL OR (p.policy->>'expires_at')::timestamptz>stamp))
    THEN RAISE EXCEPTION 'Web current parent or policy unavailable.'; END IF;
    PERFORM gmi.validate_automatic_product_state(attempt.state);
    checkpoint:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    started:=(checkpoint#>>'{current,started_at}')::timestamptz;
    input:=gmi.read_automatic_news_input(p_owner,attempt.attempt_id,execution.sha256);
    IF input->'attempt' IS DISTINCT FROM attempt.state
       OR input->>'execution' IS DISTINCT FROM encode(execution.content,'hex')
    THEN RAISE EXCEPTION 'Web captured parent differs.'; END IF;
    IF input->'bundle'<>'null'::jsonb THEN
        reference:=gmi.product_job_collection_reference(job,stamp);
        IF NOT EXISTS(SELECT 1 FROM jsonb_array_elements(checkpoint->'completed') s
            WHERE s->>'phase'='competition_collection' AND s->'reference'=reference
                AND (s->>'completed_at')::timestamptz<=started)
        THEN RAISE EXCEPTION 'Web saved collection handoff unavailable.'; END IF;
    ELSIF EXISTS(SELECT 1 FROM jsonb_array_elements(checkpoint->'completed') s
        WHERE s->>'phase'='competition_collection') THEN
        RAISE EXCEPTION 'Original-only web contains a collection handoff.';
    END IF;
    -- Shared pure derivation verifies target/B identities and retained original
    -- custody. It neither requires successful Steam news nor dispatches it.
    PERFORM gmi.derive_automatic_news_binding(input,started,stamp);
    search:=gmi.derive_official_web_search(decode(input->>'original','hex'),stamp);
    IF search IS NULL THEN RAISE EXCEPTION 'Web saved official hosts unavailable.'; END IF;
    policy:=execution.plan->'policy'; web:=policy->'official_web'; request:=b->'request';
    is_search:=request->>'version'='official-web-search-v1';
    deadline:=started+make_interval(secs=>CASE WHEN is_search THEN 120 ELSE 240 END);
    IF started IS NULL OR NOT isfinite(started) OR started>stamp OR stamp>=deadline
       OR deadline>(checkpoint#>>'{current,deadline_at}')::timestamptz
       OR deadline>job.execution_deadline OR deadline>job.session_deadline
       OR web IS NULL OR web='null'::jsonb
       OR (web#>>'{provider_permission,expires_at}')::timestamptz<deadline
       OR (web#>>'{provider_permission,retention_until}')::timestamptz<=deadline
    THEN RAISE EXCEPTION 'Web original window or permission unavailable.'; END IF;
    provider:=(web->'provider_permission')||jsonb_build_object('expires_at',gmi.news_binding_time(deadline));
    IF is_search THEN
        IF request IS DISTINCT FROM search THEN RAISE EXCEPTION 'Web saved search differs.'; END IF;
    ELSE
        SELECT * INTO saved FROM gmi.official_web_collection_records
            WHERE owner_user_id=p_owner AND attempt_id=attempt.attempt_id
                AND record#>>'{binding,request,version}'='official-web-search-v1';
        IF saved.operation_id IS NULL
           OR (SELECT count(*) FROM gmi.official_web_collection_records
                WHERE owner_user_id=p_owner AND attempt_id=attempt.attempt_id
                    AND record#>>'{binding,request,version}'='official-web-search-v1')<>1
           OR saved.record IS DISTINCT FROM convert_from(saved.content,'UTF8')::jsonb
           OR saved.record->>'state' IS DISTINCT FROM 'finished'
           OR saved.record->>'snapshot' IS NULL OR saved.record->>'completed_at' IS NULL
           OR (saved.record->>'updated_at')::timestamptz>stamp
           OR attempt.state#>'{source_charges,0,receipt}' IS DISTINCT FROM
                gmi.official_web_product_receipt_internal(saved.content)
        THEN RAISE EXCEPTION 'Web committed search unavailable.'; END IF;
        PERFORM gmi.require_official_web_collection_origin_internal(p_owner,saved.operation_id,saved.binding_sha256);
        saved_binding:=b||jsonb_build_object(
            'operation_id',saved.operation_id,'request',search,'supplier_quote',web->'search_quote',
            'page_permissions','[]'::jsonb,'deadline_at',gmi.news_binding_time(started+interval '120 seconds'),
            'provider_permission',(web->'provider_permission')||jsonb_build_object(
                'expires_at',gmi.news_binding_time(started+interval '120 seconds')));
        IF saved.record->'binding' IS DISTINCT FROM saved_binding
           OR saved.binding_sha256 IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(saved_binding,0)),'hex')
           OR request->'search' IS DISTINCT FROM search
           OR request->'search_response_sha256' IS DISTINCT FROM saved.record#>'{snapshot,response_sha256}'
           OR jsonb_typeof(request->'pages') IS DISTINCT FROM 'array'
           OR jsonb_array_length(request->'pages') NOT BETWEEN 1 AND 3
           OR jsonb_typeof(web->'page_permission') IS DISTINCT FROM 'object'
        THEN RAISE EXCEPTION 'Web extraction differs from saved discovery or page authority.'; END IF;
        page_grant:=web->'page_permission';
        IF (page_grant->>'expires_at')::timestamptz<deadline
           OR (page_grant->>'retention_until')::timestamptz<=deadline
        THEN RAISE EXCEPTION 'Web page authority expires before execution.'; END IF;
        page_grant:=page_grant||jsonb_build_object('expires_at',gmi.news_binding_time(deadline));
        selected:=request->'pages';
        IF (SELECT count(DISTINCT value->>'url') FROM jsonb_array_elements(selected))<>jsonb_array_length(selected)
           OR (SELECT count(DISTINCT value->>'ordinal') FROM jsonb_array_elements(selected))<>jsonb_array_length(selected)
        THEN RAISE EXCEPTION 'Web extraction duplicates a page.'; END IF;
        FOR row IN SELECT value FROM jsonb_array_elements(selected) LOOP
            IF NOT EXISTS(SELECT 1 FROM jsonb_array_elements(saved.record#>'{snapshot,candidates}') p WHERE p=row)
               OR gmi.official_web_host_from_url(row->>'url') IS NULL
               OR (search#>'{scope,official_hosts}' ? gmi.official_web_host_from_url(row->>'url')) IS DISTINCT FROM true
            THEN RAISE EXCEPTION 'Web page is outside saved candidates.'; END IF;
            permissions:=permissions||jsonb_build_array(jsonb_build_object('url',row->'url','permission',page_grant));
        END LOOP;
        IF request IS DISTINCT FROM jsonb_build_object('version','official-web-extract-v1',
            'search',search,'search_response_sha256',saved.record#>'{snapshot,response_sha256}','pages',selected)
        THEN RAISE EXCEPTION 'Web extraction request shape differs.'; END IF;
    END IF;
    expected:=jsonb_build_object('version','official-web-collection-binding-v1',
        'owner_user_id',p_owner,'attempt_id',attempt.attempt_id,'request_sha256',job.request_sha256,
        'parent_execution_sha256',execution.sha256,'policy_sha256',encode(sha256(gmi.news_binding_canonical(policy,0)),'hex'),
        'operation_id',b->'operation_id','session_id',job.session_id,'worker_id',job.worker_id,'fence',job.fence,
        'request',request,'supplier_quote',web->CASE WHEN is_search THEN 'search_quote' ELSE 'extract_quote' END,
        'provider_permission',provider,'page_permissions',permissions,
        'created_at',gmi.news_binding_time(started),'deadline_at',gmi.news_binding_time(deadline));
    IF b IS DISTINCT FROM expected OR clock_timestamp()>=deadline THEN
        RAISE EXCEPTION 'Web fresh binding differs from current authority.';
    END IF;
    -- Operation UUID is opaque here. The atomic source-charge bridge admits
    -- at most one operation per source reservation, regardless of chosen UUID.
    RETURN true;
END;
$web_registration_guard$;
"""

REGISTER = """
CREATE FUNCTION gmi.register_official_web_collection(
    p_owner uuid,p_product_revision integer,p_before bytea,p_after bytea,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_owned_register$
BEGIN
    PERFORM gmi.require_official_web_registration_internal(p_owner,p_content);
    RETURN gmi.official_web_product_command_internal(p_owner,p_product_revision,
        p_before,p_after,0,'register',p_content);
END;
$web_owned_register$;
"""

FUNCTIONS = ((REQUIRE_SIGNATURE, REQUIRE), (REGISTER_SIGNATURE, REGISTER))


def security_statements() -> tuple[str, ...]:
    return (
        *(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner"
            for signature, _ in FUNCTIONS
        ),
        *(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
            for signature, _ in FUNCTIONS
        ),
        f"GRANT EXECUTE ON FUNCTION gmi.{REGISTER_SIGNATURE} TO gmi_authenticated_runtime",
    )
