"""Queue holds and legacy-entry exclusion; no dispatch or fee settlement grant.

The successor owns activation. A pending job remains binding even when queue
acceptance is disabled. Only its current lease can create the matching daily
record after the start operation has exchanged the pending hold atomically.
"""

# Reviewed SQL literals with fixed identifiers.
# ruff: noqa: E501
HOLDS_SIGNATURE = "read_product_job_holds(uuid)"
GUARD_SIGNATURE = "product_job_daily_admission_guard()"

HOLDS = """
CREATE FUNCTION gmi.read_product_job_holds(p_owner uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $product_job_holds$
DECLARE result jsonb;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM
            NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product hold access unavailable.'; END IF;
    SELECT COALESCE(jsonb_agg(jsonb_build_object(
        'owner_user_id',owner_user_id,'request_id',request_id,'kind',kind,
        'window',jsonb_build_object('day',reservation_day,
            'starts_at',to_char(reservation_day,'YYYY-MM-DD')||'T00:00:00Z',
            'resets_at',to_char(reservation_day+1,'YYYY-MM-DD')||'T00:00:00Z'),
        'risk_units',reserved_units) ORDER BY accepted_at,request_id),'[]'::jsonb)
    INTO result FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND reservation_pending AND closed_at IS NULL;
    RETURN result;
END;
$product_job_holds$;
"""

GUARD = """
CREATE FUNCTION gmi.product_job_daily_admission_guard()
RETURNS trigger LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $product_job_daily_guard$
DECLARE job gmi.product_jobs%ROWTYPE; quote jsonb; stamp timestamptz;
    command jsonb; parent jsonb; original jsonb:='null'::jsonb;
BEGIN
    -- Same lock order as cancellation, control and daily admission. The disabled
    -- flag is intentionally not consulted: existing ownership survives shutdown.
    IF gmi.lock_daily_product_execution(NEW.owner_user_id) IS DISTINCT FROM true
       OR gmi.password_business_guard(NEW.owner_user_id) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product admission access unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=NEW.owner_user_id
            AND (closed_at IS NULL OR request_id=NEW.attempt_id)
        ORDER BY closed_at NULLS FIRST,request_id LIMIT 1 FOR UPDATE;
    IF job.request_id IS NULL THEN RETURN NEW; END IF;
    stamp:=clock_timestamp();
    IF job.request_id IS DISTINCT FROM NEW.attempt_id OR job.closed_at IS NOT NULL
       OR job.reservation_pending OR job.state<>'processing'
       OR job.cancellation_requested_at IS NOT NULL OR job.execution_started_at IS NULL
       OR job.execution_deadline<=stamp OR job.lease_expires_at<=stamp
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
    THEN RAISE EXCEPTION 'Existing product job requires its current execution lease.'; END IF;
    quote:=convert_from(job.quote_content,'UTF8')::jsonb;
    IF job.kind<>'report' THEN
        command:=convert_from(job.command_content,'UTF8')::jsonb;
        parent:=CASE WHEN job.kind='translation' THEN command->'command'
            ELSE command#>'{command,request,selections,0}' END;
        original:=jsonb_build_object('report_id',parent->>'report_id',
            'content_sha256',parent->>'original_sha256','bound_at',NEW.state->'created_at');
    END IF;
    IF NEW.revision<>1 OR NEW.created_at IS DISTINCT FROM job.execution_started_at
       OR NEW.updated_at IS DISTINCT FROM NEW.created_at
       OR NEW.day IS DISTINCT FROM (job.execution_started_at AT TIME ZONE 'UTC')::date
       OR NEW.state->>'owner_user_id' IS DISTINCT FROM job.owner_user_id::text
       OR NEW.state->>'attempt_id' IS DISTINCT FROM job.request_id::text
       OR NEW.state->>'request_sha256' IS DISTINCT FROM job.request_sha256
       OR NEW.state->>'kind' IS DISTINCT FROM job.kind
       OR (NEW.state->>'created_at')::timestamptz IS DISTINCT FROM NEW.created_at
       OR NEW.state->>'closed_at' IS NOT NULL
       OR COALESCE(NEW.state->'result','null'::jsonb)<>'null'::jsonb
       OR NEW.state->'original' IS DISTINCT FROM original
       OR quote->>'owner_user_id' IS DISTINCT FROM job.owner_user_id::text
       OR quote->>'request_id' IS DISTINCT FROM job.request_id::text
       OR quote->>'request_sha256' IS DISTINCT FROM job.request_sha256
       OR quote->>'kind' IS DISTINCT FROM job.kind
       OR (quote->>'execution_seconds')::integer IS DISTINCT FROM job.execution_seconds
       OR NEW.state->'stages' IS DISTINCT FROM quote->'stages'
       OR jsonb_typeof(NEW.state->'stages') IS DISTINCT FROM 'array'
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(NEW.state->'stages') s
            WHERE s->>'state' IS DISTINCT FROM 'planned')
       OR (SELECT sum((s->>'reserved_units')::bigint)
            FROM jsonb_array_elements(NEW.state->'stages') s) IS DISTINCT FROM job.reserved_units
       OR gmi.daily_product_deadline(NEW.state) IS DISTINCT FROM job.execution_deadline
    THEN RAISE EXCEPTION 'Product job and daily reservation differ.'; END IF;
    RETURN NEW;
END;
$product_job_daily_guard$;
"""

TRIGGER = """
CREATE TRIGGER product_job_daily_admission_guard
BEFORE INSERT ON gmi.daily_product_attempts
FOR EACH ROW EXECUTE FUNCTION gmi.product_job_daily_admission_guard();
"""
