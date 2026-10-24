"""Inactive historical C reference shared by reviewed and no-evidence outcomes."""

# Fixed successor SQL; no runtime grant or installation.
# ruff: noqa: E501
SIGNATURE = "product_job_news_reference(gmi.product_jobs,timestamp with time zone)"
REFERENCE = """
CREATE FUNCTION gmi.product_job_news_reference(j gmi.product_jobs,p_at timestamptz)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_reference$
DECLARE saved gmi.saved_news_outcomes%ROWTYPE; run gmi.news_collection_runs%ROWTYPE;
    model gmi.news_model_operations%ROWTYPE; state jsonb; value jsonb; completion jsonb; kind text;
BEGIN
    IF p_at IS NULL OR NOT isfinite(p_at) THEN RAISE EXCEPTION 'News reference time unavailable.'; END IF;
    SELECT * INTO saved FROM gmi.saved_news_outcomes
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id;
    SELECT * INTO run FROM gmi.news_collection_runs
        WHERE owner_user_id=saved.owner_user_id AND run_id=saved.run_id;
    SELECT a.state INTO state FROM gmi.daily_product_attempts a
        WHERE a.owner_user_id=j.owner_user_id AND a.attempt_id=j.request_id;
    value:=convert_from(saved.content,'UTF8')::jsonb;
    IF saved.report_id IS DISTINCT FROM j.report_id OR saved.run_id IS NULL
       OR saved.sha256 IS DISTINCT FROM encode(sha256(saved.content),'hex')
       OR saved.completed_at>p_at OR run.state IS DISTINCT FROM 'known'
       OR run.closed_at>saved.completed_at OR run.request_sha256 IS DISTINCT FROM j.request_sha256
       OR run.attempt_id IS DISTINCT FROM j.request_id
       OR saved.seal->>'automatic_binding_sha256' IS DISTINCT FROM run.binding_sha256
       OR saved.seal->>'outcome_sha256' IS DISTINCT FROM saved.sha256
       OR saved.seal->'original' IS DISTINCT FROM state->'original'
       OR value->'original' IS DISTINCT FROM state->'original'
       OR value->'binding' IS DISTINCT FROM run.binding
       OR saved.seal->>'collection_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(value->'collection',0)),'hex')
    THEN RAISE EXCEPTION 'News reference lacks sealed custody.'; END IF;
    IF value#>>'{outcome,kind}'='no_evidence' THEN
        IF value#>'{outcome,proof}' IS DISTINCT FROM state->'news_absence'
           OR saved.model_completion IS NOT NULL OR saved.seal->>'model_completion_sha256' IS NOT NULL
        THEN RAISE EXCEPTION 'News absence reference differs.'; END IF;
        kind:='news_absence';
    ELSIF value#>>'{outcome,kind}'='reviewed' THEN
        completion:=saved.model_completion;
        SELECT * INTO model FROM gmi.news_model_operations
            WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id;
        IF completion IS NULL OR model.operation_id IS NULL OR NOT model.closed OR NOT model.slot_released
           OR model.extraction_state IS DISTINCT FROM 'settled' OR model.synthesis_state IS DISTINCT FROM 'settled'
           OR saved.seal->>'model_completion_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(completion,0)),'hex')
           OR completion->'binding' IS DISTINCT FROM model.binding
           OR completion->'binding' IS DISTINCT FROM value#>'{outcome,model}'
           OR completion->>'artifact_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(value#>'{outcome,artifact}',0)),'hex')
           OR completion->'spent_usd_nano' IS DISTINCT FROM jsonb_build_array(model.extraction_spent,model.synthesis_spent)
           OR (completion->>'completed_at')::timestamptz IS DISTINCT FROM saved.completed_at
           OR model.closed_at>saved.completed_at OR state->>'news_absence' IS NOT NULL
           OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations operation
                WHERE operation.owner_user_id=j.owner_user_id AND operation.attempt_id=j.request_id
                    AND operation.kind='news' AND operation.operation_id=model.operation_id)
           OR (SELECT count(*) FROM jsonb_array_elements(state->'stages') s
                WHERE s->>'stage' IN('news_research','news_review') AND s->>'state'='settled'
                    AND s#>>'{execution,kind}'='news'
                    AND s#>>'{execution,request,operation_id}'=model.operation_id::text
                    AND s->'cost_policy'=model.policy
                    AND (s->>'actual_units')::bigint=CASE s->>'stage'
                        WHEN 'news_research' THEN model.extraction_spent ELSE model.synthesis_spent END)<>2
        THEN RAISE EXCEPTION 'Reviewed news reference differs from sealed completion.'; END IF;
        kind:='news';
    ELSE RAISE EXCEPTION 'News reference kind unavailable.';
    END IF;
    -- Historical validation deliberately does not renew or require expired execution permits.
    RETURN jsonb_build_object('kind',kind,'report_id',saved.report_id,
        'content_sha256',saved.sha256,'operation_id',saved.run_id);
END;
$news_reference$;
"""
