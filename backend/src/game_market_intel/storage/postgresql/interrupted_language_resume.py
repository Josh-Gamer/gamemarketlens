"""Reclaim only the already-bound product with a settled, interrupted event review."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# ruff: noqa: E501


def immutable_attempt(body: str) -> str:
    insert = "    IF TG_OP='INSERT' THEN"
    body = replace_once(
        body,
        insert,
        insert
        + """
        IF NEW.state ? 'review_output_limit_sha256'
        THEN RAISE EXCEPTION 'Interrupted review requires a saved original.'; END IF;""",
    )
    guard = "    IF OLD.state->>'evidence_refusal' IS NOT NULL AND"
    return replace_once(
        body,
        guard,
        """    IF OLD.state ? 'review_output_limit_sha256' AND NEW.state->'review_output_limit_sha256'
       IS DISTINCT FROM OLD.state->'review_output_limit_sha256'
    THEN RAISE EXCEPTION 'Interrupted review proof is immutable.'; END IF;
    IF NEW.state ? 'review_output_limit_sha256' AND (NEW.state->>'result' IS NOT NULL
        OR (SELECT count(*) FROM jsonb_array_elements(NEW.state->'stages') s
             WHERE s->>'stage' IN('strategic_synthesis','strategic_review') AND s->>'execution' IS NULL
             AND s->>'actual_units' IS NULL AND s->>'state'=CASE WHEN NEW.state->>'closed_at' IS NULL
                 THEN 'planned' ELSE 'cancelled' END)<>2)
    THEN RAISE EXCEPTION 'Interrupted review cannot complete strategic work.'; END IF;
    IF NOT (OLD.state ? 'review_output_limit_sha256') AND NEW.state ? 'review_output_limit_sha256' THEN
        IF gmi.require_product_job_application_write(NEW.owner_user_id,NEW.attempt_id) IS DISTINCT FROM true
           OR OLD.state#>>'{stages,-1,state}' IS DISTINCT FROM 'planned'
           OR NEW.state#>>'{stages,-1,stage}' IS DISTINCT FROM 'language'
           OR NOT COALESCE(NEW.state#>>'{stages,-1,state}' IN ('claimed','native_language'),false)
           OR NOT EXISTS(SELECT 1 FROM (SELECT convert_from(gmi.read_product_job_checkpoint(
               NEW.owner_user_id,NEW.attempt_id),'UTF8')::jsonb AS cp) checked
               WHERE cp->>'request_sha256'=NEW.state->>'request_sha256'
                 AND cp#>>'{current,phase}'='translation' AND (cp#>>'{current,deadline_at}')::timestamptz>clock_timestamp()
                 AND cp#>>'{completed,-1,reference,kind}'='strategy_omitted'
                 AND cp#>>'{completed,-1,reference,report_id}'=NEW.state#>>'{original,report_id}'
                 AND cp#>>'{completed,-1,reference,content_sha256}'=NEW.state->>'review_output_limit_sha256')
        THEN RAISE EXCEPTION 'Selected language lacks its verified interrupted review.'; END IF;
    END IF;
"""
        + guard,
    )


def daily_operation(body: str) -> str:
    guard = "            preceding:=false;"
    return replace_once(
        body,
        guard,
        """            IF p_kind='translation' AND charge->>'state'='planned'
               AND charge->>'stage' IN('strategic_synthesis','strategic_review')
               AND EXISTS(SELECT 1 FROM gmi.product_jobs j WHERE j.owner_user_id=p_owner AND j.request_id=p_attempt
                    AND j.request_sha256=p_request
                    AND convert_from(j.execution_checkpoint_content,'UTF8')::jsonb#>>'{completed,-1,reference,kind}'='strategy_omitted')
            THEN CONTINUE; END IF;
"""
        + guard,
    )


def resumable(body: str) -> str:
    body = replace_once(
        body, "core_completed integer;", "core_completed integer; interruption jsonb;"
    )
    checked = "                IF checkpoint_value#>>'{completed,-1,phase}'='news' THEN"
    body = replace_once(
        body,
        checked,
        """                IF plan->>'version'='automatic-research-plan-v7' AND (
                    checkpoint_value#>>'{current,phase}'='news' OR
                    EXISTS(SELECT 1 FROM jsonb_array_elements(checkpoint_value->'completed') c
                        WHERE c#>>'{reference,kind}'='news_output_limit')) THEN
                    interruption:=gmi.product_job_interrupted_review_reference(j,stamp);
                END IF;
"""
        + checked,
    )
    untouched = """NOT EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s WHERE s->>'state' IS DISTINCT FROM 'planned')
                AND NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)"""
    body = replace_once(
        body,
        untouched,
        "("
        + untouched
        + """ OR (
                plan->>'version'='automatic-research-plan-v7' AND checkpoint_value#>>'{current,phase}'='research'
                AND (checkpoint_value#>>'{current,deadline_at}')::timestamptz>stamp
                AND (SELECT count(*) FROM gmi.daily_product_operations WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)=1
                AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s WHERE s->>'stage' NOT IN ('extraction','synthesis')
                    AND s->>'state' IS DISTINCT FROM 'planned')
                AND EXISTS(SELECT 1 FROM gmi.product_root_extraction_inputs i
                    JOIN gmi.daily_product_operations o ON o.owner_user_id=i.owner_user_id AND o.attempt_id=i.request_id
                        AND o.operation_id=i.operation_id AND o.kind='research'
                    JOIN gmi.joint_runs r ON r.owner_user_id=i.owner_user_id AND r.run_id=i.operation_id
                    JOIN gmi.research_cost_operations m ON m.owner_user_id=i.owner_user_id AND m.operation_id=i.operation_id
                    WHERE i.owner_user_id=j.owner_user_id AND i.request_id=j.request_id AND i.material->>'command_sha256'=j.command_sha256
                      AND i.material->>'publication_reference' ~ '^[0-9a-f]{64}$' AND r.closed AND r.deadline>stamp
                      AND m.closed AND m.slot_released AND m.extraction_state='settled' AND m.synthesis_state='settled'
                      AND (SELECT count(*) FROM jsonb_array_elements(stages) s JOIN gmi.model_executions e
                          ON e.owner_user_id=i.owner_user_id AND e.kind='research' AND e.operation_id=i.operation_id
                            AND e.stage=s->>'stage' AND e.binding=s#>'{execution,request}'
                          WHERE e.stage IN('extraction','synthesis') AND s->>'state'='settled'
                            AND s#>>'{execution,kind}'='research' AND s->'cost_policy'=m.policy
                            AND e.response_id=e.observation->>'response_id' AND e.binding=e.observation->'binding'
                            AND e.remote_status='completed' AND e.observation->>'status'='completed'
                            AND (s->>'actual_units')::bigint=CASE e.stage WHEN 'extraction' THEN m.extraction_spent ELSE m.synthesis_spent END
                            AND (e.stage<>'extraction' OR e.binding->>'request_sha256'=i.request_sha256))=2)))""",
    )
    checked = "        IF translation_reference IS NOT NULL THEN"
    return replace_once(
        body,
        checked,
        """        IF interruption IS NOT NULL THEN
            RETURN COALESCE(NOT original_missing AND j.report_id=original->>'report_id'
                AND (checkpoint_value->'current'='null'::jsonb OR (checkpoint_value#>>'{current,deadline_at}')::timestamptz>stamp)
                AND (checkpoint_value#>>'{current,phase}'='news'
                    OR EXISTS(SELECT 1 FROM jsonb_array_elements(checkpoint_value->'completed') c
                        WHERE c->>'phase'='news' AND c->'reference'=interruption))
                AND (checkpoint_value#>>'{completed,-1,phase}'<>'translation'
                    OR (checkpoint_value#>>'{completed,-1,deadline_at}')::timestamptz>stamp)
                AND EXISTS(SELECT 1 FROM gmi.report_translation_control WHERE singleton=1 AND enabled
                    AND policy=plan->'translation_cost')
                AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s WHERE s->>'state' IS DISTINCT FROM CASE
                    WHEN s->>'stage' IN('extraction','synthesis','news_research','news_review') THEN 'settled'
                    WHEN s->>'stage' IN('strategic_synthesis','strategic_review') THEN 'planned'
                    WHEN s->>'stage'='language' THEN CASE WHEN translation_reference IS NULL THEN 'planned'
                        WHEN translation_reference->>'operation_id' IS NULL THEN 'native_language' ELSE 'settled' END
                    ELSE 'invalid' END)
                AND NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations o
                    JOIN gmi.strategy_attempts s ON s.owner_user_id=o.owner_user_id AND s.run_id=o.operation_id
                    WHERE o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id)
                AND (SELECT count(*) FROM gmi.daily_product_operations o WHERE o.owner_user_id=j.owner_user_id
                    AND o.attempt_id=j.request_id AND o.kind='translation')=CASE
                    WHEN translation_reference->>'operation_id' IS NULL THEN 0 ELSE 1 END,false);
        END IF;
"""
        + checked,
    )
