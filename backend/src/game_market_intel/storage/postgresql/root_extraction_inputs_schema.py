"""Isolated candidate for the current worker's temporary extraction inputs."""

from game_market_intel.storage.postgresql.root_publication_guard import validate_sources

# Only the current authenticated worker can use the restricted function.
# ruff: noqa: E501
SIGNATURE = (
    "product_root_extraction_input(uuid,uuid,uuid,text,text,timestamptz,text,jsonb)"
)
DDL = """
CREATE TABLE gmi.product_root_extraction_inputs (
    owner_user_id uuid NOT NULL,
    request_id uuid NOT NULL,
    operation_id uuid NOT NULL UNIQUE REFERENCES gmi.joint_runs(run_id),
    request_sha256 text NOT NULL CHECK(request_sha256 ~ '^[0-9a-f]{64}$'),
    material jsonb NOT NULL CHECK(jsonb_typeof(material)='object' AND octet_length(material::text)<=2097152),
    parked_fence bigint CHECK(parked_fence>0),
    PRIMARY KEY(owner_user_id, request_id),
    FOREIGN KEY(owner_user_id,request_id) REFERENCES gmi.product_jobs(owner_user_id,request_id) ON DELETE CASCADE
);
REVOKE ALL ON gmi.product_root_extraction_inputs FROM PUBLIC;
ALTER TABLE gmi.product_root_extraction_inputs ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.product_root_extraction_inputs FORCE ROW LEVEL SECURITY;
CREATE POLICY root_inputs_functions ON gmi.product_root_extraction_inputs
    TO gmi_auth_function_owner USING(true) WITH CHECK(true);
GRANT SELECT,INSERT,DELETE ON gmi.product_root_extraction_inputs TO gmi_auth_function_owner;
GRANT UPDATE(parked_fence,material) ON gmi.product_root_extraction_inputs TO gmi_auth_function_owner;
"""

CLEAN = """
CREATE FUNCTION gmi.clear_product_root_inputs() RETURNS trigger
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $clear$
BEGIN
    IF TG_TABLE_NAME='joint_source_grants' THEN
        -- Keep the fence for the ordinary liability reaper while erasing content.
        UPDATE gmi.product_root_extraction_inputs i SET material='{}'::jsonb
        WHERE i.owner_user_id=NEW.owner_user_id AND i.material ? 'publication_sources'
          AND (NEW.revoked OR NEW.starts_at>clock_timestamp() OR OLD.ends_at<=clock_timestamp()
               OR (NEW.ends_at<OLD.ends_at AND NOT EXISTS(
                   SELECT 1 FROM gmi.product_jobs j JOIN gmi.joint_runs r ON r.run_id=i.operation_id
                   WHERE (j.owner_user_id,j.request_id)=(i.owner_user_id,i.request_id)
                     AND NEW.ends_at>=least(j.execution_deadline,r.deadline))))
          AND EXISTS (SELECT 1 FROM jsonb_array_elements(i.material->'outcomes') o
              WHERE o->>'use_grant_reference'=NEW.grant_id::text AND o->>'disposition'='acquired');
    ELSE
        DELETE FROM gmi.product_root_extraction_inputs
        WHERE (owner_user_id,request_id)=(NEW.owner_user_id,NEW.request_id);
    END IF;
    RETURN NULL;
END;
$clear$;
"""

TRIGGER = """
CREATE TRIGGER clear_product_root_inputs AFTER UPDATE OF closed_at ON gmi.product_jobs
FOR EACH ROW WHEN (NEW.closed_at IS NOT NULL AND OLD.closed_at IS NULL)
EXECUTE FUNCTION gmi.clear_product_root_inputs();
CREATE TRIGGER clear_revoked_root_publication AFTER UPDATE OF revoked,starts_at,ends_at ON gmi.joint_source_grants
FOR EACH ROW WHEN ((NEW.revoked AND NOT OLD.revoked) OR NEW.ends_at<>OLD.ends_at OR NEW.starts_at<>OLD.starts_at)
EXECUTE FUNCTION gmi.clear_product_root_inputs();
"""

ACCESS = (
    """
CREATE FUNCTION gmi.product_root_extraction_input(
    p_owner uuid,p_request uuid,p_op uuid,p_product_hash text,p_plan_hash text,p_deadline timestamptz,
    p_hash text,p_material jsonb
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $input$
DECLARE job gmi.product_jobs%ROWTYPE; run gmi.joint_runs%ROWTYPE;
    execution gmi.model_executions%ROWTYPE; prior gmi.product_root_extraction_inputs%ROWTYPE;
    fields jsonb; scope jsonb; stream_names text[]; f jsonb; u jsonb; command jsonb; material jsonb;
BEGIN
    IF p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.require_product_job_model_phase(p_owner,p_request,'research') IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Root extraction owner unavailable.'; END IF;
    SELECT * INTO STRICT job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    SELECT r.* INTO STRICT run FROM gmi.joint_runs r JOIN gmi.daily_product_operations o
        ON o.kind='research' AND o.operation_id=r.run_id AND o.owner_user_id=r.owner_user_id
        WHERE r.owner_user_id=p_owner AND r.run_id=p_op AND o.attempt_id=p_request;
    SELECT * INTO STRICT execution FROM gmi.model_executions
        WHERE owner_user_id=p_owner AND kind='research' AND operation_id=p_op AND stage='extraction';
    IF job.kind<>'report' OR job.closed_at IS NOT NULL OR job.cancellation_requested_at IS NOT NULL
       OR job.request_sha256 IS DISTINCT FROM p_product_hash
       OR (p_material IS NOT NULL AND run.deadline IS DISTINCT FROM p_deadline)
       OR (p_material IS NULL AND p_deadline IS NOT NULL)
       OR execution.binding->>'request_sha256' IS DISTINCT FROM p_hash
       OR p_hash IS NULL OR run.deadline<=clock_timestamp() OR job.execution_deadline<=clock_timestamp()
       OR NOT EXISTS (SELECT 1 FROM gmi.daily_product_attempts a WHERE a.owner_user_id=p_owner
           AND a.attempt_id=p_request AND a.state#>>'{execution_budget,root_wait}'='root-role-wait-v1'
           AND p_plan_hash IS NOT NULL AND a.state#>>'{execution_budget,plan_sha256}'=p_plan_hash
           AND a.state->>'original' IS NULL AND a.state->>'closed_at' IS NULL)
    THEN RAISE EXCEPTION 'Root extraction binding unavailable.'; END IF;
    IF gmi.joint_source_command(p_owner,p_op,CASE WHEN p_material IS NULL THEN 'publish' ELSE 'model' END,
        run.manifest_id,run.scope_sha256,NULL,NULL,NULL,NULL,NULL)->>'outcome'
        IS DISTINCT FROM (CASE WHEN p_material IS NULL THEN 'publication_ready' ELSE 'model_ready' END)
    THEN RAISE EXCEPTION 'Root extraction source authority unavailable.'; END IF;
    SELECT * INTO prior FROM gmi.product_root_extraction_inputs
        WHERE owner_user_id=p_owner AND request_id=p_request;
    command:=convert_from(job.command_content,'UTF8')::jsonb->'command';
    material:=COALESCE(p_material,prior.material);
    IF ((material ? 'publication_reference' AND NOT material ? 'publication_sources') OR EXISTS (SELECT 1 FROM jsonb_array_elements(material->'facts') fact
        WHERE jsonb_typeof(fact)='string')) AND command->>'steam_projection_sha256' IS NULL THEN
        IF NOT EXISTS (SELECT 1 FROM gmi.automatic_reports r JOIN gmi.automatic_report_artifacts a USING(owner_user_id,report_id)
            WHERE r.owner_user_id=p_owner AND r.report_id=command#>>'{parent,report_id}' AND r.lifecycle_state='active'
              AND r.report_family='joint_game_evidence' AND a.artifact_kind='json' AND a.sha256=command#>>'{parent,original_sha256}'
              AND r.regeneration_descriptor->'scope'=command#>'{identity,scope}')
        THEN RAISE EXCEPTION 'Immutable root source unavailable.'; END IF;
    END IF;
    FOR f IN SELECT entry FROM jsonb_array_elements(material->'outcomes') entry LOOP
        IF f->>'binding_reference' IS DISTINCT FROM run.manifest_id::text
           OR f-ARRAY['stream','requested','disposition','coverage','reason','attempt_at','started_at','ended_at',
               'supplier_observed_at','supplier_updated_at','attempt_count','authorized_dispatch_count','observed_response_count',
               'supplier_internal_count','received_count','excluded_count','retained_count','binding_reference',
               'use_grant_reference','limitations']<>'{}'::jsonb
           OR jsonb_typeof(f->'limitations') IS DISTINCT FROM 'array' OR jsonb_array_length(f->'limitations')>12
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(f->'limitations') note
               WHERE jsonb_typeof(note)<>'string' OR char_length(note#>>'{}')>500)
           OR (f->>'disposition'='acquired' AND NOT EXISTS(
               SELECT 1 FROM gmi.joint_source_grants g WHERE g.owner_user_id=p_owner AND g.scope_sha256=run.scope_sha256
                 AND g.grant_id::text=f->>'use_grant_reference' AND NOT g.revoked
                 AND g.starts_at<=clock_timestamp() AND g.ends_at>clock_timestamp()
                 AND g.provider=CASE WHEN f->>'stream' IN('steam_store','steam_reviews') THEN 'steam' ELSE f->>'stream' END))
        THEN RAISE EXCEPTION 'Root source outcome unavailable.'; END IF;
    END LOOP;
    IF p_material IS NOT NULL THEN
        SELECT m.scope INTO STRICT scope FROM gmi.joint_identity_manifests m
            WHERE m.manifest_id=run.manifest_id AND m.owner_user_id=p_owner AND m.scope_sha256=run.scope_sha256;
        IF octet_length(p_material::text)>2097152 OR jsonb_typeof(p_material) IS DISTINCT FROM 'object'
           OR NOT (p_material ?& ARRAY['command_sha256','facts','outcomes','critic_high','critic_low'])
           OR p_material-ARRAY['command_sha256','facts','outcomes','critic_high','critic_low','publication_reference','publication_sources']<>'{}'::jsonb
           OR (p_material ? 'publication_reference' AND (jsonb_typeof(p_material->'publication_reference') IS DISTINCT FROM 'string'
               OR p_material->>'publication_reference' !~ '^[0-9a-f]{64}$'))
           OR p_material->>'command_sha256' IS DISTINCT FROM job.command_sha256
           OR jsonb_typeof(p_material->'facts') IS DISTINCT FROM 'array' OR jsonb_array_length(p_material->'facts')>64
           OR jsonb_typeof(p_material->'outcomes') IS DISTINCT FROM 'array' OR jsonb_array_length(p_material->'outcomes')<>6
           OR EXISTS(SELECT 1 FROM jsonb_each(p_material) b WHERE b.key IN('critic_high','critic_low')
               AND (jsonb_typeof(b.value)<>'array' OR jsonb_array_length(b.value)>14
                 OR EXISTS(SELECT 1 FROM jsonb_array_elements(b.value) k WHERE jsonb_typeof(k)<>'string'
                    OR k#>>'{}' !~ '^fact-[0-9a-f]{12}$')))
           OR execution.response_id IS NOT NULL
        THEN RAISE EXCEPTION 'Root extraction material unavailable.'; END IF;
        SELECT array_agg(entry->>'stream' ORDER BY n) INTO stream_names
            FROM jsonb_array_elements(p_material->'outcomes') WITH ORDINALITY x(entry,n);
        IF stream_names IS DISTINCT FROM ARRAY['igdb','wikidata','steam_store','steam_reviews','opencritic','itad']
        THEN RAISE EXCEPTION 'Root source outcomes unavailable.'; END IF;
        FOR f IN SELECT * FROM jsonb_array_elements(p_material->'facts') LOOP
            IF jsonb_typeof(f)='string' THEN
                IF f#>>'{}' !~ '^fact-[0-9a-f]{12}$'
                THEN RAISE EXCEPTION 'Root source reference unavailable.'; END IF;
                CONTINUE;
            END IF;
            SELECT entry INTO u FROM jsonb_array_elements(scope->'use_versions') entry
                WHERE entry->>'stream'=f->>'stream';
            IF jsonb_typeof(f) IS DISTINCT FROM 'object'
               OR f-ARRAY['fact_id','source_id','stream','kind','section_id','locator','statement','language','polarity','model_eligible']<>'{}'::jsonb
               OR NOT (f ?& ARRAY['fact_id','source_id','stream','kind','section_id','locator','statement','language','polarity','model_eligible'])
               OR f->>'fact_id' !~ '^fact-[0-9a-f]{12}$' OR f->>'source_id' !~ '^src-[0-9a-f]{12}$'
               OR jsonb_typeof(f->'statement') IS DISTINCT FROM 'string' OR char_length(f->>'statement') NOT BETWEEN 1 AND 4000
               OR f->'model_eligible' IS DISTINCT FROM 'true'::jsonb OR u->'storage' IS DISTINCT FROM 'true'::jsonb
               OR (u->>'retention_until')::timestamptz<job.execution_deadline
               OR u->(CASE WHEN f->>'kind' IN('metadata','critic_metric','offer','steam_offer')
                   THEN 'model_metrics' ELSE 'model_text' END) IS DISTINCT FROM 'true'::jsonb
               OR (f->>'stream'='steam_store' AND
                   command->>'steam_projection_sha256' IS NOT NULL)
            THEN RAISE EXCEPTION 'Root source retention unavailable.'; END IF;
        END LOOP;
"""
    + validate_sources()
    + """
        INSERT INTO gmi.product_root_extraction_inputs
            (owner_user_id,request_id,operation_id,request_sha256,material) VALUES(p_owner,p_request,p_op,p_hash,p_material)
            ON CONFLICT (owner_user_id,request_id) DO NOTHING;
    ELSIF execution.response_id IS NULL OR execution.observation->>'response_id' IS DISTINCT FROM execution.response_id
       OR execution.observation->'binding' IS DISTINCT FROM execution.binding
       OR execution.observation->>'status' IS DISTINCT FROM execution.remote_status THEN
        RAISE EXCEPTION 'Root response is unobserved.';
    END IF;
    SELECT * INTO STRICT prior FROM gmi.product_root_extraction_inputs
        WHERE owner_user_id=p_owner AND request_id=p_request;
    IF prior.operation_id<>p_op OR prior.request_sha256<>p_hash
       OR (p_material IS NOT NULL AND prior.material IS DISTINCT FROM p_material)
    THEN RAISE EXCEPTION 'Root extraction checkpoint conflict.'; END IF;
    RETURN CASE WHEN p_material IS NULL THEN jsonb_build_object('observation',execution.observation,
        'synthesis_observation',(SELECT e.observation FROM gmi.model_executions e WHERE e.owner_user_id=p_owner
            AND e.operation_id=p_op AND e.kind='research' AND e.stage='synthesis' AND e.binding=e.observation->'binding'
            AND e.response_id=e.observation->>'response_id' AND e.remote_status=e.observation->>'status'),
        'funded_handoff',prior.parked_fence IS NOT NULL AND job.fence>prior.parked_fence
            AND gmi.root_reservation_available(job,clock_timestamp()),
        'worker_expires_at',job.lease_expires_at,'material',prior.material,'window',jsonb_build_object('profile','root-role-wait-v1',
            'owner_user_id',job.owner_user_id,'request_id',job.request_id,'request_sha256',job.request_sha256,
            'plan_sha256',p_plan_hash,'operation_id',run.run_id,'started_at',run.deadline-interval '1110 seconds',
            'deadline_at',run.deadline)) ELSE 'true'::jsonb END;
END;
$input$;
"""
)
