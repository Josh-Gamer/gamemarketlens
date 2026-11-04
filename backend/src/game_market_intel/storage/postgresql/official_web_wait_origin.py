"""Reconcile historical source origin with a current worker after receipt waiting.

Only immutable source identity is returned. No old session, credential or worker
GUC is installed; current model/lease/fee guards remain in the source reader.
Inactive until the complete compatible wait installer and catalog are adopted.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed internal SQL; no grants or caller-supplied source identity.
# ruff: noqa: E501
SIGNATURE = "official_web_wait_source_origin_internal(uuid,uuid,uuid,text)"
ORIGIN = """
CREATE FUNCTION gmi.official_web_wait_source_origin_internal(
    p_owner uuid,p_request uuid,p_operation uuid,p_binding text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_origin$
DECLARE j gmi.product_jobs%ROWTYPE; w gmi.official_web_accounting_waits%ROWTYPE;
    source_origin record; anchor record;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL OR p_operation IS NULL OR p_binding IS NULL
       OR p_binding !~ '^[0-9a-f]{64}$'
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.require_product_job_model_phase(p_owner,p_request,'news') IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Web event current execution unavailable.'; END IF;
    SELECT * INTO j FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request;
    IF j.request_id IS NULL OR j.worker_id IS NULL OR j.closed_at IS NOT NULL
       OR j.cancellation_requested_at IS NOT NULL
    THEN RAISE EXCEPTION 'Web event current worker unavailable.'; END IF;
    SELECT * INTO w FROM gmi.official_web_accounting_waits
        WHERE owner_user_id=p_owner AND request_id=p_request;
    IF w.request_id IS NULL THEN
        RETURN jsonb_build_object('session_id',j.session_id,'worker_id',j.worker_id,'fence',j.fence);
    END IF;
    IF w.close_reason IS DISTINCT FROM 'ready' OR w.closed_at IS NULL
       OR w.closed_at>clock_timestamp() OR w.closed_at>=w.deadline_at
       OR j.fence<=w.original_fence
       OR w.scope->>'request_sha256' IS DISTINCT FROM j.request_sha256
       OR w.scope->>'checkpoint_sha256' IS DISTINCT FROM gmi.official_web_wait_checkpoint_internal(j)
       OR NOT EXISTS(SELECT 1 FROM gmi.automatic_research_plans e
            WHERE e.owner_user_id=p_owner AND e.attempt_id=p_request
                AND e.sha256=w.scope->>'plan_sha256'
                AND e.plan#>>'{policy,official_web,accounting_wait}'='official-web-accounting-wait-v1')
    THEN RAISE EXCEPTION 'Web event recovery is not the sealed ready phase.'; END IF;
    -- Registration captured origin for every call, including ones settled before
    -- the wait. The first sealed pending call anchors their common old session.
    SELECT a.session_id,a.worker_id,a.fence INTO anchor
      FROM gmi.official_web_completion_authority a
      JOIN gmi.official_web_collection_records r USING(owner_user_id,operation_id,binding_sha256)
      WHERE a.owner_user_id=p_owner AND r.attempt_id=p_request
        AND a.operation_id=(w.scope#>>'{sources,0,operation_id}')::uuid
        AND a.binding_sha256=w.scope#>>'{sources,0,binding_sha256}';
    SELECT a.session_id,a.worker_id,a.fence INTO source_origin
      FROM gmi.official_web_completion_authority a
      JOIN gmi.official_web_collection_records r USING(owner_user_id,operation_id,binding_sha256)
      WHERE a.owner_user_id=p_owner AND r.attempt_id=p_request
        AND a.operation_id=p_operation AND a.binding_sha256=p_binding
        AND r.record#>>'{binding,request_sha256}'=j.request_sha256
        AND r.record#>>'{binding,parent_execution_sha256}'=w.scope->>'plan_sha256';
    IF anchor.session_id IS NULL OR source_origin.session_id IS NULL
       OR anchor.worker_id IS DISTINCT FROM w.original_worker_id OR anchor.fence IS DISTINCT FROM w.original_fence
       OR source_origin.session_id IS DISTINCT FROM anchor.session_id
       OR source_origin.worker_id IS DISTINCT FROM anchor.worker_id
       OR source_origin.fence IS DISTINCT FROM anchor.fence
    THEN RAISE EXCEPTION 'Web event original source identity differs.'; END IF;
    RETURN jsonb_build_object('session_id',source_origin.session_id,
        'worker_id',source_origin.worker_id,'fence',source_origin.fence);
END;
$web_wait_origin$;
"""
FUNCTIONS = ((SIGNATURE, ORIGIN),)


def source_reader(previous: str) -> str:
    """Replace only origin equality; retain independent current input/fee guards."""
    value = replace_once(
        previous,
        "    b jsonb; expected jsonb; request jsonb; provider jsonb; page_grant jsonb; permissions jsonb;",
        "    b jsonb; expected jsonb; request jsonb; provider jsonb; page_grant jsonb; permissions jsonb; source_origin jsonb;",
    )
    value = replace_once(
        value,
        "        expected:=jsonb_build_object('version','official-web-collection-binding-v1',",
        "        source_origin:=gmi.official_web_wait_source_origin_internal(p_owner,p_attempt,row.operation_id,row.binding_sha256);\n"
        "        expected:=jsonb_build_object('version','official-web-collection-binding-v1',",
    )
    return replace_once(
        value,
        "            'operation_id',row.operation_id,'session_id',job.session_id,'worker_id',job.worker_id,'fence',job.fence,",
        "            'operation_id',row.operation_id,'session_id',source_origin->'session_id','worker_id',source_origin->'worker_id','fence',source_origin->'fence',",
    )
