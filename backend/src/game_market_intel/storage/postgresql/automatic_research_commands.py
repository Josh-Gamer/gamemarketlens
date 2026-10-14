"""Candidate request bindings; no provider, slot, settlement or publication grant."""

# Reviewed PostgreSQL literals.
# ruff: noqa: E501

BIND_SIGNATURE = "bind_automatic_research_plan(uuid,bytea)"
READ_SIGNATURE = "read_automatic_research_plan(uuid,uuid)"
SECONDS_SIGNATURE = "automatic_product_seconds(jsonb)"
STATE_SIGNATURE = "validate_automatic_product_state(jsonb)"
ORIGINAL_SIGNATURE = "automatic_product_original(uuid,uuid,text,text)"

ORIGINAL = """
CREATE FUNCTION gmi.automatic_product_original(p_owner uuid,p_attempt uuid,p_report text,p_sha text)
RETURNS boolean LANGUAGE sql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $automatic_product_original$
    -- Identity of the current product's root publication, not a fresh policy
    -- grant. Dispatch/publication callers retain their own live guards; known
    -- fee settlement and exact replay inspection do not use this predicate.
    SELECT EXISTS(
        SELECT 1 FROM gmi.automatic_research_plans e
        JOIN gmi.daily_product_attempts a USING(owner_user_id,attempt_id)
        JOIN gmi.daily_product_operations o USING(owner_user_id,attempt_id)
        JOIN gmi.automatic_reports r ON r.owner_user_id=e.owner_user_id AND r.report_id=p_report
        JOIN gmi.automatic_report_artifacts j ON j.owner_user_id=r.owner_user_id AND j.report_id=r.report_id
        WHERE e.owner_user_id=p_owner AND e.attempt_id=p_attempt
            AND a.state->>'kind'='report' AND a.state->>'request_sha256'=e.request_sha256
            AND a.state#>>'{original,report_id}'=p_report
            AND a.state#>>'{original,content_sha256}'=p_sha
            AND o.kind='research' AND o.operation_id::text=r.safe_operation_metadata->>'run_id'
            AND r.lifecycle_state='active' AND r.report_family='joint_game_evidence'
            AND j.artifact_kind='json' AND j.sha256=p_sha
            AND (SELECT count(*) FROM jsonb_array_elements(a.state->'stages') s
                WHERE s->>'stage' IN ('extraction','synthesis') AND s->>'state'='settled')=2
    );
$automatic_product_original$;
"""

SECONDS = """
CREATE FUNCTION gmi.automatic_product_seconds(p_budget jsonb)
RETURNS integer LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $automatic_seconds$
DECLARE profiles integer; histories integer;
BEGIN
    IF jsonb_typeof(p_budget) IS DISTINCT FROM 'object'
       OR (SELECT count(*) FROM jsonb_object_keys(p_budget))<>5
       OR p_budget-ARRAY['version','policy_revision','plan_sha256','profiles','histories']<>'{}'::jsonb
       OR p_budget->>'version' IS DISTINCT FROM 'automatic-product-v1'
       OR jsonb_typeof(p_budget->'policy_revision') IS DISTINCT FROM 'number'
       OR COALESCE(p_budget->>'policy_revision','') !~ '^[1-9][0-9]{0,9}$'
       OR (p_budget->>'policy_revision')::bigint>2147483647
       OR COALESCE(p_budget->>'plan_sha256','') !~ '^[0-9a-f]{64}$'
       OR jsonb_typeof(p_budget->'profiles') IS DISTINCT FROM 'number'
       OR COALESCE(p_budget->>'profiles','') !~ '^[0-6]$'
       OR jsonb_typeof(p_budget->'histories') IS DISTINCT FROM 'number'
       OR COALESCE(p_budget->>'histories','') !~ '^[01]$'
    THEN RAISE EXCEPTION 'Automatic product budget unavailable.'; END IF;
    profiles:=(p_budget->>'profiles')::integer;
    histories:=(p_budget->>'histories')::integer;
    IF profiles+histories=0 THEN RETURN 1800; END IF;
    RETURN ((profiles*114+histories*102+1830+59)/60)*60;
END;
$automatic_seconds$;
"""

BIND = """
CREATE FUNCTION gmi.bind_automatic_research_plan(p_owner uuid,p_content bytea)
RETURNS text LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $automatic_bind$
DECLARE plan jsonb; policy jsonb; attempt uuid; created timestamptz; deadline timestamptz;
    stamp timestamptz; session_end timestamptz; budget jsonb; source_use jsonb;
    prior gmi.automatic_research_plans%ROWTYPE; session_value uuid; credential bytea; session_policy text;
BEGIN
    IF p_owner IS NULL OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 65536
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Automatic research identity unavailable.'; END IF;
    plan:=convert_from(p_content,'UTF8')::jsonb;
    IF jsonb_typeof(plan) IS DISTINCT FROM 'object'
       OR (SELECT count(*) FROM jsonb_object_keys(plan))<>10
       OR plan-ARRAY['version','policy','owner_user_id','attempt_id','request_sha256',
            'selected_object_sha256','created_at','model_plan','root_cost','translation_cost']<>'{}'::jsonb
       OR plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v1'
       OR plan->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR COALESCE(plan->>'attempt_id','') !~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
       OR COALESCE(plan->>'request_sha256','') !~ '^[0-9a-f]{64}$'
       OR COALESCE(plan->>'selected_object_sha256','') !~ '^[0-9a-f]{64}$'
    THEN RAISE EXCEPTION 'Automatic research plan unavailable.'; END IF;
    attempt:=(plan->>'attempt_id')::uuid;
    session_value:=NULLIF(current_setting('app.password_session_id',true),'')::uuid;
    credential:=decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex');
    session_policy:=NULLIF(current_setting('app.password_policy_version',true),'');
    SELECT * INTO prior FROM gmi.automatic_research_plans WHERE owner_user_id=p_owner AND attempt_id=attempt;
    IF prior.attempt_id IS NOT NULL THEN
        IF prior.content IS DISTINCT FROM p_content OR prior.session_id IS DISTINCT FROM session_value
           OR prior.credential_digest IS DISTINCT FROM credential OR prior.session_policy IS DISTINCT FROM session_policy
        THEN RAISE EXCEPTION 'Automatic research replay differs.'; END IF;
        RETURN prior.sha256;
    END IF;
    IF EXISTS(SELECT 1 FROM gmi.daily_product_attempts WHERE owner_user_id=p_owner AND attempt_id=attempt)
    THEN RAISE EXCEPTION 'Cannot add a plan to an existing product.'; END IF;
    SELECT p.policy INTO policy FROM gmi.uniform_research_control c
        JOIN gmi.uniform_research_policies p USING(revision)
        WHERE c.singleton=1 AND c.enabled;
    IF policy IS NULL OR plan->'policy' IS DISTINCT FROM policy
       OR plan->'model_plan' IS DISTINCT FROM gmi.automatic_strategy_plan(p_owner,policy)
       OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_control c
            WHERE c.singleton=1 AND c.enabled AND c.policy=plan->'root_cost')
       OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE owner_user_id=p_owner AND eligible)
       OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
            WHERE m.owner_user_id=p_owner AND gmi.private_research_member(p_owner,m.trial_id))
       OR (policy->>'audience'='acceptance' AND NOT policy->'acceptance_owners' @> to_jsonb(ARRAY[p_owner::text]))
       OR (plan->'translation_cost'<>'null'::jsonb AND NOT EXISTS(
            SELECT 1 FROM gmi.report_translation_control c WHERE c.singleton=1 AND c.enabled
                AND c.policy=plan->'translation_cost'))
    THEN RAISE EXCEPTION 'Automatic research authority differs.'; END IF;
    PERFORM gmi.validate_uniform_research_policy(policy);
    budget:=jsonb_build_object('version','automatic-product-v1','policy_revision',policy->'revision',
        'plan_sha256',encode(sha256(p_content),'hex'),
        'profiles',CASE WHEN policy->'profile_permission'='null'::jsonb THEN 0
            ELSE 1+(policy->>'maximum_comparisons')::integer END,
        'histories',CASE WHEN policy->'history_permission'='null'::jsonb THEN 0 ELSE 1 END);
    created:=(plan->>'created_at')::timestamptz;
    deadline:=created+make_interval(secs=>gmi.automatic_product_seconds(budget));
    stamp:=clock_timestamp();
    SELECT least(idle_expires_at,absolute_expires_at) INTO session_end FROM gmi.application_sessions
        WHERE user_id=p_owner AND session_id=session_value AND revoked_at IS NULL;
    IF created IS NULL OR NOT isfinite(created) OR created>stamp OR created<stamp-interval '30 seconds'
       OR created<(policy->>'starts_at')::timestamptz OR deadline>=(policy->>'expires_at')::timestamptz
       OR deadline<=stamp OR session_end IS NULL OR session_end<deadline
       OR NULLIF(current_setting('app.password_deadline',true),'')::timestamptz IS NULL
       OR NULLIF(current_setting('app.password_deadline',true),'')::timestamptz<deadline
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(policy->'source_grants')
            WHERE (value->>'expires_at')::timestamptz<=deadline)
    THEN RAISE EXCEPTION 'Automatic research remaining time unavailable.'; END IF;
    FOR source_use IN SELECT policy->'profile_permission' UNION ALL SELECT policy->'history_permission' LOOP
        IF source_use<>'null'::jsonb AND (source_use->>'expires_at')::timestamptz<=deadline
        THEN RAISE EXCEPTION 'Automatic source expires before completion.'; END IF;
    END LOOP;
    INSERT INTO gmi.automatic_research_plans(owner_user_id,attempt_id,request_sha256,
        selected_object_sha256,policy_revision,content,sha256,plan,created_at,
        session_id,credential_digest,session_policy)
    VALUES(p_owner,attempt,plan->>'request_sha256',plan->>'selected_object_sha256',
        (policy->>'revision')::integer,p_content,encode(sha256(p_content),'hex'),plan,created,
        session_value,credential,session_policy);
    RETURN encode(sha256(p_content),'hex');
END;
$automatic_bind$;
"""

STATE = """
CREATE FUNCTION gmi.validate_automatic_product_state(p_state jsonb)
RETURNS void LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $automatic_state$
DECLARE item gmi.automatic_research_plans%ROWTYPE; budget jsonb; expected jsonb;
    names jsonb; stage jsonb; cost jsonb; cost_stage text; amount bigint;
BEGIN
    SELECT * INTO item FROM gmi.automatic_research_plans
        WHERE owner_user_id=(p_state->>'owner_user_id')::uuid AND attempt_id=(p_state->>'attempt_id')::uuid;
    IF item.attempt_id IS NULL OR p_state->>'kind' IS DISTINCT FROM 'report'
       OR p_state->>'request_sha256' IS DISTINCT FROM item.request_sha256
       OR (p_state->>'created_at')::timestamptz IS DISTINCT FROM item.created_at
    THEN RAISE EXCEPTION 'Automatic daily product binding differs.'; END IF;
    budget:=p_state->'execution_budget';
    PERFORM gmi.automatic_product_seconds(budget);
    expected:=jsonb_build_object('version','automatic-product-v1','policy_revision',item.policy_revision,
        'plan_sha256',item.sha256,
        'profiles',CASE WHEN item.plan#>'{policy,profile_permission}'='null'::jsonb THEN 0
            ELSE 1+(item.plan#>>'{policy,maximum_comparisons}')::integer END,
        'histories',CASE WHEN item.plan#>'{policy,history_permission}'='null'::jsonb THEN 0 ELSE 1 END);
    IF budget IS DISTINCT FROM expected
    THEN RAISE EXCEPTION 'Automatic daily source budget differs.'; END IF;
    SELECT jsonb_agg(value->'stage' ORDER BY ord) INTO names
        FROM jsonb_array_elements(p_state->'stages') WITH ORDINALITY AS stage(value,ord);
    expected:='["extraction","synthesis","strategic_synthesis","strategic_review"]'::jsonb;
    IF item.plan->'translation_cost'<>'null'::jsonb THEN expected:=expected || '["language"]'::jsonb; END IF;
    IF names IS DISTINCT FROM expected
    THEN RAISE EXCEPTION 'Automatic daily stage inventory differs.'; END IF;
    FOR stage IN SELECT value FROM jsonb_array_elements(p_state->'stages') LOOP
        cost:=CASE stage->>'stage'
            WHEN 'extraction' THEN item.plan->'root_cost' WHEN 'synthesis' THEN item.plan->'root_cost'
            WHEN 'language' THEN item.plan->'translation_cost' ELSE item.plan#>'{model_plan,cost}' END;
        cost_stage:=CASE stage->>'stage' WHEN 'strategic_synthesis' THEN 'extraction'
            WHEN 'strategic_review' THEN 'synthesis' WHEN 'language' THEN 'translation' ELSE stage->>'stage' END;
        amount:=(cost->>'input_ceiling')::bigint*(cost->>'input_rate')::bigint
            +(cost->>(cost_stage || '_output'))::bigint*(cost->>'output_rate')::bigint;
        IF stage->'cost_policy' IS DISTINCT FROM cost OR stage->'reserved_units' IS DISTINCT FROM to_jsonb(amount)
        THEN RAISE EXCEPTION 'Automatic daily fee plan differs.'; END IF;
    END LOOP;
END;
$automatic_state$;
"""

READ = """
CREATE FUNCTION gmi.read_automatic_research_plan(p_owner uuid,p_attempt uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $automatic_read$
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN NULL; END IF;
    RETURN (SELECT content FROM gmi.automatic_research_plans WHERE owner_user_id=p_owner AND attempt_id=p_attempt);
END;
$automatic_read$;
"""
