"""Owner-scoped polling projection; no queue input, lease or session is returned."""

# Reviewed SQL literals; identifiers are fixed.
# ruff: noqa: E501
PUBLIC_SIGNATURE = "product_job_public(gmi.product_jobs)"
READ_SIGNATURE = "read_product_job(uuid,uuid)"
REPLAY_SIGNATURE = "replay_product_job(uuid,uuid,text)"
LIST_SIGNATURE = "list_product_jobs(uuid,integer,timestamp with time zone,uuid)"

PUBLIC = """
CREATE FUNCTION gmi.product_job_public(j gmi.product_jobs)
RETURNS jsonb LANGUAGE sql STABLE STRICT PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $product_job_public$
    SELECT jsonb_build_object(
        'request_id',j.request_id,'kind',j.kind,'state',j.state,'phase',j.phase,
        'revision',j.revision,'accepted_at',j.accepted_at,'wait_deadline',j.wait_deadline,
        'execution_started_at',j.execution_started_at,'execution_deadline',j.execution_deadline,
        'closed_at',j.closed_at,'cancellation_requested_at',j.cancellation_requested_at,
        'report_id',j.report_id);
$product_job_public$;
"""

_OWNER = """
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM
            NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product job access unavailable.'; END IF;
"""

READ = """
CREATE FUNCTION gmi.read_product_job(p_owner uuid,p_request uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $read_product_job$
DECLARE result jsonb;
BEGIN
    PERFORM gmi.password_policy_lock();
__OWNER__
    IF p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Product job identity unavailable.'; END IF;
    SELECT gmi.product_job_public(j) INTO result FROM gmi.product_jobs j
        WHERE j.owner_user_id=p_owner AND j.request_id=p_request;
    RETURN result;
END;
$read_product_job$;
""".replace("__OWNER__", _OWNER)

REPLAY = """
CREATE FUNCTION gmi.replay_product_job(p_owner uuid,p_request uuid,p_hash text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $replay_product_job$
DECLARE job gmi.product_jobs%ROWTYPE;
BEGIN
    PERFORM gmi.password_policy_lock();
__OWNER__
    IF p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'::uuid
       OR p_hash IS NULL OR p_hash !~ '^[0-9a-f]{64}$'
    THEN RAISE EXCEPTION 'Product replay identity unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request;
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF job.request_sha256 IS DISTINCT FROM p_hash
    THEN RAISE EXCEPTION 'Product replay differs.' USING ERRCODE='23505'; END IF;
    -- The immutable semantic HTTP request hash survives input cleanup. No input
    -- is returned, revalidated, retained again or dispatched by this read.
    RETURN jsonb_build_object('accepted',true,'replayed',true,'job',gmi.product_job_public(job));
END;
$replay_product_job$;
""".replace("__OWNER__", _OWNER)

LIST = """
-- Polling never changes task state or authentication.
CREATE FUNCTION gmi.list_product_jobs(
    p_owner uuid,p_limit integer,p_before timestamptz,p_request uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $list_product_jobs$
DECLARE result jsonb;
BEGIN
    PERFORM gmi.password_policy_lock();
__OWNER__
    IF p_limit IS NULL OR p_limit NOT BETWEEN 1 AND 50
       OR (p_before IS NULL)<>(p_request IS NULL)
       OR (p_before IS NOT NULL AND NOT isfinite(p_before))
       OR p_request='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Product job page unavailable.'; END IF;
    SELECT COALESCE(jsonb_agg(page.value ORDER BY page.accepted_at DESC,page.request_id DESC),'[]'::jsonb)
        INTO result FROM (
            SELECT gmi.product_job_public(j) AS value,j.accepted_at,j.request_id
            FROM gmi.product_jobs j WHERE j.owner_user_id=p_owner
                AND (p_before IS NULL OR (j.accepted_at,j.request_id)<(p_before,p_request))
            ORDER BY j.accepted_at DESC,j.request_id DESC LIMIT p_limit
        ) page;
    RETURN result;
END;
$list_product_jobs$;
""".replace("__OWNER__", _OWNER)
