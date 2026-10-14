"""Atomic finite append after target cleanup; no re-registration or lease renewal."""

from game_market_intel.sources.igdb_competitive_profile import COMPETITIVE_FIELDS

# Reviewed PostgreSQL literals. The field list is a code-owned query constant.
# ruff: noqa: E501
SIGNATURE = (
    "append_automatic_candidates(uuid,uuid,text,bytea,jsonb,jsonb,bytea,bytea,bytea[])"
)
APPEND = """
CREATE FUNCTION gmi.append_automatic_candidates(p_owner uuid,p_run uuid,p_target text,
    p_content bytea,p_prior jsonb,p_rows jsonb,p_discovery bytea,p_source bytea,p_requests bytea[])
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $automatic_candidate_append$
DECLARE target gmi.automatic_collection_targets%ROWTYPE;
    execution gmi.automatic_research_plans%ROWTYPE; item gmi.competition_collection_runs%ROWTYPE;
    prior gmi.automatic_collection_candidates%ROWTYPE;
    binding jsonb; plan jsonb; policy jsonb; discovery jsonb; content jsonb; profile jsonb;
    profiles jsonb; limits jsonb; source_hash text; ids text[]; actual_ids text[];
    original_hash text; request jsonb; request_bytes bytea; pos integer;
    stamp timestamptz; retained_until timestamptz; request_hashes text[]; frozen_profiles integer;
BEGIN
    IF p_owner IS NULL OR p_run IS NULL OR p_target IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 32768
       OR p_prior IS NULL OR p_rows IS NULL
       OR octet_length(p_prior::text)>32768 OR octet_length(p_rows::text)>32768
       OR (p_discovery IS NULL) IS DISTINCT FROM (p_source IS NULL)
       OR (p_discovery IS NOT NULL AND octet_length(p_discovery) NOT BETWEEN 1 AND 98304)
       OR (p_source IS NOT NULL AND octet_length(p_source) NOT BETWEEN 1 AND 65536)
       OR p_requests IS NULL OR cardinality(p_requests)>6
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Automatic append identity unavailable.'; END IF;
    SELECT * INTO target FROM gmi.automatic_collection_targets
        WHERE owner_user_id=p_owner AND run_id=p_run AND sha256=p_target;
    SELECT * INTO item FROM gmi.competition_collection_runs
        WHERE owner_user_id=p_owner AND run_id=p_run FOR UPDATE;
    IF target.run_id IS NULL OR item.run_id IS NULL THEN
        RAISE EXCEPTION 'Automatic append target unavailable.'; END IF;
    -- Inspect retains exact owner/session/credential/product binding, including recovery.
    PERFORM gmi.competition_collection_command(p_owner,item.report_id,p_run,'inspect',
        NULL,item.binding_sha256,item.plan,NULL);
    SELECT * INTO prior FROM gmi.automatic_collection_candidates
        WHERE owner_user_id=p_owner AND run_id=p_run;
    source_hash:=CASE WHEN p_source IS NULL THEN NULL ELSE encode(sha256(p_source),'hex') END;
    SELECT COALESCE(array_agg(encode(sha256(value),'hex') ORDER BY n),ARRAY[]::text[]) INTO request_hashes
        FROM unnest(p_requests) WITH ORDINALITY AS requests(value,n);
    IF prior.run_id IS NOT NULL THEN
        IF prior.parent_sha256 IS DISTINCT FROM p_target OR prior.content IS DISTINCT FROM p_content
           OR prior.prior_receipts IS DISTINCT FROM p_prior OR prior.receipts IS DISTINCT FROM p_rows
           OR prior.discovery_sha256 IS DISTINCT FROM source_hash
           OR prior.discovery_bytes_sha256 IS DISTINCT FROM encode(sha256(p_discovery),'hex')
           OR prior.request_hashes IS DISTINCT FROM request_hashes
        THEN RAISE EXCEPTION 'Automatic append replay differs.'; END IF;
        RETURN gmi.read_automatic_collection_phase(p_owner,p_run,p_target);
    END IF;
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=target.attempt_id;
    policy:=execution.plan->'policy'; stamp:=greatest(clock_timestamp(),item.updated_at);
    SELECT (state#>>'{execution_budget,profiles}')::integer INTO frozen_profiles
        FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=target.attempt_id;
    IF execution.attempt_id IS NULL OR item.state<>'collecting'
       OR item.binding_sha256<>target.sha256 OR item.plan<>target.binding->'plan'
       OR item.collection_receipts IS DISTINCT FROM p_prior OR stamp>=item.source_deadline_at
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR gmi.automatic_collection_allowed(p_owner,target.attempt_id,p_run,item.plan) IS DISTINCT FROM true
       OR gmi.daily_product_operation(p_owner,target.attempt_id,execution.request_sha256,'strategy',p_run,false) IS DISTINCT FROM true
       OR EXISTS(SELECT 1 FROM gmi.source_turns WHERE owner_user_id=p_owner
           AND operation_id=p_run AND state IN ('waiting','running'))
    THEN RAISE EXCEPTION 'Automatic append authority unavailable.'; END IF;
    SELECT a.sha256 INTO original_hash FROM gmi.automatic_report_artifacts a
        JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
        WHERE a.owner_user_id=p_owner AND a.report_id=item.report_id
            AND a.artifact_kind='json' AND r.lifecycle_state='active'
            AND a.sha256=encode(sha256(a.content),'hex') FOR UPDATE OF r;
    IF original_hash IS DISTINCT FROM item.original_sha256
       OR gmi.competition_receipts_unresolved(p_prior)
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_prior) WHERE
           CASE WHEN value#>>'{call,stage}'='history' THEN value->>'state'<>'reserved'
           ELSE value->>'state' NOT IN ('settled','released') END)
    THEN RAISE EXCEPTION 'Automatic append prior state unavailable.'; END IF;
    binding:=convert_from(p_content,'UTF8')::jsonb; plan:=binding->'plan';
    profiles:=item.plan->'profiles'; limits:=target.binding->'limitations';
    IF p_discovery IS NOT NULL THEN
        discovery:=convert_from(p_discovery,'UTF8')::jsonb;
        content:=convert_from(p_source,'UTF8')::jsonb;
        IF discovery->>'version' IS DISTINCT FROM 'strategic-igdb-snapshot-v1'
           OR discovery-ARRAY['version','content','use','content_sha256']<>'{}'::jsonb
           OR ((discovery->'content')-ARRAY['retrieved_at','provider_updated_at'])
                IS DISTINCT FROM (content-ARRAY['retrieved_at','provider_updated_at'])
           OR (discovery#>>'{content,retrieved_at}')::timestamptz
                IS DISTINCT FROM (content->>'retrieved_at')::timestamptz
           OR (discovery#>>'{content,provider_updated_at}')::timestamptz
                IS DISTINCT FROM (content->>'provider_updated_at')::timestamptz
           OR discovery->>'content_sha256' IS DISTINCT FROM source_hash
           OR jsonb_array_length(profiles)<>1 OR discovery->'use' IS DISTINCT FROM profiles->0
           OR content#>>'{profile,source_game_id}' IS DISTINCT FROM profiles->0->>'igdb_id'
           OR content->>'schema_version' IS DISTINCT FROM 'igdb_competitive_profile_v1'
           OR (content->>'retrieved_at')::timestamptz NOT BETWEEN item.created_at AND stamp
           OR COALESCE(content->>'retrieved_at','')=''
           OR jsonb_typeof(content->'candidates') IS DISTINCT FROM 'array'
        THEN RAISE EXCEPTION 'Automatic append discovery differs.'; END IF;
        IF jsonb_array_length(content->'candidates')>20
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(content->'candidates')
               WHERE jsonb_typeof(value->'igdb_id') IS DISTINCT FROM 'number'
                   OR COALESCE(value->>'igdb_id','') !~ '^[1-9][0-9]{0,9}$'
                   OR value->>'igdb_id'=profiles->0->>'igdb_id')
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(content->'candidates')
               GROUP BY value->>'igdb_id' HAVING count(*)>1)
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_prior)
               WHERE value#>>'{call,stage}'<>'history' AND
                   (value->>'state'<>'settled' OR value#>'{observation,status_code}'<>'200'::jsonb
                    OR value#>'{observation,body_complete}'<>'true'::jsonb))
        THEN RAISE EXCEPTION 'Automatic append discovery receipts unavailable.'; END IF;
        FOR profile IN SELECT value FROM jsonb_array_elements(content->'candidates')
            WITH ORDINALITY ORDER BY ordinality LIMIT (policy->>'maximum_comparisons')::integer LOOP
            profiles:=profiles || jsonb_build_array(((policy->'profile_permission')-'model_metrics')
                || jsonb_build_object('version','strategic-igdb-profile-use-v1',
                    'igdb_id',(profile->>'igdb_id')::integer));
        END LOOP;
        IF jsonb_array_length(content->'candidates')>(policy->>'maximum_comparisons')::integer THEN
            limits:=limits || '["Candidate acquisition stopped at the policy limit."]'::jsonb;
        END IF;
        retained_until:=(discovery#>>'{use,retention_until}')::timestamptz;
        IF retained_until<=stamp OR NOT isfinite(retained_until)
        THEN RAISE EXCEPTION 'Automatic append discovery expired.'; END IF;
    ELSIF jsonb_array_length(profiles)>0 THEN
        limits:=limits || '["Target discovery was unavailable; no candidates were added."]'::jsonb;
    END IF;
    IF binding IS DISTINCT FROM ((target.binding-ARRAY['phase','parent_sha256','discovery_sha256','plan','limitations'])
        || jsonb_build_object('phase','candidates','parent_sha256',p_target,
            'discovery_sha256',source_hash,'plan',plan,'limitations',limits))
       OR plan IS DISTINCT FROM ((item.plan-ARRAY['profiles','deadline_seconds'])
        || jsonb_build_object('profiles',profiles,'deadline_seconds',
            jsonb_array_length(profiles)*114+jsonb_array_length(item.plan->'histories')*102+510))
       OR frozen_profiles IS NULL OR jsonb_array_length(profiles)>frozen_profiles
    THEN RAISE EXCEPTION 'Automatic append derived plan differs.'; END IF;
    PERFORM gmi.validate_competition_plan(plan);
    PERFORM gmi.competition_receipts_validate(p_rows);
    SELECT array_agg(id ORDER BY position) INTO ids FROM (
        SELECT 'igdb-' || (p->>'igdb_id') || '-' || stage AS id,n*4+s AS position
            FROM jsonb_array_elements(profiles) WITH ORDINALITY AS ps(p,n)
            CROSS JOIN unnest(ARRAY['token','validate','games','revoke']) WITH ORDINALITY AS ss(stage,s)
        UNION ALL SELECT 'history-' || (n-1)::text,100+n
            FROM jsonb_array_elements(plan->'histories') WITH ORDINALITY AS hs(h,n)
    ) AS calls;
    SELECT array_agg(value#>>'{call,call_id}' ORDER BY ordinality) INTO actual_ids
        FROM jsonb_array_elements(p_rows) WITH ORDINALITY;
    IF ids IS DISTINCT FROM actual_ids
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_prior) old WHERE
           NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows) new WHERE new=old))
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows) new WHERE
           NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_prior) old
               WHERE old#>>'{call,call_id}'=new#>>'{call,call_id}') AND new->>'state'<>'reserved')
       OR cardinality(p_requests)<>jsonb_array_length(profiles)
    THEN RAISE EXCEPTION 'Automatic append inventory differs.'; END IF;
    pos:=0;
    FOREACH request_bytes IN ARRAY p_requests LOOP
        IF request_bytes IS NULL OR octet_length(request_bytes) NOT BETWEEN 1 AND 8192
        THEN RAISE EXCEPTION 'Automatic append request unavailable.'; END IF;
        profile:=profiles->pos; pos:=pos+1;
        request:=convert_from(request_bytes,'UTF8')::jsonb;
        IF request IS DISTINCT FROM jsonb_build_object('use',profile,'query',
            'where id = ' || (profile->>'igdb_id') || E';\nfields __COMPETITIVE_FIELDS__;\nlimit 1;')
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows)
               WHERE split_part(value#>>'{call,call_id}','-',2)=profile->>'igdb_id'
                 AND value#>>'{call,stage}'<>'history'
                 AND value#>>'{call,request_sha256}'<>encode(sha256(request_bytes),'hex'))
        THEN RAISE EXCEPTION 'Automatic append request binding differs.'; END IF;
    END LOOP;
    stamp:=greatest(clock_timestamp(),item.updated_at);
    IF stamp>=item.source_deadline_at
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR gmi.automatic_collection_allowed(p_owner,target.attempt_id,p_run,item.plan) IS DISTINCT FROM true
       OR EXISTS(SELECT 1 FROM (
            SELECT value FROM jsonb_array_elements(plan->'profiles')
            UNION ALL SELECT value->'use' FROM jsonb_array_elements(plan->'histories')
        ) grants WHERE (value->>'expires_at')::timestamptz<=stamp
            OR (value->>'retention_until')::timestamptz<=stamp)
    THEN RAISE EXCEPTION 'Automatic append authority expired.'; END IF;
    INSERT INTO gmi.automatic_collection_candidates VALUES(p_owner,p_run,p_target,p_content,
        encode(sha256(p_content),'hex'),binding,p_prior,p_rows,source_hash,
        encode(sha256(p_discovery),'hex'),request_hashes,stamp);
    IF p_discovery IS NOT NULL THEN
        INSERT INTO gmi.automatic_collection_discovery VALUES(p_owner,p_run,p_discovery,
            encode(sha256(p_discovery),'hex'),retained_until);
    END IF;
    UPDATE gmi.competition_collection_runs SET binding_sha256=encode(sha256(p_content),'hex'),
        plan=binding->'plan',collection_receipts=p_rows,updated_at=stamp,revision=revision+1
        WHERE run_id=p_run;
    INSERT INTO gmi.competition_collection_events
        SELECT owner_user_id,run_id,revision,'append_candidates',NULL,stamp,collection_receipts
            FROM gmi.competition_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run;
    RETURN gmi.read_automatic_collection_phase(p_owner,p_run,p_target);
END;
$automatic_candidate_append$;
""".replace("__COMPETITIVE_FIELDS__", COMPETITIVE_FIELDS.replace("'", "''"))
