"""Inactive collected-source handoff; saved custody is distinct from model work."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL; these internal helpers have no runtime grant or active installer.
# ruff: noqa: E501
REFERENCE_SIGNATURE = (
    "product_job_collection_reference(gmi.product_jobs,timestamp with time zone)"
)
REFERENCE = """
CREATE FUNCTION gmi.product_job_collection_reference(j gmi.product_jobs,p_at timestamptz)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $job_collection_reference$
DECLARE result jsonb;
BEGIN
    IF j.kind IS DISTINCT FROM 'report' OR p_at IS NULL OR NOT isfinite(p_at)
       OR (SELECT count(*) FROM gmi.competition_collection_runs
            WHERE owner_user_id=j.owner_user_id AND product_attempt_id=j.request_id)<>1
    THEN RAISE EXCEPTION 'Collection checkpoint custody unavailable.'; END IF;
    -- Historical validation supplies its completion time. Live continuation
    -- supplies the current time: an old finite artifact is never renewed.
    SELECT jsonb_build_object('kind','collection','report_id',r.report_id,
        'content_sha256',b.sha256,'operation_id',r.run_id) INTO result
    FROM gmi.competition_collection_runs r
    JOIN gmi.daily_product_operations o ON o.owner_user_id=r.owner_user_id
        AND o.attempt_id=r.product_attempt_id AND o.operation_id=r.run_id AND o.kind='strategy'
    JOIN gmi.automatic_research_plans e ON e.owner_user_id=r.owner_user_id AND e.attempt_id=r.product_attempt_id
    JOIN gmi.daily_product_attempts a ON a.owner_user_id=e.owner_user_id AND a.attempt_id=e.attempt_id
    JOIN gmi.automatic_collection_targets t ON t.owner_user_id=r.owner_user_id AND t.run_id=r.run_id
    JOIN gmi.automatic_collection_candidates c ON c.owner_user_id=r.owner_user_id AND c.run_id=r.run_id
    JOIN gmi.competition_collection_artifacts b ON b.owner_user_id=r.owner_user_id AND b.run_id=r.run_id
    LEFT JOIN gmi.automatic_collection_discovery d ON d.owner_user_id=c.owner_user_id AND d.run_id=c.run_id
    WHERE r.owner_user_id=j.owner_user_id AND r.product_attempt_id=j.request_id
        AND e.plan->>'version'='automatic-research-plan-v5'
        AND e.sha256=encode(sha256(e.content),'hex')
        AND e.request_sha256=j.request_sha256 AND r.product_request_sha256=j.request_sha256
        AND r.report_id=j.report_id AND r.report_id=a.state#>>'{original,report_id}'
        AND r.original_sha256=a.state#>>'{original,content_sha256}'
        AND t.attempt_id=j.request_id AND t.sha256=encode(sha256(t.content),'hex')
        AND t.binding->>'execution_sha256'=e.sha256 AND t.binding->>'phase'='target'
        AND t.binding->>'original_report_id'=r.report_id AND t.binding->>'original_sha256'=r.original_sha256
        AND c.parent_sha256=t.sha256 AND c.sha256=encode(sha256(c.content),'hex')
        AND c.binding->>'phase'='candidates' AND c.binding->>'execution_sha256'=e.sha256
        AND c.binding->>'original_report_id'=r.report_id AND c.binding->>'original_sha256'=r.original_sha256
        AND c.binding->'plan'=r.plan AND c.sha256=r.binding_sha256
        AND r.plan->>'version'='strategic-competition-plan-v7'
        AND r.plan->'model_plan'=e.plan->'model_plan'
        AND r.state='collected' AND r.closed_at IS NOT NULL AND r.closed_at<=p_at
        AND r.bundle_sha256=b.sha256 AND b.sha256=encode(sha256(b.content),'hex')
        AND convert_from(b.content,'UTF8')::jsonb->>'schema_version'='strategy_evidence_v3'
        AND (b.retention_until IS NULL OR b.retention_until>p_at)
        AND NOT gmi.competition_receipts_unresolved(r.collection_receipts)
        AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(r.collection_receipts) x
            WHERE x->>'state' NOT IN('settled','released','transport_timeout','transport_failure'))
        AND ((c.discovery_sha256 IS NULL AND d.run_id IS NULL)
            OR (c.discovery_sha256 IS NOT NULL AND d.sha256=c.discovery_bytes_sha256
                AND d.sha256=encode(sha256(d.content),'hex')
                AND (d.retention_until IS NULL OR d.retention_until>p_at)))
        AND EXISTS(SELECT 1 FROM gmi.competition_collection_inputs i
            WHERE i.owner_user_id=j.owner_user_id AND i.run_id=r.run_id
                AND i.report_id=r.report_id AND i.original_sha256=r.original_sha256);
    IF result IS NULL THEN RAISE EXCEPTION 'Collection checkpoint custody unavailable.'; END IF;
    RETURN result;
END;
$job_collection_reference$;
"""

SIGNATURE = "handoff_product_job_collection(uuid,uuid)"
HANDOFF = """
CREATE FUNCTION gmi.handoff_product_job_collection(p_owner uuid,p_request uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $handoff_job_collection$
DECLARE job gmi.product_jobs%ROWTYPE; attempt gmi.daily_product_attempts%ROWTYPE;
    value jsonb; reference jsonb; finished jsonb; next_phase jsonb; content bytea;
    stamp timestamptz; session_until timestamptz; format_value text; paused boolean; remaining integer;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL
       OR gmi.require_product_job_execution(p_owner,p_request,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Collection handoff execution unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF job.execution_checkpoint_content IS NULL
       OR job.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(job.execution_checkpoint_content),'hex')
    THEN RAISE EXCEPTION 'Collection handoff checkpoint unavailable.'; END IF;
    value:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    IF jsonb_array_length(value->'completed')=2
       AND value#>>'{completed,1,phase}'='competition_collection' THEN
        RETURN job.execution_checkpoint_content;
    END IF;
    IF jsonb_array_length(value->'completed')<>1
       OR value#>>'{current,phase}' IS DISTINCT FROM 'competition_collection'
    THEN RAISE EXCEPTION 'Collection phase was not entered.'; END IF;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_request;
    IF attempt.state->>'closed_at' IS NOT NULL
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(attempt.state->'stages') s
            WHERE s->>'state' IS DISTINCT FROM (CASE WHEN s->>'stage' IN('extraction','synthesis')
                THEN 'settled' ELSE 'planned' END))
       OR (SELECT count(*) FROM gmi.daily_product_operations
            WHERE owner_user_id=p_owner AND attempt_id=p_request)<>2
       OR EXISTS(SELECT 1 FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND attempt_id=p_request)
       OR EXISTS(SELECT 1 FROM gmi.daily_product_operations o
            JOIN gmi.model_executions m ON m.owner_user_id=o.owner_user_id AND m.operation_id=o.operation_id
            WHERE o.owner_user_id=p_owner AND o.attempt_id=p_request AND o.kind='strategy')
    THEN RAISE EXCEPTION 'Collection handoff requires an untouched model tail.'; END IF;
    stamp:=clock_timestamp();
    IF stamp>=(value#>>'{current,deadline_at}')::timestamptz
    THEN RAISE EXCEPTION 'Collection phase deadline elapsed.'; END IF;
    reference:=gmi.product_job_collection_reference(job,stamp);
    format_value:='YYYY-MM-DD"T"HH24:MI:SS.US"Z"';
    finished:=(value->'current') || jsonb_build_object(
        'completed_at',to_char(stamp AT TIME ZONE 'UTC',format_value),'reference',reference);
    next_phase:=value#>'{inventory,phases,2}';
    SELECT sum((item->>'seconds')::integer) INTO remaining
        FROM jsonb_array_elements(value#>'{inventory,phases}') WITH ORDINALITY s(item,ordinal)
        WHERE ordinal>2;
    remaining:=remaining+(value#>>'{inventory,protected_headroom_seconds}')::integer;
    IF stamp+make_interval(secs=>remaining)>job.execution_deadline
    THEN RAISE EXCEPTION 'Remaining phases no longer fit the product deadline.'; END IF;
    SELECT least(job.session_deadline,idle_expires_at,absolute_expires_at) INTO session_until
        FROM gmi.application_sessions WHERE session_id=job.session_id AND user_id=p_owner;
    paused:=session_until IS NULL OR session_until<stamp+make_interval(secs=>(next_phase->>'seconds')::integer);
    value:=value || jsonb_build_object('completed',(value->'completed') || jsonb_build_array(finished),'current',
        CASE WHEN paused THEN 'null'::jsonb ELSE jsonb_build_object(
            'phase',next_phase->'phase','started_at',to_char(stamp AT TIME ZONE 'UTC',format_value),
            'deadline_at',to_char((stamp+make_interval(secs=>(next_phase->>'seconds')::integer))
                AT TIME ZONE 'UTC',format_value)) END);
    content:=convert_to(value::text,'UTF8');
    PERFORM gmi.validate_product_job_checkpoint(job,content);
    UPDATE gmi.product_jobs SET revision=revision+1,
        execution_checkpoint_content=content,execution_checkpoint_sha256=encode(sha256(content),'hex'),
        state=CASE WHEN paused THEN 'awaiting_auth' ELSE state END,
        fence=CASE WHEN paused THEN fence+1 ELSE fence END,
        worker_id=CASE WHEN paused THEN NULL ELSE worker_id END,
        claimed_at=CASE WHEN paused THEN NULL ELSE claimed_at END,
        lease_expires_at=CASE WHEN paused THEN NULL ELSE lease_expires_at END
        WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO job;
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
        VALUES(gen_random_uuid(),p_owner,p_request,job.revision,stamp,
            CASE WHEN paused THEN 'awaiting_auth' ELSE 'phase' END,job.state,job.phase,
            CASE WHEN paused THEN 'authentication' ELSE 'progress' END);
    RETURN content;
END;
$handoff_job_collection$;
"""


def validation(previous: str) -> str:
    """Add stored source custody without making old receipts depend on today's clock."""
    return replace_once(
        previous,
        """        -- Root bytes are checked above. Other references are structural only:
        -- source closure, C output/absence seals and model fee fencing remain
        -- the future persistence owner's responsibility, never inferred here.
        preceding:=finished;""",
        """        -- Root and collection custody are now checked independently.
        -- News output/absence seals and later model fee fencing remain pending.
        IF expected_kind='collection' AND reference IS DISTINCT FROM
            gmi.product_job_collection_reference(j,finished)
        THEN RAISE EXCEPTION 'Product checkpoint collection reference differs.'; END IF;
        preceding:=finished;""",
    )
