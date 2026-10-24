"""Inactive atomic C projection publication and owned saved reads."""

from game_market_intel.storage.postgresql.news_collection_schema import PROJECTION

# Fixed reviewed SQL; no direct runtime table grant.
# ruff: noqa: E501
TABLE = "news_collection_projections"
PUBLISH_SIGNATURE = "publish_news_projection(uuid,uuid,text,integer,integer,bytea)"
READ_SIGNATURE = "read_news_projection(uuid,text,uuid,integer)"
DDL = """
CREATE TABLE gmi.news_collection_projections (
    owner_user_id uuid NOT NULL,
    run_id uuid NOT NULL,
    source_index integer NOT NULL CHECK(source_index BETWEEN 0 AND 5),
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 524288),
    sha256 text NOT NULL CHECK(sha256=encode(sha256(content),'hex')),
    snapshot_sha256 text NOT NULL CHECK(snapshot_sha256 ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL CHECK(isfinite(created_at)),
    PRIMARY KEY(owner_user_id,run_id,source_index),
    FOREIGN KEY(owner_user_id,run_id) REFERENCES gmi.news_collection_runs(owner_user_id,run_id)
);
ALTER TABLE gmi.news_collection_projections ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.news_collection_projections FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.news_collection_projections FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.news_collection_projections TO gmi_auth_function_owner;
CREATE POLICY news_internal ON gmi.news_collection_projections TO gmi_auth_function_owner
    USING(true) WITH CHECK(true);
"""
PUBLISH = (
    """
CREATE FUNCTION gmi.publish_news_projection(
    p_owner uuid,p_run uuid,p_binding text,p_revision integer,p_index integer,p_payload bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $news_publish$
DECLARE item gmi.news_collection_runs%ROWTYPE; initial gmi.news_collection_runs%ROWTYPE;
    saved gmi.news_collection_projections%ROWTYPE; snapshot jsonb; retained jsonb;
    source jsonb; receipt jsonb; stamp timestamptz; content bytea; outcome jsonb;
BEGIN
    IF p_owner IS NULL OR p_run IS NULL OR p_binding IS NULL OR p_revision IS NULL
       OR p_index IS NULL OR p_payload IS NULL OR octet_length(p_payload) NOT BETWEEN 1 AND 524288
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'News projection publication unavailable.'; END IF;
    SELECT * INTO initial FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run;
    IF initial.run_id IS NULL OR initial.binding_sha256 IS DISTINCT FROM p_binding
       OR gmi.require_automatic_news_binding(p_owner,initial.attempt_id,p_run,initial.binding_content) IS DISTINCT FROM true
       OR gmi.require_product_job_source(p_owner,p_run,'news') IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'News projection authority unavailable.'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run FOR UPDATE;
    IF item.binding_content IS DISTINCT FROM initial.binding_content OR item.state<>'collecting'
       OR item.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR item.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR item.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
       OR p_index<0 OR p_index>=jsonb_array_length(item.collection_receipts)
    THEN RAISE EXCEPTION 'News projection owner or session differs.'; END IF;
    stamp:=greatest(clock_timestamp(),item.updated_at);
    source:=item.binding#>ARRAY['plan','sources',p_index::text];
    snapshot:=convert_from(p_payload,'UTF8')::jsonb;
    IF p_payload IS DISTINCT FROM gmi.news_binding_canonical(snapshot,0)
    THEN RAISE EXCEPTION 'News projection requires exact canonical bytes.'; END IF;
    retained:=gmi.retain_news_projection(source,snapshot,stamp);
    content:=gmi.news_binding_canonical(retained,0);
    outcome:=jsonb_build_object('kind','projection','snapshot_sha256',retained->>'snapshot_sha256',
        'permitted_items',CASE WHEN source#>'{permission,model_text}'='true'::jsonb
            THEN jsonb_array_length(retained->'items') ELSE 0 END);
    receipt:=item.collection_receipts->p_index;
    SELECT * INTO saved FROM gmi.news_collection_projections
        WHERE owner_user_id=p_owner AND run_id=p_run AND source_index=p_index;
    IF saved.run_id IS NOT NULL THEN
        IF saved.content IS DISTINCT FROM content OR saved.sha256<>encode(sha256(content),'hex')
           OR receipt->'outcome' IS DISTINCT FROM outcome
           OR p_revision NOT IN (item.revision,item.revision-1)
        THEN RAISE EXCEPTION 'News projection replay differs.'; END IF;
        RETURN """
    + PROJECTION
    + """;
    END IF;
    IF item.revision<>p_revision OR item.revision>=128
       OR receipt->>'state' IS DISTINCT FROM 'settled' OR receipt->'outcome' IS DISTINCT FROM 'null'::jsonb
       OR receipt->>'source_sha256' IS DISTINCT FROM retained->>'source_sha256'
       OR receipt#>'{observation,status_code}' IS DISTINCT FROM '200'::jsonb
       OR receipt#>'{observation,body_complete}' IS DISTINCT FROM 'true'::jsonb
       OR receipt#>'{observation,received_bytes}' IS DISTINCT FROM retained->'response_bytes'
       OR receipt->'spent_usd_nano' IS DISTINCT FROM '0'::jsonb
    THEN RAISE EXCEPTION 'News projection requires exact settled observation.'; END IF;
    receipt:=receipt||jsonb_build_object('updated_at',stamp,'outcome',outcome);
    INSERT INTO gmi.news_collection_projections VALUES(
        p_owner,p_run,p_index,content,encode(sha256(content),'hex'),retained->>'snapshot_sha256',stamp);
    UPDATE gmi.news_collection_runs SET
        collection_receipts=jsonb_set(collection_receipts,ARRAY[p_index::text],receipt,false),
        revision=revision+1,updated_at=stamp WHERE run_id=p_run RETURNING * INTO item;
    INSERT INTO gmi.news_collection_events VALUES(
        p_owner,p_run,item.revision,'projection',p_index,stamp,item.collection_receipts,item.state);
    RETURN """
    + PROJECTION
    + """;
END;
$news_publish$;
"""
)
READ = """
CREATE FUNCTION gmi.read_news_projection(p_owner uuid,p_report text,p_run uuid,p_index integer)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $news_projection_read$
DECLARE run jsonb; saved gmi.news_collection_projections%ROWTYPE; value jsonb;
BEGIN
    run:=gmi.read_news_collection(p_owner,p_report,p_run);
    SELECT * INTO saved FROM gmi.news_collection_projections
        WHERE owner_user_id=p_owner AND run_id=p_run AND source_index=p_index;
    IF saved.run_id IS NULL OR saved.sha256 IS DISTINCT FROM encode(sha256(saved.content),'hex')
       OR run#>>ARRAY['collection_receipts',p_index::text,'outcome','snapshot_sha256'] IS DISTINCT FROM saved.snapshot_sha256
       OR (run#>>ARRAY['binding','plan','sources',p_index::text,'permission','retention_until'])::timestamptz<=clock_timestamp()
    THEN RAISE EXCEPTION 'Saved news projection unavailable.'; END IF;
    value:=convert_from(saved.content,'UTF8')::jsonb;
    IF value->>'snapshot_sha256' IS DISTINCT FROM saved.snapshot_sha256
       OR value->>'source_sha256' IS DISTINCT FROM run#>>ARRAY['collection_receipts',p_index::text,'source_sha256']
    THEN RAISE EXCEPTION 'Saved news projection seal differs.'; END IF;
    RETURN saved.content;
END;
$news_projection_read$;
"""
