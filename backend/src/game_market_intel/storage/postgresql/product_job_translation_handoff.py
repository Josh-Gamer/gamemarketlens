"""Inactive final language handoff; no dispatch or success accounting."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed successor definitions. Existing clocks, result custody and fee guards stay.
# ruff: noqa: E501
SIGNATURE = "handoff_product_job_translation(uuid,uuid)"
HANDOFF = """
CREATE FUNCTION gmi.handoff_product_job_translation(p_owner uuid,p_request uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $handoff_translation$
DECLARE job gmi.product_jobs%ROWTYPE; value jsonb; finished jsonb; reference jsonb;
    content bytea; stamp timestamptz; completed integer;
BEGIN
    IF gmi.require_product_job_execution(p_owner,p_request,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Translation handoff execution unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF job.execution_checkpoint_content IS NULL OR job.execution_checkpoint_sha256 IS DISTINCT FROM
        encode(sha256(job.execution_checkpoint_content),'hex')
    THEN RAISE EXCEPTION 'Translation handoff checkpoint unavailable.'; END IF;
    value:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    IF value#>>'{completed,-1,phase}'='translation' THEN RETURN job.execution_checkpoint_content; END IF;
    completed:=jsonb_array_length(value->'completed'); stamp:=clock_timestamp();
    IF value#>>'{current,phase}' IS DISTINCT FROM 'translation'
       OR completed+1<>jsonb_array_length(value#>'{inventory,phases}')
    THEN RAISE EXCEPTION 'Translation handoff is not the final phase.'; END IF;
    IF stamp>=(value#>>'{current,deadline_at}')::timestamptz
    THEN RAISE EXCEPTION 'Translation handoff deadline elapsed.'; END IF;
    reference:=gmi.product_job_translation_reference(job,stamp);
    finished:=(value->'current')||jsonb_build_object(
        'completed_at',gmi.news_binding_time(stamp),'reference',reference);
    value:=value||jsonb_build_object('completed',(value->'completed')||jsonb_build_array(finished),'current',NULL);
    content:=convert_to(value::text,'UTF8');
    PERFORM gmi.validate_product_job_checkpoint(job,content);
    UPDATE gmi.product_jobs SET revision=revision+1,
        execution_checkpoint_content=content,execution_checkpoint_sha256=encode(sha256(content),'hex')
        WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO job;
    IF gmi.product_job_resumable(job) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Translation handoff policy or saved continuation unavailable.'; END IF;
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
        VALUES(gen_random_uuid(),p_owner,p_request,job.revision,stamp,'phase',job.state,job.phase,'progress');
    -- A saved partial translation is also a terminal phase receipt.
    -- Canonical completion alone decides full success; no clock or fee changes.
    RETURN content;
END;
$handoff_translation$;
"""


def transition(previous: str) -> str:
    value = replace_once(
        previous,
        "jsonb->'completed') NOT IN(0,1,2,3)",
        "jsonb->'completed') NOT IN(0,1,2,3,4)",
    )
    return replace_once(
        value,
        "checkpoint_value#>>'{completed,-1,phase}' NOT IN('research','competition_collection','news','strategy')",
        "checkpoint_value#>>'{completed,-1,phase}' NOT IN('research','competition_collection','news','strategy','translation')",
    )


def resumable(previous: str) -> str:
    value = replace_once(
        previous,
        "collection_reference jsonb; strategy_reference jsonb;",
        "collection_reference jsonb; strategy_reference jsonb; translation_reference jsonb;",
    )
    value = replace_once(
        value,
        """                IF checkpoint_value#>>'{completed,-1,phase}'='strategy' THEN
                    strategy_reference:=gmi.product_job_strategy_reference(j,stamp);
                END IF;""",
        """                IF checkpoint_value#>>'{completed,-1,phase}'='strategy' THEN
                    strategy_reference:=gmi.product_job_strategy_reference(j,stamp);
                END IF;
                IF checkpoint_value#>>'{completed,-1,phase}'='translation'
                   OR (checkpoint_value#>>'{current,phase}'='translation' AND EXISTS(
                        SELECT 1 FROM jsonb_array_elements(stages) s
                        WHERE s->>'stage'='language' AND s->>'state' IN('settled','native_language'))) THEN
                    translation_reference:=gmi.product_job_translation_reference(j,stamp);
                END IF;""",
    )
    return replace_once(
        value,
        """    IF plan->>'version'='automatic-research-plan-v5' THEN
        IF checkpoint_value#>>'{completed,-1,phase}'='strategy' THEN""",
        """    IF plan->>'version'='automatic-research-plan-v5' THEN
        IF translation_reference IS NOT NULL THEN
            -- A worker lost after saving may finish the same phase, never call
            -- the model again. Both paths preserve the already-entered clock.
            RETURN COALESCE(NOT original_missing AND j.report_id=original->>'report_id'
                AND ((checkpoint_value#>>'{completed,-1,phase}'='translation'
                    AND checkpoint_value->'current'='null'::jsonb
                    AND jsonb_array_length(checkpoint_value->'completed') IN(4,5)
                    AND jsonb_array_length(checkpoint_value->'completed')=jsonb_array_length(checkpoint_value#>'{inventory,phases}')
                    AND (checkpoint_value#>>'{completed,-1,deadline_at}')::timestamptz>stamp)
                    OR (checkpoint_value#>>'{completed,-1,phase}'='strategy'
                        AND checkpoint_value#>>'{current,phase}'='translation'
                        AND (checkpoint_value#>>'{current,deadline_at}')::timestamptz>stamp))
                AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s
                    WHERE s->>'state' IS DISTINCT FROM CASE
                        WHEN s->>'stage'='language' AND translation_reference->>'operation_id' IS NULL THEN 'native_language'
                        WHEN s->>'stage' IN('news_research','news_review') THEN CASE
                            WHEN EXISTS(SELECT 1 FROM jsonb_array_elements(checkpoint_value->'completed') cp
                                WHERE cp->>'phase'='news' AND cp#>>'{reference,kind}'='news') THEN 'settled'
                            ELSE 'no_evidence' END ELSE 'settled' END)
                AND (SELECT count(*) FROM gmi.daily_product_operations
                    WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)=CASE
                        WHEN EXISTS(SELECT 1 FROM jsonb_array_elements(checkpoint_value->'completed') cp
                                WHERE cp->>'phase'='news' AND cp#>>'{reference,kind}'='news') THEN 3 ELSE 2 END
                        + CASE WHEN translation_reference->>'operation_id' IS NULL THEN 0 ELSE 1 END
                AND plan->'translation_cost'<>'null'::jsonb
                AND EXISTS(SELECT 1 FROM gmi.report_translation_control WHERE singleton=1
                    AND enabled AND policy=plan->'translation_cost'),false);
        END IF;
        IF checkpoint_value#>>'{completed,-1,phase}'='strategy' THEN""",
    )
