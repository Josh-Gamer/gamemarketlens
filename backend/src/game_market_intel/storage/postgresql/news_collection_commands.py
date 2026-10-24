"""Compare-and-set C source commands; no model dispatch or outcome publication."""

from game_market_intel.storage.postgresql.news_collection_schema import PROJECTION

# Reviewed fixed SQL literals.
# ruff: noqa: E501
SIGNATURE = "news_collection_command(uuid,uuid,text,integer,text,integer,bytea)"
COMMAND = (
    """
CREATE FUNCTION gmi.news_collection_command(
    p_owner uuid,p_run uuid,p_binding text,p_revision integer,p_action text,p_index integer,p_payload bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $news_command$
DECLARE item gmi.news_collection_runs%ROWTYPE;
    dispatch_attempt uuid; dispatch_binding bytea; dispatch_hash text;
    row jsonb; revised jsonb; payload jsonb; reason text; stamp timestamptz;
    status integer; unresolved boolean; next_state text; ending timestamptz;
BEGIN
    IF p_owner IS NULL OR p_run IS NULL OR p_binding IS NULL OR p_revision IS NULL OR p_action IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_action NOT IN ('dispatch','return','settle','ordinary_failure','transport_failure','queue_release','close','fail')
       OR ((p_action IN ('close','fail')) IS DISTINCT FROM (p_index IS NULL))
       OR ((p_action IN ('return','ordinary_failure','transport_failure','queue_release')) IS DISTINCT FROM (p_payload IS NOT NULL))
       OR (p_payload IS NOT NULL AND octet_length(p_payload) NOT BETWEEN 1 AND 1024)
    THEN RAISE EXCEPTION 'News command unavailable.'; END IF;
    IF p_action='dispatch' THEN
        -- Read only immutable keys here. The full guard owns policy/fee/owner/
        -- job/B/report lock ordering before this command takes its C row lock.
        SELECT attempt_id,binding_content,binding_sha256
            INTO dispatch_attempt,dispatch_binding,dispatch_hash
            FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run;
        IF dispatch_attempt IS NULL OR dispatch_hash IS DISTINCT FROM p_binding
           OR to_regprocedure('gmi.require_automatic_news_binding(uuid,uuid,uuid,bytea)') IS NULL
        THEN RAISE EXCEPTION 'News dispatch binding unavailable.'; END IF;
        IF gmi.require_automatic_news_binding(p_owner,dispatch_attempt,p_run,dispatch_binding) IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'News automatic binding unavailable.'; END IF;
        IF gmi.require_product_job_source(p_owner,p_run,'news') IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'News source lease or permission unavailable.'; END IF;
    END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'News owner unavailable.'; END IF;
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run FOR UPDATE;
    IF item.run_id IS NULL OR item.binding_sha256 IS DISTINCT FROM p_binding
       OR item.revision IS DISTINCT FROM p_revision OR item.revision>=128
       OR (p_action='dispatch' AND (item.attempt_id IS DISTINCT FROM dispatch_attempt
            OR item.binding_content IS DISTINCT FROM dispatch_binding
            OR item.binding_sha256 IS DISTINCT FROM dispatch_hash))
       OR item.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR item.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR item.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
       OR item.state='known'
       OR (item.state<>'collecting' AND p_action NOT IN ('return','settle','ordinary_failure'))
    THEN RAISE EXCEPTION 'News command binding or revision differs.'; END IF;
    stamp:=greatest(clock_timestamp(),item.updated_at);
    revised:=item.collection_receipts;
    next_state:=item.state;
    ending:=item.closed_at;
    IF p_index IS NOT NULL THEN
        IF p_index<0 OR p_index>=jsonb_array_length(revised)
        THEN RAISE EXCEPTION 'News source index unavailable.'; END IF;
        row:=revised->p_index;
    END IF;
    IF p_action='dispatch' THEN
        IF row->>'state' IS DISTINCT FROM 'reserved' OR stamp>=item.source_deadline_at
           OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'News dispatch authority unavailable.'; END IF;
        PERFORM gmi.source_dispatch_guard(p_owner,p_run,'steam','report','news-' || p_index::text,false);
        row:=row || jsonb_build_object('state','dispatched','updated_at',stamp);
    ELSIF p_action='return' THEN
        -- Original-bound observations settle an already dispatched call. They
        -- confer no new lease and cannot start or reopen any source work.
        IF row->>'state' IS DISTINCT FROM 'dispatched'
        THEN RAISE EXCEPTION 'News response has no unmatched dispatch.'; END IF;
        payload:=convert_from(p_payload,'UTF8')::jsonb;
        IF jsonb_typeof(payload) IS DISTINCT FROM 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(payload))<>4
           OR payload-ARRAY['status_code','received_bytes','body_complete','elapsed_ms']<>'{}'::jsonb
           OR jsonb_typeof(payload->'status_code') IS DISTINCT FROM 'number'
           OR jsonb_typeof(payload->'received_bytes') IS DISTINCT FROM 'number'
           OR jsonb_typeof(payload->'elapsed_ms') IS DISTINCT FROM 'number'
           OR jsonb_typeof(payload->'body_complete') IS DISTINCT FROM 'boolean'
           OR COALESCE(payload->>'status_code','') !~ '^[0-9]{3}$'
           OR COALESCE(payload->>'received_bytes','') !~ '^[0-9]{1,6}$'
           OR COALESCE(payload->>'elapsed_ms','') !~ '^[0-9]{1,6}$'
           OR (payload->>'status_code')::integer NOT BETWEEN 100 AND 599
           OR (payload->>'received_bytes')::integer NOT BETWEEN 0 AND 262144
           OR (payload->>'elapsed_ms')::integer NOT BETWEEN 0 AND 300000
        THEN RAISE EXCEPTION 'News response metadata differs.'; END IF;
        row:=row || jsonb_build_object('state','returned','updated_at',stamp,'observation',payload);
    ELSIF p_action='settle' THEN
        IF row->>'state' IS DISTINCT FROM 'returned'
           OR item.binding#>>ARRAY['plan','sources',p_index::text,'source_charge']
                IS DISTINCT FROM 'explicitly-included-no-incremental-charge'
        THEN RAISE EXCEPTION 'News included-source settlement unavailable.'; END IF;
        row:=row || jsonb_build_object('state','settled','updated_at',stamp,'spent_usd_nano',0);
    ELSIF p_action IN ('ordinary_failure','transport_failure','queue_release') THEN
        payload:=convert_from(p_payload,'UTF8')::jsonb;
        IF jsonb_typeof(payload) IS DISTINCT FROM 'object' OR (SELECT count(*) FROM jsonb_object_keys(payload))<>1
           OR NOT payload ? 'reason' OR jsonb_typeof(payload->'reason') IS DISTINCT FROM 'string'
        THEN RAISE EXCEPTION 'News classification reason unavailable.'; END IF;
        reason:=payload->>'reason';
        IF p_action='transport_failure' THEN
            -- Local transport ended without headers. Retain the consumed dispatch
            -- and missing response; price is known from the exact included plan.
            -- This command cannot resolve a lost dispatch/commit acknowledgement.
            IF row->>'state' IS DISTINCT FROM 'dispatched'
               OR row->'observation' IS DISTINCT FROM 'null'::jsonb
               OR row->'outcome' IS DISTINCT FROM 'null'::jsonb
               OR row->'spent_usd_nano' IS DISTINCT FROM 'null'::jsonb
               OR reason NOT IN ('news_timeout','news_upstream')
               OR item.binding#>>ARRAY['plan','sources',p_index::text,'source_charge']
                    IS DISTINCT FROM 'explicitly-included-no-incremental-charge'
            THEN RAISE EXCEPTION 'News transport failure lacks included dispatch.'; END IF;
            row:=row || jsonb_build_object('state','settled','updated_at',stamp,'spent_usd_nano',0,
                'outcome',jsonb_build_object('kind','transport_failure','reason',reason));
        ELSIF p_action='queue_release' THEN
            IF row->>'state' IS DISTINCT FROM 'reserved'
               OR reason NOT IN ('source_queue_busy','source_wait_expired')
            THEN RAISE EXCEPTION 'News queue omission is not undispatched.'; END IF;
            row:=row || jsonb_build_object('state','released','updated_at',stamp,
                'outcome',jsonb_build_object('kind','queue_omission','reason',reason));
        ELSE
            status:=(row#>>'{observation,status_code}')::integer;
            IF row->>'state' IS DISTINCT FROM 'settled' OR row->'outcome' IS DISTINCT FROM 'null'::jsonb
               OR status IS NULL OR status IN (400,401,403)
               OR NOT (reason IN ('news_timeout','news_response_invalid')
                    OR (reason='news_rate_limited' AND status=429)
                    OR (reason='news_unavailable' AND status=404)
                    OR (reason='news_upstream' AND status>=500))
            THEN RAISE EXCEPTION 'News ordinary failure lacks exact safe accounting.'; END IF;
            row:=row || jsonb_build_object('updated_at',stamp,
                'outcome',jsonb_build_object('kind','ordinary_failure','reason',reason));
        END IF;
    ELSIF p_action='close' THEN
        IF EXISTS(SELECT 1 FROM jsonb_array_elements(revised) r
            WHERE r->>'state' NOT IN ('settled','released') OR r->'outcome' IS NULL OR r->'outcome'='null'::jsonb)
        THEN RAISE EXCEPTION 'News collection still lacks classified outcomes.'; END IF;
        -- An empty identity-derived inventory is known; absence acceptance and
        -- release of model reservations belong to the separate publication owner.
        next_state:='known'; ending:=stamp;
    END IF;
    IF p_index IS NOT NULL THEN revised:=jsonb_set(revised,ARRAY[p_index::text],row,false); END IF;
    SELECT EXISTS(SELECT 1 FROM jsonb_array_elements(revised) r
        WHERE r->>'state' IN ('dispatched','returned')) INTO unresolved;
    IF p_action='fail' THEN
        next_state:=CASE WHEN unresolved THEN 'uncertain' ELSE 'failed' END; ending:=stamp;
    ELSIF item.state='uncertain' AND NOT unresolved THEN
        next_state:='failed';
    END IF;
    UPDATE gmi.news_collection_runs SET collection_receipts=revised,state=next_state,
        revision=revision+1,updated_at=stamp,closed_at=ending WHERE run_id=p_run RETURNING * INTO item;
    INSERT INTO gmi.news_collection_events(owner_user_id,run_id,revision,action,source_index,
        occurred_at,collection_receipts,state)
        VALUES(p_owner,p_run,item.revision,p_action,p_index,stamp,revised,item.state);
    RETURN """
    + PROJECTION
    + """;
END;
$news_command$;
"""
)
