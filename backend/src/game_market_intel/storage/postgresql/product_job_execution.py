"""Current-lease gates for queue-owned stages and exact-bound completion.

No provider IO or recovery grant. Retained response observations and separately
restricted fee reconciliation keep their existing authority after lease loss.
"""

# Reviewed SQL literals; fixed identifiers only.
# ruff: noqa: E501
REQUIRE_SIGNATURE = "require_product_job_execution(uuid,uuid,boolean)"
OPERATION_SIGNATURE = "require_product_job_operation(uuid,text,uuid,boolean)"

REQUIRE = """
CREATE FUNCTION gmi.require_product_job_execution(
    p_owner uuid,p_request uuid,p_fresh boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_execution$
DECLARE job gmi.product_jobs%ROWTYPE;
BEGIN
    IF p_request IS NULL OR p_fresh IS NULL
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product execution context unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF job.request_id IS NULL THEN
        -- Historical work remains usable; an accepted job cannot be bypassed
        -- through a fresh legacy request, even while queue acceptance is off.
        IF p_fresh AND EXISTS(SELECT 1 FROM gmi.product_jobs
            WHERE owner_user_id=p_owner AND closed_at IS NULL)
        THEN RAISE EXCEPTION 'Accepted product job requires its bound request.'; END IF;
        RETURN true;
    END IF;
    -- Both source and model boundaries share the same immutable lease proof.
    RETURN gmi.require_product_job_lease(job,p_fresh);
END;
$job_execution$;
"""

OPERATION = """
CREATE FUNCTION gmi.require_product_job_operation(
    p_owner uuid,p_kind text,p_operation uuid,p_fresh boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_operation$
DECLARE linked gmi.daily_product_operations%ROWTYPE;
BEGIN
    IF p_kind IS NULL OR p_kind NOT IN('research','translation','strategy')
       OR p_operation IS NULL OR p_fresh IS NULL
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product operation context unavailable.'; END IF;
    SELECT * INTO linked FROM gmi.daily_product_operations
        WHERE kind=p_kind AND operation_id=p_operation;
    IF linked.operation_id IS NULL THEN
        IF p_fresh AND EXISTS(SELECT 1 FROM gmi.product_jobs
            WHERE owner_user_id=p_owner AND closed_at IS NULL)
        THEN RAISE EXCEPTION 'Accepted product job requires a bound operation.'; END IF;
        RETURN true;
    END IF;
    IF linked.owner_user_id IS DISTINCT FROM p_owner
    THEN RAISE EXCEPTION 'Product operation owner differs.'; END IF;
    RETURN gmi.require_product_job_execution(p_owner,linked.attempt_id,p_fresh);
END;
$job_operation$;
"""
