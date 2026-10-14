"""Original-only automatic strategy authority; metadata and digests, no source copy.

This candidate component is not a production migration. Existing strategy
attempts, inputs, artifacts and recovery remain the owners of model accounting.
"""

# Reviewed PostgreSQL literals.
# ruff: noqa: E501

TABLE = "automatic_strategy_originals"
REGISTER_SIGNATURE = "register_automatic_original(uuid,uuid,uuid,bytea,bytea,jsonb)"
ALLOWED_SIGNATURE = "automatic_original_allowed(uuid,text,uuid,jsonb)"
GUARD_SIGNATURE = "automatic_original_guard(uuid,text,uuid,text,text,jsonb,bytea)"

DDL = """
CREATE TABLE gmi.automatic_strategy_originals (
    owner_user_id uuid NOT NULL,
    run_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 32768),
    sha256 text NOT NULL CHECK(sha256=encode(sha256(content),'hex')),
    binding jsonb NOT NULL CHECK(binding=convert_from(content,'UTF8')::jsonb),
    bundle_digest text NOT NULL CHECK(bundle_digest ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(created_at)),
    PRIMARY KEY(owner_user_id,run_id),
    UNIQUE(owner_user_id,attempt_id),
    FOREIGN KEY(owner_user_id,attempt_id)
        REFERENCES gmi.automatic_research_plans(owner_user_id,attempt_id)
);
ALTER TABLE gmi.automatic_strategy_originals ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.automatic_strategy_originals FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.automatic_strategy_originals FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.automatic_strategy_originals TO gmi_auth_function_owner;
CREATE POLICY automatic_original_internal ON gmi.automatic_strategy_originals
    TO gmi_auth_function_owner USING(true) WITH CHECK(true);
"""

ALLOWED = """
CREATE FUNCTION gmi.automatic_original_allowed(p_owner uuid,p_report text,p_run uuid,p_plan jsonb)
RETURNS boolean LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $original_allowed$
    SELECT EXISTS(
        SELECT 1 FROM gmi.automatic_strategy_originals b
        JOIN gmi.automatic_research_plans e USING(owner_user_id,attempt_id)
        JOIN gmi.daily_product_attempts a USING(owner_user_id,attempt_id)
        JOIN gmi.daily_product_operations o USING(owner_user_id,attempt_id)
        JOIN gmi.uniform_research_control c ON c.singleton=1 AND c.enabled AND c.revision=e.policy_revision
        JOIN gmi.uniform_research_policies p ON p.revision=c.revision
        WHERE b.owner_user_id=p_owner AND b.run_id=p_run
            AND o.kind='strategy' AND o.operation_id=p_run
            AND b.binding->>'original_report_id'=p_report
            AND gmi.automatic_product_original(p_owner,b.attempt_id,
                p_report,b.binding->>'original_sha256')
            AND b.binding->>'execution_sha256'=e.sha256
            AND p_plan=e.plan->'model_plan' AND p.policy=e.plan->'policy'
            AND a.state->>'closed_at' IS NULL AND a.state->>'kind'='report'
            AND a.state->>'request_sha256'=e.request_sha256
            AND clock_timestamp()<gmi.daily_product_deadline(a.state)
            AND (p.policy->>'starts_at')::timestamptz<=clock_timestamp()
            AND (p.policy->>'expires_at')::timestamptz>clock_timestamp()
            AND e.session_id=NULLIF(current_setting('app.password_session_id',true),'')::uuid
            AND e.credential_digest=decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
            AND e.session_policy=NULLIF(current_setting('app.password_policy_version',true),'')
            AND NOT EXISTS(SELECT 1 FROM gmi.competition_collection_runs WHERE run_id=p_run)
    );
$original_allowed$;
"""

REGISTER = """
CREATE FUNCTION gmi.register_automatic_original(
    p_owner uuid,p_attempt uuid,p_run uuid,p_content bytea,p_subject bytea,p_bundle jsonb)
RETURNS text LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $original_register$
DECLARE execution gmi.automatic_research_plans%ROWTYPE;
    prior gmi.automatic_strategy_originals%ROWTYPE;
    original gmi.automatic_report_artifacts%ROWTYPE;
    binding jsonb; policy jsonb; document jsonb; scope jsonb; target_id text; digest text;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_run IS NULL
       OR p_run='00000000-0000-0000-0000-000000000000'
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 32768
       OR p_subject IS NULL OR octet_length(p_subject) NOT BETWEEN 1 AND 8192
       OR jsonb_typeof(p_bundle) IS DISTINCT FROM 'object' OR octet_length(p_bundle::text)>1048576
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Automatic original identity unavailable.'; END IF;
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    IF execution.attempt_id IS NULL
       OR execution.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR execution.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR execution.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
       OR execution.selected_object_sha256 IS DISTINCT FROM encode(sha256(p_subject),'hex')
    THEN RAISE EXCEPTION 'Automatic original execution differs.'; END IF;
    binding:=convert_from(p_content,'UTF8')::jsonb;
    policy:=execution.plan->'policy';
    IF jsonb_typeof(binding) IS DISTINCT FROM 'object'
       OR (SELECT count(*) FROM jsonb_object_keys(binding))<>9
       OR binding-ARRAY['version','execution_sha256','original_report_id','original_sha256',
            'phase','parent_sha256','discovery_sha256','plan','limitations']<>'{}'::jsonb
       OR binding->>'version' IS DISTINCT FROM 'automatic-collection-binding-v1'
       OR binding->>'execution_sha256' IS DISTINCT FROM execution.sha256
       OR binding->>'phase' IS DISTINCT FROM 'target'
       OR binding->'parent_sha256' IS DISTINCT FROM 'null'::jsonb
       OR binding->'discovery_sha256' IS DISTINCT FROM 'null'::jsonb
       OR binding->'plan' IS DISTINCT FROM 'null'::jsonb
       OR jsonb_typeof(binding->'limitations') IS DISTINCT FROM 'array'
       OR jsonb_array_length(binding->'limitations')>8
    THEN RAISE EXCEPTION 'Automatic original binding differs.'; END IF;
    digest:=encode(sha256(convert_to(p_bundle::text,'UTF8')),'hex');
    SELECT * INTO prior FROM gmi.automatic_strategy_originals
        WHERE owner_user_id=p_owner AND run_id=p_run;
    IF prior.run_id IS NOT NULL THEN
        IF prior.attempt_id IS DISTINCT FROM p_attempt OR prior.content IS DISTINCT FROM p_content
           OR prior.bundle_digest IS DISTINCT FROM digest
        THEN RAISE EXCEPTION 'Automatic original replay differs.'; END IF;
        RETURN prior.sha256;
    END IF;
    IF gmi.automatic_product_original(p_owner,p_attempt,
        binding->>'original_report_id',binding->>'original_sha256') IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Automatic original root publication differs.'; END IF;
    IF gmi.daily_product_operation(p_owner,p_attempt,execution.request_sha256,'strategy',p_run,false) IS DISTINCT FROM true
       OR EXISTS(SELECT 1 FROM gmi.competition_collection_runs WHERE run_id=p_run)
       OR EXISTS(SELECT 1 FROM gmi.strategy_attempts WHERE run_id=p_run)
       OR EXISTS(SELECT 1 FROM gmi.model_queue WHERE kind='strategy' AND operation_id=p_run)
       OR EXISTS(SELECT 1 FROM gmi.model_executions WHERE kind='strategy' AND operation_id=p_run)
       OR EXISTS(SELECT 1 FROM gmi.daily_product_attempts a,
            jsonb_array_elements(a.state->'stages') s
            WHERE a.owner_user_id=p_owner AND a.attempt_id=p_attempt
                AND s->>'stage' IN ('strategic_synthesis','strategic_review')
                AND (s->>'state'<>'planned'
                    OR s->'cost_policy' IS DISTINCT FROM execution.plan#>'{model_plan,cost}'))
    THEN RAISE EXCEPTION 'Automatic original operation unavailable.'; END IF;
    SELECT a.* INTO original FROM gmi.automatic_report_artifacts a
        JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
        WHERE a.owner_user_id=p_owner AND a.report_id=binding->>'original_report_id'
            AND a.artifact_kind='json' AND r.lifecycle_state='active'
            AND r.report_family='joint_game_evidence' FOR UPDATE OF r;
    IF original.sha256 IS NULL OR original.sha256 IS DISTINCT FROM binding->>'original_sha256'
       OR original.sha256 IS DISTINCT FROM encode(sha256(original.content),'hex')
       OR octet_length(original.content)>1048576
    THEN RAISE EXCEPTION 'Automatic original unavailable.'; END IF;
    document:=convert_from(original.content,'UTF8')::jsonb;
    scope:=document#>'{descriptor,scope}';
    IF scope->'research_object' IS DISTINCT FROM convert_from(p_subject,'UTF8')::jsonb
       OR document#>>'{report,report_id}' IS DISTINCT FROM original.report_id
       OR (document#>>'{report,generated_at}')::timestamptz>clock_timestamp()
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(document#>'{report,source_records}')
            WHERE value->'synthetic' IS DISTINCT FROM execution.plan#>'{model_plan,cost,synthetic}')
    THEN RAISE EXCEPTION 'Automatic original selected object differs.'; END IF;
    SELECT value->>'provider_id' INTO target_id FROM jsonb_array_elements(scope->'bindings')
        WHERE value->>'stream'='igdb';
    IF (policy->'profile_permission'<>'null'::jsonb AND target_id IS NOT NULL
        AND NOT COALESCE(scope#>'{edition_base,inherited_streams}' @> '["igdb"]'::jsonb,false)
        AND target_id ~ '^[1-9][0-9]{0,9}$' AND target_id::bigint<=2147483647)
       OR (policy->'history_permission'<>'null'::jsonb AND document->>'pricing' IS NOT NULL
        AND NOT COALESCE(scope#>'{edition_base,inherited_streams}' @> '["itad"]'::jsonb,false))
    THEN RAISE EXCEPTION 'Available automatic collection cannot be skipped.'; END IF;
    IF jsonb_typeof(p_bundle#>'{scope,subjects}') IS DISTINCT FROM 'array'
       OR jsonb_array_length(p_bundle#>'{scope,subjects}')<>1
       OR p_bundle#>>'{scope,subjects,0,role}' IS DISTINCT FROM 'target'
       OR p_bundle#>>'{scope,subjects,0,original_report_id}' IS DISTINCT FROM original.report_id
       OR p_bundle#>>'{scope,subjects,0,original_sha256}' IS DISTINCT FROM original.sha256
       OR p_bundle->'synthetic' IS DISTINCT FROM execution.plan#>'{model_plan,cost,synthetic}'
       OR NULLIF(p_bundle#>>'{scope,as_of}','') IS NULL
       OR NOT isfinite((p_bundle#>>'{scope,as_of}')::timestamptz)
       OR (p_bundle#>>'{scope,as_of}')::timestamptz NOT BETWEEN execution.created_at AND clock_timestamp()
       OR p_bundle#>'{scope,history_days}' IS DISTINCT FROM policy->'history_days'
       OR jsonb_typeof(p_bundle->'evidence') IS DISTINCT FROM 'array'
       OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_bundle->'evidence')
            WHERE value->'model_allowed'='true'::jsonb)
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_bundle->'evidence') e
            WHERE e->>'original_sha256' IS DISTINCT FROM original.sha256
                OR e->>'subject_id' IS DISTINCT FROM p_bundle#>>'{scope,subjects,0,subject_id}'
                OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(document#>'{report,structured_facts}') f
                    WHERE f->>'fact_id'=e->>'original_fact_id'
                        AND f->>'statement'=e->>'statement'
                        AND f->>'locator'=e->>'locator'
                        AND (e->'model_allowed'<>'true'::jsonb OR (
                            f->'model_eligible'='true'::jsonb
                            AND EXISTS(SELECT 1
                                FROM jsonb_array_elements(scope->'use_versions') u,
                                     jsonb_array_elements(policy->'source_grants') g
                                WHERE u->>'stream'=f->>'stream' AND g->>'stream'=f->>'stream'
                                    AND g->>'original_use_version'=u->>'version'
                                    AND u->'storage'='true'::jsonb AND g->'storage'='true'::jsonb
                                    AND (g->>'expires_at')::timestamptz>clock_timestamp()
                                    AND (u->>'retention_until' IS NULL
                                        OR (u->>'retention_until')::timestamptz>clock_timestamp())
                                    AND CASE WHEN f->>'kind' IN ('offer','steam_offer','critic_metric')
                                        THEN u->'model_metrics'='true'::jsonb AND g->'model_metrics'='true'::jsonb
                                        ELSE u->'model_text'='true'::jsonb AND g->'model_text'='true'::jsonb END)))))
    THEN RAISE EXCEPTION 'Automatic original evidence unavailable.'; END IF;
    INSERT INTO gmi.automatic_strategy_originals(owner_user_id,run_id,attempt_id,content,sha256,binding,bundle_digest)
        VALUES(p_owner,p_run,p_attempt,p_content,encode(sha256(p_content),'hex'),binding,digest);
    IF gmi.automatic_original_allowed(p_owner,original.report_id,p_run,execution.plan->'model_plan') IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Automatic original authority unavailable.'; END IF;
    RETURN encode(sha256(p_content),'hex');
END;
$original_register$;
"""

GUARD = """
CREATE FUNCTION gmi.automatic_original_guard(
    p_owner uuid,p_report text,p_run uuid,p_action text,p_binding text,p_inputs jsonb,p_payload bytea)
RETURNS void LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $original_guard$
DECLARE item gmi.automatic_strategy_originals%ROWTYPE; document jsonb; expected jsonb;
BEGIN
    SELECT * INTO item FROM gmi.automatic_strategy_originals WHERE owner_user_id=p_owner AND run_id=p_run;
    IF item.run_id IS NULL THEN RETURN; END IF;
    expected:=jsonb_build_array(jsonb_build_object('report_id',item.binding->>'original_report_id',
        'original_sha256',item.binding->>'original_sha256'));
    IF item.binding->>'original_report_id' IS DISTINCT FROM p_report
       OR item.sha256 IS DISTINCT FROM p_binding OR p_inputs IS DISTINCT FROM expected
    THEN RAISE EXCEPTION 'Automatic original model binding differs.'; END IF;
    IF p_action='complete' THEN
        IF p_payload IS NULL OR octet_length(p_payload) NOT BETWEEN 1 AND 1048576
        THEN RAISE EXCEPTION 'Automatic original publication unavailable.'; END IF;
        document:=convert_from(p_payload,'UTF8')::jsonb;
        IF document->>'schema_version' IS DISTINCT FROM 'saved_strategic_research_v1'
           OR encode(sha256(convert_to((document#>'{artifact,bundle}')::text,'UTF8')),'hex')
                IS DISTINCT FROM item.bundle_digest
        THEN RAISE EXCEPTION 'Automatic original publication evidence differs.'; END IF;
    END IF;
END;
$original_guard$;
"""
