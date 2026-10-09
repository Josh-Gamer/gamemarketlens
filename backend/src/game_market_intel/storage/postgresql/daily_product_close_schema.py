"""Synchronize retained fee evidence when an owned product is closed.

The operation accepts no amount or response from the caller, cannot invoke a
provider, and cannot reopen publication. Only exact, already fenced executions
owned by the same authenticated account are eligible.
"""

# Keep reviewed PostgreSQL literals exact.
# ruff: noqa: E501
SIGNATURE = "synchronize_closed_daily_product(uuid,uuid)"

SYNCHRONIZE = """
CREATE FUNCTION gmi.synchronize_closed_daily_product(p_owner uuid,p_attempt uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $daily_close_sync$
DECLARE attempt gmi.daily_product_attempts%ROWTYPE; charge jsonb; item jsonb;
    kind_name text; operation uuid; changed boolean:=false;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_owner IS NULL OR p_attempt IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product synchronization authorization unavailable.'; END IF;
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product synchronization identity unavailable.'; END IF;
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt FOR UPDATE;
    IF attempt.attempt_id IS NULL
    THEN RAISE EXCEPTION 'Product unavailable.'; END IF;
    IF attempt.state->>'result' IS NOT NULL THEN RETURN false; END IF;
    IF NOT gmi.daily_product_operations_fenced(p_owner,p_attempt)
    THEN RAISE EXCEPTION 'Product operation is not fenced.'; END IF;
    -- Before closure this only acquires the shared-then-owner locks and checks
    -- linked workers. The journal transition and final synchronization share
    -- this transaction, so no fresh queue or dispatch can slip between them.
    IF attempt.state->>'closed_at' IS NULL THEN RETURN false; END IF;
    IF jsonb_typeof(attempt.state->'stages') IS DISTINCT FROM 'array'
       OR jsonb_array_length(attempt.state->'stages') NOT BETWEEN 1 AND 5
    THEN RAISE EXCEPTION 'Product stages unavailable.'; END IF;
    FOR charge IN SELECT value FROM jsonb_array_elements(attempt.state->'stages') LOOP
        IF jsonb_typeof(charge->'execution') IS DISTINCT FROM 'object' THEN CONTINUE; END IF;
        kind_name:=charge#>>'{execution,kind}';
        operation:=(charge#>>'{execution,request,operation_id}')::uuid;
        IF NOT EXISTS(SELECT 1 FROM gmi.model_executions e
            WHERE e.kind=kind_name AND e.operation_id=operation
                AND e.stage=charge#>>'{execution,request,stage}' AND e.owner_user_id=p_owner
                AND e.binding=charge#>'{execution,request}')
           OR NOT EXISTS(SELECT 1 FROM gmi.model_queue q
            WHERE q.kind=kind_name AND q.operation_id=operation AND q.owner_user_id=p_owner
                AND q.state IN ('finished','cancelled','expired'))
        THEN RAISE EXCEPTION 'Product execution is not fenced.'; END IF;
        IF kind_name='research' THEN
            SELECT to_jsonb(t) INTO item FROM gmi.research_cost_operations t
                WHERE operation_id=operation AND owner_user_id=p_owner;
        ELSIF kind_name='translation' THEN
            SELECT to_jsonb(t) INTO item FROM gmi.report_translation_attempts t
                WHERE attempt_id=operation AND owner_user_id=p_owner;
        ELSIF kind_name='strategy' THEN
            SELECT to_jsonb(t) INTO item FROM gmi.strategy_attempts t
                WHERE run_id=operation AND owner_user_id=p_owner;
        ELSE RAISE EXCEPTION 'Product execution kind unavailable.'; END IF;
        IF item->>'slot_released' IS DISTINCT FROM 'true'
        THEN RAISE EXCEPTION 'Product fee slot is not released.'; END IF;
        changed:=gmi.reconcile_daily_product(kind_name,operation,
            charge#>>'{execution,request,stage}') OR changed;
    END LOOP;
    RETURN changed;
END;
$daily_close_sync$;
"""
