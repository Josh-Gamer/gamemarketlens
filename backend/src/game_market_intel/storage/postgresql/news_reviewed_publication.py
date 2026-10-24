"""Inactive reviewed C publication and next-phase transition in one transaction.

The caller validates the artifact graph outside locks. SQL independently binds
its immutable envelope to the current journal, completed observations and fees.
Publication never increments the product attempt or complete-success counters.
"""

# Exact successor SQL, installed only by the isolated candidate fixture.
# ruff: noqa: E501
SIGNATURE = "publish_reviewed_news(uuid,uuid,integer,bytea)"
PUBLISH = """
CREATE FUNCTION gmi.publish_reviewed_news(p_owner uuid,p_run uuid,p_revision integer,p_payload bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $reviewed_news$
DECLARE item gmi.news_collection_runs%ROWTYPE; job gmi.product_jobs%ROWTYPE;
    saved gmi.saved_news_outcomes%ROWTYPE; captured jsonb; value jsonb; artifact jsonb;
    expected jsonb; completion jsonb; receipts jsonb; seal_value jsonb;
    stamp timestamptz; finished timestamptz; generated timestamptz; digest text;
BEGIN
    IF p_owner IS NULL OR p_run IS NULL OR p_revision IS NULL OR p_payload IS NULL
       OR octet_length(p_payload) NOT BETWEEN 1 AND 1048576
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Reviewed news publication unavailable.'; END IF;
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run;
    IF item.run_id IS NULL OR gmi.require_product_job_execution(p_owner,item.attempt_id,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Reviewed news execution unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=item.attempt_id FOR UPDATE;
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run FOR UPDATE;
    SELECT * INTO saved FROM gmi.saved_news_outcomes WHERE owner_user_id=p_owner AND run_id=p_run;
    IF saved.run_id IS NOT NULL THEN
        IF saved.content IS DISTINCT FROM p_payload OR item.revision IS DISTINCT FROM p_revision
           OR saved.model_completion IS NULL
           OR gmi.product_job_news_reference(job,clock_timestamp())->>'kind' IS DISTINCT FROM 'news'
        THEN RAISE EXCEPTION 'Reviewed news replay differs.'; END IF;
        RETURN jsonb_build_object('seal',saved.seal,
            'checkpoint',convert_from(job.execution_checkpoint_content,'UTF8')::jsonb);
    END IF;
    IF item.revision IS DISTINCT FROM p_revision OR item.state IS DISTINCT FROM 'known'
    THEN RAISE EXCEPTION 'Reviewed news revision unavailable.'; END IF;
    captured:=gmi.capture_news_model_completion(p_owner,item.attempt_id);
    value:=convert_from(p_payload,'UTF8')::jsonb;
    artifact:=value#>'{outcome,artifact}';
    stamp:=(captured->>'captured_at')::timestamptz;
    finished:=(value->>'completed_at')::timestamptz;
    generated:=(artifact->>'generated_at')::timestamptz;
    IF finished IS NULL OR NOT isfinite(finished) OR finished>stamp
       OR finished<(captured->>'closed_at')::timestamptz
       OR finished>=(captured#>>'{binding,deadline_at}')::timestamptz
       OR value->>'completed_at' IS DISTINCT FROM gmi.news_binding_time(finished)
       OR generated IS NULL OR NOT isfinite(generated)
       OR generated<(captured#>>'{binding,created_at}')::timestamptz
       OR generated>(captured->>'closed_at')::timestamptz
       OR artifact->>'schema_version' IS DISTINCT FROM 'news-event-artifact-v1'
       OR artifact->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR artifact->>'product_request_id' IS DISTINCT FROM item.attempt_id::text
       OR artifact->>'analysis_id' IS DISTINCT FROM 'news-'||replace(captured#>>'{binding,operation_id}','-','')
       OR artifact->'synthetic' IS DISTINCT FROM captured#>'{binding,cost,synthetic}'
       OR artifact->'records' IS DISTINCT FROM captured->'records'
       OR jsonb_array_length(artifact->'roles') IS DISTINCT FROM 2
       OR artifact#>>'{roles,0,role}' IS DISTINCT FROM 'events_researcher'
       OR artifact#>>'{roles,1,role}' IS DISTINCT FROM 'evidence_reviewer'
       OR artifact#>>'{roles,0,status}' IS DISTINCT FROM 'completed'
       OR artifact#>>'{roles,1,status}' IS DISTINCT FROM 'completed'
       OR artifact#>>'{roles,0,output_sha256}' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(artifact->'draft',0)),'hex')
       OR artifact#>>'{roles,1,output_sha256}' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(artifact->'review',0)),'hex')
    THEN RAISE EXCEPTION 'Reviewed news artifact or completion differs.'; END IF;
    SELECT COALESCE(jsonb_agg(row_value||jsonb_build_object('updated_at',
        gmi.news_binding_time((row_value->>'updated_at')::timestamptz)) ORDER BY ordinal),'[]'::jsonb)
        INTO receipts FROM jsonb_array_elements(item.collection_receipts) WITH ORDINALITY r(row_value,ordinal);
    expected:=jsonb_build_object('schema_version','saved-news-outcome-v1','owner_user_id',p_owner,
        'attempt_id',item.attempt_id,'request_sha256',item.request_sha256,
        'original',captured#>'{attempt,original}','binding',item.binding,'collection',receipts,
        'completed_at',gmi.news_binding_time(finished),
        'outcome',jsonb_build_object('kind','reviewed','model',captured->'binding','artifact',artifact));
    IF value IS DISTINCT FROM expected THEN RAISE EXCEPTION 'Reviewed news envelope differs from custody.'; END IF;
    completion:=jsonb_build_object('binding',captured->'binding','observations',captured->'observations',
        'artifact_sha256',encode(sha256(gmi.news_binding_canonical(artifact,0)),'hex'),
        'spent_usd_nano',captured->'spent_usd_nano','completed_at',gmi.news_binding_time(finished));
    digest:=encode(sha256(p_payload),'hex');
    seal_value:=jsonb_build_object('owner_user_id',p_owner,'attempt_id',item.attempt_id,
        'request_sha256',item.request_sha256,'original',captured#>'{attempt,original}',
        'outcome_sha256',digest,'automatic_binding_sha256',item.binding_sha256,
        'collection_sha256',encode(sha256(gmi.news_binding_canonical(receipts,0)),'hex'),
        'model_completion_sha256',encode(sha256(gmi.news_binding_canonical(completion,0)),'hex'),
        'completed_at',gmi.news_binding_time(finished));
    INSERT INTO gmi.saved_news_outcomes(owner_user_id,attempt_id,run_id,report_id,content,sha256,seal,completed_at,model_completion)
        VALUES(p_owner,item.attempt_id,p_run,item.report_id,p_payload,digest,seal_value,finished,completion);
    -- A failed transition/event rolls back the saved artifact too. Fees remain settled.
    RETURN jsonb_build_object('seal',seal_value,'checkpoint',convert_from(
        gmi.handoff_product_job_news(p_owner,item.attempt_id),'UTF8')::jsonb);
END;
$reviewed_news$;
"""
