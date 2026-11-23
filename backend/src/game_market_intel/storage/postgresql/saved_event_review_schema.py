"""One operator grant, one independent paid review and one immutable reader version."""

# Fixed definitions. Bind values only at the restricted entry points.
# ruff: noqa: E501

DDL = """
CREATE TABLE gmi.saved_event_reviews (
    singleton integer PRIMARY KEY CHECK(singleton=1),
    operation_id uuid UNIQUE NOT NULL,
    owner_user_id uuid NOT NULL,
    report_id text NOT NULL,
    source_request_id uuid NOT NULL,
    source_run_id uuid NOT NULL,
    grant_data jsonb NOT NULL,
    policy_sha256 text NOT NULL CHECK(policy_sha256 ~ '^[0-9a-f]{64}$'),
    policy jsonb NOT NULL,
    granted_at timestamptz NOT NULL CHECK(isfinite(granted_at)),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline) AND deadline>granted_at
        AND deadline<=granted_at+interval '3 hours'),
    revoked_at timestamptz,
    registered_at timestamptz,
    registered_session uuid,
    request_binding jsonb,
    invoked_at timestamptz,
    observation jsonb,
    output_sha256 text CHECK(output_sha256 ~ '^[0-9a-f]{64}$'),
    abandonment jsonb,
    billing jsonb CHECK(octet_length(billing::text)<=2048),
    actual_units bigint CHECK(actual_units IS NULL OR actual_units BETWEEN 0 AND 242788000),
    settled_at timestamptz,
    published_at timestamptz,
    payload bytea CHECK(octet_length(payload) BETWEEN 1 AND 2097152),
    payload_sha256 text CHECK(payload_sha256 ~ '^[0-9a-f]{64}$'),
    CHECK(operation_id<>source_request_id AND operation_id<>'00000000-0000-0000-0000-000000000000'),
    CHECK((request_binding IS NULL)=(registered_at IS NULL)),
    CHECK((registered_at IS NULL)=(registered_session IS NULL)),
    CHECK(invoked_at IS NULL OR registered_at IS NOT NULL),
    CHECK(observation IS NULL OR registered_at IS NOT NULL),
    CHECK((actual_units IS NULL)=(settled_at IS NULL) AND (actual_units IS NULL)=(billing IS NULL)),
    CHECK(settled_at IS NULL OR observation IS NOT NULL),
    CHECK((published_at IS NULL)=(payload_sha256 IS NULL)),
    CHECK(payload IS NULL OR (published_at IS NOT NULL AND settled_at IS NOT NULL
        AND payload_sha256=encode(sha256(payload),'hex')))
);
ALTER TABLE gmi.saved_event_reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.saved_event_reviews FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.saved_event_reviews FROM PUBLIC;
GRANT SELECT,INSERT,UPDATE ON gmi.saved_event_reviews TO gmi_auth_function_owner;
CREATE POLICY saved_review_internal ON gmi.saved_event_reviews
    TO gmi_auth_function_owner USING(true) WITH CHECK(true);
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_saved_event_review(p_grant jsonb,p_policy text,p_deadline timestamptz)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE n gmi.news_collection_runs%ROWTYPE; old gmi.news_model_operations%ROWTYPE;
    e gmi.model_executions%ROWTYPE; owner uuid; op uuid; report text; attempt uuid;
    stamp timestamptz:=clock_timestamp(); cost jsonb;
BEGIN
    IF jsonb_typeof(p_grant) IS DISTINCT FROM 'object' OR octet_length(p_grant::text)>4096
       OR (SELECT array_agg(k ORDER BY k COLLATE "C") FROM jsonb_object_keys(p_grant) k) IS DISTINCT FROM
        ARRAY['candidate_count','draft_request_sha256','draft_response_id','expected_request_sha256','operation_id','original_sha256',
            'owner_user_id','prior_binding_sha256','report_id','review_manifest_sha256','review_text_sha256','source_request_id']
       OR EXISTS(SELECT 1 FROM jsonb_each_text(p_grant) fields(k,v) WHERE v IS NULL
            OR (k LIKE '%sha256' AND v !~ '^[0-9a-f]{64}$'))
       OR p_grant->'candidate_count' IS DISTINCT FROM '20'::jsonb
       OR p_policy IS NULL OR p_policy !~ '^[0-9a-f]{64}$' OR NOT isfinite(p_deadline)
       OR p_deadline IS NULL OR p_deadline<=stamp OR p_deadline>stamp+interval '3 hours'
    THEN RAISE EXCEPTION 'Invalid supplemental review grant.'; END IF;
    owner:=(p_grant->>'owner_user_id')::uuid; op:=(p_grant->>'operation_id')::uuid;
    report:=p_grant->>'report_id'; attempt:=(p_grant->>'source_request_id')::uuid;
    SELECT * INTO n FROM gmi.news_collection_runs WHERE owner_user_id=owner AND attempt_id=attempt
        AND report_id=report AND original_sha256=p_grant->>'original_sha256' AND state='known';
    SELECT * INTO old FROM gmi.news_model_operations WHERE owner_user_id=owner
        AND attempt_id=attempt AND run_id=n.run_id AND binding_sha256=p_grant->>'prior_binding_sha256'
        AND closed AND slot_released AND extraction_state='settled' AND synthesis_state='settled';
    SELECT * INTO e FROM gmi.model_executions WHERE kind='news' AND stage='extraction'
        AND operation_id=old.operation_id AND owner_user_id=owner AND remote_status='completed';
    SELECT p.policy#>'{news,cost}' INTO cost FROM gmi.uniform_research_policies p
        JOIN gmi.uniform_research_control u USING(revision) WHERE u.enabled AND p.sha256=p_policy;
    IF n.run_id IS NULL OR old.operation_id IS NULL OR op=old.operation_id
       OR e.response_id IS DISTINCT FROM p_grant->>'draft_response_id'
       OR e.binding->>'request_sha256' IS DISTINCT FROM p_grant->>'draft_request_sha256'
       OR NOT EXISTS(SELECT 1 FROM gmi.model_executions WHERE kind='news' AND stage='synthesis'
           AND operation_id=old.operation_id AND owner_user_id=owner AND remote_status='incomplete')
       OR NOT EXISTS(SELECT 1 FROM gmi.product_jobs WHERE owner_user_id=owner AND request_id=attempt
           AND report_id=report AND state='partial' AND closed_at IS NOT NULL)
       OR EXISTS(SELECT 1 FROM gmi.saved_news_outcomes WHERE owner_user_id=owner AND report_id=report)
       OR cost->>'model' IS DISTINCT FROM 'gpt-6-luna' OR cost->'synthesis_output' IS DISTINCT FROM '16384'::jsonb
       OR (cost-'synthesis_output') IS DISTINCT FROM (old.policy-'synthesis_output')
       OR (cost->>'input_ceiling')::bigint*(cost->>'input_rate')::bigint
            +16384*(cost->>'output_rate')::bigint IS DISTINCT FROM 242788000
    THEN RAISE EXCEPTION 'Supplemental review origin is unavailable.'; END IF;
    INSERT INTO gmi.saved_event_reviews(singleton,operation_id,owner_user_id,report_id,source_request_id,
        source_run_id,grant_data,policy_sha256,policy,granted_at,deadline)
        VALUES(1,op,owner,report,attempt,n.run_id,p_grant,p_policy,cost,stamp,p_deadline)
        ON CONFLICT(singleton) DO NOTHING;
    IF NOT EXISTS(SELECT 1 FROM gmi.saved_event_reviews WHERE singleton=1
        AND grant_data=p_grant AND policy_sha256=p_policy AND deadline=p_deadline)
    THEN RAISE EXCEPTION 'A different supplemental grant already exists.'; END IF;
    RETURN op;
END;
$f$;
"""

REVOKE_GRANT = """
CREATE FUNCTION gmi.revoke_saved_event_review(p_operation uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
BEGIN
    UPDATE gmi.saved_event_reviews SET revoked_at=clock_timestamp()
        WHERE operation_id=p_operation AND revoked_at IS NULL;
    RETURN FOUND;
END;$f$;
"""

# Capture enough to validate old source custody in Python, without returning old
# sessions, credentials, other owners, model outputs or raw upstream pages.
READ_INPUT = """
CREATE FUNCTION gmi.read_saved_event_review_input(p_owner uuid,p_report text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE s gmi.saved_event_reviews%ROWTYPE; original_sha text; old jsonb; pages jsonb; attempt jsonb;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_saved_read_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Saved review read unavailable.'; END IF;
    SELECT * INTO s FROM gmi.saved_event_reviews WHERE owner_user_id=p_owner AND report_id=p_report;
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT a.sha256 INTO original_sha FROM gmi.automatic_reports r JOIN gmi.automatic_report_artifacts a
        USING(owner_user_id,report_id) WHERE r.owner_user_id=p_owner AND r.report_id=p_report
        AND r.lifecycle_state='active' AND a.artifact_kind='json' AND a.sha256=encode(sha256(a.content),'hex');
    IF original_sha IS DISTINCT FROM s.grant_data->>'original_sha256' THEN RETURN NULL; END IF;
    SELECT binding INTO STRICT old FROM gmi.news_model_operations WHERE owner_user_id=p_owner
        AND attempt_id=s.source_request_id AND run_id=s.source_run_id
        AND binding_sha256=s.grant_data->>'prior_binding_sha256'
        AND encode(sha256(binding_content),'hex')=binding_sha256 AND closed;
    SELECT state INTO STRICT attempt FROM gmi.daily_product_attempts WHERE owner_user_id=p_owner
        AND attempt_id=s.source_request_id AND state->>'closed_at' IS NOT NULL;
    SELECT COALESCE(jsonb_agg(record ORDER BY
        CASE record#>>'{binding,request,version}' WHEN 'official-web-search-v1' THEN 0 ELSE 1 END,
        operation_id),'[]'::jsonb) INTO pages
        FROM gmi.official_web_collection_records WHERE owner_user_id=p_owner AND attempt_id=s.source_request_id;
    RETURN jsonb_build_object('grant',s.grant_data,'run_id',s.source_run_id,
        'prior',old,'policy_sha256',s.policy_sha256,'policy',s.policy,'web',pages,
        'original_attempt',attempt,'deadline',s.deadline,'revoked_at',s.revoked_at,
        'request',s.request_binding,'registered_at',s.registered_at,
        'invoked_at',s.invoked_at,'receipt',s.observation,
        'output_sha256',s.output_sha256,'abandonment',s.abandonment,
        'actual_units',s.actual_units,'billing',s.billing,'published_sha256',s.payload_sha256);
END;$f$;
"""

READ_STATUS = """
CREATE FUNCTION gmi.read_saved_event_review_status(p_owner uuid,p_report text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
BEGIN
    IF p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_saved_read_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Saved review status unavailable.'; END IF;
    RETURN (SELECT CASE WHEN s.payload IS NOT NULL THEN 'published'
        WHEN s.revoked_at IS NOT NULL OR s.abandonment IS NOT NULL OR s.deadline<=clock_timestamp() THEN 'closed'
        WHEN s.actual_units IS NOT NULL AND (s.output_sha256 IS NULL OR s.observation->>'status'<>'completed') THEN 'closed'
        WHEN s.actual_units IS NOT NULL THEN 'settled'
        WHEN s.registered_at IS NOT NULL THEN 'registered' ELSE 'available' END
        FROM gmi.saved_event_reviews s JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
        WHERE s.owner_user_id=p_owner AND s.report_id=p_report AND r.lifecycle_state='active');
END;$f$;
"""

READ_VERSION = """
CREATE FUNCTION gmi.read_saved_event_review_version(p_owner uuid,p_report text)
RETURNS bytea
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_saved_read_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Saved review read unavailable.'; END IF;
    RETURN (SELECT s.payload FROM gmi.saved_event_reviews s JOIN gmi.automatic_reports r
        USING(owner_user_id,report_id) JOIN gmi.automatic_report_artifacts a USING(owner_user_id,report_id)
        WHERE s.owner_user_id=p_owner AND s.report_id=p_report AND r.lifecycle_state='active'
          AND a.artifact_kind='json' AND a.sha256=s.grant_data->>'original_sha256'
          AND s.payload_sha256=encode(sha256(s.payload),'hex') AND s.actual_units IS NOT NULL);
END;$f$;
"""
