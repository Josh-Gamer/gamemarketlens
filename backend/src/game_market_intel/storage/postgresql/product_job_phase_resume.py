"""Inactive saved-root continuation; no reacquisition or new product allowance.

Only the untouched next phase may enter. Reauthentication/claim remain existing
owners, and current authority must still cover the complete next phase. Later
checkpoints and uncertain operations remain with recovery, never inferred safe.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL definitions; never caller-selected clocks, phase names or references.
# ruff: noqa: E501
SIGNATURE = "enter_product_job_next_phase(uuid,uuid)"
ENTER = """
CREATE FUNCTION gmi.enter_product_job_next_phase(p_owner uuid,p_request uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $enter_product_phase$
DECLARE job gmi.product_jobs%ROWTYPE; value jsonb; next_phase jsonb; content bytea;
    stamp timestamptz; session_until timestamptz; remaining integer; format_value text;
BEGIN
    IF p_owner IS NULL OR p_request IS NULL
       OR gmi.require_product_job_execution(p_owner,p_request,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Phase continuation execution unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF NOT gmi.product_job_resumable(job)
    THEN RAISE EXCEPTION 'Phase continuation checkpoint unavailable.'; END IF;
    value:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    IF value->'current'<>'null'::jsonb THEN
        -- A lost response or fresh worker reads the exact first-entry clock.
        RETURN job.execution_checkpoint_content;
    END IF;
    stamp:=clock_timestamp();
    next_phase:=value#>'{inventory,phases}'->jsonb_array_length(value->'completed');
    SELECT sum((item->>'seconds')::integer) INTO remaining
        FROM jsonb_array_elements(value#>'{inventory,phases}') WITH ORDINALITY s(item,ordinal)
        WHERE ordinal>jsonb_array_length(value->'completed');
    remaining:=remaining+(value#>>'{inventory,protected_headroom_seconds}')::integer;
    IF remaining IS NULL OR stamp+make_interval(secs=>remaining)>job.execution_deadline
    THEN RAISE EXCEPTION 'Remaining phases no longer fit the product deadline.'; END IF;
    SELECT least(job.session_deadline,idle_expires_at,absolute_expires_at) INTO session_until
        FROM gmi.application_sessions WHERE session_id=job.session_id AND user_id=p_owner;
    IF session_until IS NULL OR session_until<stamp+make_interval(secs=>(next_phase->>'seconds')::integer)
    THEN RAISE EXCEPTION 'Authentication does not cover the next phase.'; END IF;
    format_value:='YYYY-MM-DD"T"HH24:MI:SS.US"Z"';
    value:=value || jsonb_build_object('current',jsonb_build_object(
        'phase',next_phase->'phase','started_at',to_char(stamp AT TIME ZONE 'UTC',format_value),
        'deadline_at',to_char((stamp+make_interval(secs=>(next_phase->>'seconds')::integer))
            AT TIME ZONE 'UTC',format_value)));
    content:=convert_to(value::text,'UTF8');
    PERFORM gmi.validate_product_job_checkpoint(job,content);
    UPDATE gmi.product_jobs SET revision=revision+1,
        execution_checkpoint_content=content,execution_checkpoint_sha256=encode(sha256(content),'hex')
        WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO job;
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
        VALUES(gen_random_uuid(),p_owner,p_request,job.revision,stamp,'phase',job.state,job.phase,'progress');
    RETURN content;
END;
$enter_product_phase$;
"""


def eligible(previous: str) -> str:
    """Retain existing account/fee/root checks; extend only an untouched C tail."""
    value = replace_once(
        previous,
        "    owner_context text; original_missing boolean;",
        "    owner_context text; original_missing boolean; checkpoint_value jsonb; collection_reference jsonb;",
    )
    value = replace_once(
        value,
        "    EXCEPTION WHEN OTHERS THEN\n        PERFORM set_config('app.current_user_id',owner_context,true);",
        """        IF plan->>'version'='automatic-research-plan-v5' THEN
            IF j.execution_checkpoint_content IS NULL
               OR j.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(j.execution_checkpoint_content),'hex')
            THEN original_missing:=true;
            ELSE
                checkpoint_value:=gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content);
                IF jsonb_array_length(checkpoint_value->'completed')=2 THEN
                    collection_reference:=gmi.product_job_collection_reference(j,stamp);
                END IF;
            END IF;
        END IF;
    EXCEPTION WHEN OTHERS THEN
        PERFORM set_config('app.current_user_id',owner_context,true);""",
    )
    return replace_once(
        value,
        "    IF jsonb_typeof(original) IS DISTINCT FROM 'object'",
        """    IF plan->>'version'='automatic-research-plan-v5' THEN
        RETURN COALESCE(NOT original_missing AND checkpoint_value IS NOT NULL
            AND j.report_id=original->>'report_id'
            AND jsonb_array_length(checkpoint_value->'completed') IN(1,2)
            AND checkpoint_value#>>'{completed,0,phase}'='research'
            AND (checkpoint_value->'current'='null'::jsonb OR
                (checkpoint_value#>'{current,phase}'=
                    checkpoint_value#>'{inventory,phases}'->jsonb_array_length(checkpoint_value->'completed')->'phase'
                    AND (checkpoint_value#>>'{current,deadline_at}')::timestamptz>stamp))
            AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s
                WHERE s->>'state' IS DISTINCT FROM (CASE WHEN s->>'stage' IN('extraction','synthesis')
                    THEN 'settled' ELSE 'planned' END))
            AND (SELECT count(*) FROM gmi.daily_product_operations
                WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)=jsonb_array_length(checkpoint_value->'completed')
            AND ((jsonb_array_length(checkpoint_value->'completed')=1
                AND NOT EXISTS(SELECT 1 FROM gmi.competition_collection_runs
                    WHERE owner_user_id=j.owner_user_id AND product_attempt_id=j.request_id))
                OR (jsonb_array_length(checkpoint_value->'completed')=2
                    AND checkpoint_value#>>'{completed,1,phase}'='competition_collection'
                    AND checkpoint_value#>'{completed,1,reference}'=collection_reference
                    AND NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations o
                        JOIN gmi.model_executions m ON m.owner_user_id=o.owner_user_id AND m.operation_id=o.operation_id
                        WHERE o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id AND o.kind='strategy')))
            AND NOT EXISTS(SELECT 1 FROM gmi.news_collection_runs
                WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)
            AND (plan->'translation_cost'='null'::jsonb OR EXISTS(
                SELECT 1 FROM gmi.report_translation_control WHERE singleton=1 AND enabled
                    AND policy=plan->'translation_cost')),false);
    END IF;
    IF jsonb_typeof(original) IS DISTINCT FROM 'object'""",
    )


def transition(previous: str) -> str:
    """Permit null-to-first-entry only; completed history and existing clocks freeze."""
    return replace_once(
        previous,
        "        IF OLD.execution_checkpoint_content IS NOT NULL THEN",
        """        IF OLD.execution_checkpoint_content IS NOT NULL
           AND convert_from(OLD.execution_checkpoint_content,'UTF8')::jsonb->'current'='null'::jsonb THEN
            PERFORM gmi.validate_product_job_checkpoint(OLD,OLD.execution_checkpoint_content);
            checkpoint_value:=gmi.validate_product_job_checkpoint(NEW,NEW.execution_checkpoint_content);
            IF OLD.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(OLD.execution_checkpoint_content),'hex')
               OR NEW.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(NEW.execution_checkpoint_content),'hex')
               OR NEW.execution_checkpoint_content IS NULL OR NEW.execution_checkpoint_sha256 IS NULL
               OR OLD.state<>'processing' OR NEW.state<>'processing'
               OR OLD.worker_id IS DISTINCT FROM NEW.worker_id OR OLD.fence<>NEW.fence
               OR gmi.require_product_job_lease(OLD,true) IS DISTINCT FROM true
               OR gmi.product_job_resumable(OLD) IS DISTINCT FROM true
               OR checkpoint_value-'current' IS DISTINCT FROM
                    convert_from(OLD.execution_checkpoint_content,'UTF8')::jsonb-'current'
               OR checkpoint_value->'current'='null'::jsonb
               OR (checkpoint_value#>>'{current,started_at}')::timestamptz>clock_timestamp()
            THEN RAISE EXCEPTION 'Checkpoint phase entry rewrites history or ownership.'; END IF;
        ELSIF OLD.execution_checkpoint_content IS NOT NULL THEN""",
    )


def resume(previous: str) -> str:
    value = replace_once(
        previous,
        "DECLARE job gmi.product_jobs%ROWTYPE; a jsonb;",
        "DECLARE job gmi.product_jobs%ROWTYPE; a jsonb; source_run uuid; saved_input jsonb;",
    )
    value = replace_once(
        value,
        "    SELECT state INTO a FROM gmi.daily_product_attempts",
        """    IF job.execution_checkpoint_content IS NOT NULL THEN
        PERFORM gmi.enter_product_job_next_phase(p_owner,p_request);
        SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request;
    END IF;
    SELECT state INTO a FROM gmi.daily_product_attempts""",
    )
    value = replace_once(
        value,
        "    RETURN jsonb_build_object('started',true,'replayed',true,",
        """    IF EXISTS(SELECT 1 FROM jsonb_array_elements(a->'stages') s
        WHERE s->>'stage'='strategic_synthesis' AND s->>'state'='planned') THEN
        IF a#>>'{execution_budget,version}'='automatic-product-v4'
           AND EXISTS(SELECT 1 FROM gmi.daily_product_operations
                WHERE owner_user_id=p_owner AND attempt_id=p_request AND kind='strategy') THEN
            -- The original-only C path has no collection run. Reopen its
            -- existing preparation identity from independently saved custody,
            -- after the same resumability/phase/session checks above.
            saved_input:=gmi.read_automatic_news_input(
                p_owner,p_request,a#>>'{execution_budget,plan_sha256}');
            source_run:=(saved_input->>'run_id')::uuid;
            IF source_run IS NULL OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations
                WHERE owner_user_id=p_owner AND attempt_id=p_request AND kind='strategy'
                    AND operation_id=source_run)
            THEN RAISE EXCEPTION 'Saved product preparation identity differs.'; END IF;
        ELSE
            source_run:=gmi.product_job_collection_checkpoint(job);
        END IF;
    END IF;
    RETURN jsonb_build_object('started',true,'replayed',true,""",
    )
    return replace_once(
        value,
        "            THEN gmi.product_job_collection_checkpoint(job) END);",
        "            THEN source_run END);",
    )
