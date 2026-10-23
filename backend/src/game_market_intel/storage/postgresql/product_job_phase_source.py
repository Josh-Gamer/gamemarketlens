"""Inactive C source binding; keep model admission and source locks separate.

The successor installer must adopt these exact definitions. No runtime grant,
model permit, new source allowance or production setting is installed here.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL and predecessor anchors; no request-selected identifiers.
# ruff: noqa: E501
PHASE_SIGNATURE = "require_product_job_source_phase(gmi.product_jobs,text)"
BIND_SIGNATURE = "bind_product_job_collection(uuid,uuid,text,uuid,boolean)"
PHASE = """
CREATE FUNCTION gmi.require_product_job_source_phase(job gmi.product_jobs,p_phase text)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $job_source_phase$
DECLARE value jsonb; stamp timestamptz;
BEGIN
    -- Caller holds policy -> owner -> job locks. Do not acquire the model-fee
    -- lock here: ordinary independent source turns must not block that queue.
    IF p_phase IS NULL OR p_phase NOT IN('research','competition_collection','news')
       OR gmi.require_product_job_lease(job,true) IS DISTINCT FROM true
       OR job.execution_checkpoint_content IS NULL
       OR job.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(job.execution_checkpoint_content),'hex')
    THEN RAISE EXCEPTION 'Product source phase receipt unavailable.'; END IF;
    value:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    stamp:=clock_timestamp();
    IF value->'current'='null'::jsonb OR value#>>'{current,phase}' IS DISTINCT FROM p_phase
       OR (value#>>'{current,started_at}')::timestamptz>stamp
       OR (value#>>'{current,deadline_at}')::timestamptz<=stamp
    THEN RAISE EXCEPTION 'Product source phase is not current.'; END IF;
    IF gmi.product_job_authorization_state(job,true) IS DISTINCT FROM 'authorized'
    THEN RAISE EXCEPTION 'Product source phase session coverage unavailable.'; END IF;
    RETURN true;
END;
$job_source_phase$;
"""

BIND = """
CREATE FUNCTION gmi.bind_product_job_collection(
    p_owner uuid,p_request uuid,p_hash text,p_operation uuid,p_bind boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $bind_job_collection$
DECLARE job gmi.product_jobs%ROWTYPE; attempt gmi.daily_product_attempts%ROWTYPE;
    linked gmi.daily_product_operations%ROWTYPE;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL OR p_hash IS NULL OR p_operation IS NULL OR p_bind IS NULL
       OR p_hash !~ '^[0-9a-f]{64}$' OR p_operation='00000000-0000-0000-0000-000000000000'::uuid
       OR gmi.require_product_job_execution(p_owner,p_request,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Collection operation authority unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_request FOR UPDATE;
    IF job.request_id IS NULL OR attempt.attempt_id IS NULL
       OR job.request_sha256 IS DISTINCT FROM p_hash
       OR attempt.state->>'request_sha256' IS DISTINCT FROM p_hash
       OR attempt.state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v4'
       OR attempt.state->>'closed_at' IS NOT NULL
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(attempt.state->'stages') s
            WHERE s->>'state' IS DISTINCT FROM CASE WHEN s->>'stage' IN('extraction','synthesis')
                THEN 'settled' ELSE 'planned' END)
       OR gmi.require_product_job_source_phase(job,'competition_collection') IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Collection operation requires its untouched source phase.'; END IF;
    SELECT * INTO linked FROM gmi.daily_product_operations
        WHERE kind='strategy' AND operation_id=p_operation;
    IF NOT p_bind THEN
        IF linked.owner_user_id IS DISTINCT FROM p_owner OR linked.attempt_id IS DISTINCT FROM p_request
        THEN RAISE EXCEPTION 'Collection operation binding unavailable.'; END IF;
    ELSIF linked.operation_id IS NOT NULL OR EXISTS(SELECT 1 FROM gmi.daily_product_operations
        WHERE owner_user_id=p_owner AND attempt_id=p_request AND kind='strategy') THEN
        RAISE EXCEPTION 'Collection operation is already bound.';
    END IF;
    IF EXISTS(SELECT 1 FROM gmi.model_queue WHERE kind='strategy' AND operation_id=p_operation)
       OR EXISTS(SELECT 1 FROM gmi.model_executions WHERE kind='strategy' AND operation_id=p_operation)
       OR EXISTS(SELECT 1 FROM gmi.strategy_attempts WHERE run_id=p_operation)
    THEN RAISE EXCEPTION 'Collection operation has model activity.'; END IF;
    IF p_bind THEN
        -- The immutable strategy operation identity also owns its source run.
        -- Binding does not dispatch, reserve fees or count another attempt.
        INSERT INTO gmi.daily_product_operations(owner_user_id,attempt_id,kind,operation_id)
            VALUES(p_owner,p_request,'strategy',p_operation);
    END IF;
    RETURN true;
END;
$bind_job_collection$;
"""


def source(previous: str) -> str:
    return replace_once(
        previous,
        "    RETURN gmi.require_product_job_lease(job,true);",
        """    IF EXISTS(SELECT 1 FROM gmi.daily_product_attempts a
        WHERE a.owner_user_id=p_owner AND a.attempt_id=linked
            AND a.state#>>'{execution_budget,version}'='automatic-product-v4') THEN
        IF EXISTS(SELECT 1 FROM gmi.daily_product_operations o
            WHERE o.owner_user_id=p_owner AND o.attempt_id=linked
                AND o.operation_id=p_operation AND o.kind='strategy') THEN
            IF p_family<>'report' THEN RAISE EXCEPTION 'Collection source family differs.'; END IF;
            RETURN gmi.require_product_job_source_phase(job,'competition_collection');
        END IF;
        RETURN gmi.require_product_job_source_phase(job,'research');
    END IF;
    RETURN gmi.require_product_job_lease(job,true);""",
    )
