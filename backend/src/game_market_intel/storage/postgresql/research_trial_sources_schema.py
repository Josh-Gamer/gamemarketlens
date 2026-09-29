"""Trial manifests share provider allowances across all chosen games."""

MANIFEST_COMMAND = """
CREATE FUNCTION gmi.research_trial_manifest(
    p_owner uuid,p_trial uuid,p_action text,p_document jsonb
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $trial_manifest$
DECLARE
    trial gmi.research_trials%ROWTYPE;
    source gmi.research_trial_sources%ROWTYPE;
    manifest gmi.joint_identity_manifests%ROWTYPE;
    scope jsonb;
    version jsonb;
    scope_hash text;
    identity uuid;
    revision_number bigint;
BEGIN
    IF p_owner IS NULL OR p_trial IS NULL
       OR p_owner IS DISTINCT FROM
          NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_action IS NULL OR p_action NOT IN ('prepare','read','permissions')
       OR jsonb_typeof(p_document) IS DISTINCT FROM 'object'
       OR octet_length(p_document::text)>65536 THEN
        RAISE EXCEPTION 'Trial identity unavailable.'; END IF;
    SELECT * INTO trial FROM gmi.research_trials
        WHERE trial_id=p_trial AND owner_user_id=p_owner FOR SHARE;
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true THEN
        RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    IF NOT FOUND OR trial.closed OR trial.starts_at IS NULL
       OR clock_timestamp()<trial.starts_at OR clock_timestamp()>=trial.ends_at THEN
        RETURN jsonb_build_object('outcome','unavailable'); END IF;
    IF p_action='permissions' THEN
        IF p_document<>'{}'::jsonb THEN
            RAISE EXCEPTION 'Trial permission request unavailable.'; END IF;
        RETURN jsonb_build_object('outcome','available',
            'use_versions',trial.use_versions,'retention_until',trial.retention_until,
            'providers',(SELECT jsonb_agg(provider ORDER BY provider)
                FROM gmi.research_trial_sources WHERE trial_id=p_trial));
    END IF;
    revision_number:=(p_document->>'revision')::bigint;
    IF p_action='read' THEN
        IF p_document - ARRAY['revision','igdb_id','selected_title']<>'{}'::jsonb
            OR (SELECT count(*) FROM jsonb_object_keys(p_document))<>3 THEN
            RAISE EXCEPTION 'Trial selection unavailable.'; END IF;
        SELECT m.* INTO manifest FROM gmi.joint_identity_manifests m
            JOIN gmi.research_trial_manifests t USING(manifest_id)
            WHERE t.trial_id=p_trial AND t.revision=revision_number
            AND m.owner_user_id=p_owner AND NOT m.revoked;
        IF NOT FOUND OR manifest.expires_at<=clock_timestamp()
           OR manifest.scope->'research_object'->>'canonical_source_id'
                IS DISTINCT FROM p_document->>'igdb_id'
           OR manifest.scope->'research_object'->>'title'
                IS DISTINCT FROM p_document->>'selected_title' THEN
            RETURN jsonb_build_object('outcome','unavailable'); END IF;
        RETURN jsonb_build_object('outcome','available','manifest',jsonb_build_object(
            'manifest_id',manifest.manifest_id,'scope',manifest.scope,
            'verified_at',manifest.verified_at,'expires_at',manifest.expires_at,
            'revoked',manifest.revoked));
    END IF;
    scope:=p_document->'scope';
    scope_hash:=p_document->>'scope_sha256';
    identity:=(p_document->>'manifest_id')::uuid;
    IF p_document - ARRAY['manifest_id','scope','scope_sha256','revision']<>'{}'::jsonb
       OR (SELECT count(*) FROM jsonb_object_keys(p_document))<>4
       OR identity IS NULL OR scope_hash !~ '^[0-9a-f]{64}$'
       OR jsonb_typeof(scope) IS DISTINCT FROM 'object'
       OR jsonb_typeof(scope->'use_versions') IS DISTINCT FROM 'array'
       OR jsonb_typeof(scope->'bindings') IS DISTINCT FROM 'array'
       OR jsonb_array_length(scope->'bindings') NOT BETWEEN 1 AND 6
       OR revision_number IS NULL OR revision_number<1
       OR revision_number>=trial.next_revision
       OR (scope->'research_object'->>'revision')::bigint IS DISTINCT FROM revision_number
       OR scope->'research_object'->>'canonical_source' IS DISTINCT FROM 'IGDB'
    THEN RAISE EXCEPTION 'Trial identity scope unavailable.'; END IF;
    FOR version IN SELECT value FROM jsonb_array_elements(scope->'use_versions') LOOP
        IF (version->>'retention_until')::timestamptz IS DISTINCT FROM trial.retention_until
           OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(trial.use_versions) v
                WHERE v=version-'retention_until') THEN
            RAISE EXCEPTION 'Trial source use unavailable.'; END IF;
    END LOOP;
    IF jsonb_array_length(scope->'use_versions')<>jsonb_array_length(trial.use_versions)
       OR (SELECT count(DISTINCT v->>'stream') FROM
            jsonb_array_elements(scope->'use_versions') v)
            <>jsonb_array_length(trial.use_versions)
    THEN RAISE EXCEPTION 'Trial source use unavailable.'; END IF;
    INSERT INTO gmi.joint_identity_manifests VALUES(
        identity,p_owner,scope_hash,scope,clock_timestamp(),trial.ends_at,false);
    INSERT INTO gmi.research_trial_manifests VALUES(identity,p_trial,revision_number);
    FOR source IN SELECT * FROM gmi.research_trial_sources WHERE trial_id=p_trial LOOP
        INSERT INTO gmi.joint_source_grants VALUES(
            gen_random_uuid(),p_owner,source.provider,source.account_reference,
            identity,trial.starts_at,trial.ends_at,scope_hash,source.permission_snapshot,
            source.request_limit,source.byte_limit,0,0,false);
    END LOOP;
    RETURN jsonb_build_object('outcome','prepared','manifest_id',identity);
END;
$trial_manifest$;
"""  # noqa: E501

JOINT_COMMAND = """
CREATE FUNCTION gmi.joint_source_command(
    p_owner uuid,p_run uuid,p_action text,p_manifest uuid,p_scope text,
    p_grant uuid,p_permit uuid,p_stream text,p_key text,p_bytes integer
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $trial_joint$
DECLARE
    trial gmi.research_trials%ROWTYPE;
    allowance gmi.research_trial_sources%ROWTYPE;
    provider_name text;
    result jsonb;
    is_cleanup boolean;
BEGIN
    SELECT t.* INTO trial FROM gmi.research_trials t
        JOIN gmi.research_trial_manifests m USING(trial_id)
        WHERE m.manifest_id=p_manifest FOR SHARE OF t;
    IF NOT FOUND THEN
        RETURN gmi.joint_source_command_before_trial(p_owner,p_run,p_action,
            p_manifest,p_scope,p_grant,p_permit,p_stream,p_key,p_bytes);
    END IF;
    IF trial.owner_user_id IS DISTINCT FROM p_owner OR p_owner IS DISTINCT FROM
        NULLIF(current_setting('app.current_user_id',true),'')::uuid THEN
        RAISE EXCEPTION 'Trial source unavailable.'; END IF;
    is_cleanup:=COALESCE(p_action='permit' AND p_stream='igdb' AND p_key='revoke',false);
    IF p_action NOT IN ('observe','finish','close') AND NOT is_cleanup
       AND (trial.closed OR trial.starts_at IS NULL
            OR clock_timestamp()<trial.starts_at OR clock_timestamp()>=trial.ends_at)
    THEN RAISE EXCEPTION 'Trial source window unavailable.'; END IF;
    provider_name:=CASE WHEN p_stream IN ('steam_store','steam_reviews')
        THEN 'steam' ELSE p_stream END;
    IF p_action IN ('source','permit') THEN
        SELECT * INTO allowance FROM gmi.research_trial_sources
            WHERE trial_id=trial.trial_id AND provider=provider_name FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'Trial source permission unavailable.'; END IF;
        IF NOT is_cleanup AND (
            EXISTS(SELECT 1 FROM gmi.research_trial_discovery d
                WHERE d.trial_id=trial.trial_id AND d.provider=provider_name
                AND NOT d.completed)
            OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs d
                WHERE d.trial_id=trial.trial_id AND (NOT d.closed OR d.failed))
            OR EXISTS(SELECT 1 FROM gmi.joint_source_permits p
                JOIN gmi.joint_source_grants g USING(grant_id)
                WHERE g.window_reference IN (SELECT manifest_id
                    FROM gmi.research_trial_manifests WHERE trial_id=trial.trial_id)
                AND g.provider=provider_name AND NOT p.completed)) THEN
            RETURN jsonb_build_object('outcome','dispatch_unknown'); END IF;
        IF allowance.requests_occupied>=allowance.request_limit
           OR allowance.bytes_occupied>=allowance.byte_limit
           OR (p_action='permit' AND
                allowance.bytes_occupied+p_bytes>allowance.byte_limit) THEN
            RETURN jsonb_build_object('outcome','quota_exhausted'); END IF;
    END IF;
    result:=gmi.joint_source_command_before_trial(p_owner,p_run,p_action,
        p_manifest,p_scope,p_grant,p_permit,p_stream,p_key,p_bytes);
    IF p_action='permit' AND result->>'outcome'='permitted' THEN
        IF NOT is_cleanup AND clock_timestamp()>=trial.ends_at THEN
            RAISE EXCEPTION 'Trial source window elapsed.'; END IF;
        UPDATE gmi.research_trial_sources
            SET requests_occupied=requests_occupied+1,bytes_occupied=bytes_occupied+p_bytes
            WHERE trial_id=trial.trial_id AND provider=provider_name;
        result:=jsonb_set(result,'{remaining_requests}',
            to_jsonb(least((result->>'remaining_requests')::bigint,
                allowance.request_limit-allowance.requests_occupied-1)));
    ELSIF p_action='renew' AND result->>'outcome'='renewed' THEN
        UPDATE gmi.joint_identity_manifests SET expires_at=trial.ends_at
            WHERE manifest_id=p_manifest;
    END IF;
    RETURN result;
END;
$trial_joint$;
"""  # noqa: E501
