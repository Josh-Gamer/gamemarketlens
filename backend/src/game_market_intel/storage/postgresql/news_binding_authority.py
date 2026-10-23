"""Inactive C dispatch authority over stored input and the current product lease."""
# Fixed reviewed SQL; no new grants or production installation on import.
# ruff: noqa: E501

SIGNATURE = "require_automatic_news_binding(uuid,uuid,uuid,bytea)"
REQUIRE = """
CREATE FUNCTION gmi.require_automatic_news_binding(p_owner uuid,p_attempt uuid,p_run uuid,p_binding bytea)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_binding_guard$
DECLARE job gmi.product_jobs%ROWTYPE; execution gmi.automatic_research_plans%ROWTYPE;
    attempt gmi.daily_product_attempts%ROWTYPE; existing gmi.news_collection_runs%ROWTYPE;
    value jsonb; input jsonb; expected jsonb; reference jsonb; stamp timestamptz; started timestamptz;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_run IS NULL
       OR p_run='00000000-0000-0000-0000-000000000000'::uuid
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_binding IS NULL OR octet_length(p_binding) NOT BETWEEN 1 AND 65536
       OR gmi.require_product_job_execution(p_owner,p_attempt,true) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'News binding execution unavailable.'; END IF;
    -- The existing execution owner takes policy/fee/owner/job locks. Configuration,
    -- deletion, cancellation and reauthentication use the same serialization.
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_attempt;
    SELECT * INTO execution FROM gmi.automatic_research_plans WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT * INTO attempt FROM gmi.daily_product_attempts WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    IF job.request_id IS NULL OR execution.attempt_id IS NULL OR attempt.attempt_id IS NULL
       OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v5'
       OR execution.request_sha256 IS DISTINCT FROM job.request_sha256
       OR attempt.state->>'closed_at' IS NOT NULL
       OR gmi.require_product_job_source_phase(job,'news') IS DISTINCT FROM true
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(attempt.state->'stages') s
            WHERE s->>'state' IS DISTINCT FROM CASE WHEN s->>'stage' IN('extraction','synthesis')
                THEN 'settled' ELSE 'planned' END)
       OR NOT EXISTS(SELECT 1 FROM gmi.uniform_research_control c
            JOIN gmi.uniform_research_policies p ON p.revision=c.revision
            WHERE c.singleton=1 AND c.enabled AND c.revision=execution.policy_revision
                AND p.policy=execution.plan->'policy'
                AND (p.policy->>'starts_at')::timestamptz<=clock_timestamp()
                AND (p.policy->>'expires_at' IS NULL OR (p.policy->>'expires_at')::timestamptz>clock_timestamp()))
    THEN RAISE EXCEPTION 'News binding parent or policy unavailable.'; END IF;
    PERFORM gmi.validate_automatic_product_state(attempt.state);
    value:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    started:=(value#>>'{current,started_at}')::timestamptz;
    stamp:=clock_timestamp();
    input:=gmi.read_automatic_news_input(p_owner,p_attempt,execution.sha256);
    IF input->'bundle'<>'null'::jsonb THEN
        reference:=gmi.product_job_collection_reference(job,stamp);
        IF NOT EXISTS(SELECT 1 FROM jsonb_array_elements(value->'completed') s
            WHERE s->>'phase'='competition_collection' AND s->'reference'=reference
                AND (s->>'completed_at')::timestamptz<=started)
        THEN RAISE EXCEPTION 'News binding collection handoff unavailable.'; END IF;
    ELSIF EXISTS(SELECT 1 FROM jsonb_array_elements(value->'completed') s
        WHERE s->>'phase'='competition_collection') THEN
        RAISE EXCEPTION 'Original-only news contains a collection handoff.';
    END IF;
    expected:=gmi.derive_automatic_news_binding(input,started,stamp);
    IF p_binding IS DISTINCT FROM gmi.news_binding_canonical(expected,0)
       OR (expected->'plan'<>'null'::jsonb AND
            started+make_interval(secs=>98*jsonb_array_length(expected#>'{plan,sources}')+630)
                >(value#>>'{current,deadline_at}')::timestamptz)
    THEN RAISE EXCEPTION 'News binding differs from stored authority.'; END IF;
    SELECT * INTO existing FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    IF existing.run_id IS NOT NULL AND (existing.run_id<>p_run OR existing.binding_content<>p_binding
       OR existing.state<>'collecting'
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(existing.collection_receipts) r
            WHERE r->>'state' NOT IN('reserved','settled','released')
                OR r#>>'{observation,status_code}' IN('400','401','403'))) THEN
        RAISE EXCEPTION 'News binding has closed or unresolved source custody.';
    END IF;
    RETURN true;
END;
$news_binding_guard$;
"""
