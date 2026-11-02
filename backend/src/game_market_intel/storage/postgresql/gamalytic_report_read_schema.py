"""Report-owned commercial custody, independent of later analysis publication."""

# Fixed reviewed SQL; no caller-selected identifiers or import-time installation.
# ruff: noqa: E501
SIGNATURE = "read_saved_gamalytic_report(uuid,text)"

READ = """
CREATE FUNCTION gmi.read_saved_gamalytic_report(p_owner uuid,p_report text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $commercial_report_read$
DECLARE execution gmi.automatic_research_plans%ROWTYPE;
    frozen gmi.uniform_research_policies%ROWTYPE;
    attempt gmi.daily_product_attempts%ROWTYPE;
    item gmi.gamalytic_collection_phases%ROWTYPE;
    original jsonb; expected text[]; name text; value jsonb; stamp timestamptz;
    inventory jsonb:='[]'; comparison jsonb:=NULL; audience_input jsonb:=NULL;
    source_input jsonb; found_count integer;
BEGIN
    IF p_owner IS NULL OR p_report IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_report !~ '^report-[0-9a-f]{12}$'
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR NOT EXISTS(SELECT 1 FROM gmi.automatic_reports r
            JOIN gmi.automatic_report_artifacts a USING(owner_user_id,report_id)
            WHERE r.owner_user_id=p_owner AND r.report_id=p_report
              AND r.lifecycle_state='active' AND a.artifact_kind='json'
              AND a.sha256=encode(sha256(a.content),'hex'))
    THEN RAISE EXCEPTION 'Owned commercial report unavailable.'; END IF;
    SELECT count(*) INTO found_count FROM gmi.daily_product_attempts a
        WHERE a.owner_user_id=p_owner AND a.state->>'kind'='report'
          AND a.state#>>'{original,report_id}'=p_report;
    IF found_count=0 THEN RETURN NULL; END IF;
    IF found_count<>1 THEN RAISE EXCEPTION 'Commercial report attempt is ambiguous.'; END IF;
    SELECT * INTO attempt FROM gmi.daily_product_attempts a
        WHERE a.owner_user_id=p_owner AND a.state->>'kind'='report'
          AND a.state#>>'{original,report_id}'=p_report;
    SELECT * INTO execution FROM gmi.automatic_research_plans e
        WHERE e.owner_user_id=p_owner AND e.attempt_id=attempt.attempt_id;
    IF execution.attempt_id IS NULL THEN
        IF attempt.state#>>'{execution_budget,plan_sha256}' IS NOT NULL
        THEN RAISE EXCEPTION 'Commercial report plan is missing.'; END IF;
        RETURN NULL;
    END IF;
    SELECT * INTO frozen FROM gmi.uniform_research_policies WHERE revision=execution.policy_revision;
    original:=attempt.state->'original';
    IF frozen.revision IS NULL
       OR execution.sha256 IS DISTINCT FROM encode(sha256(execution.content),'hex')
       OR execution.plan IS DISTINCT FROM convert_from(execution.content,'UTF8')::jsonb
       OR execution.plan->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR execution.plan->>'attempt_id' IS DISTINCT FROM attempt.attempt_id::text
       OR execution.plan->>'request_sha256' IS DISTINCT FROM execution.request_sha256
       OR attempt.state->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR attempt.state->>'attempt_id' IS DISTINCT FROM attempt.attempt_id::text
       OR attempt.state->>'request_sha256' IS DISTINCT FROM execution.request_sha256
       OR attempt.state#>>'{execution_budget,plan_sha256}' IS DISTINCT FROM execution.sha256
       OR frozen.sha256 IS DISTINCT FROM encode(sha256(frozen.content),'hex')
       OR frozen.policy IS DISTINCT FROM convert_from(frozen.content,'UTF8')::jsonb
       OR execution.plan->'policy' IS DISTINCT FROM frozen.policy
       OR NOT EXISTS(SELECT 1 FROM gmi.automatic_report_artifacts a
            WHERE a.owner_user_id=p_owner AND a.report_id=p_report AND a.artifact_kind='json'
              AND a.sha256=original->>'content_sha256'
              AND a.sha256=encode(sha256(a.content),'hex'))
    THEN RAISE EXCEPTION 'Commercial report plan or original differs.'; END IF;
    IF execution.plan->>'version' IN(
        'automatic-research-plan-v1','automatic-research-plan-v2','automatic-research-plan-v3',
        'automatic-research-plan-v4','automatic-research-plan-v5')
       AND COALESCE(frozen.policy->'gamalytic','null'::jsonb)='null'::jsonb
    THEN RETURN NULL; END IF;
    IF execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v6'
       OR frozen.policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v8'
       OR jsonb_typeof(frozen.policy#>'{gamalytic,maximum_comparison_details}') IS DISTINCT FROM 'number'
       OR COALESCE(frozen.policy#>>'{gamalytic,maximum_comparison_details}','') !~ '^[0-5]$'
    THEN RAISE EXCEPTION 'Commercial report plan version differs.'; END IF;
    expected:=CASE WHEN (frozen.policy#>>'{gamalytic,maximum_comparison_details}')::integer>0
        THEN ARRAY['commercial_target','commercial_comparisons'] ELSE ARRAY['commercial_target'] END;
    IF EXISTS(SELECT 1 FROM gmi.gamalytic_collection_phases p
        WHERE p.owner_user_id=p_owner AND p.attempt_id=attempt.attempt_id
          AND NOT p.phase=ANY(expected))
    THEN RAISE EXCEPTION 'Commercial report phase inventory differs.'; END IF;
    FOREACH name IN ARRAY expected LOOP
        SELECT * INTO item FROM gmi.gamalytic_collection_phases p
            WHERE p.owner_user_id=p_owner AND p.attempt_id=attempt.attempt_id AND p.phase=name;
        IF item.operation_id IS NOT NULL THEN
            IF item.sha256 IS DISTINCT FROM encode(sha256(item.content),'hex')
               OR item.binding IS DISTINCT FROM convert_from(item.content,'UTF8')::jsonb
               OR item.binding->>'owner_user_id' IS DISTINCT FROM p_owner::text
               OR item.binding->>'attempt_id' IS DISTINCT FROM attempt.attempt_id::text
               OR item.binding->>'request_sha256' IS DISTINCT FROM execution.request_sha256
               OR item.binding->>'execution_sha256' IS DISTINCT FROM execution.sha256
               OR item.binding->>'policy_sha256' IS DISTINCT FROM frozen.sha256
               OR item.binding#>>'{preview,phase,phase}' IS DISTINCT FROM name
               OR item.binding#>>'{preview,operation_id}' IS DISTINCT FROM item.operation_id::text
               OR item.result_content IS DISTINCT FROM gmi.read_gamalytic_phase_result_internal(
                    p_owner,attempt.attempt_id,name,item.sha256)
               OR (item.result_content IS NULL) IS DISTINCT FROM (item.result_sha256 IS NULL)
               OR (item.result_content IS NULL) IS DISTINCT FROM (item.published_at IS NULL)
            THEN RAISE EXCEPTION 'Commercial report phase custody differs.'; END IF;
        END IF;
        IF item.result_content IS NOT NULL THEN
            value:=convert_from(item.result_content,'UTF8')::jsonb;
            stamp:=(value->>'completed_at')::timestamptz;
            IF item.result_sha256 IS DISTINCT FROM encode(sha256(item.result_content),'hex')
               OR stamp IS NULL OR NOT isfinite(stamp) OR NOT isfinite(item.published_at)
               OR COALESCE(value->>'version','') NOT IN(
                    'gamalytic-phase-result-v1','gamalytic-phase-result-v2','gamalytic-phase-result-v3')
               OR value->'binding' IS DISTINCT FROM item.binding
               OR stamp<item.registered_at OR stamp>item.published_at
               OR stamp<(item.binding#>>'{preview,phase,started_at}')::timestamptz
               OR stamp>=(execution.plan->>'deadline_at')::timestamptz
               OR (value->>'version'='gamalytic-phase-result-v3'
                    AND stamp<(item.binding#>>'{preview,phase,deadline_at}')::timestamptz)
               OR (value->>'version'<>'gamalytic-phase-result-v3'
                    AND stamp>=(item.binding#>>'{preview,phase,deadline_at}')::timestamptz)
               OR (name='commercial_target' AND stamp>(original->>'bound_at')::timestamptz)
            THEN RAISE EXCEPTION 'Commercial report completion differs.'; END IF;
            IF name='commercial_comparisons' THEN
                -- Reuse independent B custody, including retention and original
                -- bytes. Never derive this seal from the commercial payload.
                source_input:=gmi.read_automatic_news_input(p_owner,attempt.attempt_id,execution.sha256);
                IF source_input->'collection' IS NULL OR source_input->'collection'='null'::jsonb
                   OR source_input->'attempt' IS DISTINCT FROM attempt.state
                   OR source_input->>'execution' IS DISTINCT FROM encode(execution.content,'hex')
                THEN RAISE EXCEPTION 'Commercial comparison source custody differs.'; END IF;
                comparison:=jsonb_build_object(
                    'run_id',source_input#>>'{collection,run_id}',
                    'binding_sha256',source_input#>>'{collection,binding_sha256}',
                    'bundle_sha256',source_input#>>'{collection,bundle_sha256}',
                    'collected_at',source_input#>>'{collection,closed_at}');
            END IF;
        END IF;
        inventory:=inventory||jsonb_build_array(jsonb_build_object(
            'phase',name,'content',encode(item.result_content,'hex'),'sha256',item.result_sha256));
    END LOOP;
    IF COALESCE(frozen.policy->'language_profile','null'::jsonb)<>'null'::jsonb THEN
        -- A sealed B source survives missing later commercial/news/model stages.
        -- Reuse the comparison capture when present; never rebuild it twice.
        IF source_input IS NULL AND EXISTS(
            SELECT 1 FROM gmi.competition_collection_runs r
            WHERE r.owner_user_id=p_owner AND r.product_attempt_id=attempt.attempt_id
              AND (r.state='collected' OR r.bundle_sha256 IS NOT NULL
                  OR EXISTS(SELECT 1 FROM gmi.competition_collection_artifacts b
                      WHERE b.owner_user_id=r.owner_user_id AND b.run_id=r.run_id)))
        THEN
            source_input:=gmi.read_automatic_news_input(p_owner,attempt.attempt_id,execution.sha256);
        END IF;
        IF source_input IS NOT NULL THEN
            IF source_input->'collection' IS NULL OR source_input->'collection'='null'::jsonb
               OR source_input->'attempt' IS DISTINCT FROM attempt.state
               OR source_input->>'execution' IS DISTINCT FROM encode(execution.content,'hex')
            THEN RAISE EXCEPTION 'Audience source custody differs.'; END IF;
            audience_input:=source_input;
        END IF;
    END IF;
    -- Missing/unsealed material remains explicit. A corrupt or expired sealed
    -- source raises above, never silently becomes missing. No work is started.
    RETURN jsonb_build_object('execution',encode(execution.content,'hex'),
        'execution_sha256',execution.sha256,'attempt',attempt.state,
        'phases',inventory,'comparison',comparison,'audience_input',audience_input);
END;
$commercial_report_read$;
REVOKE ALL ON FUNCTION gmi.read_saved_gamalytic_report(uuid,text)
    FROM gmi_authenticated_runtime,PUBLIC;
"""
