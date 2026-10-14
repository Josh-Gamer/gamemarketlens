"""Guarded automatic target registration; reuse the existing collection lifecycle."""

# Reviewed PostgreSQL literals.
# ruff: noqa: E501

SIGNATURE = "register_automatic_collection(uuid,uuid,uuid,bytea,jsonb,bytea,bytea)"
REGISTER = """
CREATE FUNCTION gmi.register_automatic_collection(
    p_owner uuid,p_attempt uuid,p_run uuid,p_content bytea,p_rows jsonb,p_subject bytea,p_history bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $automatic_collection_register$
DECLARE execution gmi.automatic_research_plans%ROWTYPE;
    prior gmi.automatic_collection_targets%ROWTYPE;
    original gmi.automatic_report_artifacts%ROWTYPE;
    binding jsonb; plan jsonb; policy jsonb; document jsonb; scope jsonb;
    profiles jsonb:='[]'::jsonb; histories jsonb:='[]'::jsonb; expected jsonb; request jsonb;
    target_id text; expected_ids text[]; actual_ids text[]; receipt jsonb;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_run IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 32768
       OR p_subject IS NULL OR octet_length(p_subject) NOT BETWEEN 1 AND 8192
       OR p_rows IS NULL OR octet_length(p_rows::text)>32768
       OR (p_history IS NOT NULL AND octet_length(p_history) NOT BETWEEN 1 AND 8192)
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Automatic collection identity unavailable.'; END IF;
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    IF execution.attempt_id IS NULL
       OR execution.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR execution.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR execution.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
       OR execution.selected_object_sha256 IS DISTINCT FROM encode(sha256(p_subject),'hex')
    THEN RAISE EXCEPTION 'Automatic collection execution differs.'; END IF;
    binding:=convert_from(p_content,'UTF8')::jsonb;
    plan:=binding->'plan'; policy:=execution.plan->'policy';
    IF jsonb_typeof(binding) IS DISTINCT FROM 'object'
       OR (SELECT count(*) FROM jsonb_object_keys(binding))<>9
       OR binding-ARRAY['version','execution_sha256','original_report_id','original_sha256',
            'phase','parent_sha256','discovery_sha256','plan','limitations']<>'{}'::jsonb
       OR binding->>'version' IS DISTINCT FROM 'automatic-collection-binding-v1'
       OR binding->>'execution_sha256' IS DISTINCT FROM execution.sha256
       OR binding->>'phase' IS DISTINCT FROM 'target'
       OR binding->'parent_sha256' IS DISTINCT FROM 'null'::jsonb
       OR binding->'discovery_sha256' IS DISTINCT FROM 'null'::jsonb
       OR jsonb_typeof(binding->'limitations') IS DISTINCT FROM 'array'
       OR jsonb_array_length(binding->'limitations')>8
       OR plan->>'version' IS DISTINCT FROM 'strategic-competition-plan-v2'
       OR plan->'model_plan' IS DISTINCT FROM execution.plan->'model_plan'
       OR plan->'collection_authorization_reference' IS DISTINCT FROM policy->'authorization_reference'
       OR plan->'source_charge' IS DISTINCT FROM policy->'source_charge'
    THEN RAISE EXCEPTION 'Automatic collection target differs.'; END IF;
    -- Exact replay inspects the original run; it never renews a deadline or call.
    SELECT * INTO prior FROM gmi.automatic_collection_targets
        WHERE owner_user_id=p_owner AND run_id=p_run;
    IF prior.run_id IS NOT NULL THEN
        IF prior.attempt_id IS DISTINCT FROM p_attempt OR prior.content IS DISTINCT FROM p_content
           OR prior.receipts IS DISTINCT FROM p_rows
        THEN RAISE EXCEPTION 'Automatic collection replay differs.'; END IF;
        RETURN gmi.competition_collection_command(p_owner,binding->>'original_report_id',
            p_run,'inspect',NULL,prior.sha256,plan,NULL);
    END IF;
    IF gmi.automatic_product_original(p_owner,p_attempt,
        binding->>'original_report_id',binding->>'original_sha256') IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Automatic collection root publication differs.'; END IF;
    PERFORM gmi.validate_competition_plan(plan);
    PERFORM gmi.competition_receipts_validate(p_rows);
    SELECT a.* INTO original FROM gmi.automatic_report_artifacts a
        JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
        WHERE a.owner_user_id=p_owner AND a.report_id=binding->>'original_report_id'
            AND a.artifact_kind='json' AND r.lifecycle_state='active'
            AND r.report_family='joint_game_evidence' FOR UPDATE OF r;
    IF original.sha256 IS NULL OR original.sha256 IS DISTINCT FROM binding->>'original_sha256'
       OR original.sha256 IS DISTINCT FROM encode(sha256(original.content),'hex')
       OR octet_length(original.content)>1048576
    THEN RAISE EXCEPTION 'Automatic collection original unavailable.'; END IF;
    document:=convert_from(original.content,'UTF8')::jsonb;
    scope:=document#>'{descriptor,scope}';
    IF scope->'research_object' IS DISTINCT FROM convert_from(p_subject,'UTF8')::jsonb
       OR document#>>'{report,report_id}' IS DISTINCT FROM original.report_id
       OR (document#>>'{report,generated_at}')::timestamptz>clock_timestamp()
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(document#>'{report,source_records}')
            WHERE value->'synthetic' IS DISTINCT FROM plan#>'{model_plan,cost,synthetic}')
    THEN RAISE EXCEPTION 'Automatic collection selected object differs.'; END IF;
    SELECT value->>'provider_id' INTO target_id FROM jsonb_array_elements(scope->'bindings')
        WHERE value->>'stream'='igdb';
    IF policy->'profile_permission'<>'null'::jsonb AND target_id IS NOT NULL
       AND NOT COALESCE(scope#>'{edition_base,inherited_streams}' @> '["igdb"]'::jsonb,false)
       AND target_id ~ '^[1-9][0-9]{0,9}$' AND target_id::bigint<=2147483647 THEN
        expected:=((policy->'profile_permission')-'model_metrics')
            || jsonb_build_object('version','strategic-igdb-profile-use-v1','igdb_id',target_id::integer);
        profiles:=jsonb_build_array(expected);
    END IF;
    IF policy->'history_permission'<>'null'::jsonb AND document->>'pricing' IS NOT NULL
       AND NOT COALESCE(scope#>'{edition_base,inherited_streams}' @> '["itad"]'::jsonb,false) THEN
        IF p_history IS NULL THEN RAISE EXCEPTION 'Automatic history request missing.'; END IF;
        request:=convert_from(p_history,'UTF8')::jsonb;
        IF request->'binding' IS DISTINCT FROM document#>'{pricing,binding}'
           OR (request->>'window_end')::timestamptz IS DISTINCT FROM execution.created_at
           OR (request->>'window_start')::timestamptz IS DISTINCT FROM
                execution.created_at-make_interval(days=>(policy->>'history_days')::integer)
           OR request->'baseline_lookback_days' IS DISTINCT FROM policy->'baseline_lookback_days'
        THEN RAISE EXCEPTION 'Automatic history window differs.'; END IF;
        expected:=((policy->'history_permission')-'model_text')
            || jsonb_build_object('version','strategic-itad-history-use-v1',
                'request_sha256',encode(sha256(p_history),'hex'));
        histories:=jsonb_build_array(jsonb_build_object('request',request,'use',expected));
    ELSIF p_history IS NOT NULL THEN RAISE EXCEPTION 'Unexpected automatic history.'; END IF;
    IF plan->'profiles' IS DISTINCT FROM profiles OR plan->'histories' IS DISTINCT FROM histories
    THEN RAISE EXCEPTION 'Automatic collection source inventory differs.'; END IF;
    SELECT array_agg(id ORDER BY position) INTO expected_ids FROM (
        SELECT 'igdb-' || (p->>'igdb_id') || '-' || stage AS id,n*4+s AS position
            FROM jsonb_array_elements(profiles) WITH ORDINALITY AS ps(p,n)
            CROSS JOIN unnest(ARRAY['token','validate','games','revoke']) WITH ORDINALITY AS ss(stage,s)
        UNION ALL SELECT 'history-' || (n-1)::text,100+n
            FROM jsonb_array_elements(histories) WITH ORDINALITY AS hs(h,n)
    ) AS calls;
    SELECT array_agg(value#>>'{call,call_id}' ORDER BY ordinality) INTO actual_ids
        FROM jsonb_array_elements(p_rows) WITH ORDINALITY;
    IF expected_ids IS NULL OR expected_ids IS DISTINCT FROM actual_ids
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows) WHERE value->>'state'<>'reserved')
       OR (p_history IS NOT NULL AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows)
            WHERE value#>>'{call,call_id}'='history-0'
                AND value#>>'{call,request_sha256}'=encode(sha256(p_history),'hex')))
    THEN RAISE EXCEPTION 'Automatic collection call inventory differs.'; END IF;
    INSERT INTO gmi.automatic_collection_targets(owner_user_id,run_id,attempt_id,content,sha256,binding,receipts)
        VALUES(p_owner,p_run,p_attempt,p_content,encode(sha256(p_content),'hex'),binding,p_rows);
    receipt:=gmi.register_competition_collection(p_owner,original.report_id,p_run,p_attempt,
        execution.request_sha256,original.sha256,encode(sha256(p_content),'hex'),plan,
        execution.plan->'translation_cost'<>'null'::jsonb);
    IF receipt->>'outcome'='authentication_required'
    THEN RAISE EXCEPTION 'Automatic collection authentication expired.'; END IF;
    RETURN receipt;
END;
$automatic_collection_register$;
"""
