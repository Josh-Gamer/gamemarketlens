"""Inactive, atomic first C checkpoint; no completion or phase-advance grant.

The initial clock is the already bound request start, not the write time. The
same transaction must create the plan, daily reservation and checkpoint.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed PostgreSQL definitions; no caller supplied SQL or checkpoint bytes.
# ruff: noqa: E501
SIGNATURE = "initialize_product_job_checkpoint(uuid,uuid)"
INITIALIZE = """
CREATE FUNCTION gmi.initialize_product_job_checkpoint(p_owner uuid,p_request uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $initialize_job_checkpoint$
DECLARE job gmi.product_jobs%ROWTYPE; execution gmi.automatic_research_plans%ROWTYPE;
    value jsonb; inventory jsonb; content bytea; format_value text;
BEGIN
    -- Invoked by start under its existing policy/fee/owner locks. This helper is
    -- internal, with no runtime EXECUTE grant and no caller-built receipt.
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF gmi.require_product_job_lease(job,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Checkpoint start lease unavailable.'; END IF;
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=p_request;
    IF execution.attempt_id IS NULL
       OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v5'
       OR execution.plan#>>'{policy,version}' IS DISTINCT FROM 'uniform-research-policy-v7'
    THEN RAISE EXCEPTION 'Checkpoint start plan unavailable.'; END IF;
    IF job.execution_checkpoint_content IS NOT NULL THEN
        IF job.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(job.execution_checkpoint_content),'hex')
        THEN RAISE EXCEPTION 'Checkpoint start digest differs.'; END IF;
        PERFORM gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
        RETURN job.execution_checkpoint_content;
    END IF;
    IF job.execution_checkpoint_sha256 IS NOT NULL
       OR EXISTS(SELECT 1 FROM gmi.daily_product_operations WHERE owner_user_id=p_owner AND attempt_id=p_request)
       OR EXISTS(SELECT 1 FROM gmi.daily_product_attempts a,
            jsonb_array_elements(a.state->'stages') s
            WHERE a.owner_user_id=p_owner AND a.attempt_id=p_request
                AND s->>'state' IS DISTINCT FROM 'planned')
    THEN RAISE EXCEPTION 'Checkpoint must precede all product operations.'; END IF;
    inventory:=gmi.product_job_phase_inventory(execution.plan->'policy',
        execution.plan->'translation_cost'<>'null'::jsonb);
    format_value:='YYYY-MM-DD"T"HH24:MI:SS.US"Z"';
    value:=jsonb_build_object('version','product-job-checkpoint-v1',
        'owner_user_id',p_owner,'request_id',p_request,'request_sha256',job.request_sha256,
        'quote_sha256',job.quote_sha256,'plan_sha256',execution.sha256,
        'execution_started_at',to_char(job.execution_started_at AT TIME ZONE 'UTC',format_value),
        'execution_deadline',to_char(job.execution_deadline AT TIME ZONE 'UTC',format_value),
        'inventory',inventory,'completed','[]'::jsonb,'current',jsonb_build_object(
            'phase','research',
            'started_at',to_char(job.execution_started_at AT TIME ZONE 'UTC',format_value),
            'deadline_at',to_char((job.execution_started_at+make_interval(
                secs=>(inventory#>>'{phases,0,seconds}')::integer)) AT TIME ZONE 'UTC',format_value)));
    content:=convert_to(value::text,'UTF8');
    PERFORM gmi.validate_product_job_checkpoint(job,content);
    UPDATE gmi.product_jobs SET revision=revision+1,
        execution_checkpoint_content=content,execution_checkpoint_sha256=encode(sha256(content),'hex')
        WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO job;
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
        VALUES(gen_random_uuid(),p_owner,p_request,job.revision,clock_timestamp(),'phase',job.state,job.phase,'progress');
    RETURN content;
END;
$initialize_job_checkpoint$;
"""


def transition(previous: str) -> str:
    value = replace_once(
        previous,
        "DECLARE before_binding jsonb; after_binding jsonb;",
        "DECLARE before_binding jsonb; after_binding jsonb; checkpoint_value jsonb;",
    )
    value = replace_once(
        value,
        "           OR NEW.cancellation_requested_at IS NOT NULL OR NEW.report_id IS NOT NULL",
        """           OR NEW.cancellation_requested_at IS NOT NULL OR NEW.report_id IS NOT NULL
           OR NEW.execution_checkpoint_content IS NOT NULL OR NEW.execution_checkpoint_sha256 IS NOT NULL""",
    )
    old = "'credential_digest','session_policy','session_deadline','reservation_pending'];"
    new = """'credential_digest','session_policy','session_deadline','reservation_pending',
        'execution_checkpoint_content','execution_checkpoint_sha256'];"""
    if value.count(old) != 2:
        raise ValueError("Checkpoint immutable-binding predecessor differs.")
    value = value.replace(old, new)
    return replace_once(
        value,
        "    IF before_binding IS DISTINCT FROM after_binding OR OLD.closed_at IS NOT NULL",
        """    IF (NEW.execution_checkpoint_content,NEW.execution_checkpoint_sha256)
        IS DISTINCT FROM (OLD.execution_checkpoint_content,OLD.execution_checkpoint_sha256) THEN
        -- This version permits only the initial receipt. Completion/advance is
        -- separately owned; neither an empty prefix nor edited bytes is proof.
        IF OLD.execution_checkpoint_content IS NOT NULL OR OLD.execution_checkpoint_sha256 IS NOT NULL
           OR NEW.execution_checkpoint_content IS NULL OR NEW.execution_checkpoint_sha256 IS NULL
           OR NEW.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(NEW.execution_checkpoint_content),'hex')
           OR OLD.state<>'processing' OR NEW.state<>'processing'
           OR OLD.worker_id IS DISTINCT FROM NEW.worker_id OR OLD.fence IS DISTINCT FROM NEW.fence
           OR gmi.require_product_job_lease(OLD,true) IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Checkpoint initial write requires current ownership.'; END IF;
        checkpoint_value:=gmi.validate_product_job_checkpoint(NEW,NEW.execution_checkpoint_content);
        IF checkpoint_value->'completed' IS DISTINCT FROM '[]'::jsonb
           OR checkpoint_value#>>'{current,phase}' IS DISTINCT FROM 'research'
        THEN RAISE EXCEPTION 'Checkpoint initial write cannot skip a phase.'; END IF;
    END IF;
    IF before_binding IS DISTINCT FROM after_binding OR OLD.closed_at IS NOT NULL""",
    )


def start(previous: str) -> str:
    context = """    saved_worker:=COALESCE(current_setting('app.product_job_worker',true),'');
    saved_fence:=COALESCE(current_setting('app.product_job_fence',true),'');
    PERFORM set_config('app.product_job_worker',p_worker::text,true);
    PERFORM set_config('app.product_job_fence',p_fence::text,true);
"""
    value = replace_once(previous, context, "")
    value = replace_once(
        value,
        "    IF job.kind='report' THEN",
        context + "    IF job.kind='report' THEN",
    )
    value = replace_once(
        value,
        "        budget:=jsonb_build_object('version',CASE WHEN plan#>>'{policy,version}' IN",
        "        budget:=jsonb_build_object('version',CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v7' THEN 'automatic-product-v4' WHEN plan#>>'{policy,version}' IN",
    )
    value = replace_once(
        value,
        """    ELSE
        IF p_plan IS NOT NULL THEN RAISE EXCEPTION 'Extension cannot bind a report plan.'; END IF;""",
        """        IF plan#>>'{policy,version}'='uniform-research-policy-v7' THEN
            budget:=budget || jsonb_build_object('news_subjects',plan#>'{policy,news,maximum_subjects}');
        END IF;
    ELSE
        IF p_plan IS NOT NULL THEN RAISE EXCEPTION 'Extension cannot bind a report plan.'; END IF;""",
    )
    value = replace_once(
        value,
        "    PERFORM set_config('app.product_job_worker',saved_worker,true);",
        """    IF job.kind='report' AND plan#>>'{policy,version}'='uniform-research-policy-v7' THEN
        PERFORM gmi.initialize_product_job_checkpoint(p_owner,p_request);
        SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request;
    END IF;
    PERFORM set_config('app.product_job_worker',saved_worker,true);""",
    )
    return replace_once(
        value,
        "        RETURN jsonb_build_object('started',true,'replayed',true,'job',gmi.product_job_public(job),'attempt',state_value);",
        """        IF state_value#>>'{execution_budget,version}'='automatic-product-v4' THEN
            IF job.execution_checkpoint_content IS NULL
               OR job.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(job.execution_checkpoint_content),'hex')
            THEN RAISE EXCEPTION 'Started news product lost its checkpoint.'; END IF;
            PERFORM gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
        END IF;
        RETURN jsonb_build_object('started',true,'replayed',true,'job',gmi.product_job_public(job),'attempt',state_value);""",
    )
