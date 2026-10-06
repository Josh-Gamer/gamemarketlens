"""Strategic admission and two-role accounting in short, session-bound transactions."""

CONFIGURE = """
CREATE FUNCTION gmi.configure_strategy(p_owner uuid,p_plan jsonb,p_enabled boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $strategy_configure$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    cost jsonb;
    grant_row jsonb;
BEGIN
    PERFORM gmi.password_policy_lock();
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF p_enabled IS false AND EXISTS(SELECT 1 FROM gmi.strategy_control
        WHERE owner_user_id=p_owner AND plan=p_plan) THEN
        UPDATE gmi.strategy_control SET enabled=false WHERE owner_user_id=p_owner;
        RETURN true;
    END IF;
    cost:=p_plan->'cost';
    IF p_owner IS NULL OR p_enabled IS NULL OR control.singleton IS NULL
       OR jsonb_typeof(p_plan) IS DISTINCT FROM 'object'
       OR octet_length(p_plan::text)>16384
       OR p_plan-ARRAY['version','owner_user_id','authorization_reference','expires_at',
            'cost','source_grants','maximum_subjects','model_calls','source_calls',
            'role_concurrency','correction_calls','deadline_seconds',
            'synthesis_input_bytes','review_input_bytes']<>'{}'::jsonb
       OR (SELECT count(*) FROM jsonb_object_keys(p_plan))<>14
       OR NULLIF(p_plan->>'expires_at','') IS NULL
       OR NOT isfinite((p_plan->>'expires_at')::timestamptz)
       OR NULLIF(cost->>'version','') IS NULL
       OR p_plan->>'version' IS DISTINCT FROM 'strategic-plan-v1'
       OR p_plan->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR NULLIF(p_plan->>'authorization_reference','') IS NULL
       OR (p_plan->>'expires_at')::timestamptz<=clock_timestamp()
       OR p_plan->'maximum_subjects' IS DISTINCT FROM '6'::jsonb
       OR p_plan->'model_calls' IS DISTINCT FROM '2'::jsonb
       OR p_plan->'source_calls' IS DISTINCT FROM '0'::jsonb
       OR p_plan->'correction_calls' IS DISTINCT FROM '0'::jsonb
       OR p_plan->'role_concurrency' IS DISTINCT FROM '1'::jsonb
       OR p_plan->'deadline_seconds' IS DISTINCT FROM '120'::jsonb
       OR p_plan->'synthesis_input_bytes' IS DISTINCT FROM '262144'::jsonb
       OR p_plan->'review_input_bytes' IS DISTINCT FROM '524288'::jsonb
       OR jsonb_typeof(p_plan->'source_grants') IS DISTINCT FROM 'array'
       OR jsonb_array_length(p_plan->'source_grants') NOT BETWEEN 1 AND 6
       OR cost->'request_bytes' IS DISTINCT FROM '1048576'::jsonb
       OR cost ? 'translation_output'
       OR (cost-ARRAY['version','extraction_output','synthesis_output','request_bytes'])
          IS DISTINCT FROM
          (control.policy-ARRAY['version','extraction_output','synthesis_output','request_bytes'])
       OR NOT (
           (cost->>'model'='gpt-6-luna'
            AND cost->>'version'='strategic-core-gpt6-v1'
            AND cost->'synthetic'='false'::jsonb
            AND cost->'extraction_output'='16384'::jsonb
            AND cost->'synthesis_output'='8192'::jsonb)
           OR (cost->>'model'='synthetic-model'
            AND cost->>'version'='strategic-core-synthetic-v1'
            AND cost->'synthetic'='true'::jsonb
            AND cost->'extraction_output'='512'::jsonb
            AND cost->'synthesis_output'='512'::jsonb))
    THEN RAISE EXCEPTION 'Strategic configuration unavailable.'; END IF;
    FOR grant_row IN SELECT value FROM jsonb_array_elements(p_plan->'source_grants') LOOP
        IF jsonb_typeof(grant_row) IS DISTINCT FROM 'object'
           OR grant_row-ARRAY['version','stream','original_use_version',
                'authorization_reference','model_text','model_metrics','display',
                'export','storage','synthetic','expires_at']<>'{}'::jsonb
           OR (SELECT count(*) FROM jsonb_object_keys(grant_row))<>11
           OR grant_row->>'version' IS DISTINCT FROM 'strategic-source-use-v1'
           OR grant_row->>'stream' NOT IN
                ('igdb','wikidata','steam_store','steam_reviews','opencritic','itad')
           OR NULLIF(grant_row->>'stream','') IS NULL
           OR NULLIF(grant_row->>'original_use_version','') IS NULL
           OR NULLIF(grant_row->>'authorization_reference','') IS NULL
           OR NULLIF(grant_row->>'expires_at','') IS NULL
           OR NOT isfinite((grant_row->>'expires_at')::timestamptz)
           OR (grant_row->>'expires_at')::timestamptz<=clock_timestamp()
           OR (grant_row->>'expires_at')::timestamptz>(p_plan->>'expires_at')::timestamptz
           OR grant_row->'synthetic' IS DISTINCT FROM cost->'synthetic'
           OR EXISTS(SELECT 1 FROM unnest(ARRAY['model_text','model_metrics','display',
                'export','storage','synthetic']) AS k
                WHERE jsonb_typeof(grant_row->k) IS DISTINCT FROM 'boolean')
        THEN RAISE EXCEPTION 'Strategic source authorization unavailable.'; END IF;
    END LOOP;
    IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_plan->'source_grants') AS g
        GROUP BY g->>'stream',g->>'original_use_version' HAVING count(*)>1)
    THEN RAISE EXCEPTION 'Ambiguous strategic source authorization.'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.strategy_attempts WHERE owner_user_id=p_owner
        AND state IN ('reserved','running','uncertain')) AND EXISTS(
        SELECT 1 FROM gmi.strategy_control WHERE owner_user_id=p_owner
            AND plan IS DISTINCT FROM p_plan)
    THEN RAISE EXCEPTION 'Retain the active strategic policy.'; END IF;
    INSERT INTO gmi.strategy_control(owner_user_id,plan,enabled)
        VALUES(p_owner,p_plan,p_enabled)
        ON CONFLICT(owner_user_id) DO UPDATE SET
            plan=excluded.plan,enabled=excluded.enabled;
    RETURN true;
END;
$strategy_configure$;
"""  # noqa: E501

COMMAND = """
CREATE FUNCTION gmi.strategy_command(
    p_owner uuid,p_report text,p_run uuid,p_action text,p_stage text,p_prior uuid,
    p_binding text,p_plan jsonb,p_inputs jsonb,p_amount bigint,p_payload bytea
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $strategy_command$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    account gmi.research_cost_owners%ROWTYPE;
    configuration gmi.strategy_control%ROWTYPE;
    item gmi.strategy_attempts%ROWTYPE;
    previous gmi.strategy_attempts%ROWTYPE;
    report_row gmi.automatic_reports%ROWTYPE;
    original gmi.automatic_report_artifacts%ROWTYPE;
    input_row jsonb;
    document jsonb;
    cost jsonb;
    proof_session uuid;
    proof_digest bytea;
    proof_policy text;
    stage_state text;
    reserved bigint;
    spent bigint;
    released bigint:=0;
    synthesis_reserve bigint;
    review_reserve bigint;
    stamp timestamptz;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_owner IS NULL OR p_report IS NULL OR p_report !~ '^report-[0-9a-f]{12}$'
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_action IS NULL
       OR p_action NOT IN ('reserve','dispatch','settle','complete','fail','inspect')
       OR (p_action<>'inspect' AND p_run IS NULL)
       OR (p_action NOT IN ('dispatch','settle') AND p_stage IS NOT NULL)
       OR (p_action IN ('dispatch','settle') AND
           (p_stage IS NULL OR p_stage NOT IN ('synthesis','review')))
       OR (p_action<>'reserve' AND (p_prior IS NOT NULL OR p_inputs IS NOT NULL))
       OR (p_action<>'settle' AND p_amount IS NOT NULL)
       OR (p_action<>'complete' AND p_payload IS NOT NULL)
    THEN RAISE EXCEPTION 'Strategic operation unavailable.'; END IF;
    proof_session:=NULLIF(current_setting('app.password_session_id',true),'')::uuid;
    proof_digest:=decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex');
    proof_policy:=NULLIF(current_setting('app.password_policy_version',true),'');
    IF proof_session IS NULL OR proof_digest IS NULL OR proof_policy IS NULL
    THEN RAISE EXCEPTION 'Strategic authorization unavailable.'; END IF;
    IF p_action NOT IN ('settle','fail') AND
       gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    IF p_action='inspect' THEN
        SELECT * INTO item FROM gmi.strategy_attempts
            WHERE owner_user_id=p_owner AND report_id=p_report
                AND (p_run IS NULL OR run_id=p_run)
            ORDER BY created_at DESC,run_id DESC LIMIT 1;
        RETURN CASE WHEN item.run_id IS NULL THEN jsonb_build_object('outcome','absent')
            ELSE to_jsonb(item)-ARRAY['session_id','credential_digest','session_policy'] END;
    END IF;
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO account FROM gmi.research_cost_owners WHERE owner_user_id=p_owner FOR UPDATE;
    SELECT * INTO configuration FROM gmi.strategy_control WHERE owner_user_id=p_owner FOR SHARE;
    IF control.singleton IS NULL OR account.owner_user_id IS NULL
    THEN RAISE EXCEPTION 'Strategic accounting unavailable.'; END IF;
    SELECT * INTO item FROM gmi.strategy_attempts
        WHERE run_id=p_run AND owner_user_id=p_owner AND report_id=p_report FOR UPDATE;
    IF p_action IN ('reserve','dispatch','complete') THEN
        IF configuration.owner_user_id IS NULL OR NOT configuration.enabled
           OR configuration.plan IS DISTINCT FROM p_plan
           OR (p_plan->>'expires_at')::timestamptz<=clock_timestamp()
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_plan->'source_grants') AS g
                WHERE (g->>'expires_at')::timestamptz<=clock_timestamp())
           OR ((p_plan->'cost')-ARRAY[
                'version','extraction_output','synthesis_output','request_bytes'])
              IS DISTINCT FROM (control.policy-ARRAY[
                'version','extraction_output','synthesis_output','request_bytes'])
           OR NOT control.enabled OR NOT account.eligible
           OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
                WHERE m.owner_user_id=p_owner AND gmi.private_research_member(p_owner,m.trial_id))
        THEN RAISE EXCEPTION 'Strategic admission unavailable.'; END IF;
        IF p_action='reserve' THEN
            IF jsonb_typeof(p_inputs) IS DISTINCT FROM 'array'
               OR jsonb_array_length(p_inputs) NOT BETWEEN 1 AND 6
               OR p_inputs->0->>'report_id' IS DISTINCT FROM p_report
               OR p_binding IS NULL OR p_binding !~ '^[0-9a-f]{64}$'
            THEN RAISE EXCEPTION 'Strategic originals unavailable.'; END IF;
        ELSE
            p_inputs:=(SELECT jsonb_agg(jsonb_build_object(
                'report_id',report_id,'original_sha256',original_sha256) ORDER BY report_id)
                FROM gmi.strategy_inputs WHERE owner_user_id=p_owner AND run_id=p_run);
            IF p_inputs IS NULL THEN RAISE EXCEPTION 'Strategic originals unavailable.'; END IF;
        END IF;
        FOR input_row IN SELECT value FROM jsonb_array_elements(p_inputs)
            ORDER BY value->>'report_id' LOOP
            SELECT * INTO report_row FROM gmi.automatic_reports
                WHERE owner_user_id=p_owner AND report_id=input_row->>'report_id' FOR UPDATE;
            SELECT * INTO original FROM gmi.automatic_report_artifacts
                WHERE owner_user_id=p_owner AND report_id=input_row->>'report_id'
                    AND artifact_kind='json';
            IF report_row.lifecycle_state IS DISTINCT FROM 'active'
               OR report_row.report_family IS DISTINCT FROM 'joint_game_evidence'
               OR original.sha256 IS DISTINCT FROM input_row->>'original_sha256'
               OR original.sha256 IS DISTINCT FROM encode(sha256(original.content),'hex')
            THEN RAISE EXCEPTION 'Strategic originals changed.'; END IF;
        END LOOP;
    END IF;
    stamp:=clock_timestamp();
    IF p_action='reserve' THEN
        SELECT * INTO previous FROM gmi.strategy_attempts
            WHERE owner_user_id=p_owner AND report_id=p_report
            ORDER BY created_at DESC,run_id DESC LIMIT 1;
        IF item.run_id IS NOT NULL
           OR previous.run_id IS DISTINCT FROM p_prior
           OR (previous.run_id IS NOT NULL AND previous.state NOT IN ('completed','failed'))
           OR control.active_count>=control.max_active OR account.active_count>=account.max_active
        THEN RAISE EXCEPTION 'Strategic attempt already exists or is unavailable.'; END IF;
        cost:=p_plan->'cost';
        synthesis_reserve:=(cost->>'input_ceiling')::bigint*(cost->>'input_rate')::bigint
            +(cost->>'extraction_output')::bigint*(cost->>'output_rate')::bigint;
        review_reserve:=(cost->>'input_ceiling')::bigint*(cost->>'input_rate')::bigint
            +(cost->>'synthesis_output')::bigint*(cost->>'output_rate')::bigint;
        reserved:=synthesis_reserve+review_reserve;
        IF reserved IS NULL OR reserved NOT BETWEEN 1 AND 9000000000000000
           OR (control.limit_units IS NOT NULL AND
                control.spent_units+control.held_units+reserved>control.limit_units)
           OR (account.limit_units IS NOT NULL AND
                account.spent_units+account.held_units+reserved>account.limit_units)
        THEN RAISE EXCEPTION 'Strategic budget unavailable.'; END IF;
        INSERT INTO gmi.strategy_attempts(run_id,owner_user_id,report_id,binding_sha256,
            plan,synthesis_reserved,review_reserved,session_id,credential_digest,session_policy)
        VALUES(p_run,p_owner,p_report,p_binding,p_plan,synthesis_reserve,review_reserve,
            proof_session,proof_digest,proof_policy);
        INSERT INTO gmi.strategy_inputs(owner_user_id,run_id,report_id,original_sha256)
            SELECT p_owner,p_run,value->>'report_id',value->>'original_sha256'
            FROM jsonb_array_elements(p_inputs);
        UPDATE gmi.research_cost_control SET held_units=held_units+reserved,
            active_count=active_count+1 WHERE singleton=1;
        UPDATE gmi.research_cost_owners SET held_units=held_units+reserved,
            active_count=active_count+1 WHERE owner_user_id=p_owner;
    ELSE
        IF item.run_id IS NULL OR item.plan IS DISTINCT FROM p_plan
           OR item.binding_sha256 IS DISTINCT FROM p_binding
           OR item.session_id IS DISTINCT FROM proof_session
           OR item.credential_digest IS DISTINCT FROM proof_digest
           OR item.session_policy IS DISTINCT FROM proof_policy
        THEN RAISE EXCEPTION 'Strategic execution binding unavailable.'; END IF;
        stamp:=greatest(stamp,item.updated_at);
        stage_state:=CASE p_stage WHEN 'synthesis' THEN item.synthesis_state ELSE item.review_state END;
        reserved:=CASE p_stage WHEN 'synthesis' THEN item.synthesis_reserved ELSE item.review_reserved END;
        spent:=CASE p_stage WHEN 'synthesis' THEN item.synthesis_spent ELSE item.review_spent END;
        IF p_action='dispatch' THEN
            IF item.state NOT IN ('reserved','running') OR stage_state<>'reserved'
               OR (p_stage='review' AND item.synthesis_state<>'settled')
               OR stamp>item.created_at+interval '120 seconds'
            THEN RAISE EXCEPTION 'Strategic dispatch unavailable.'; END IF;
            UPDATE gmi.strategy_attempts SET state='running',updated_at=stamp,
                synthesis_state=CASE p_stage WHEN 'synthesis' THEN 'dispatched' ELSE synthesis_state END,
                review_state=CASE p_stage WHEN 'review' THEN 'dispatched' ELSE review_state END
                WHERE run_id=p_run;
        ELSIF p_action='settle' THEN
            IF p_amount IS NULL OR p_amount<0 OR p_amount>reserved
               OR stage_state NOT IN ('dispatched','settled')
               OR (stage_state='settled' AND spent IS DISTINCT FROM p_amount)
            THEN RAISE EXCEPTION 'Strategic settlement unavailable.'; END IF;
            IF stage_state='dispatched' THEN
                UPDATE gmi.strategy_attempts SET updated_at=stamp,
                    synthesis_state=CASE p_stage WHEN 'synthesis' THEN 'settled' ELSE synthesis_state END,
                    review_state=CASE p_stage WHEN 'review' THEN 'settled' ELSE review_state END,
                    synthesis_spent=CASE p_stage WHEN 'synthesis' THEN p_amount ELSE synthesis_spent END,
                    review_spent=CASE p_stage WHEN 'review' THEN p_amount ELSE review_spent END
                    WHERE run_id=p_run;
                UPDATE gmi.research_cost_control SET held_units=held_units-reserved,
                    spent_units=spent_units+p_amount WHERE singleton=1;
                UPDATE gmi.research_cost_owners SET held_units=held_units-reserved,
                    spent_units=spent_units+p_amount WHERE owner_user_id=p_owner;
            END IF;
        ELSIF p_action='complete' THEN
            IF item.state<>'running' OR item.synthesis_state<>'settled'
               OR item.review_state<>'settled' OR p_payload IS NULL
               OR octet_length(p_payload) NOT BETWEEN 1 AND 1048576
               OR stamp>item.created_at+interval '120 seconds'
            THEN RAISE EXCEPTION 'Strategic publication unavailable.'; END IF;
            document:=convert_from(p_payload,'UTF8')::jsonb;
            IF document->>'schema_version' IS DISTINCT FROM 'saved_strategic_research_v1'
               OR document->'artifact'->>'analysis_id'
                    IS DISTINCT FROM 'strategy-' || replace(p_run::text,'-','')
            THEN RAISE EXCEPTION 'Strategic publication identity unavailable.'; END IF;
            IF jsonb_typeof(document#>'{artifact,bundle,scope,subjects}')
                    IS DISTINCT FROM 'array'
               OR document#>>'{artifact,bundle,scope,subjects,0,original_report_id}'
                    IS DISTINCT FROM p_report
               OR document#>'{artifact,bundle,synthetic}'
                    IS DISTINCT FROM item.plan#>'{cost,synthetic}'
               OR (SELECT jsonb_agg(jsonb_build_object(
                    'report_id',s->>'original_report_id',
                    'original_sha256',s->>'original_sha256')
                    ORDER BY s->>'original_report_id')
                    FROM jsonb_array_elements(
                        document#>'{artifact,bundle,scope,subjects}') AS s)
                    IS DISTINCT FROM p_inputs
            THEN RAISE EXCEPTION 'Strategic publication originals unavailable.'; END IF;
            INSERT INTO gmi.strategy_artifacts(owner_user_id,run_id,content,sha256)
                VALUES(p_owner,p_run,p_payload,encode(sha256(p_payload),'hex'));
            UPDATE gmi.strategy_attempts SET state='completed',updated_at=stamp,
                artifact_sha256=encode(sha256(p_payload),'hex'),slot_released=true WHERE run_id=p_run;
            UPDATE gmi.research_cost_control SET active_count=active_count-1 WHERE singleton=1;
            UPDATE gmi.research_cost_owners SET active_count=active_count-1 WHERE owner_user_id=p_owner;
        ELSIF p_action='fail' AND item.state NOT IN ('completed','failed') THEN
            released:=CASE item.synthesis_state WHEN 'reserved' THEN item.synthesis_reserved ELSE 0 END
                +CASE item.review_state WHEN 'reserved' THEN item.review_reserved ELSE 0 END;
            UPDATE gmi.strategy_attempts SET updated_at=stamp,
                synthesis_state=CASE synthesis_state WHEN 'reserved' THEN 'released' ELSE synthesis_state END,
                review_state=CASE review_state WHEN 'reserved' THEN 'released' ELSE review_state END,
                state=CASE WHEN 'dispatched' IN (synthesis_state,review_state) THEN 'uncertain' ELSE 'failed' END,
                slot_released='dispatched' NOT IN (synthesis_state,review_state)
                WHERE run_id=p_run;
            UPDATE gmi.research_cost_control SET held_units=held_units-released,
                active_count=active_count-CASE WHEN 'dispatched' IN
                    (item.synthesis_state,item.review_state) THEN 0 ELSE 1 END WHERE singleton=1;
            UPDATE gmi.research_cost_owners SET held_units=held_units-released,
                active_count=active_count-CASE WHEN 'dispatched' IN
                    (item.synthesis_state,item.review_state) THEN 0 ELSE 1 END WHERE owner_user_id=p_owner;
        END IF;
    END IF;
    SELECT * INTO item FROM gmi.strategy_attempts WHERE run_id=p_run AND owner_user_id=p_owner;
    RETURN to_jsonb(item)-ARRAY['session_id','credential_digest','session_policy'];
END;
$strategy_command$;
"""  # noqa: E501
