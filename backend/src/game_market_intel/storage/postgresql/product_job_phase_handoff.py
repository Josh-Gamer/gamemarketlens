"""Inactive research-to-next-phase handoff; never renew the product/session clock.

The existing publication owner proves the saved root. The checkpoint records a
single finished phase and either enters the next phase or fences the worker for
authentication. Neither outcome changes cost journals or grants provider access.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL; no caller supplied receipt, timestamps, references or phase names.
# ruff: noqa: E501
SIGNATURE = "handoff_product_job_research(uuid,uuid)"
HANDOFF = """
CREATE FUNCTION gmi.handoff_product_job_research(p_owner uuid,p_request uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $handoff_job_research$
DECLARE job gmi.product_jobs%ROWTYPE; attempt gmi.daily_product_attempts%ROWTYPE;
    value jsonb; original jsonb; finished jsonb; next_phase jsonb; content bytea;
    stamp timestamptz; session_until timestamptz; format_value text; paused boolean;
BEGIN
    -- The existing owner uses policy -> fee -> owner -> job lock order. A caller
    -- cannot complete or pause another worker's request, even after a timeout.
    IF p_owner IS NULL OR p_request IS NULL
       OR gmi.require_product_job_execution(p_owner,p_request,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Research handoff execution unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF job.execution_checkpoint_content IS NULL
       OR job.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(job.execution_checkpoint_content),'hex')
    THEN RAISE EXCEPTION 'Research handoff checkpoint unavailable.'; END IF;
    value:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    IF jsonb_array_length(value->'completed')>0 THEN
        -- A lost response may read the exact committed receipt, never restart
        -- its next phase clock, create another event or repeat the root work.
        IF jsonb_array_length(value->'completed')<>1
           OR value#>>'{completed,0,phase}' IS DISTINCT FROM 'research'
        THEN RAISE EXCEPTION 'Research handoff has already advanced further.'; END IF;
        RETURN job.execution_checkpoint_content;
    END IF;
    IF value#>>'{current,phase}' IS DISTINCT FROM 'research'
    THEN RAISE EXCEPTION 'Research phase was not entered.'; END IF;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_request;
    original:=attempt.state->'original';
    IF attempt.state->>'closed_at' IS NOT NULL OR original->>'report_id' IS NULL
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(attempt.state->'stages') s
            WHERE s->>'state' IS DISTINCT FROM (CASE WHEN s->>'stage' IN('extraction','synthesis')
                THEN 'settled' ELSE 'planned' END))
       OR (SELECT count(*) FROM gmi.daily_product_operations
            WHERE owner_user_id=p_owner AND attempt_id=p_request)<>1
       OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations o
            JOIN gmi.automatic_reports r ON r.owner_user_id=o.owner_user_id
                AND r.safe_operation_metadata->>'run_id'=o.operation_id::text
            WHERE o.owner_user_id=p_owner AND o.attempt_id=p_request AND o.kind='research'
                AND r.report_id=original->>'report_id')
    THEN RAISE EXCEPTION 'Research handoff requires a saved, settled root only.'; END IF;
    -- Reuse complete existing publication/identity/parent/artifact checks, in
    -- this same transaction. A later handoff failure rolls this write back too.
    PERFORM gmi.checkpoint_product_job(p_owner,p_request,'synthesis',original->>'report_id');
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request;
    stamp:=clock_timestamp();
    IF stamp>=(value#>>'{current,deadline_at}')::timestamptz
    THEN RAISE EXCEPTION 'Research phase deadline elapsed.'; END IF;
    format_value:='YYYY-MM-DD"T"HH24:MI:SS.US"Z"';
    finished:=(value->'current') || jsonb_build_object(
        'completed_at',to_char(stamp AT TIME ZONE 'UTC',format_value),
        'reference',jsonb_build_object('kind','original','report_id',original->>'report_id',
            'content_sha256',original->>'content_sha256'));
    next_phase:=value#>'{inventory,phases,1}';
    SELECT least(job.session_deadline,idle_expires_at,absolute_expires_at) INTO session_until
        FROM gmi.application_sessions WHERE session_id=job.session_id AND user_id=p_owner;
    paused:=session_until IS NULL OR session_until<stamp+make_interval(secs=>(next_phase->>'seconds')::integer);
    value:=value || jsonb_build_object('completed',jsonb_build_array(finished),'current',
        CASE WHEN paused THEN 'null'::jsonb ELSE jsonb_build_object(
            'phase',next_phase->'phase','started_at',to_char(stamp AT TIME ZONE 'UTC',format_value),
            'deadline_at',to_char((stamp+make_interval(secs=>(next_phase->>'seconds')::integer))
                AT TIME ZONE 'UTC',format_value)) END);
    -- Even a pause cannot promise work that no longer fits the original total
    -- deadline. The recovery owner retains the saved root and real fee state.
    IF stamp+make_interval(secs=>job.execution_seconds
        -(value#>>'{inventory,phases,0,seconds}')::integer)>job.execution_deadline
    THEN RAISE EXCEPTION 'Remaining phases no longer fit the product deadline.'; END IF;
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
$handoff_job_research$;
"""


def transition(previous: str) -> str:
    """Allow root and collected-source completion; later phase writers stay closed."""
    old = """        -- This version permits only the initial receipt. Completion/advance is
        -- separately owned; neither an empty prefix nor edited bytes is proof.
        IF OLD.execution_checkpoint_content IS NOT NULL OR OLD.execution_checkpoint_sha256 IS NOT NULL"""
    value = replace_once(
        previous,
        old,
        """        IF OLD.execution_checkpoint_content IS NOT NULL THEN
            PERFORM gmi.validate_product_job_checkpoint(OLD,OLD.execution_checkpoint_content);
            checkpoint_value:=gmi.validate_product_job_checkpoint(NEW,NEW.execution_checkpoint_content);
            IF OLD.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(OLD.execution_checkpoint_content),'hex')
               OR NEW.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(NEW.execution_checkpoint_content),'hex')
               OR NEW.execution_checkpoint_content IS NULL OR NEW.execution_checkpoint_sha256 IS NULL
               OR OLD.state<>'processing' OR NEW.state NOT IN('processing','awaiting_auth')
               OR gmi.require_product_job_lease(OLD,true) IS DISTINCT FROM true
               OR jsonb_array_length(convert_from(OLD.execution_checkpoint_content,'UTF8')::jsonb->'completed') NOT IN(0,1)
               OR (checkpoint_value->'completed')-(jsonb_array_length(checkpoint_value->'completed')-1) IS DISTINCT FROM
                    convert_from(OLD.execution_checkpoint_content,'UTF8')::jsonb->'completed'
               OR checkpoint_value-ARRAY['completed','current'] IS DISTINCT FROM
                    convert_from(OLD.execution_checkpoint_content,'UTF8')::jsonb-ARRAY['completed','current']
               OR jsonb_array_length(checkpoint_value->'completed')<>1+
                    jsonb_array_length(convert_from(OLD.execution_checkpoint_content,'UTF8')::jsonb->'completed')
               OR (checkpoint_value#>'{completed,-1}')-ARRAY['completed_at','reference'] IS DISTINCT FROM
                    convert_from(OLD.execution_checkpoint_content,'UTF8')::jsonb->'current'
               OR checkpoint_value#>>'{completed,-1,phase}' IS DISTINCT FROM
                    (CASE jsonb_array_length(checkpoint_value->'completed')
                        WHEN 1 THEN 'research' WHEN 2 THEN 'competition_collection' END)
               OR (checkpoint_value#>>'{completed,-1,completed_at}')::timestamptz>clock_timestamp()
               OR (NEW.state='processing' AND (checkpoint_value->'current'='null'::jsonb
                    OR NEW.worker_id IS DISTINCT FROM OLD.worker_id OR NEW.fence<>OLD.fence
                    OR checkpoint_value#>'{current,started_at}' IS DISTINCT FROM checkpoint_value#>'{completed,-1,completed_at}'))
               OR (NEW.state='awaiting_auth' AND (checkpoint_value->'current'<>'null'::jsonb
                    OR NEW.worker_id IS NOT NULL OR NEW.fence<>OLD.fence+1))
            THEN RAISE EXCEPTION 'Checkpoint phase handoff rewrites history or ownership.'; END IF;
        ELSE
        IF OLD.execution_checkpoint_sha256 IS NOT NULL""",
    )
    return replace_once(
        value,
        """        THEN RAISE EXCEPTION 'Checkpoint initial write cannot skip a phase.'; END IF;
    END IF;""",
        """        THEN RAISE EXCEPTION 'Checkpoint initial write cannot skip a phase.'; END IF;
        END IF;
    END IF;""",
    )
