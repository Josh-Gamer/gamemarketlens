"""Request-scoped target custody for the automatic collection candidate.

No source bodies are stored here. Rows are immutable request/permission/call
metadata; the existing run and event tables own dispatch, recovery and costs.
A deferred foreign key prevents committing a target without its exact run.
"""

# Reviewed PostgreSQL literals.
# ruff: noqa: E501

TABLE = "automatic_collection_targets"
DDL = """
CREATE TABLE gmi.automatic_collection_targets (
    owner_user_id uuid NOT NULL,
    run_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 32768),
    sha256 text NOT NULL CHECK(sha256 ~ '^[0-9a-f]{64}$'
        AND sha256=encode(sha256(content),'hex')),
    binding jsonb NOT NULL CHECK(jsonb_typeof(binding)='object'
        AND binding=convert_from(content,'UTF8')::jsonb),
    receipts jsonb NOT NULL CHECK(jsonb_typeof(receipts)='array'
        AND jsonb_array_length(receipts) BETWEEN 1 AND 5
        AND octet_length(receipts::text)<=32768),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(created_at)),
    PRIMARY KEY(owner_user_id,run_id),
    UNIQUE(owner_user_id,attempt_id),
    FOREIGN KEY(owner_user_id,attempt_id)
        REFERENCES gmi.automatic_research_plans(owner_user_id,attempt_id),
    FOREIGN KEY(owner_user_id,run_id)
        REFERENCES gmi.competition_collection_runs(owner_user_id,run_id)
        DEFERRABLE INITIALLY DEFERRED,
    CHECK(binding->>'phase' IS NOT DISTINCT FROM 'target')
);
ALTER TABLE gmi.automatic_collection_targets ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.automatic_collection_targets FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.automatic_collection_targets FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.automatic_collection_targets TO gmi_auth_function_owner;
CREATE POLICY automatic_collection_internal ON gmi.automatic_collection_targets
    TO gmi_auth_function_owner USING(true) WITH CHECK(true);
"""

AUTHORITY_SIGNATURE = "automatic_collection_allowed(uuid,uuid,uuid,jsonb)"
AUTHORITY = """
CREATE FUNCTION gmi.automatic_collection_allowed(p_owner uuid,p_attempt uuid,p_run uuid,p_plan jsonb)
RETURNS boolean LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $automatic_collection_allowed$
DECLARE execution gmi.automatic_research_plans%ROWTYPE;
BEGIN
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    IF execution.attempt_id IS NULL THEN
        RETURN EXISTS(SELECT 1 FROM gmi.competition_collection_control
            WHERE owner_user_id=p_owner AND enabled AND plan=p_plan)
            AND EXISTS(SELECT 1 FROM gmi.strategy_control
                WHERE owner_user_id=p_owner AND enabled AND plan=p_plan->'model_plan');
    END IF;
    -- An automatic attempt never falls back to a legacy per-owner catalog.
    RETURN EXISTS(SELECT 1 FROM gmi.automatic_collection_targets t
        JOIN gmi.uniform_research_control c ON c.singleton=1 AND c.enabled
            AND c.revision=execution.policy_revision
        JOIN gmi.uniform_research_policies p ON p.revision=c.revision
        WHERE t.owner_user_id=p_owner AND t.attempt_id=p_attempt AND t.run_id=p_run
            AND t.binding->'plan'=p_plan AND t.binding->>'execution_sha256'=execution.sha256
            AND p.policy=execution.plan->'policy'
            AND gmi.automatic_product_original(p_owner,p_attempt,
                t.binding->>'original_report_id',t.binding->>'original_sha256')
            AND p_plan->'model_plan'=execution.plan->'model_plan'
            AND (p.policy->>'starts_at')::timestamptz<=statement_timestamp()
            AND (p.policy->>'expires_at')::timestamptz>statement_timestamp());
END;
$automatic_collection_allowed$;
"""
