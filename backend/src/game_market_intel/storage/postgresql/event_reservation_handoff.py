"""Seal reviewed events and release the worker before starting the strategy clock."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SC61 predecessors; the caller has already locked the product and sources.
# ruff: noqa: E501

MODE = "reviewed-event-accounting-wait-v1"


def handoff(previous: str) -> str:
    value = replace_once(
        previous,
        "    paused boolean; remaining integer; completed integer;",
        "    paused boolean; remaining integer; completed integer;\n"
        "    reviewed jsonb; refs jsonb; scope jsonb; projected gmi.product_jobs%ROWTYPE; ends timestamptz;",
    )
    value = replace_once(
        value,
        "    value:=value||jsonb_build_object('completed',",
        """    IF reference->>'kind'='news' THEN
        SELECT convert_from(saved.content,'UTF8')::jsonb INTO reviewed FROM gmi.saved_news_outcomes saved
            WHERE saved.owner_user_id=p_owner AND saved.attempt_id=p_request AND saved.sha256=reference->>'content_sha256';
        SELECT jsonb_agg(jsonb_build_object('operation_id',s->'operation_id','binding_sha256',s->'binding_sha256',
            'content_sha256',s->'content_sha256','endpoint',s->'kind') ORDER BY ordinal) INTO refs
            FROM jsonb_array_elements(reviewed->'web') WITH ORDINALITY sources(s,ordinal)
            WHERE s ? 'reservation_at_review';
    END IF;
    IF refs IS NOT NULL THEN
        IF jsonb_array_length(refs) NOT BETWEEN 1 AND 2 OR NOT EXISTS(
            SELECT 1 FROM gmi.automatic_research_plans e JOIN gmi.uniform_research_policies p
                ON p.revision=e.policy_revision AND p.policy=e.plan->'policy'
            JOIN gmi.uniform_research_control c ON c.singleton=1 AND c.enabled AND c.revision=p.revision
            WHERE e.owner_user_id=p_owner AND e.attempt_id=p_request AND e.sha256=reviewed#>>'{model,scope,parent_execution_sha256}'
                AND p.policy#>>'{official_web,event_model_funding}'='full-source-reservation-v1')
        THEN RAISE EXCEPTION 'Reviewed source accounting handoff unavailable.'; END IF;
        paused:=true;
    END IF;
    value:=value||jsonb_build_object('completed',""",
    )
    value = replace_once(
        value,
        "    UPDATE gmi.product_jobs SET revision=revision+1,",
        f"""    IF refs IS NOT NULL THEN
        projected:=job;
        projected.execution_checkpoint_content:=content;
        projected.execution_checkpoint_sha256:=encode(sha256(content),'hex');
        ends:=least(stamp+interval '1800 seconds',(finished->>'deadline_at')::timestamptz);
        scope:=jsonb_build_object('version','{MODE}','owner_user_id',p_owner,'request_id',p_request,
            'request_sha256',job.request_sha256,'plan_sha256',reviewed#>'{{model,scope,parent_execution_sha256}}',
            'checkpoint_sha256',gmi.official_web_wait_checkpoint_internal(projected),
            'news_run_id',reference->'operation_id','news_collection_sha256',reviewed#>'{{model,scope,news_collection_sha256}}',
            'sources',refs,'opened_at',gmi.news_binding_time(stamp),'deadline_at',gmi.news_binding_time(ends),
            'lookups','[]'::jsonb,'closed_at',NULL,'close_reason',NULL);
        INSERT INTO gmi.official_web_accounting_waits(owner_user_id,request_id,scope_content,scope_sha256,scope,
            original_worker_id,original_fence,opened_at,deadline_at)
            VALUES(p_owner,p_request,gmi.news_binding_canonical(scope,0),encode(sha256(gmi.news_binding_canonical(scope,0)),'hex'),
                scope,job.worker_id,job.fence,stamp,ends);
        PERFORM gmi.require_official_web_wait_reference_internal(p_owner,p_request,(s->>'operation_id')::uuid)
            FROM jsonb_array_elements(refs) s;
    END IF;
    UPDATE gmi.product_jobs SET revision=revision+1,""",
    )
    value = replace_once(
        value,
        "state=CASE WHEN paused THEN 'awaiting_auth' ELSE state END,",
        "state=CASE WHEN refs IS NOT NULL THEN 'recovering' WHEN paused THEN 'awaiting_auth' ELSE state END,",
    )
    return replace_once(
        value,
        """CASE WHEN paused THEN 'awaiting_auth' ELSE 'phase' END,job.state,job.phase,
            CASE WHEN paused THEN 'authentication' ELSE 'progress' END""",
        """CASE WHEN refs IS NOT NULL THEN 'recovering' WHEN paused THEN 'awaiting_auth' ELSE 'phase' END,job.state,job.phase,
            CASE WHEN paused AND refs IS NULL THEN 'authentication' ELSE 'progress' END""",
    )


def transition(previous: str) -> str:
    value = replace_once(
        previous,
        "OLD.state<>'processing' OR NEW.state NOT IN('processing','awaiting_auth')",
        f"""OLD.state<>'processing' OR (NEW.state NOT IN('processing','awaiting_auth') AND NOT (
                    NEW.state='recovering' AND checkpoint_value#>>'{{completed,-1,phase}}'='news'
                    AND checkpoint_value#>>'{{completed,-1,reference,kind}}'='news'
                    AND EXISTS(SELECT 1 FROM gmi.official_web_accounting_waits w WHERE w.owner_user_id=NEW.owner_user_id
                        AND w.request_id=NEW.request_id AND w.scope->>'version'='{MODE}' AND w.closed_at IS NULL
                        AND w.original_worker_id=OLD.worker_id AND w.original_fence=OLD.fence
                        AND w.scope->>'checkpoint_sha256'=gmi.official_web_wait_checkpoint_internal(NEW))))""",
    )
    return replace_once(
        value,
        "(NEW.state='awaiting_auth' AND (checkpoint_value->'current'",
        "(NEW.state IN('awaiting_auth','recovering') AND (checkpoint_value->'current'",
    )


def publication(previous: str) -> str:
    return replace_once(
        previous,
        """    RETURN jsonb_build_object('seal',seal_value,'checkpoint',convert_from(
        gmi.handoff_product_job_news(p_owner,item.attempt_id),'UTF8')::jsonb);""",
        f"""    expected:=jsonb_build_object('seal',seal_value,'checkpoint',convert_from(
        gmi.handoff_product_job_news(p_owner,item.attempt_id),'UTF8')::jsonb);
    IF EXISTS(SELECT 1 FROM gmi.official_web_accounting_waits w WHERE w.owner_user_id=p_owner
        AND w.request_id=item.attempt_id AND w.closed_at IS NULL AND w.scope->>'version'='{MODE}') THEN
        -- Verify what was stored while the publishing transaction still owns the
        -- attempt. Return this readback with the handoff instead of locking the
        -- same owner and replaying the whole catalog a second time.
        SELECT s.* INTO STRICT saved FROM gmi.saved_news_outcomes s
            WHERE s.owner_user_id=p_owner AND s.attempt_id=item.attempt_id
                AND s.run_id=p_run AND s.report_id=item.report_id;
        IF saved.content IS DISTINCT FROM p_payload OR saved.sha256 IS DISTINCT FROM encode(sha256(saved.content),'hex')
           OR saved.seal IS DISTINCT FROM seal_value OR saved.model_completion IS DISTINCT FROM completion
        THEN RAISE EXCEPTION 'Reviewed event persisted bytes differ.'; END IF;
        expected:=expected||jsonb_build_object('waiting',convert_from(
            gmi.read_official_web_accounting_wait_internal(p_owner,item.attempt_id),'UTF8')::jsonb,
            'attempt',(SELECT a.state FROM gmi.daily_product_attempts a WHERE a.owner_user_id=p_owner
                AND a.attempt_id=item.attempt_id),'report_id',saved.report_id,'model_completion',saved.model_completion);
    END IF;
    RETURN expected;""",
    )
