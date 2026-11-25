CREATE FUNCTION gmi.price_refresh_read(who uuid, operation uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $fn$
DECLARE r gmi.price_refresh%ROWTYPE;
BEGIN
 IF who IS NULL OR who IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
   OR gmi.password_saved_read_guard(who) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Refresh read unavailable'; END IF;
 SELECT p.* INTO STRICT r FROM gmi.price_refresh p JOIN gmi.automatic_report_artifacts a
 ON a.owner_user_id=p.owner_id AND a.report_id=p.report_id AND a.artifact_kind='json' AND a.sha256=p.base_hash
 JOIN gmi.automatic_reports t ON t.owner_user_id=p.owner_id AND t.report_id=p.report_id
 JOIN gmi.strategy_attempts s ON s.owner_user_id=p.owner_id AND s.report_id=p.report_id AND s.run_id=p.run_id
 JOIN gmi.competition_collection_artifacts ca ON ca.run_id=s.run_id AND ca.owner_user_id=s.owner_user_id
 WHERE p.op=price_refresh_read.operation AND p.owner_id=who AND t.lifecycle_state='active' AND s.state='completed' AND s.artifact_sha256=p.analysis_hash
 AND (ca.retention_until IS NULL OR ca.retention_until>clock_timestamp()) AND NOT p.revoked AND p.keep_until>clock_timestamp();
 RETURN jsonb_build_object('state',r.state,'scope',r.scope,'subject',r.subject,'run_id',r.run_id,'analysis_hash',r.analysis_hash,
   'request',r.request_data,'use',r.use_data,'valid_until',r.valid_until,'source_turn',r.source_turn,'base_hash',r.base_hash,'old_history',r.old_history,
   'snapshot_hash',r.snapshot_hash,'result_hash',r.result_hash,'snapshot',CASE WHEN r.state IN ('received','saved') THEN convert_from(r.normalized,'UTF8')::jsonb END);
END;$fn$;
