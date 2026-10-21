"""Shared lease validation and owner-locked source boundaries for queued jobs.

Source calls retain policy -> owner -> source locking; they do not acquire the
shared model-fee lock. Exact late observations and cleanup keep their original
proof checks and gain no new dispatch permission.
"""

# Reviewed fixed SQL literals, never request-controlled identifiers.
# ruff: noqa: E501
LEASE_SIGNATURE = "require_product_job_lease(gmi.product_jobs,boolean)"
SOURCE_SIGNATURE = "require_product_job_source(uuid,uuid,text)"

LEASE = """
CREATE FUNCTION gmi.require_product_job_lease(job gmi.product_jobs,p_fresh boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_lease$
DECLARE stamp timestamptz:=clock_timestamp();
BEGIN
    IF job.request_id IS NULL OR p_fresh IS NULL
       OR job.owner_user_id IS DISTINCT FROM
            NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR job.state<>'processing' OR job.closed_at IS NOT NULL
       OR job.cancellation_requested_at IS NOT NULL OR job.reservation_pending
       OR job.execution_started_at IS NULL OR job.execution_deadline<=stamp
       OR job.lease_expires_at<=stamp
       OR job.worker_id IS DISTINCT FROM
            NULLIF(current_setting('app.product_job_worker',true),'')::uuid
       OR job.fence IS DISTINCT FROM
            NULLIF(current_setting('app.product_job_fence',true),'')::bigint
       OR job.session_id IS DISTINCT FROM
            NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR job.credential_digest IS DISTINCT FROM
            decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR job.session_policy IS DISTINCT FROM
            NULLIF(current_setting('app.password_policy_version',true),'')
       OR job.session_deadline IS DISTINCT FROM
            NULLIF(current_setting('app.password_deadline',true),'')::timestamptz
    THEN RAISE EXCEPTION 'Product job execution lease unavailable.'; END IF;
    IF p_fresh AND gmi.password_business_guard(job.owner_user_id) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product execution authentication unavailable.'; END IF;
    RETURN true;
END;
$job_lease$;
"""

SOURCE = """
CREATE FUNCTION gmi.require_product_job_source(p_owner uuid,p_operation uuid,p_family text)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_source$
DECLARE linked uuid; matches integer; job gmi.product_jobs%ROWTYPE;
BEGIN
    IF p_owner IS NULL OR p_operation IS NULL OR p_family IS NULL
       OR p_family NOT IN ('joint','report')
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Product source context unavailable.'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Product source owner unavailable.'; END IF;
    -- Both ordinary joint runs and competition collections bind their operation
    -- to the original daily product. The latter uses its strategy operation ID.
    SELECT count(DISTINCT attempt_id),min(attempt_id::text)::uuid INTO matches,linked
        FROM gmi.daily_product_operations WHERE owner_user_id=p_owner
            AND operation_id=p_operation
            AND (kind='research' OR (p_family='report' AND kind='strategy'));
    IF matches>1 THEN RAISE EXCEPTION 'Product source operation is ambiguous.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=linked FOR UPDATE;
    IF job.request_id IS NULL THEN
        IF EXISTS(SELECT 1 FROM gmi.product_jobs WHERE owner_user_id=p_owner AND closed_at IS NULL)
        THEN RAISE EXCEPTION 'Accepted product job requires a bound operation.'; END IF;
        -- Admission/cancel also hold this owner, so neither can race this check.
        -- The unchanged legacy path must not wait on another owner's fee lock.
        RETURN true;
    END IF;
    RETURN gmi.require_product_job_lease(job,true);
END;
$job_source$;
"""
