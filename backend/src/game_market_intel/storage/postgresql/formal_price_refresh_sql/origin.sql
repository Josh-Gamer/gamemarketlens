-- Read only the accepted target of the most recent saved analysis. All identifiers
-- and price request fields below originate in storage, never in a browser body.
CREATE FUNCTION gmi.price_refresh_origin(who uuid, baseline text, chosen text)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, gmi, pg_temp AS $origin$
DECLARE
    row_data record;
    source jsonb;
    target jsonb;
    prior jsonb;
    old_hash text;
    req jsonb;
    purpose jsonb;
    now_at timestamptz := clock_timestamp();
    keep_until timestamptz;
    valid_until timestamptz;
    span interval;
BEGIN
    IF who IS NULL OR who IS DISTINCT FROM nullif(current_setting('app.current_user_id',true),'')::uuid
       OR chosen IS NULL OR chosen NOT IN ('analysis','chart') THEN RETURN NULL; END IF;
    SELECT a.sha256 AS original, s.run_id, s.artifact_sha256 AS analysis, b.content AS bundle,
           b.retention_until AS source_deadline,
           CASE WHEN chosen='chart' THEN convert_from(st.content,'UTF8')::jsonb->'history_figures' END AS figures,
           p.synthetic AS synthetic
      INTO row_data
      FROM gmi.automatic_report_artifacts a
      JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
      JOIN gmi.strategy_attempts s USING(owner_user_id,report_id)
      JOIN gmi.strategy_artifacts st USING(owner_user_id,run_id)
      JOIN gmi.competition_collection_artifacts b USING(owner_user_id,run_id)
      JOIN gmi.price_refresh_policy p ON p.singleton=1 AND p.enabled
     WHERE a.owner_user_id=who AND a.report_id=baseline AND a.artifact_kind='json'
       AND r.lifecycle_state='active' AND r.report_family='joint_game_evidence'
       AND s.state='completed' AND s.artifact_sha256=st.sha256
       AND (b.retention_until IS NULL OR b.retention_until>now_at)
     ORDER BY s.created_at DESC,s.run_id DESC LIMIT 1;
    IF NOT FOUND THEN RETURN NULL; END IF;
    source := convert_from(row_data.bundle,'UTF8')::jsonb;
    target := source#>'{base,scope,subjects,0}';
    IF target->>'role' IS DISTINCT FROM 'target'
       OR target->>'original_report_id' IS DISTINCT FROM baseline
       OR target->>'original_sha256' IS DISTINCT FROM row_data.original THEN RETURN NULL; END IF;
    SELECT h->'snapshot' INTO prior FROM jsonb_array_elements(source->'histories') h
        WHERE h->>'subject_id'=target->>'subject_id';
    IF prior IS NULL OR prior#>'{use,synthetic}' IS DISTINCT FROM to_jsonb(row_data.synthetic)
       OR NOT (prior->'use' @> '{"display":true,"storage":true,"export":true}'::jsonb)
       OR NOT (prior->'request' @> '{"country":"US","platform":"Windows","shop":61,"currency":"USD"}'::jsonb)
       OR (prior->>'retrieved_at')::timestamptz >= now_at THEN RETURN NULL; END IF;

    old_hash := encode(sha256(gmi.news_binding_canonical(prior,0)),'hex');
    IF chosen='chart' AND NOT EXISTS (SELECT FROM jsonb_array_elements(row_data.figures) f
        WHERE f->>'subject_id'=target->>'subject_id' AND f->>'snapshot_sha256'=old_hash) THEN RETURN NULL; END IF;
    keep_until := least(now_at+interval '7 days',row_data.source_deadline,(prior#>>'{use,retention_until}')::timestamptz);
    valid_until := least(now_at+interval '30 minutes',keep_until-interval '1 microsecond');
    IF valid_until <= now_at+interval '8 seconds' THEN RETURN NULL; END IF;
    req := prior->'request';
    span := (req->>'window_end')::timestamptz-(req->>'window_start')::timestamptz;
    IF span <= interval '0 days' OR span > interval '730 days' THEN RETURN NULL; END IF;
    req := req || jsonb_build_object('window_end',gmi.news_binding_time(now_at),
                                     'window_start',gmi.news_binding_time(now_at-span));
    purpose := jsonb_build_object('version','strategic-itad-history-use-v1',
        'request_sha256',encode(sha256(gmi.news_binding_canonical(req,0)),'hex'),
        'authorization_reference','d-owner-selected-us-steam-history-v1',
        'expires_at',gmi.news_binding_time(valid_until),'retention_until',gmi.news_binding_time(keep_until),
        'collection',true,'storage',true,'model_metrics',false,'display',true,'export',true,'synthetic',row_data.synthetic);
    RETURN jsonb_build_object('original',row_data.original,'run',row_data.run_id,'analysis',row_data.analysis,
        'subject',target->>'subject_id','old_history',old_hash,'request',req,'use',purpose);
END;
$origin$;
REVOKE ALL ON FUNCTION gmi.price_refresh_origin(uuid,text,text) FROM PUBLIC;
