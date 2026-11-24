"""Bind an interrupted event review to its original model and product records."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed catalog bodies with exact predecessor checks.
# ruff: noqa: E501
DDL = """
ALTER TABLE gmi.model_executions ADD COLUMN event_review_output_limit boolean NOT NULL DEFAULT false,
    ADD CHECK (NOT event_review_output_limit OR
        (kind='news' AND stage='synthesis' AND remote_status IS NOT DISTINCT FROM 'incomplete'));
"""


def record(definition: str) -> str:
    """Keep the four-field execution receipt compatible with financial recovery."""
    definition = replace_once(
        definition,
        "    status:=p_observation->>'status';",
        """    status:=p_observation->>'status';
    IF p_observation ? 'review_interruption' THEN
        IF p_kind IS DISTINCT FROM 'news' OR p_stage IS DISTINCT FROM 'synthesis'
           OR status IS DISTINCT FROM 'incomplete'
           OR p_observation->>'review_interruption' IS DISTINCT FROM 'max_output_tokens'
           OR (prior.remote_status IN ('completed','failed','incomplete','cancelled')
               AND NOT prior.event_review_output_limit)
        THEN RAISE EXCEPTION 'Event review interruption cannot be recorded.'; END IF;
        p_observation:=p_observation-'review_interruption';
        marked_limit:=true;
    END IF;""",
    )
    definition = replace_once(
        definition, "    status text;", "    status text; marked_limit boolean:=false;"
    )
    return replace_once(
        definition,
        "SET observation=p_observation,",
        "SET observation=p_observation,event_review_output_limit=marked_limit,",
    )


REFERENCE_SIGNATURE = "product_job_interrupted_review_reference(gmi.product_jobs,timestamp with time zone)"
REFERENCE = """
CREATE FUNCTION gmi.product_job_interrupted_review_reference(j gmi.product_jobs,p_at timestamptz)
RETURNS jsonb LANGUAGE sql STABLE PARALLEL SAFE SECURITY INVOKER SET search_path=pg_catalog,gmi,pg_temp
AS $interruption$
SELECT jsonb_build_object('kind','news_output_limit','report_id',j.report_id,
    'operation_id',m.operation_id,'content_sha256',e.observation->>'response_sha256')
FROM gmi.news_model_operations m
JOIN gmi.news_collection_runs n USING(owner_user_id,attempt_id,run_id)
JOIN gmi.model_executions e ON (e.owner_user_id,e.operation_id)=(m.owner_user_id,m.operation_id)
JOIN gmi.model_executions draft ON (draft.owner_user_id,draft.operation_id)=(m.owner_user_id,m.operation_id)
JOIN gmi.daily_product_operations o ON (o.owner_user_id,o.attempt_id,o.operation_id)=(m.owner_user_id,m.attempt_id,m.operation_id)
JOIN gmi.daily_product_attempts a ON (a.owner_user_id,a.attempt_id)=(m.owner_user_id,m.attempt_id)
WHERE (m.owner_user_id,m.attempt_id)=(j.owner_user_id,j.request_id)
    AND n.report_id=j.report_id AND n.request_sha256=j.request_sha256 AND n.state='known'
    AND n.original_sha256=a.state#>>'{original,content_sha256}' AND a.state#>>'{original,report_id}'=j.report_id
    AND a.state->>'request_sha256'=j.request_sha256 AND a.state->>'kind'='report' AND o.kind='news'
    AND isfinite(p_at) AND j.kind='report' AND j.execution_started_at<=m.created_at
    AND n.execution_sha256=a.state#>>'{execution_budget,plan_sha256}'
    AND a.state#>>'{execution_budget,version}'='automatic-product-v6'
    AND m.binding->>'version'='news-model-binding-v3' AND m.binding->>'request_sha256'=j.request_sha256
    AND m.binding#>>'{scope,parent_execution_sha256}'=n.execution_sha256
    AND m.binding#>>'{scope,news_binding_sha256}'=n.binding_sha256
    AND m.binding->>'execution_sha256'=encode(sha256(gmi.news_binding_canonical(m.binding->'scope',0)),'hex')
    AND m.binding=convert_from(m.binding_content,'UTF8')::jsonb AND m.binding_sha256=encode(sha256(m.binding_content),'hex')
    AND n.binding=convert_from(n.binding_content,'UTF8')::jsonb AND n.binding_sha256=encode(sha256(n.binding_content),'hex')
    AND EXISTS(SELECT 1 FROM jsonb_array_elements(a.state->'stages') s WHERE s->>'stage'='language')
    AND j.command_content IS NOT NULL AND convert_from(j.command_content,'UTF8')::jsonb#>>'{command,report_language}' IN ('en','zh-CN','zh-TW')
    AND m.closed AND m.slot_released AND m.closed_at<=p_at AND n.closed_at<=m.closed_at
    AND m.extraction_state='settled' AND m.synthesis_state='settled'
    AND e.kind='news' AND e.stage='synthesis' AND e.remote_status='incomplete' AND e.event_review_output_limit
    AND draft.kind='news' AND draft.stage='extraction' AND draft.remote_status='completed'
    AND e.response_id=e.observation->>'response_id' AND e.binding=e.observation->'binding'
    AND NOT EXISTS(SELECT 1 FROM gmi.saved_news_outcomes s WHERE (s.owner_user_id,s.attempt_id)=(j.owner_user_id,j.request_id))
    AND (SELECT count(*) FROM jsonb_array_elements(a.state->'stages') s
         WHERE s->>'state'='settled' AND s#>>'{execution,kind}'='news' AND s->'cost_policy'=m.policy
           AND ((s->>'stage'='news_review' AND s#>'{execution,request}'=e.binding
                AND (s->>'actual_units')::bigint=m.synthesis_spent)
             OR (s->>'stage'='news_research' AND s#>'{execution,request}'=draft.binding
                AND (s->>'actual_units')::bigint=m.extraction_spent)))=2;
$interruption$;
"""
