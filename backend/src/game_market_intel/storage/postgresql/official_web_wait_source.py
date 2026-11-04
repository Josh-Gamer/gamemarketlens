"""Receipt-only turns share the existing Tavily lane and fair source queue.

No new queue, provider slot, rate limit or paid collection. Current DB-owned
session authority is scoped inside the wrapper and never returned or persisted.
"""

from game_market_intel.storage.postgresql import official_web_source_schedule as web
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Exact predecessor transforms; native successor/ACL proof is still mandatory.
# ruff: noqa: E501
DDL = replace_once(
    web.DDL,
    "step IN('official-web-search','official-web-extract')",
    "step IN('official-web-search','official-web-extract','official-web-logs')",
)


def source(previous: str) -> str:
    if "gmi.official_web_accounting_lookups" in previous:
        raise ValueError("Web lookup source hook already installed.")
    return replace_once(
        previous,
        "    IF EXISTS(SELECT 1 FROM gmi.official_web_collection_records WHERE operation_id=p_operation) THEN",
        """    IF EXISTS(SELECT 1 FROM gmi.official_web_accounting_lookups WHERE lookup_id=p_operation) THEN
        IF p_family<>'report' THEN RAISE EXCEPTION 'Web lookup family differs.'; END IF;
        RETURN gmi.check_official_web_accounting_lookup(p_owner,p_operation,
            NULLIF(current_setting('app.web_lookup_worker',true),'')::uuid);
    END IF;
    IF EXISTS(SELECT 1 FROM gmi.official_web_collection_records WHERE operation_id=p_operation) THEN""",
    )


def parent(previous: str) -> str:
    if "gmi.official_web_accounting_lookups" in previous:
        raise ValueError("Web lookup parent hook already installed.")
    return replace_once(
        previous,
        "    IF p_purpose='report' AND EXISTS(SELECT 1 FROM gmi.official_web_collection_records",
        """    IF p_purpose='report' AND EXISTS(SELECT 1 FROM gmi.official_web_accounting_lookups
        WHERE lookup_id=p_operation) THEN
        SELECT least(l.lease_expires_at,w.deadline_at,j.execution_deadline) INTO end_at
          FROM gmi.official_web_accounting_lookups l
          JOIN gmi.official_web_accounting_waits w USING(owner_user_id,request_id)
          JOIN gmi.product_jobs j USING(owner_user_id,request_id)
          WHERE l.owner_user_id=p_owner AND l.lookup_id=p_operation
            AND l.worker_id=NULLIF(current_setting('app.web_lookup_worker',true),'')::uuid
            AND l.finished_at IS NULL AND w.closed_at IS NULL
            AND j.state='recovering' AND j.closed_at IS NULL AND j.cancellation_requested_at IS NULL
            AND j.session_id=session_value AND j.credential_digest=credential
            AND j.session_policy=NULLIF(current_setting('app.password_policy_version',true),'');
    ELSIF p_purpose='report' AND EXISTS(SELECT 1 FROM gmi.official_web_collection_records""",
    )


def command(previous: str) -> str:
    if "p_step='official-web-logs'" in previous:
        raise ValueError("Web lookup command already installed.")
    value = replace_once(
        previous,
        """        IF p_purpose<>'report' OR p_provider<>'tavily'
           OR NOT EXISTS(SELECT 1 FROM gmi.official_web_collection_records r""",
        """        IF p_purpose='report' AND p_provider='tavily' AND p_step='official-web-logs' THEN
            IF p_request<>p_operation OR gmi.check_official_web_accounting_lookup(p_owner,p_operation,
                NULLIF(current_setting('app.web_lookup_worker',true),'')::uuid) IS DISTINCT FROM true
            THEN RAISE EXCEPTION 'Web lookup source claim unavailable.'; END IF;
        ELSIF p_purpose<>'report' OR p_provider<>'tavily'
           OR NOT EXISTS(SELECT 1 FROM gmi.official_web_collection_records r""",
    )
    value = replace_once(
        value,
        """            WHEN p_purpose='report' AND p_provider='tavily'
                AND p_step IN('official-web-search','official-web-extract') THEN 30""",
        """            WHEN p_purpose='report' AND p_provider='tavily' AND p_step='official-web-logs' THEN 10
            WHEN p_purpose='report' AND p_provider='tavily'
                AND p_step IN('official-web-search','official-web-extract') THEN 30""",
    )
    return replace_once(
        value,
        "WHEN p_step IN ('official-web-search','official-web-extract') THEN 'tavily'",
        "WHEN p_step IN ('official-web-search','official-web-extract','official-web-logs') THEN 'tavily'",
    )


SIGNATURE = "official_web_wait_source_command(uuid,uuid,uuid,text,integer)"
COMMAND = """
CREATE FUNCTION gmi.official_web_wait_source_command(
    p_owner uuid,p_lookup uuid,p_worker uuid,p_action text,p_remaining_ms integer
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_source$
DECLARE l gmi.official_web_accounting_lookups%ROWTYPE; job gmi.product_jobs%ROWTYPE;
    turn gmi.source_turns%ROWTYPE; operation uuid; result jsonb;
    names text[]:=ARRAY['app.password_session_id','app.password_credential_digest',
        'app.password_policy_version','app.password_deadline','app.source_turn_id','app.web_lookup_worker'];
    previous text[]; name text; index_value integer;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_lookup IS NULL OR p_worker IS NULL OR p_action IS NULL
       OR p_action NOT IN('enter','claim','dispatch','finish','cancel')
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Web lookup source context unavailable.'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    SELECT * INTO l FROM gmi.official_web_accounting_lookups
        WHERE owner_user_id=p_owner AND lookup_id=p_lookup AND worker_id=p_worker;
    IF l.lookup_id IS NULL THEN RAISE EXCEPTION 'Web lookup source ownership differs.'; END IF;
    SELECT (w.scope#>>'{sources,0,operation_id}')::uuid INTO operation
        FROM gmi.official_web_accounting_waits w WHERE w.owner_user_id=p_owner AND w.request_id=l.request_id;
    PERFORM gmi.require_official_web_wait_lookup_internal(p_owner,p_lookup,p_worker,operation,
        p_action IN('enter','claim','dispatch'));
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=l.request_id FOR SHARE;
    SELECT * INTO turn FROM gmi.source_turns WHERE request_id=p_lookup;
    IF p_action IN('finish','cancel') AND turn.request_id IS NULL
    THEN RETURN jsonb_build_object('outcome','missing'); END IF;
    IF turn.request_id IS NOT NULL AND (turn.owner_user_id<>p_owner OR turn.operation_id<>p_lookup
        OR turn.purpose<>'report' OR turn.provider<>'tavily' OR turn.step<>'official-web-logs')
    THEN RAISE EXCEPTION 'Web lookup source turn differs.'; END IF;
    FOREACH name IN ARRAY names LOOP previous:=array_append(previous,COALESCE(current_setting(name,true),'')); END LOOP;
    -- Cleanup uses only the original source-turn identity and can never dispatch.
    -- Live work uses the current job's checked session, not an exported password
    -- or the ended collection worker's execution proof.
    IF p_action IN('finish','cancel') THEN
        PERFORM set_config('app.password_session_id',turn.session_id::text,true);
        PERFORM set_config('app.password_credential_digest',encode(turn.credential_digest,'hex'),true);
        PERFORM set_config('app.password_policy_version',turn.session_policy,true);
        PERFORM set_config('app.password_deadline',turn.parent_deadline::text,true);
    ELSE
        PERFORM set_config('app.password_session_id',job.session_id::text,true);
        PERFORM set_config('app.password_credential_digest',encode(job.credential_digest,'hex'),true);
        PERFORM set_config('app.password_policy_version',job.session_policy,true);
        PERFORM set_config('app.password_deadline',job.session_deadline::text,true);
    END IF;
    PERFORM set_config('app.source_turn_id',p_lookup::text,true);
    PERFORM set_config('app.web_lookup_worker',p_worker::text,true);
    BEGIN
        IF p_action='dispatch' THEN
            PERFORM gmi.source_dispatch_guard(p_owner,p_lookup,'tavily','report','official-web-logs',false);
            result:=jsonb_build_object('outcome','authorized');
        ELSE
            result:=gmi.source_turn_command(p_owner,p_lookup,p_lookup,'tavily','report',
                'official-web-logs',p_action,p_remaining_ms);
        END IF;
    EXCEPTION WHEN OTHERS THEN
        FOR index_value IN 1..cardinality(names) LOOP
            PERFORM set_config(names[index_value],previous[index_value],true);
        END LOOP;
        RAISE;
    END;
    FOR index_value IN 1..cardinality(names) LOOP
        PERFORM set_config(names[index_value],previous[index_value],true);
    END LOOP;
    RETURN result;
END;
$web_wait_source$;
"""
FUNCTIONS = ((SIGNATURE, COMMAND),)
RUNTIME_SIGNATURES = (SIGNATURE,)
