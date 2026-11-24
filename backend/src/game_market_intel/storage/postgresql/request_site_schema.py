"""Private per-request origin claims and a fenced receipt for the saved original."""

# ruff: noqa: E501
CONTRACT = "gml-security-v71-request-site-refresh"
REVISION = "r6of0102"
TABLE = "request_site_checks"
COMMAND = "request_site_check(uuid,uuid,text,bytea,text,bytea)"
TABLE_SQL = """
CREATE TABLE gmi.request_site_checks (
    owner_user_id uuid NOT NULL, attempt_id uuid NOT NULL,
    binding jsonb NOT NULL CHECK (jsonb_typeof(binding)='object'),
    worker_id uuid NOT NULL, fence bigint NOT NULL CHECK (fence>0),
    state text NOT NULL CHECK(state IN ('robots_claimed','robots_allowed','page_claimed','omitted','verified')),
    changed_at timestamptz NOT NULL, reason text, receipt bytea, receipt_sha256 text,
    PRIMARY KEY(owner_user_id,attempt_id),
    FOREIGN KEY(owner_user_id,attempt_id) REFERENCES gmi.daily_product_attempts(owner_user_id,attempt_id),
    CHECK ((state='omitted')=(reason IS NOT NULL)),
    CHECK (reason IS NULL OR reason IN ('prior_dispatch_unconfirmed','permission','observation_expired',
        'address','certificate','target','status','media_type','encoding','size','timeout','transport','robots','subject','source_busy')),
    CHECK ((state='verified')=(receipt IS NOT NULL) AND (state='verified')=(receipt_sha256 IS NOT NULL)),
    CHECK (octet_length(receipt) BETWEEN 1 AND 16384 AND receipt_sha256=encode(sha256(receipt),'hex'))
)
"""

COMMAND_SQL = """
CREATE FUNCTION gmi.request_site_check(p_owner uuid,p_attempt uuid,p_action text,p_binding bytea,p_reason text,p_receipt bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $origin$
DECLARE j gmi.product_jobs%ROWTYPE; saved gmi.request_site_checks%ROWTYPE; stamp timestamptz;
    root_bytes bytea; root jsonb; parent jsonb; plan_sha text; policy jsonb; web jsonb;
    b jsonb; d jsonb; s jsonb; src jsonb; uses jsonb; cert jsonb; proof jsonb; ref jsonb;
    target text; stream text; row_count integer; site jsonb; rights jsonb; page jsonb; k text;
    checkpoint bytea;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_action IS NULL OR
        p_action NOT IN ('capture','state','claim_robots','allow_robots','claim_page','omit','verify')
        OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
        OR NULLIF(current_setting('app.product_job_worker',true),'') IS NULL
        OR (p_action='capture') IS DISTINCT FROM (p_binding IS NULL)
        OR (p_action='omit') IS DISTINCT FROM (p_reason IS NOT NULL)
        OR (p_action='verify') IS DISTINCT FROM (p_receipt IS NOT NULL)
        OR octet_length(p_binding)>16384 OR octet_length(p_receipt)>16384
    THEN RAISE EXCEPTION 'Unbound official site request.'; END IF;
    checkpoint:=gmi.read_product_job_checkpoint(p_owner,p_attempt);
    SELECT * INTO STRICT j FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_attempt FOR UPDATE;
    IF checkpoint IS NULL OR gmi.require_product_job_source_phase(j,'research') IS DISTINCT FROM true
       OR j.report_id IS NOT NULL OR (convert_from(checkpoint,'UTF8')::jsonb)#>>'{current,phase}' IS DISTINCT FROM 'research'
    THEN RAISE EXCEPTION 'Inactive official site checkpoint.'; END IF;
    stamp:=clock_timestamp();
    SELECT a.state,e.sha256,p.policy,art.content INTO STRICT parent,plan_sha,policy,root_bytes
      FROM gmi.automatic_research_plans e
      JOIN gmi.uniform_research_control ctl ON ctl.singleton=1 AND ctl.enabled AND ctl.revision=e.policy_revision
      JOIN gmi.uniform_research_policies p ON p.revision=ctl.revision AND p.policy=e.plan->'policy'
      JOIN gmi.daily_product_attempts a USING(owner_user_id,attempt_id)
      JOIN gmi.daily_product_operations o USING(owner_user_id,attempt_id)
      JOIN gmi.automatic_reports r ON r.owner_user_id=p_owner AND r.report_id=a.state#>>'{original,report_id}'
        AND r.safe_operation_metadata->>'run_id'=o.operation_id::text AND r.lifecycle_state='active'
        AND r.report_family='joint_game_evidence'
      JOIN gmi.automatic_report_artifacts art ON art.owner_user_id=p_owner AND art.report_id=r.report_id
        AND art.artifact_kind='json' AND art.sha256=a.state#>>'{original,content_sha256}' AND art.sha256=encode(sha256(art.content),'hex')
      WHERE e.owner_user_id=p_owner AND e.attempt_id=p_attempt AND o.kind='research'
        AND e.request_sha256=j.request_sha256 AND e.sha256=encode(sha256(e.content),'hex')
        AND a.state->>'request_sha256'=j.request_sha256 AND a.state->>'closed_at' IS NULL
        AND a.state->>'result' IS NULL AND e.plan->>'version'='automatic-research-plan-v7'
        AND e.plan=convert_from(e.content,'UTF8')::jsonb AND p.sha256=encode(sha256(p.content),'hex')
        AND p.policy=convert_from(p.content,'UTF8')::jsonb
        AND (p.policy->>'starts_at')::timestamptz<=stamp
        AND (p.policy->>'expires_at' IS NULL OR (p.policy->>'expires_at')::timestamptz>stamp);
    web:=policy->'official_web'; page:=web->'page_permission';
    IF web->>'host_sources' IS DISTINCT FROM 'verified-official-sites-v3'
        OR jsonb_typeof(web->'origin_refresh') IS DISTINCT FROM 'array'
        OR jsonb_array_length(web->'origin_refresh') NOT BETWEEN 1 AND 32
        OR octet_length(root_bytes) NOT BETWEEN 1 AND 1048576
    THEN RAISE EXCEPTION 'No admitted official site refresh.'; END IF;
    IF p_action='capture' THEN
        RETURN jsonb_build_object('original',encode(root_bytes,'hex'),'plan_sha256',plan_sha,'at',stamp);
    END IF;
    b:=convert_from(p_binding,'UTF8')::jsonb; d:=b->'declaration'; stream:=d->>'identity_stream';
    IF p_binding IS DISTINCT FROM gmi.news_binding_canonical(b,0)
        OR b->>'owner_user_id' IS DISTINCT FROM p_owner::text OR b->>'attempt_id' IS DISTINCT FROM p_attempt::text
        OR b->>'plan_sha256' IS DISTINCT FROM plan_sha OR b->>'request_sha256' IS DISTINCT FROM j.request_sha256
        OR b->>'original_sha256' IS DISTINCT FROM parent#>>'{original,content_sha256}'
        OR b->>'report_id' IS DISTINCT FROM parent#>>'{original,report_id}'
        OR b->>'operation_id' IS NULL OR (b->>'operation_id')::uuid IS NULL
        OR COALESCE(stream,'') NOT IN ('steam_store','wikidata','igdb')
        OR COALESCE(d->>'declared_url','') NOT LIKE 'http://%'
    THEN RAISE EXCEPTION 'Official site claim differs from its request.'; END IF;
    SELECT * INTO saved FROM gmi.request_site_checks WHERE owner_user_id=p_owner AND attempt_id=p_attempt FOR UPDATE;
    IF saved.state IS NOT NULL AND saved.binding IS DISTINCT FROM b THEN RAISE EXCEPTION 'Other site already selected.'; END IF;
    IF p_action='state' THEN RETURN jsonb_build_object('state',saved.state); END IF;
    IF p_action='omit' THEN
        UPDATE gmi.request_site_checks SET state='omitted',reason=p_reason,changed_at=stamp,worker_id=j.worker_id,fence=j.fence
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND binding=b AND state IN ('robots_claimed','robots_allowed','page_claimed')
          AND ((worker_id=j.worker_id AND fence=j.fence AND p_reason<>'prior_dispatch_unconfirmed')
            OR (fence<j.fence AND p_reason='prior_dispatch_unconfirmed'));
        GET DIAGNOSTICS row_count=ROW_COUNT;
        RETURN jsonb_build_object('changed',row_count=1);
    END IF;
    root:=convert_from(root_bytes,'UTF8')::jsonb;
    s:=root#>'{descriptor,scope}';
    src:=(SELECT v FROM jsonb_array_elements(root#>'{report,source_records}') v WHERE v->>'stream'=stream);
    uses:=(SELECT v FROM jsonb_array_elements(s->'use_versions') v WHERE v->>'stream'=stream);
    IF src->>'source_id' IS DISTINCT FROM b->>'source_id' OR src->>'content_sha256' IS DISTINCT FROM d->>'source_sha256'
       OR src->>'provider_source_id' IS DISTINCT FROM d->>'provider_source_id'
       OR (src->>'retrieved_at')::timestamptz IS DISTINCT FROM (d->>'observed_at')::timestamptz
       OR src->'synthetic' IS DISTINCT FROM d->'synthetic' OR src IS NULL
       OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(s->'bindings') v WHERE v->>'stream'=stream AND v->>'provider_id'=src->>'provider_source_id')
       OR COALESCE(s#>'{edition_base,inherited_streams}' ? stream,false)
       OR uses->'storage' IS DISTINCT FROM 'true'::jsonb
       OR (uses->>'retention_until')::timestamptz<=stamp+interval '240 seconds'
    THEN RAISE EXCEPTION 'Unlicensed source or mismatched subject.'; END IF;
    IF stream='wikidata' THEN
        SELECT jsonb_build_object('url',v,'locator','/official_websites/'||(i-1)::text) INTO ref
        FROM jsonb_array_elements(root#>'{wikidata_projection,official_websites}') WITH ORDINALITY l(v,i)
        WHERE '/official_websites/'||(i-1)::text=b->>'locator';
    ELSE
        SELECT v INTO ref FROM jsonb_array_elements(root->'official_site_records') rec
        CROSS JOIN LATERAL jsonb_array_elements(rec->'values') v
        WHERE rec->>'stream'=stream AND rec->>'provider_source_id'=src->>'provider_source_id'
          AND rec->>'source_id'=b->>'source_id' AND v->>'locator'=b->>'locator';
    END IF;
    IF ref IS NULL OR ref->>'url' IS DISTINCT FROM d->>'declared_url' THEN RAISE EXCEPTION 'Declaration locator differs.'; END IF;
    target:='https://'||substr(d->>'declared_url',8);
    IF substr(target,9) ~ '^[^/?]+([?].*)?$' THEN
        target:='https://'||split_part(substr(target,9),'?',1)||'/'||substr(target,9+length(split_part(substr(target,9),'?',1)));
    END IF;
    site:=(SELECT item FROM jsonb_array_elements(web->'origin_refresh') item
        WHERE item#>>'{subject,final_url}'=target AND item#>>'{subject,identity_stream}'=stream
          AND item#>>'{subject,provider_source_id}'=d->>'provider_source_id');
    rights:=site#>'{site_grant,permission}';
    IF site IS NULL OR gmi.official_web_host_from_url(target) IS DISTINCT FROM site#>>'{site_grant,host}'
        OR d->'synthetic' IS DISTINCT FROM site#>'{subject,synthetic}'
        OR d->'synthetic' IS DISTINCT FROM rights->'synthetic' OR d->'synthetic' IS DISTINCT FROM page->'synthetic'
        OR ((page->>'model_metrics')::boolean AND NOT (rights->>'model_metrics')::boolean)
        OR (rights->>'retention_until' IS NOT NULL AND
          (page->>'retention_until' IS NULL OR (page->>'retention_until')::timestamptz>(rights->>'retention_until')::timestamptz))
        OR EXISTS(SELECT 1 FROM (VALUES(rights),(page)) AS grants(value)
          WHERE (value @> '{"collection":true,"storage":true,"model_text":true,"display":true,"export":true}'::jsonb) IS DISTINCT FROM true
            OR (value->>'expires_at')::timestamptz<=stamp+interval '240 seconds'
            OR (value->>'retention_until')::timestamptz<=stamp+interval '240 seconds')
    THEN RAISE EXCEPTION 'Official site use rights unavailable.'; END IF;
    IF p_action='claim_robots' THEN
        INSERT INTO gmi.request_site_checks(owner_user_id,attempt_id,binding,worker_id,fence,state,changed_at)
        VALUES(p_owner,p_attempt,b,j.worker_id,j.fence,'robots_claimed',stamp) ON CONFLICT DO NOTHING;
    ELSIF p_action='allow_robots' THEN
        UPDATE gmi.request_site_checks SET state='robots_allowed',changed_at=stamp WHERE owner_user_id=p_owner AND attempt_id=p_attempt
        AND binding=b AND state='robots_claimed' AND worker_id=j.worker_id AND fence=j.fence;
    ELSIF p_action='claim_page' THEN
        UPDATE gmi.request_site_checks SET state='page_claimed',changed_at=stamp,worker_id=j.worker_id,fence=j.fence
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND binding=b AND state='robots_allowed'
          AND (fence<j.fence OR (fence=j.fence AND worker_id=j.worker_id));
    ELSE
        proof:=convert_from(p_receipt,'UTF8')::jsonb; cert:=proof->'verification';
        IF p_receipt IS DISTINCT FROM gmi.news_binding_canonical(proof,0) OR proof->'binding' IS DISTINCT FROM b
          OR cert->>'final_url' IS DISTINCT FROM target OR cert->>'declared_url' IS DISTINCT FROM d->>'declared_url'
          OR cert->>'identity_stream' IS DISTINCT FROM stream OR cert->>'provider_source_id' IS DISTINCT FROM d->>'provider_source_id'
          OR cert->>'page_sha256' IS DISTINCT FROM site#>>'{subject,page_sha256}'
          OR cert->>'site_permission_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(site->'site_grant',0)),'hex')
          OR cert->>'subject_evidence_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(jsonb_build_object('declaration',d,'review',site->'subject'),0)),'hex')
          OR NOT ((cert->>'checked_at')::timestamptz BETWEEN saved.changed_at AND stamp AND
              (cert->>'valid_until')::timestamptz>stamp+interval '240 seconds'
              AND (cert->>'valid_until')::timestamptz<=j.execution_deadline)
        THEN RAISE EXCEPTION 'Official site receipt differs from authorized observation.'; END IF;
        PERFORM gmi.official_web_policy_reservations((web-'origin_refresh')||jsonb_build_object('origin_verifications',jsonb_build_array(cert)));
        UPDATE gmi.request_site_checks SET state='verified',receipt=p_receipt,receipt_sha256=encode(sha256(p_receipt),'hex'),changed_at=stamp
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND binding=b AND state='page_claimed' AND worker_id=j.worker_id AND fence=j.fence;
    END IF;
    GET DIAGNOSTICS row_count=ROW_COUNT;
    RETURN jsonb_build_object('changed',row_count=1);
END;
$origin$;
"""
