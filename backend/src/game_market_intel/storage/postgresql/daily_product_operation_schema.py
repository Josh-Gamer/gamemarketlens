"""Immutable product/operation links established before queue or fee admission.

These are scheduling identities, not request, invocation or zero-cost evidence.
The checked operation gate serializes with product closure and preserves SC20
paths without a product context. No policy defaults or provider IO are added.
"""

# Reviewed PostgreSQL literals.
# ruff: noqa: E501
TABLE = "daily_product_operations"
GATE_SIGNATURE = "daily_product_operation(uuid,uuid,text,text,uuid,boolean)"
FENCED_SIGNATURE = "daily_product_operations_fenced(uuid,uuid)"
LOCK_SIGNATURE = "lock_daily_product_execution(uuid)"

LOCK = """
CREATE FUNCTION gmi.lock_daily_product_execution(p_owner uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $daily_lock$
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM
        NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RETURN false; END IF;
    -- Same configuration advisory lock as research_cost_command, including
    -- an absent cost-control row. No identity row may be locked before these.
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    -- Completion may deliberately skip fresh authentication. Still take the
    -- owner row before task/report rows, including the later daily settlement.
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    -- Locking grants no operation permission. Each caller keeps its original
    -- fresh-auth or exact-bound-completion checks after this ordering boundary.
    RETURN true;
END;
$daily_lock$;
"""

DDL = """
CREATE TABLE gmi.daily_product_operations (
    owner_user_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    kind text NOT NULL CHECK(kind IN ('research','translation','strategy')),
    operation_id uuid NOT NULL CHECK(operation_id<>'00000000-0000-0000-0000-000000000000'),
    bound_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(bound_at)),
    PRIMARY KEY(kind,operation_id),
    UNIQUE(owner_user_id,attempt_id,kind),
    FOREIGN KEY(owner_user_id,attempt_id)
        REFERENCES gmi.daily_product_attempts(owner_user_id,attempt_id)
);
ALTER TABLE gmi.daily_product_operations ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.daily_product_operations FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.daily_product_operations FROM PUBLIC;
GRANT SELECT ON gmi.daily_product_operations TO gmi_authenticated_runtime,gmi_operator_runtime;
GRANT SELECT,INSERT ON gmi.daily_product_operations TO gmi_auth_function_owner;
CREATE POLICY daily_operations_owned ON gmi.daily_product_operations
    FOR SELECT TO gmi_authenticated_runtime USING(
        owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid
        AND gmi.password_business_guard(owner_user_id));
CREATE POLICY daily_operations_operator ON gmi.daily_product_operations
    FOR SELECT TO gmi_operator_runtime USING(true);
CREATE POLICY daily_operations_functions ON gmi.daily_product_operations
    TO gmi_auth_function_owner USING(true) WITH CHECK(true);
"""

GATE = """
CREATE FUNCTION gmi.daily_product_operation(
    p_owner uuid,p_attempt uuid,p_request text,p_kind text,p_operation uuid,p_bind boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $daily_operation$
DECLARE attempt gmi.daily_product_attempts%ROWTYPE; linked gmi.daily_product_operations%ROWTYPE;
    charge jsonb; wanted text[]; preceding boolean:=true; selected integer:=0;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_owner IS NULL OR p_attempt IS NULL OR p_operation IS NULL OR p_bind IS NULL
       OR p_operation='00000000-0000-0000-0000-000000000000'
       OR p_kind IS NULL OR p_kind NOT IN ('research','translation','strategy')
       OR p_request IS NULL OR p_request !~ '^[0-9a-f]{64}$'
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product operation authorization unavailable.'; END IF;
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product operation identity unavailable.'; END IF;
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt FOR UPDATE;
    IF attempt.attempt_id IS NULL OR attempt.state->>'closed_at' IS NOT NULL
       OR attempt.created_at+interval '30 minutes'<=clock_timestamp()
       OR attempt.state->>'request_sha256' IS DISTINCT FROM p_request
    THEN RAISE EXCEPTION 'Product operation is closed or mismatched.'; END IF;
    SELECT * INTO linked FROM gmi.daily_product_operations
        WHERE kind=p_kind AND operation_id=p_operation;
    IF NOT p_bind THEN
        IF linked.owner_user_id IS DISTINCT FROM p_owner
           OR linked.attempt_id IS DISTINCT FROM p_attempt
        THEN RAISE EXCEPTION 'Product operation binding unavailable.'; END IF;
        RETURN true;
    END IF;
    -- A repeated bind cannot grant another queue or provider permit.
    IF linked.operation_id IS NOT NULL OR EXISTS(SELECT 1 FROM gmi.daily_product_operations
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND kind=p_kind)
    THEN RAISE EXCEPTION 'Product operation is already bound.'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.model_queue WHERE kind=p_kind AND operation_id=p_operation)
       OR EXISTS(SELECT 1 FROM gmi.model_executions WHERE kind=p_kind AND operation_id=p_operation)
       OR (p_kind='research' AND EXISTS(SELECT 1 FROM gmi.research_cost_operations WHERE operation_id=p_operation))
       OR (p_kind='translation' AND EXISTS(SELECT 1 FROM gmi.report_translation_attempts WHERE attempt_id=p_operation))
       OR (p_kind='strategy' AND EXISTS(SELECT 1 FROM gmi.strategy_attempts WHERE run_id=p_operation))
    THEN RAISE EXCEPTION 'Product operation has prior activity.'; END IF;
    wanted:=CASE p_kind WHEN 'research' THEN ARRAY['extraction','synthesis']
        WHEN 'strategy' THEN ARRAY['strategic_synthesis','strategic_review']
        ELSE ARRAY['language'] END;
    FOR charge IN SELECT value FROM jsonb_array_elements(attempt.state->'stages') LOOP
        IF charge->>'stage'=ANY(wanted) THEN
            IF NOT preceding OR charge->>'state' IS DISTINCT FROM 'planned'
               OR jsonb_typeof(charge->'cost_policy') IS DISTINCT FROM 'object'
            THEN RAISE EXCEPTION 'Product operation stage is not ready.'; END IF;
            selected:=selected+1;
        ELSIF selected=0 AND charge->>'state' IS DISTINCT FROM 'settled' THEN
            preceding:=false;
        END IF;
    END LOOP;
    IF selected<>cardinality(wanted)
    THEN RAISE EXCEPTION 'Product operation plan unavailable.'; END IF;
    INSERT INTO gmi.daily_product_operations(owner_user_id,attempt_id,kind,operation_id)
        VALUES(p_owner,p_attempt,p_kind,p_operation);
    RETURN true;
END;
$daily_operation$;
"""

FENCED = """
CREATE FUNCTION gmi.daily_product_operations_fenced(p_owner uuid,p_attempt uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $daily_operations_fenced$
DECLARE link record; ticket gmi.model_queue%ROWTYPE; item jsonb;
BEGIN
    -- Internal caller already holds the shared fee and product owner locks.
    FOR link IN SELECT * FROM gmi.daily_product_operations
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt ORDER BY kind LIMIT 4
    LOOP
        SELECT * INTO ticket FROM gmi.model_queue
            WHERE kind=link.kind AND operation_id=link.operation_id;
        IF ticket.operation_id IS NOT NULL AND ticket.owner_user_id<>p_owner
        THEN RAISE EXCEPTION 'Product queue owner differs.'; END IF;
        IF ticket.operation_id IS NOT NULL
           AND ticket.state NOT IN ('finished','cancelled','expired') THEN RETURN false; END IF;
        IF link.kind='research' THEN
            SELECT to_jsonb(t) INTO item FROM gmi.research_cost_operations t
                WHERE operation_id=link.operation_id;
        ELSIF link.kind='translation' THEN
            SELECT to_jsonb(t) INTO item FROM gmi.report_translation_attempts t
                WHERE attempt_id=link.operation_id;
        ELSE
            SELECT to_jsonb(t) INTO item FROM gmi.strategy_attempts t
                WHERE run_id=link.operation_id;
        END IF;
        IF item IS NOT NULL THEN
            IF item->>'owner_user_id' IS DISTINCT FROM p_owner::text
            THEN RAISE EXCEPTION 'Product fee owner differs.'; END IF;
            IF item->>'slot_released' IS DISTINCT FROM 'true' THEN RETURN false; END IF;
        ELSIF EXISTS(SELECT 1 FROM gmi.model_executions
            WHERE kind=link.kind AND operation_id=link.operation_id) THEN
            RAISE EXCEPTION 'Product request has no fee binding.';
        END IF;
    END LOOP;
    RETURN true;
END;
$daily_operations_fenced$;
"""
