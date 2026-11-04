"""Owned ready-wait capture; no collection, model reservation or old authority.

The complete successor installer must grant this wrapper explicitly. Its absence
or any failed check stops continuation; no fallback starts the sources again.
"""

# ruff: noqa: E501
SIGNATURE = "capture_official_web_wait_resume(uuid,uuid)"
CAPTURE = """
CREATE FUNCTION gmi.capture_official_web_wait_resume(p_owner uuid,p_request uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_resume$
DECLARE waiting gmi.official_web_accounting_waits%ROWTYPE; content bytea; records jsonb; item jsonb;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.require_product_job_model_phase(p_owner,p_request,'news') IS DISTINCT FROM true
       OR NOT EXISTS(SELECT 1 FROM gmi.automatic_research_plans
            WHERE owner_user_id=p_owner AND attempt_id=p_request
                AND plan#>>'{policy,official_web,accounting_wait}'='official-web-accounting-wait-v1')
    THEN RAISE EXCEPTION 'Web wait resume execution unavailable.'; END IF;
    SELECT * INTO waiting FROM gmi.official_web_accounting_waits
        WHERE owner_user_id=p_owner AND request_id=p_request;
    IF waiting.request_id IS NULL THEN RETURN NULL; END IF;
    IF waiting.closed_at IS NULL OR waiting.close_reason IS DISTINCT FROM 'ready'
       OR waiting.closed_at>=waiting.deadline_at
       OR gmi.product_job_official_web_calls_ready((SELECT state FROM gmi.daily_product_attempts
            WHERE owner_user_id=p_owner AND attempt_id=p_request)) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Web wait is not ready for continuation.'; END IF;
    -- Independently verify the entire retained graph, current execution and
    -- remaining model headroom. Historical source identity is data only.
    PERFORM gmi.read_event_accounting_input_internal(p_owner,p_request,630);
    FOR item IN SELECT value FROM jsonb_array_elements(waiting.scope->'sources') LOOP
        PERFORM gmi.require_official_web_wait_reference_internal(p_owner,p_request,(item->>'operation_id')::uuid);
    END LOOP;
    content:=gmi.read_official_web_accounting_wait_internal(p_owner,p_request);
    SELECT jsonb_agg(record ORDER BY CASE record#>>'{binding,request,version}'
        WHEN 'official-web-search-v1' THEN 0 ELSE 1 END) INTO records
        FROM gmi.official_web_collection_records WHERE owner_user_id=p_owner AND attempt_id=p_request;
    IF records IS NULL OR jsonb_array_length(records) NOT BETWEEN 1 AND 2 THEN
        RAISE EXCEPTION 'Web wait source inventory unavailable.';
    END IF;
    RETURN gmi.news_binding_canonical(jsonb_build_object('waiting',convert_from(content,'UTF8')::jsonb,'web',records),0);
END;
$web_wait_resume$;
"""
FUNCTIONS = ((SIGNATURE, CAPTURE),)
RUNTIME_SIGNATURES = (SIGNATURE,)
