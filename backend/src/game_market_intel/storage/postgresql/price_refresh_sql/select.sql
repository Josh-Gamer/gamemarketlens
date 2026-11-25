CREATE FUNCTION gmi.price_refresh_select(who uuid,baseline text,chosen text,start_request boolean)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $select$
DECLARE allow_row gmi.price_refresh_allowance%ROWTYPE; stored_scope text; projected jsonb;
BEGIN
 IF who IS NULL OR who IS DISTINCT FROM nullif(current_setting('app.current_user_id',true),'')::uuid
  OR chosen IS NULL OR chosen NOT IN ('chart','analysis') OR start_request IS NULL
  OR gmi.password_saved_read_guard(who) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Refresh unavailable'; END IF;
 IF start_request AND gmi.password_business_guard(who) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Refresh unavailable'; END IF;
 SELECT * INTO allow_row FROM gmi.price_refresh_allowance a WHERE a.owner_id=who AND a.report_id=baseline AND a.permitted_scope=chosen
  AND EXISTS (SELECT 1 FROM gmi.automatic_report_artifacts original JOIN gmi.automatic_reports report USING(owner_user_id,report_id)
    JOIN gmi.strategy_attempts analysis USING(owner_user_id,report_id)
    JOIN gmi.competition_collection_artifacts materials USING(owner_user_id,run_id)
    WHERE original.owner_user_id=who AND original.report_id=baseline AND original.artifact_kind='json'
      AND original.sha256=a.base_hash AND report.lifecycle_state='active' AND analysis.run_id=a.run_id
      AND analysis.artifact_sha256=a.analysis_hash AND analysis.state='completed'
      AND (materials.retention_until IS NULL OR materials.retention_until>clock_timestamp()))
  AND NOT a.withdrawn AND a.keep_until>clock_timestamp();
 IF NOT FOUND THEN RETURN NULL; END IF;
 IF start_request THEN
   -- Serialize selection with other submissions by the same owner.
   PERFORM user_id FROM gmi.users WHERE user_id=who AND status='active' AND deleted_at IS NULL FOR UPDATE;
   IF NOT FOUND THEN RAISE EXCEPTION 'Refresh unavailable'; END IF;
   SELECT scope INTO stored_scope FROM gmi.price_refresh WHERE op=allow_row.op AND owner_id=who;
   IF NOT FOUND THEN
     IF allow_row.valid_until<=clock_timestamp() THEN RETURN NULL; END IF;
     INSERT INTO gmi.price_refresh(owner_id,report_id,base_hash,run_id,analysis_hash,old_history,op,scope,subject,
       request_data,use_data,valid_until,keep_until)
     VALUES(who,baseline,allow_row.base_hash,allow_row.run_id,allow_row.analysis_hash,allow_row.old_history,
       allow_row.op,chosen,allow_row.subject,allow_row.request_data,allow_row.use_data,allow_row.valid_until,allow_row.keep_until);
   ELSIF stored_scope<>chosen THEN RETURN NULL; END IF;
   PERFORM gmi.price_refresh_command(who,allow_row.op,'start',allow_row.op,NULL,NULL,NULL);
 ELSE
   IF NOT EXISTS (SELECT 1 FROM gmi.price_refresh WHERE op=allow_row.op AND owner_id=who AND scope=chosen) THEN
      IF allow_row.valid_until<=clock_timestamp() THEN RETURN NULL; END IF;
      RETURN jsonb_build_object('operation',allow_row.op,'state','offered','scope',chosen,
             'original',allow_row.base_hash,'snapshot',NULL,'version',NULL);
   END IF;
 END IF;
 projected:=gmi.price_refresh_read(who,allow_row.op);
 RETURN jsonb_build_object('operation',allow_row.op,'state',CASE WHEN projected->>'state'='waiting' AND allow_row.valid_until<=clock_timestamp()
         THEN 'expired' ELSE projected->>'state' END,'scope',projected->>'scope',
     'original',projected->>'base_hash','snapshot',projected->>'snapshot_hash','version',projected->>'result_hash');
END;$select$;
