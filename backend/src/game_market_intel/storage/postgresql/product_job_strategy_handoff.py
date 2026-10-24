"""Inactive saved-strategy handoff; no translation dispatch or success receipt."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Exact successor definitions only. No installed runtime grants.
# ruff: noqa: E501
SIGNATURE = "handoff_product_job_strategy(uuid,uuid)"
HANDOFF = """
CREATE FUNCTION gmi.handoff_product_job_strategy(p_owner uuid,p_request uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $handoff_strategy$
DECLARE job gmi.product_jobs%ROWTYPE; value jsonb; finished jsonb; reference jsonb;
    next_phase jsonb; content bytea; stamp timestamptz; session_until timestamptz;
    paused boolean := false; remaining integer; completed integer;
BEGIN
    IF gmi.require_product_job_execution(p_owner,p_request,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Strategy handoff execution unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF job.execution_checkpoint_content IS NULL OR job.execution_checkpoint_sha256 IS DISTINCT FROM
        encode(sha256(job.execution_checkpoint_content),'hex')
    THEN RAISE EXCEPTION 'Strategy handoff checkpoint unavailable.'; END IF;
    value:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    IF value#>>'{completed,-1,phase}'='strategy' THEN RETURN job.execution_checkpoint_content; END IF;
    IF value#>>'{current,phase}' IS DISTINCT FROM 'strategy'
    THEN RAISE EXCEPTION 'Strategy handoff is not current.'; END IF;
    stamp:=clock_timestamp(); completed:=jsonb_array_length(value->'completed');
    IF stamp>=(value#>>'{current,deadline_at}')::timestamptz
    THEN RAISE EXCEPTION 'Strategy handoff deadline elapsed.'; END IF;
    reference:=gmi.product_job_strategy_reference(job,stamp);
    finished:=(value->'current')||jsonb_build_object(
        'completed_at',gmi.news_binding_time(stamp),'reference',reference);
    next_phase:=value#>'{inventory,phases}'->(completed+1);
    SELECT COALESCE(sum((item->>'seconds')::integer),0) INTO remaining
        FROM jsonb_array_elements(value#>'{inventory,phases}') WITH ORDINALITY s(item,ordinal)
        WHERE ordinal>completed+1;
    remaining:=remaining+(value#>>'{inventory,protected_headroom_seconds}')::integer;
    IF (next_phase IS NOT NULL AND next_phase->>'phase' IS DISTINCT FROM 'translation')
       OR stamp+make_interval(secs=>remaining)>job.execution_deadline
    THEN RAISE EXCEPTION 'Strategy handoff cannot fit the remaining product phases.'; END IF;
    IF next_phase IS NOT NULL THEN
        SELECT least(job.session_deadline,idle_expires_at,absolute_expires_at) INTO session_until
            FROM gmi.application_sessions WHERE session_id=job.session_id AND user_id=p_owner;
        paused:=session_until IS NULL OR session_until<stamp+make_interval(secs=>(next_phase->>'seconds')::integer);
    END IF;
    value:=value||jsonb_build_object('completed',(value->'completed')||jsonb_build_array(finished),
        'current',CASE WHEN paused OR next_phase IS NULL THEN 'null'::jsonb ELSE jsonb_build_object(
            'phase','translation','started_at',gmi.news_binding_time(stamp),
            'deadline_at',gmi.news_binding_time(stamp+make_interval(secs=>(next_phase->>'seconds')::integer))) END);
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
    IF gmi.product_job_resumable(job) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Strategy handoff policy or saved continuation unavailable.'; END IF;
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
        VALUES(gen_random_uuid(),p_owner,p_request,job.revision,stamp,
            CASE WHEN paused THEN 'awaiting_auth' ELSE 'phase' END,job.state,job.phase,
            CASE WHEN paused THEN 'authentication' ELSE 'progress' END);
    -- A final checkpoint still requires canonical completion/partial closure.
    -- It does not extend the last phase clock, grant a model call or count success.
    RETURN content;
END;
$handoff_strategy$;
"""


def transition(previous: str) -> str:
    value = replace_once(
        previous,
        "jsonb->'completed') NOT IN(0,1,2)",
        "jsonb->'completed') NOT IN(0,1,2,3)",
    )
    value = replace_once(
        value,
        "checkpoint_value#>>'{completed,-1,phase}' NOT IN('research','competition_collection','news')",
        "checkpoint_value#>>'{completed,-1,phase}' NOT IN('research','competition_collection','news','strategy')",
    )
    return replace_once(
        value,
        """               OR (NEW.state='processing' AND (checkpoint_value->'current'='null'::jsonb
                    OR NEW.worker_id IS DISTINCT FROM OLD.worker_id OR NEW.fence<>OLD.fence
                    OR checkpoint_value#>'{current,started_at}' IS DISTINCT FROM checkpoint_value#>'{completed,-1,completed_at}'))
               OR (NEW.state='awaiting_auth' AND (checkpoint_value->'current'<>'null'::jsonb
                    OR NEW.worker_id IS NOT NULL OR NEW.fence<>OLD.fence+1))""",
        """               OR (NEW.state='processing' AND (
                    NEW.worker_id IS DISTINCT FROM OLD.worker_id OR NEW.fence<>OLD.fence
                    OR (checkpoint_value->'current'='null'::jsonb AND
                        jsonb_array_length(checkpoint_value->'completed')<>jsonb_array_length(checkpoint_value#>'{inventory,phases}'))
                    OR (checkpoint_value->'current'<>'null'::jsonb AND
                        checkpoint_value#>'{current,started_at}' IS DISTINCT FROM checkpoint_value#>'{completed,-1,completed_at}')))
               OR (NEW.state='awaiting_auth' AND (checkpoint_value->'current'<>'null'::jsonb
                    OR jsonb_array_length(checkpoint_value->'completed')=jsonb_array_length(checkpoint_value#>'{inventory,phases}')
                    OR NEW.worker_id IS NOT NULL OR NEW.fence<>OLD.fence+1))""",
    )


def coverage(previous: str) -> str:
    return replace_once(
        previous,
        """    IF completed>=jsonb_array_length(inventory->'phases')
    THEN RAISE EXCEPTION 'Session coverage has no unfinished phase.'; END IF;""",
        """    IF completed=jsonb_array_length(inventory->'phases') THEN
        -- Final validation uses the already-entered last phase's coverage.
        -- Reading/reclaiming this receipt never creates another phase clock.
        IF value#>>'{completed,-1,phase}' NOT IN('strategy','translation')
           OR (value#>>'{completed,-1,deadline_at}')::timestamptz<=stamp
        THEN RAISE EXCEPTION 'Final product phase coverage expired.'; END IF;
        RETURN (value#>>'{completed,-1,deadline_at}')::timestamptz;
    END IF;""",
    )


def enter(previous: str) -> str:
    return replace_once(
        previous,
        "    IF value->'current'<>'null'::jsonb THEN\n",
        """    IF value->'current'<>'null'::jsonb
       OR jsonb_array_length(value->'completed')=jsonb_array_length(value#>'{inventory,phases}') THEN
""",
    )


def resumable(previous: str) -> str:
    value = replace_once(
        previous,
        "checkpoint_value jsonb; collection_reference jsonb;",
        "checkpoint_value jsonb; collection_reference jsonb; strategy_reference jsonb;",
    )
    value = replace_once(
        value,
        "                checkpoint_value:=gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content);\n",
        """                checkpoint_value:=gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content);
                IF checkpoint_value#>>'{completed,-1,phase}'='strategy' THEN
                    strategy_reference:=gmi.product_job_strategy_reference(j,stamp);
                END IF;
""",
    )
    return replace_once(
        value,
        """    IF plan->>'version'='automatic-research-plan-v5' THEN
        IF checkpoint_value#>>'{completed,-1,phase}'='news' THEN""",
        """    IF plan->>'version'='automatic-research-plan-v5' THEN
        IF checkpoint_value#>>'{completed,-1,phase}'='strategy' THEN
            RETURN COALESCE(NOT original_missing AND j.report_id=original->>'report_id'
                AND jsonb_array_length(checkpoint_value->'completed') IN(3,4)
                AND checkpoint_value#>'{completed,-1,reference}'=strategy_reference
                AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s
                    WHERE s->>'state' IS DISTINCT FROM CASE
                        WHEN s->>'stage'='language' THEN 'planned'
                        WHEN s->>'stage' IN('news_research','news_review') THEN CASE
                            WHEN checkpoint_value#>>'{completed,-2,reference,kind}'='news' THEN 'settled'
                            ELSE 'no_evidence' END ELSE 'settled' END)
                AND (SELECT count(*) FROM gmi.daily_product_operations
                    WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)=CASE
                        WHEN checkpoint_value#>>'{completed,-2,reference,kind}'='news' THEN 3 ELSE 2 END
                AND NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations
                    WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id AND kind='translation')
                AND ((plan->'translation_cost'='null'::jsonb
                    AND checkpoint_value->'current'='null'::jsonb
                    AND jsonb_array_length(checkpoint_value->'completed')=jsonb_array_length(checkpoint_value#>'{inventory,phases}')
                    AND (checkpoint_value#>>'{completed,-1,deadline_at}')::timestamptz>stamp)
                    OR (plan->'translation_cost'<>'null'::jsonb
                        AND (checkpoint_value->'current'='null'::jsonb OR (
                            checkpoint_value#>>'{current,phase}'='translation'
                            AND (checkpoint_value#>>'{current,deadline_at}')::timestamptz>stamp))
                        AND EXISTS(SELECT 1 FROM gmi.report_translation_control WHERE singleton=1
                            AND enabled AND policy=plan->'translation_cost'))),false);
        END IF;
        IF checkpoint_value#>>'{completed,-1,phase}'='news' THEN""",
    )
