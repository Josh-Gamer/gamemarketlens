"""Owned cancellation fences work; it never settles or releases model charges."""

# Reviewed SQL literal; no dynamic identifier or replacement authentication.
# ruff: noqa: E501
SIGNATURE = "cancel_product_job(uuid,uuid)"

CANCEL = """
CREATE FUNCTION gmi.cancel_product_job(p_owner uuid,p_request uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $cancel_product_job$
DECLARE job gmi.product_jobs%ROWTYPE; updated gmi.product_jobs%ROWTYPE; stamp timestamptz;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL
       OR p_request='00000000-0000-0000-0000-000000000000'::uuid
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product cancellation access unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF job.request_id IS NULL THEN RETURN NULL; END IF;
    IF job.closed_at IS NOT NULL OR job.cancellation_requested_at IS NOT NULL
    THEN RETURN gmi.product_job_public(job); END IF;
    stamp:=clock_timestamp();
    IF job.execution_started_at IS NULL THEN
        -- A pending reservation has never become an executable daily attempt.
        -- Refuse inconsistent state instead of claiming an unproven free release.
        IF EXISTS(SELECT 1 FROM gmi.daily_product_attempts
            WHERE owner_user_id=p_owner AND attempt_id=p_request)
           OR EXISTS(SELECT 1 FROM gmi.daily_product_operations
            WHERE owner_user_id=p_owner AND attempt_id=p_request)
        THEN RAISE EXCEPTION 'Pending product requires recovery.'; END IF;
        UPDATE gmi.product_jobs SET
            revision=revision+1,state='cancelled',closed_at=stamp,
            cancellation_requested_at=stamp,reservation_pending=false,
            command_content=NULL,quote_content=NULL,credential_digest=NULL,
            fence=fence+CASE WHEN worker_id IS NULL THEN 0 ELSE 1 END,
            worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL
            WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO updated;
        INSERT INTO gmi.product_job_events(
            event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
            VALUES(gen_random_uuid(),p_owner,p_request,updated.revision,stamp,
                'cancelled',updated.state,updated.phase,'user_request');
    ELSE
        -- Stop further publication immediately. Existing invocation/fee records
        -- decide later whether closure is cancelled, partial or still recovering.
        UPDATE gmi.product_jobs SET
            revision=revision+1,state='recovering',cancellation_requested_at=stamp,
            fence=fence+CASE WHEN worker_id IS NULL THEN 0 ELSE 1 END,
            worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL
            WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO updated;
        INSERT INTO gmi.product_job_events(
            event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
            VALUES(gen_random_uuid(),p_owner,p_request,updated.revision,stamp,
                'cancel_requested',updated.state,updated.phase,'user_request');
    END IF;
    RETURN gmi.product_job_public(updated);
END;
$cancel_product_job$;
"""
