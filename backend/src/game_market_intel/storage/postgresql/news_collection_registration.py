"""C registration requires the independently derived, current-phase SQL binding.

No fallback derives a C identity from a B model result or account ID.
"""

from game_market_intel.storage.postgresql.news_collection_schema import PROJECTION

# Reviewed fixed SQL literals.
# ruff: noqa: E501
SIGNATURE = "register_news_collection(uuid,uuid,uuid,bytea,bytea[])"
BINDING_GUARD = "require_automatic_news_binding(uuid,uuid,uuid,bytea)"
REGISTER = (
    """
CREATE FUNCTION gmi.register_news_collection(
    p_owner uuid,p_attempt uuid,p_run uuid,p_binding bytea,p_sources bytea[])
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $news_register$
DECLARE item gmi.news_collection_runs%ROWTYPE;
    execution gmi.automatic_research_plans%ROWTYPE;
    attempt gmi.daily_product_attempts%ROWTYPE;
    job gmi.product_jobs%ROWTYPE;
    binding jsonb; plan jsonb; sources jsonb; receipts jsonb:='[]'::jsonb;
    source jsonb; source_bytes bytea; position integer:=0;
    stamp timestamptz; created timestamptz; cutoff timestamptz;
    session_value uuid; credential bytea; session_policy text;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_run IS NULL
       OR p_run='00000000-0000-0000-0000-000000000000'::uuid
       OR p_binding IS NULL OR octet_length(p_binding) NOT BETWEEN 1 AND 65536
       OR p_sources IS NULL OR cardinality(p_sources)>6
       OR (cardinality(p_sources)>0 AND (array_ndims(p_sources)<>1 OR array_lower(p_sources,1)<>1))
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR to_regprocedure('gmi.require_automatic_news_binding(uuid,uuid,uuid,bytea)') IS NULL
    THEN RAISE EXCEPTION 'News registration authority unavailable.'; END IF;
    -- The complete binding guard takes canonical policy/fee/owner/job/B/report
    -- locks first. No owner-only preflight may precede that global boundary.
    IF gmi.require_automatic_news_binding(p_owner,p_attempt,p_run,p_binding) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'News automatic binding unavailable.'; END IF;
    IF gmi.require_product_job_execution(p_owner,p_attempt,true) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'News registration authority unavailable.'; END IF;
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_attempt;
    IF execution.attempt_id IS NULL OR attempt.attempt_id IS NULL
       OR attempt.state->>'closed_at' IS NOT NULL
       OR attempt.state->>'request_sha256' IS DISTINCT FROM execution.request_sha256
    THEN RAISE EXCEPTION 'News parent unavailable.'; END IF;
    binding:=convert_from(p_binding,'UTF8')::jsonb;
    plan:=binding->'plan';
    sources:=CASE WHEN plan='null'::jsonb THEN '[]'::jsonb ELSE plan->'sources' END;
    IF COALESCE(binding->>'version','') NOT IN ('automatic-news-binding-v1','automatic-news-binding-v2')
       OR binding->>'execution_sha256' IS DISTINCT FROM execution.sha256
       OR binding->'original' IS DISTINCT FROM attempt.state->'original'
       OR jsonb_typeof(sources) IS DISTINCT FROM 'array'
       OR jsonb_array_length(sources)<>cardinality(p_sources)
       OR (plan<>'null'::jsonb AND (
            plan->>'owner_user_id' IS DISTINCT FROM p_owner::text
            OR plan->>'attempt_id' IS DISTINCT FROM p_attempt::text
            OR plan->>'request_sha256' IS DISTINCT FROM execution.request_sha256
            OR plan->>'parent_execution_sha256' IS DISTINCT FROM execution.sha256))
    THEN RAISE EXCEPTION 'News frozen source inventory differs.'; END IF;
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND attempt_id=p_attempt FOR UPDATE;
    IF item.run_id IS NOT NULL THEN
        IF item.run_id<>p_run OR item.binding_content IS DISTINCT FROM p_binding
        THEN RAISE EXCEPTION 'News registration replay differs.'; END IF;
        -- Exact inspection after a lost reply does not renew the run or dispatch.
        RETURN """
    + PROJECTION
    + """;
    END IF;
    created:=(binding->>'created_at')::timestamptz;
    stamp:=clock_timestamp();
    cutoff:=created+make_interval(secs=>98*cardinality(p_sources));
    IF created IS NULL OR NOT isfinite(created) OR created>stamp
       OR created<execution.created_at OR job.request_id IS NULL
       OR created IS DISTINCT FROM ((convert_from(job.execution_checkpoint_content,'UTF8')::jsonb)#>>'{current,started_at}')::timestamptz
       OR (cardinality(p_sources)>0 AND cutoff<=stamp)
       OR cutoff>=gmi.daily_product_deadline(attempt.state)
    THEN RAISE EXCEPTION 'News source time unavailable.'; END IF;
    FOREACH source_bytes IN ARRAY p_sources LOOP
        IF source_bytes IS NULL OR octet_length(source_bytes) NOT BETWEEN 1 AND 16384
        THEN RAISE EXCEPTION 'News source bytes unavailable.'; END IF;
        source:=convert_from(source_bytes,'UTF8')::jsonb;
        IF source IS DISTINCT FROM sources->position
           OR source_bytes IS DISTINCT FROM gmi.news_binding_canonical(source,0)
        THEN RAISE EXCEPTION 'News source order differs.'; END IF;
        receipts:=receipts || jsonb_build_array(jsonb_build_object(
            'source_sha256',encode(sha256(source_bytes),'hex'),'state','reserved',
            'updated_at',binding->'created_at','observation',NULL,'spent_usd_nano',NULL,'outcome',NULL));
        position:=position+1;
    END LOOP;
    -- Read the authoritative admitted session row; never persist a caller's proof.
    session_value:=CASE WHEN job.request_id IS NOT NULL THEN job.session_id ELSE execution.session_id END;
    credential:=CASE WHEN job.request_id IS NOT NULL THEN job.credential_digest ELSE execution.credential_digest END;
    session_policy:=CASE WHEN job.request_id IS NOT NULL THEN job.session_policy ELSE execution.session_policy END;
    IF session_value IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR credential IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
    THEN RAISE EXCEPTION 'News original session differs.'; END IF;
    INSERT INTO gmi.news_collection_runs(run_id,owner_user_id,attempt_id,request_sha256,report_id,
        original_sha256,execution_sha256,binding_content,binding_sha256,binding,collection_receipts,
        session_id,credential_digest,session_policy,created_at,updated_at,source_deadline_at)
    VALUES(p_run,p_owner,p_attempt,execution.request_sha256,binding#>>'{original,report_id}',
        binding#>>'{original,content_sha256}',execution.sha256,p_binding,encode(sha256(p_binding),'hex'),
        binding,receipts,session_value,credential,session_policy,created,stamp,cutoff)
    RETURNING * INTO item;
    INSERT INTO gmi.news_collection_events(owner_user_id,run_id,revision,action,occurred_at,collection_receipts,state)
        VALUES(p_owner,p_run,1,'register',stamp,receipts,item.state);
    RETURN """
    + PROJECTION
    + """;
END;
$news_register$;
"""
)
