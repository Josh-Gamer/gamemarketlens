"""Inactive authenticated commercial readback, independent of strategic prose.

No installer, role grant or execution entry is added here. Legitimately retained
reports do not inherit the expired execution window or current policy revision.
"""

# Reviewed fixed SQL. Caller data never selects identifiers.
# ruff: noqa: E501
SIGNATURE = "read_saved_gamalytic_phases(uuid,text,uuid,text)"

READ = """
CREATE FUNCTION gmi.read_saved_gamalytic_phases(
    p_owner uuid,p_report text,p_attempt uuid,p_execution text)
RETURNS TABLE(phase text,content bytea)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $saved_commercial_read$
DECLARE execution gmi.automatic_research_plans%ROWTYPE;
    frozen gmi.uniform_research_policies%ROWTYPE;
    attempt gmi.daily_product_attempts%ROWTYPE;
    item gmi.gamalytic_collection_phases%ROWTYPE;
    expected text[]; name text; value jsonb; original jsonb; stamp timestamptz;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_report IS NULL OR p_execution IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_report !~ '^report-[0-9a-f]{12}$' OR p_execution !~ '^[0-9a-f]{64}$'
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Saved commercial read unavailable.'; END IF;
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT * INTO frozen FROM gmi.uniform_research_policies WHERE revision=execution.policy_revision;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    original:=attempt.state->'original';
    IF execution.attempt_id IS NULL OR frozen.revision IS NULL OR attempt.attempt_id IS NULL
       OR execution.sha256 IS DISTINCT FROM p_execution
       OR execution.sha256 IS DISTINCT FROM encode(sha256(execution.content),'hex')
       OR execution.plan IS DISTINCT FROM convert_from(execution.content,'UTF8')::jsonb
       OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v6'
       OR execution.plan->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR execution.plan->>'attempt_id' IS DISTINCT FROM p_attempt::text
       OR execution.plan->>'request_sha256' IS DISTINCT FROM execution.request_sha256
       OR attempt.state->>'request_sha256' IS DISTINCT FROM execution.request_sha256
       OR frozen.sha256 IS DISTINCT FROM encode(sha256(frozen.content),'hex')
       OR frozen.policy IS DISTINCT FROM convert_from(frozen.content,'UTF8')::jsonb
       OR frozen.policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v8'
       OR execution.plan->'policy' IS DISTINCT FROM frozen.policy
       OR jsonb_typeof(frozen.policy#>'{gamalytic,maximum_comparison_details}') IS DISTINCT FROM 'number'
       OR COALESCE(frozen.policy#>>'{gamalytic,maximum_comparison_details}','') !~ '^[0-5]$'
       OR jsonb_typeof(original) IS DISTINCT FROM 'object'
       OR original->>'report_id' IS DISTINCT FROM p_report
       OR NOT EXISTS(SELECT 1 FROM gmi.automatic_reports r
            JOIN gmi.automatic_report_artifacts a USING(owner_user_id,report_id)
            WHERE r.owner_user_id=p_owner AND r.report_id=p_report
              AND r.lifecycle_state='active' AND a.artifact_kind='json'
              AND a.sha256=original->>'content_sha256'
              AND a.sha256=encode(sha256(a.content),'hex'))
    THEN RAISE EXCEPTION 'Saved commercial request or original differs.'; END IF;
    expected:=CASE WHEN (frozen.policy#>>'{gamalytic,maximum_comparison_details}')::integer>0
        THEN ARRAY['commercial_target','commercial_comparisons'] ELSE ARRAY['commercial_target'] END;
    IF (SELECT count(*) FROM gmi.gamalytic_collection_phases
            WHERE owner_user_id=p_owner AND attempt_id=p_attempt)<>cardinality(expected)
    THEN RAISE EXCEPTION 'Saved commercial inventory incomplete.'; END IF;
    FOREACH name IN ARRAY expected LOOP
        SELECT * INTO item FROM gmi.gamalytic_collection_phases p
            WHERE p.owner_user_id=p_owner AND p.attempt_id=p_attempt AND p.phase=name;
        IF item.operation_id IS NULL OR item.result_content IS NULL OR item.result_sha256 IS NULL
           OR item.published_at IS NULL OR NOT isfinite(item.published_at)
           OR item.sha256 IS DISTINCT FROM encode(sha256(item.content),'hex')
           OR item.binding IS DISTINCT FROM convert_from(item.content,'UTF8')::jsonb
           OR item.result_sha256 IS DISTINCT FROM encode(sha256(item.result_content),'hex')
           OR item.result_content IS DISTINCT FROM gmi.read_gamalytic_phase_result_internal(
                p_owner,p_attempt,name,item.sha256)
           OR item.binding->>'owner_user_id' IS DISTINCT FROM p_owner::text
           OR item.binding->>'attempt_id' IS DISTINCT FROM p_attempt::text
           OR item.binding->>'request_sha256' IS DISTINCT FROM execution.request_sha256
           OR item.binding->>'execution_sha256' IS DISTINCT FROM execution.sha256
           OR item.binding->>'policy_sha256' IS DISTINCT FROM frozen.sha256
           OR item.binding#>>'{preview,phase,phase}' IS DISTINCT FROM name
           OR item.binding#>>'{preview,operation_id}' IS DISTINCT FROM item.operation_id::text
        THEN RAISE EXCEPTION 'Saved commercial seal differs.'; END IF;
        value:=convert_from(item.result_content,'UTF8')::jsonb;
        stamp:=(value->>'completed_at')::timestamptz;
        IF stamp IS NULL OR NOT isfinite(stamp)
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
        THEN RAISE EXCEPTION 'Saved commercial completion differs.'; END IF;
        -- Publisher custody is immutable. Read-time expiry is checked by each
        -- display/export/model purpose, never by extending the old execution.
        phase:=name; content:=item.result_content; RETURN NEXT;
    END LOOP;
END;
$saved_commercial_read$;
REVOKE ALL ON FUNCTION gmi.read_saved_gamalytic_phases(uuid,text,uuid,text)
    FROM PUBLIC,gmi_authenticated_runtime;
"""
