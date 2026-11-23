"""Atomic permission, reservation, observation and publication for one saved review."""

from game_market_intel.storage.postgresql.event_reviewed_publication import COLLECTION

# SQL values are bound parameters. The functions have no dynamic SQL.
# ruff: noqa: E501

ADMIT = """
CREATE FUNCTION gmi.admit_saved_event_review(p_owner uuid,p_report text,p_operation uuid,p_request jsonb)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE s gmi.saved_event_reviews%ROWTYPE; current_policy jsonb; prior_policy jsonb; due bigint:=242788000;
BEGIN
    IF gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR gmi.research_cost_availability(p_owner) IS DISTINCT FROM 'available'
       OR gmi.model_risk_availability(p_owner,due) IS DISTINCT FROM 'available'
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Saved review admission unavailable.'; END IF;
    SELECT * INTO STRICT s FROM gmi.saved_event_reviews WHERE owner_user_id=p_owner AND report_id=p_report
        AND operation_id=p_operation FOR UPDATE;
    SELECT p.policy INTO current_policy FROM gmi.uniform_research_control c JOIN gmi.uniform_research_policies p USING(revision)
        WHERE c.enabled AND p.sha256=s.policy_sha256 AND p.sha256=encode(sha256(p.content),'hex');
    SELECT plan->'policy' INTO prior_policy FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=s.source_request_id AND sha256=encode(sha256(content),'hex');
    IF s.registered_at IS NOT NULL OR s.revoked_at IS NOT NULL OR s.deadline<=clock_timestamp()
       OR current_policy IS NULL OR prior_policy IS NULL OR current_policy#>'{news,cost}' IS DISTINCT FROM s.policy
       OR current_policy#>'{news,permission}' IS DISTINCT FROM prior_policy#>'{news,permission}'
       OR current_policy->'official_web' IS DISTINCT FROM prior_policy->'official_web'
       OR current_policy->>'audience' IS DISTINCT FROM 'all_admitted'
       OR current_policy#>'{news,permission,model_text}' IS DISTINCT FROM 'true'::jsonb
       OR current_policy#>'{official_web,page_permission,model_text}' IS DISTINCT FROM 'true'::jsonb
       OR EXISTS(SELECT 1 FROM unnest(ARRAY[current_policy->>'expires_at',
           current_policy#>>'{news,permission,expires_at}',current_policy#>>'{news,permission,retention_until}',
           current_policy#>>'{official_web,page_permission,expires_at}',current_policy#>>'{official_web,page_permission,retention_until}']) d
           WHERE d IS NOT NULL AND d::timestamptz<=clock_timestamp())
       OR NOT EXISTS(SELECT 1 FROM gmi.product_queue_control WHERE singleton=1 AND accepting AND claiming)
       OR EXISTS(SELECT 1 FROM gmi.model_queue WHERE state IN('waiting','ready','running','recovering'))
       OR gmi.read_saved_event_review_input(p_owner,p_report) IS NULL
       OR (SELECT array_agg(k ORDER BY k COLLATE "C") FROM jsonb_object_keys(p_request) k)
            IS DISTINCT FROM ARRAY['model','operation_id','request_sha256','stage']
       OR p_request->>'operation_id' IS DISTINCT FROM p_operation::text
       OR p_request->>'stage' IS DISTINCT FROM 'synthesis' OR p_request->>'model' IS DISTINCT FROM s.policy->>'model'
       OR p_request->>'request_sha256' IS DISTINCT FROM s.grant_data->>'expected_request_sha256'
       OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_attempts d WHERE d.owner_user_id=p_owner
            AND d.attempt_id=p_operation AND d.state->>'kind'='event_review'
            AND d.state->>'request_sha256'=s.grant_data->>'review_manifest_sha256'
            AND d.state->>'closed_at' IS NULL AND jsonb_array_length(d.state->'stages')=1
            AND d.state#>>'{stages,0,stage}'='news_review' AND d.state#>>'{stages,0,state}'='planned'
            AND (d.state#>>'{stages,0,reserved_units}')::bigint=due AND d.state#>'{stages,0,cost_policy}'=s.policy)
    THEN RAISE EXCEPTION 'Supplemental review does not match the active grant.'; END IF;
    UPDATE gmi.research_cost_control SET held_units=held_units+due,active_count=active_count+1
        WHERE singleton=1 AND enabled AND active_count<max_active AND spent_units+assessed_units+held_units+due<=limit_units;
    IF NOT FOUND THEN RAISE EXCEPTION 'Shared review budget unavailable.'; END IF;
    UPDATE gmi.research_cost_owners SET held_units=held_units+due,active_count=active_count+1
        WHERE owner_user_id=p_owner AND eligible AND active_count<max_active
        AND (limit_units IS NULL OR spent_units+assessed_units+held_units+due<=limit_units);
    IF NOT FOUND THEN RAISE EXCEPTION 'Account review budget unavailable.'; END IF;
    UPDATE gmi.saved_event_reviews SET registered_at=clock_timestamp(),request_binding=p_request,
        registered_session=NULLIF(current_setting('app.password_session_id',true),'')::uuid WHERE operation_id=p_operation;
    RETURN true;
END;$f$;
"""

# The transport can record that a call happened even if the browser disconnected.
# Replay may only look up the same registered response. A missing response never
# implies zero usage or a fresh dispatch permit.
RECORD = """
CREATE FUNCTION gmi.record_saved_event_review(p_owner uuid,p_operation uuid,p_action text,p_value jsonb)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE s gmi.saved_event_reviews%ROWTYPE; stamp timestamptz:=clock_timestamp(); amount bigint;
    prior_status text; next_status text;
BEGIN
    IF gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Supplemental review accounting unavailable.'; END IF;
    SELECT * INTO STRICT s FROM gmi.saved_event_reviews WHERE owner_user_id=p_owner AND operation_id=p_operation FOR UPDATE;
    IF s.registered_at IS NULL OR s.abandonment IS NOT NULL THEN RAISE EXCEPTION 'Review registration unavailable.'; END IF;
    IF p_action='invoked' AND p_value=s.request_binding THEN
        UPDATE gmi.saved_event_reviews SET invoked_at=COALESCE(invoked_at,stamp) WHERE operation_id=p_operation;
        RETURN true;
    ELSIF p_action='abandon' THEN
        IF s.registered_session IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
           OR s.invoked_at IS NOT NULL OR s.observation IS NOT NULL OR s.actual_units IS NOT NULL
           OR p_value->'binding' IS DISTINCT FROM s.request_binding OR p_value->>'reason' IS DISTINCT FROM 'deadline_before_create'
           OR (p_value->>'registered_at')::timestamptz IS DISTINCT FROM s.registered_at
           OR (p_value->>'released_units')::bigint IS DISTINCT FROM 242788000
        THEN RAISE EXCEPTION 'Review cannot release an unconfirmed invocation.'; END IF;
        UPDATE gmi.research_cost_control SET held_units=held_units-242788000,active_count=active_count-1
            WHERE singleton=1 AND held_units>=242788000 AND active_count>0;
        IF NOT FOUND THEN RAISE EXCEPTION 'Shared unused hold unavailable.'; END IF;
        UPDATE gmi.research_cost_owners SET held_units=held_units-242788000,active_count=active_count-1
            WHERE owner_user_id=p_owner AND held_units>=242788000 AND active_count>0;
        IF NOT FOUND THEN RAISE EXCEPTION 'Account unused hold unavailable.'; END IF;
        UPDATE gmi.saved_event_reviews SET abandonment=p_value WHERE operation_id=p_operation;
        RETURN true;
    ELSIF p_action = 'observe' THEN
        prior_status:=s.observation->>'status'; next_status:=p_value->>'status';
        IF (SELECT array_agg(k ORDER BY k COLLATE "C") FROM jsonb_object_keys(p_value) k) IS DISTINCT FROM
                ARRAY['binding','response_id','response_sha256','status']
           OR p_value->'binding' IS DISTINCT FROM s.request_binding
           OR p_value->>'response_id' IS NULL OR p_value->>'response_id' !~ '^resp_[A-Za-z0-9_-]{1,160}$'
           OR p_value->>'response_sha256' IS NULL OR p_value->>'response_sha256' !~ '^[0-9a-f]{64}$'
           OR next_status IS NULL OR next_status NOT IN('queued','in_progress','completed','incomplete','cancelled','failed')
           OR (s.observation IS NOT NULL AND s.observation->>'response_id' IS DISTINCT FROM p_value->>'response_id')
           OR (prior_status='in_progress' AND next_status='queued')
           OR (prior_status IN('completed','incomplete','cancelled','failed') AND s.observation IS DISTINCT FROM p_value)
        THEN RAISE EXCEPTION 'Review observation differs from its execution.'; END IF;
        UPDATE gmi.saved_event_reviews SET invoked_at=COALESCE(invoked_at,stamp),observation=p_value WHERE operation_id=p_operation;
        RETURN true;
    ELSIF p_action='settle' THEN
        IF s.observation IS NULL OR s.observation IS DISTINCT FROM p_value->'observation'
           OR s.observation->>'status' NOT IN('completed','incomplete','cancelled','failed')
           OR octet_length(p_value::text)>3072 OR jsonb_typeof(p_value->'units') IS DISTINCT FROM 'number'
        THEN RAISE EXCEPTION 'Review settlement evidence unavailable.'; END IF;
        amount:=gmi.saved_event_review_charge(p_value->'billing');
        IF amount IS NULL OR to_jsonb(amount) IS DISTINCT FROM p_value->'units' OR amount>242788000
        THEN RAISE EXCEPTION 'Review amount differs from its receipt.'; END IF;
        IF s.actual_units IS NOT NULL THEN
            IF s.actual_units<>amount OR s.billing IS DISTINCT FROM p_value->'billing' THEN RAISE EXCEPTION 'Review settlement differs.'; END IF;
            RETURN false;
        END IF;
        UPDATE gmi.research_cost_control SET held_units=held_units-242788000,spent_units=spent_units+amount,active_count=active_count-1
            WHERE singleton=1 AND held_units>=242788000 AND active_count>0;
        IF NOT FOUND THEN RAISE EXCEPTION 'Shared review hold unavailable.'; END IF;
        UPDATE gmi.research_cost_owners SET held_units=held_units-242788000,spent_units=spent_units+amount,active_count=active_count-1
            WHERE owner_user_id=p_owner AND held_units>=242788000 AND active_count>0;
        IF NOT FOUND THEN RAISE EXCEPTION 'Account review hold unavailable.'; END IF;
        UPDATE gmi.saved_event_reviews SET actual_units=amount,billing=p_value->'billing',
            output_sha256=p_value->>'output_sha256',settled_at=stamp WHERE operation_id=p_operation;
        RETURN true;
    END IF;
    RAISE EXCEPTION 'Unsupported supplemental review transition.';
END;$f$;
"""

PUBLISH = (
    """
CREATE FUNCTION gmi.publish_saved_event_review(p_owner uuid,p_operation uuid,p_payload bytea)
RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE s gmi.saved_event_reviews%ROWTYPE; v jsonb; h text; info jsonb; stages jsonb;
    item gmi.news_collection_runs%ROWTYPE; journal jsonb;
BEGIN
    IF gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_payload IS NULL OR octet_length(p_payload) NOT BETWEEN 1 AND 2097152
    THEN RAISE EXCEPTION 'Saved review publication unavailable.'; END IF;
    SELECT * INTO STRICT s FROM gmi.saved_event_reviews WHERE owner_user_id=p_owner AND operation_id=p_operation FOR UPDATE;
    info:=gmi.read_saved_event_review_input(p_owner,s.report_id);
    SELECT * INTO STRICT item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=s.source_run_id
        AND attempt_id=s.source_request_id AND report_id=s.report_id AND state='known' FOR SHARE;
"""
    + COLLECTION
    + """
    h:=encode(sha256(p_payload),'hex'); v:=convert_from(p_payload,'UTF8')::jsonb;
    SELECT state->'stages' INTO stages FROM gmi.daily_product_attempts WHERE owner_user_id=p_owner AND attempt_id=p_operation
        AND state->>'kind'='event_review' AND state->>'closed_at' IS NOT NULL AND state->>'result' IS NULL;
    IF info IS NULL OR s.revoked_at IS NOT NULL OR s.deadline<=clock_timestamp() OR s.settled_at IS NULL
       OR s.observation->>'status' IS DISTINCT FROM 'completed'
       OR v->>'schema_version' IS DISTINCT FROM 'saved-event-supplement-v1'
       OR v->'grant' IS DISTINCT FROM s.grant_data OR v->'policy' IS DISTINCT FROM s.policy
       OR v->'prior' IS DISTINCT FROM info->'prior' OR v->'receipt' IS DISTINCT FROM s.observation
       OR s.output_sha256 IS NULL OR v#>>'{artifact,roles,1,output_sha256}' IS DISTINCT FROM s.output_sha256
       OR encode(sha256(gmi.news_binding_canonical(v#>'{artifact,review}',0)),'hex') IS DISTINCT FROM s.output_sha256
       OR (v->'spent_units') IS DISTINCT FROM to_jsonb(s.actual_units)
       OR stages#>>'{0,state}' IS DISTINCT FROM 'settled' OR stages#>'{0,execution,request}' IS DISTINCT FROM s.request_binding
       OR stages#>'{0,actual_units}' IS DISTINCT FROM to_jsonb(s.actual_units)
       OR v#>>'{artifact,analysis_id}' IS DISTINCT FROM 'news-'||replace(p_operation::text,'-','')
       OR v#>>'{artifact,owner_user_id}' IS DISTINCT FROM p_owner::text
       OR v#>>'{artifact,product_request_id}' IS DISTINCT FROM s.source_request_id::text
       OR v#>'{artifact,roles,1,input_sha256}' IS DISTINCT FROM s.grant_data->'review_manifest_sha256'
       OR v->'collection' IS DISTINCT FROM journal
       OR v->'web' IS DISTINCT FROM gmi.saved_event_web_metadata_internal(p_owner,s.source_request_id)
       OR encode(sha256(gmi.news_binding_canonical(v#>'{artifact,records}',0)),'hex')
           IS DISTINCT FROM info#>>'{prior,records_sha256}'
    THEN RAISE EXCEPTION 'Saved review publication differs from its settled evidence.'; END IF;
    IF s.payload_sha256 IS NOT NULL THEN
        IF s.payload_sha256=h AND s.payload=p_payload THEN RETURN h; END IF;
        RAISE EXCEPTION 'Saved review version is immutable.';
    END IF;
    UPDATE gmi.saved_event_reviews SET published_at=clock_timestamp(),payload=p_payload,payload_sha256=h WHERE operation_id=p_operation;
    RETURN h;
END;$f$;
"""
)
