"""Inactive C-absence to strategy handoff with sealed historical references."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Exact successor SQL, no installed grants.
# ruff: noqa: E501
REFERENCE_SIGNATURE = (
    "product_job_news_absence_reference(gmi.product_jobs,timestamp with time zone)"
)
REFERENCE = """
CREATE FUNCTION gmi.product_job_news_absence_reference(j gmi.product_jobs,p_at timestamptz)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_absence_reference$
DECLARE result jsonb;
BEGIN
    IF p_at IS NULL OR NOT isfinite(p_at) THEN RAISE EXCEPTION 'News reference time unavailable.'; END IF;
    SELECT jsonb_build_object('kind','news_absence','report_id',s.report_id,
        'content_sha256',s.sha256,'operation_id',s.run_id) INTO result
    FROM gmi.saved_news_outcomes s JOIN gmi.news_collection_runs n USING(owner_user_id,run_id)
    JOIN gmi.daily_product_attempts a ON a.owner_user_id=s.owner_user_id AND a.attempt_id=s.attempt_id
    WHERE s.owner_user_id=j.owner_user_id AND s.attempt_id=j.request_id AND s.report_id=j.report_id
        AND s.sha256=encode(sha256(s.content),'hex') AND s.completed_at<=p_at
        AND n.state='known' AND n.closed_at<=s.completed_at
        AND n.request_sha256=j.request_sha256 AND n.attempt_id=s.attempt_id
        AND s.seal->>'automatic_binding_sha256'=n.binding_sha256
        AND convert_from(s.content,'UTF8')::jsonb#>>'{outcome,kind}'='no_evidence'
        AND convert_from(s.content,'UTF8')::jsonb#>'{outcome,proof}'=a.state->'news_absence'
        AND s.seal->'original'=a.state->'original';
    IF result IS NULL THEN RAISE EXCEPTION 'News absence reference lacks sealed custody.'; END IF;
    RETURN result;
END;
$news_absence_reference$;
"""
SIGNATURE = "handoff_product_job_news_absence(uuid,uuid)"
HANDOFF = """
CREATE FUNCTION gmi.handoff_product_job_news_absence(p_owner uuid,p_request uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $handoff_news_absence$
DECLARE job gmi.product_jobs%ROWTYPE; value jsonb; finished jsonb; reference jsonb;
    next_phase jsonb; content bytea; stamp timestamptz; session_until timestamptz;
    paused boolean; remaining integer; completed integer;
BEGIN
    IF gmi.require_product_job_execution(p_owner,p_request,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'News handoff execution unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    value:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    IF value#>>'{completed,-1,phase}'='news' AND value#>>'{completed,-1,reference,kind}'='news_absence' THEN
        RETURN job.execution_checkpoint_content;
    END IF;
    IF value#>>'{current,phase}' IS DISTINCT FROM 'news'
    THEN RAISE EXCEPTION 'News handoff is not current.'; END IF;
    stamp:=clock_timestamp(); completed:=jsonb_array_length(value->'completed');
    IF stamp>=(value#>>'{current,deadline_at}')::timestamptz
    THEN RAISE EXCEPTION 'News handoff deadline elapsed.'; END IF;
    reference:=gmi.product_job_news_absence_reference(job,stamp);
    finished:=(value->'current')||jsonb_build_object(
        'completed_at',gmi.news_binding_time(stamp),'reference',reference);
    next_phase:=value#>'{inventory,phases}'->(completed+1);
    SELECT sum((item->>'seconds')::integer) INTO remaining
        FROM jsonb_array_elements(value#>'{inventory,phases}') WITH ORDINALITY s(item,ordinal)
        WHERE ordinal>completed+1;
    remaining:=remaining+(value#>>'{inventory,protected_headroom_seconds}')::integer;
    IF next_phase->>'phase' IS DISTINCT FROM 'strategy'
       OR remaining IS NULL OR stamp+make_interval(secs=>remaining)>job.execution_deadline
    THEN RAISE EXCEPTION 'News handoff cannot fit the remaining product phases.'; END IF;
    SELECT least(job.session_deadline,idle_expires_at,absolute_expires_at) INTO session_until
        FROM gmi.application_sessions WHERE session_id=job.session_id AND user_id=p_owner;
    paused:=session_until IS NULL OR session_until<stamp+make_interval(secs=>(next_phase->>'seconds')::integer);
    value:=value||jsonb_build_object('completed',(value->'completed')||jsonb_build_array(finished),
        'current',CASE WHEN paused THEN 'null'::jsonb ELSE jsonb_build_object(
            'phase','strategy','started_at',gmi.news_binding_time(stamp),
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
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
        VALUES(gen_random_uuid(),p_owner,p_request,job.revision,stamp,
            CASE WHEN paused THEN 'awaiting_auth' ELSE 'phase' END,job.state,job.phase,
            CASE WHEN paused THEN 'authentication' ELSE 'progress' END);
    RETURN content;
END;
$handoff_news_absence$;
"""


def validation(previous: str) -> str:
    return replace_once(
        previous,
        "        preceding:=finished;\n",
        """        IF expected_kind='news' AND (reference->>'kind' IS DISTINCT FROM 'news_absence'
            OR reference IS DISTINCT FROM gmi.product_job_news_absence_reference(j,finished))
        THEN RAISE EXCEPTION 'Product checkpoint news reference differs.'; END IF;
        preceding:=finished;
""",
    )


def transition(previous: str) -> str:
    value = replace_once(
        previous,
        "jsonb->'completed') NOT IN(0,1)",
        "jsonb->'completed') NOT IN(0,1,2)",
    )
    return replace_once(
        value,
        """               OR checkpoint_value#>>'{completed,-1,phase}' IS DISTINCT FROM
                    (CASE jsonb_array_length(checkpoint_value->'completed')
                        WHEN 1 THEN 'research' WHEN 2 THEN 'competition_collection' END)""",
        """               OR checkpoint_value#>>'{completed,-1,phase}' NOT IN('research','competition_collection','news')
               OR (checkpoint_value#>>'{completed,-1,phase}'='news'
                    AND checkpoint_value#>>'{completed,-1,reference,kind}' IS DISTINCT FROM 'news_absence')""",
    )


def resumable(previous: str) -> str:
    value = replace_once(
        previous,
        "IF jsonb_array_length(checkpoint_value->'completed')=2 THEN",
        "IF checkpoint_value#>>'{completed,1,phase}'='competition_collection' THEN",
    )
    return replace_once(
        value,
        """    IF plan->>'version'='automatic-research-plan-v5' THEN
        RETURN COALESCE(NOT original_missing""",
        """    IF plan->>'version'='automatic-research-plan-v5' THEN
        IF checkpoint_value#>>'{completed,-1,phase}'='news' THEN
            RETURN COALESCE(NOT original_missing AND j.report_id=original->>'report_id'
                AND jsonb_array_length(checkpoint_value->'completed') IN(2,3)
                AND checkpoint_value#>>'{completed,-1,reference,kind}'='news_absence'
                AND checkpoint_value#>'{completed,-1,reference}'=gmi.product_job_news_absence_reference(j,stamp)
                AND (checkpoint_value->'current'='null'::jsonb OR (
                    checkpoint_value#>>'{current,phase}'='strategy'
                    AND (checkpoint_value#>>'{current,deadline_at}')::timestamptz>stamp))
                AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s
                    WHERE s->>'state' IS DISTINCT FROM CASE
                        WHEN s->>'stage' IN('extraction','synthesis') THEN 'settled'
                        WHEN s->>'stage' IN('news_research','news_review') THEN 'no_evidence' ELSE 'planned' END)
                AND (SELECT count(*) FROM gmi.daily_product_operations
                    WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)=2
                AND NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations o
                    JOIN gmi.model_executions m USING(owner_user_id,operation_id)
                    WHERE o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id AND o.kind<>'research')
                AND NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations o
                    JOIN gmi.strategy_attempts s ON s.owner_user_id=o.owner_user_id AND s.run_id=o.operation_id
                    WHERE o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id AND o.kind='strategy')
                AND (plan->'translation_cost'='null'::jsonb OR EXISTS(
                    SELECT 1 FROM gmi.report_translation_control WHERE singleton=1 AND enabled
                        AND policy=plan->'translation_cost')),false);
        END IF;
        RETURN COALESCE(NOT original_missing""",
    )
