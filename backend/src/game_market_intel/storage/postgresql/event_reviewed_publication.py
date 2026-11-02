"""Private mixed reviewed-event publication and historical owned reading.

The typed artifact validator owns graph semantics. SQL independently binds the
entire envelope to current sources, closed model observations and posted money,
then reuses the existing atomic handoff. Nothing is installed on import.
"""

from game_market_intel.research_reports.saved_events import MAX_SAVED_EVENTS_BYTES
from game_market_intel.storage.postgresql import event_absence_publication as absence
from game_market_intel.storage.postgresql import news_reviewed_publication as legacy
from game_market_intel.storage.postgresql import news_saved_reference
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed successor SQL; no caller-selected function names or statements.
# ruff: noqa: E501

COLLECTION = """
    -- Keep publication and historical reading equal to the typed journal;
    -- command receipts use native timestamptz JSON rather than its UTC-Z form.
    journal:=(to_jsonb(item)-ARRAY['binding_content','session_id','credential_digest','session_policy'])
        ||jsonb_build_object('version','news-collection-run-v1',
            'collection_receipts',(SELECT COALESCE(jsonb_agg(r||jsonb_build_object(
                'updated_at',gmi.news_binding_time((r->>'updated_at')::timestamptz)) ORDER BY ord),'[]'::jsonb)
                FROM jsonb_array_elements(item.collection_receipts) WITH ORDINALITY receipts(r,ord)),
            'created_at',gmi.news_binding_time(item.created_at),'updated_at',gmi.news_binding_time(item.updated_at),
            'source_deadline_at',gmi.news_binding_time(item.source_deadline_at),'closed_at',gmi.news_binding_time(item.closed_at));
"""

PUBLISH_SIGNATURE = "publish_reviewed_events_internal(uuid,uuid,integer,bytea)"
PUBLISH = replace_once(
    legacy.PUBLISH,
    "octet_length(p_payload) NOT BETWEEN 1 AND 1048576",
    f"octet_length(p_payload) NOT BETWEEN 1 AND {MAX_SAVED_EVENTS_BYTES}",
)
for old, new in (
    ("publish_reviewed_news(", "publish_reviewed_events_internal("),
    ("SECURITY DEFINER", "SECURITY INVOKER"),
    (
        "expected jsonb; completion jsonb; receipts jsonb; seal_value jsonb;",
        "expected jsonb; completion jsonb; journal jsonb; seal_value jsonb;",
    ),
    (
        "    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run FOR UPDATE;",
        """    IF job.request_id IS NULL THEN RAISE EXCEPTION 'Reviewed event job unavailable.'; END IF;
    PERFORM attempt_id FROM gmi.daily_product_attempts WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id FOR UPDATE;
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run FOR UPDATE;
    PERFORM operation_id FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id ORDER BY operation_id FOR SHARE;""",
    ),
    (
        "    artifact:=value#>'{outcome,artifact}';",
        """    IF captured->>'version' IS DISTINCT FROM 'news-completion-input-v2'
    THEN RAISE EXCEPTION 'Reviewed event requires mixed completion.'; END IF;
    artifact:=value->'artifact';""",
    ),
    (
        "OR artifact->>'schema_version' IS DISTINCT FROM 'news-event-artifact-v1'",
        """OR artifact->>'schema_version' IS DISTINCT FROM (CASE WHEN EXISTS(
            SELECT 1 FROM jsonb_array_elements(captured->'records') r
            WHERE r->>'version'='retained-official-web-excerpt-v1')
            THEN 'news-event-artifact-v2' ELSE 'news-event-artifact-v1' END)""",
    ),
    (
        """    SELECT COALESCE(jsonb_agg(row_value||jsonb_build_object('updated_at',
        gmi.news_binding_time((row_value->>'updated_at')::timestamptz)) ORDER BY ordinal),'[]'::jsonb)
        INTO receipts FROM jsonb_array_elements(item.collection_receipts) WITH ORDINALITY r(row_value,ordinal);
    expected:=jsonb_build_object('schema_version','saved-news-outcome-v1','owner_user_id',p_owner,
        'attempt_id',item.attempt_id,'request_sha256',item.request_sha256,
        'original',captured#>'{attempt,original}','binding',item.binding,'collection',receipts,
        'completed_at',gmi.news_binding_time(finished),
        'outcome',jsonb_build_object('kind','reviewed','model',captured->'binding','artifact',artifact));""",
        COLLECTION
        + """    expected:=jsonb_build_object('schema_version','saved-news-outcome-v2','kind','reviewed',
        'collection',journal,'web',gmi.saved_event_web_metadata_internal(p_owner,item.attempt_id),
        'model',captured->'binding','artifact',artifact,'completed_at',gmi.news_binding_time(finished));""",
    ),
    (
        """    seal_value:=jsonb_build_object('owner_user_id',p_owner,'attempt_id',item.attempt_id,
        'request_sha256',item.request_sha256,'original',captured#>'{attempt,original}',
        'outcome_sha256',digest,'automatic_binding_sha256',item.binding_sha256,
        'collection_sha256',encode(sha256(gmi.news_binding_canonical(receipts,0)),'hex'),
        'model_completion_sha256',encode(sha256(gmi.news_binding_canonical(completion,0)),'hex'),
        'completed_at',gmi.news_binding_time(finished));""",
        """    seal_value:=jsonb_build_object('version','news-journal-seal-v2','owner_user_id',p_owner,'attempt_id',item.attempt_id,
        'request_sha256',item.request_sha256,'original',captured#>'{attempt,original}',
        'outcome_sha256',digest,'scope_sha256',encode(sha256(gmi.news_binding_canonical(captured#>'{binding,scope}',0)),'hex'),
        'model_completion_sha256',encode(sha256(gmi.news_binding_canonical(completion,0)),'hex'),
        'completed_at',gmi.news_binding_time(finished));""",
    ),
):
    PUBLISH = replace_once(PUBLISH, old, new)

REFERENCE_SIGNATURE = (
    "reviewed_event_reference_internal(uuid,uuid,timestamp with time zone)"
)
REFERENCE = (
    """
CREATE FUNCTION gmi.reviewed_event_reference_internal(p_owner uuid,p_attempt uuid,p_at timestamptz)
RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $reviewed_event_reference$
DECLARE saved gmi.saved_news_outcomes%ROWTYPE; item gmi.news_collection_runs%ROWTYPE;
    model gmi.news_model_operations%ROWTYPE; state jsonb; value jsonb; completion jsonb;
    journal jsonb; web jsonb; web_hashes jsonb; observations jsonb; expected_seal jsonb;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_at IS NULL OR NOT isfinite(p_at)
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Reviewed event reference unavailable.'; END IF;
    SELECT * INTO saved FROM gmi.saved_news_outcomes WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=saved.run_id;
    SELECT * INTO model FROM gmi.news_model_operations WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT a.state INTO state FROM gmi.daily_product_attempts a WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    value:=convert_from(saved.content,'UTF8')::jsonb; completion:=saved.model_completion;
"""
    + COLLECTION
    + """
    web:=gmi.saved_event_web_metadata_internal(p_owner,p_attempt);
    SELECT COALESCE(jsonb_agg(r->'content_sha256' ORDER BY r->>'content_sha256'),'[]'::jsonb)
        INTO web_hashes FROM jsonb_array_elements(web) r;
    SELECT jsonb_agg(observation ORDER BY stage) INTO observations FROM gmi.model_executions
        WHERE owner_user_id=p_owner AND kind='news' AND operation_id=model.operation_id;
    expected_seal:=jsonb_build_object('version','news-journal-seal-v2','owner_user_id',p_owner,'attempt_id',p_attempt,
        'request_sha256',state->'request_sha256','original',state->'original','outcome_sha256',saved.sha256,
        'scope_sha256',encode(sha256(gmi.news_binding_canonical(model.binding->'scope',0)),'hex'),
        'model_completion_sha256',encode(sha256(gmi.news_binding_canonical(completion,0)),'hex'),
        'completed_at',gmi.news_binding_time(saved.completed_at));
    IF saved.run_id IS NULL OR item.run_id IS NULL OR state IS NULL OR model.operation_id IS NULL
       OR item.state IS DISTINCT FROM 'known' OR item.closed_at>saved.completed_at OR saved.completed_at>p_at
       OR saved.report_id IS DISTINCT FROM item.report_id OR saved.report_id IS DISTINCT FROM state#>>'{original,report_id}'
       OR item.attempt_id IS DISTINCT FROM p_attempt OR item.request_sha256 IS DISTINCT FROM state->>'request_sha256'
       OR item.execution_sha256 IS DISTINCT FROM state#>>'{execution_budget,plan_sha256}'
       OR saved.sha256 IS DISTINCT FROM encode(sha256(saved.content),'hex')
       OR value->>'schema_version' IS DISTINCT FROM 'saved-news-outcome-v2' OR value->>'kind' IS DISTINCT FROM 'reviewed'
       OR value->'collection' IS DISTINCT FROM journal OR value->'web' IS DISTINCT FROM web
       OR item.binding->'original' IS DISTINCT FROM state->'original' OR saved.seal IS DISTINCT FROM expected_seal
       OR value->'model' IS DISTINCT FROM model.binding OR model.binding->>'version' IS DISTINCT FROM 'news-model-binding-v2'
       OR model.binding#>>'{scope,parent_execution_sha256}' IS DISTINCT FROM item.execution_sha256
       OR model.binding#>>'{scope,news_binding_sha256}' IS DISTINCT FROM item.binding_sha256
       OR model.binding#>>'{scope,news_collection_sha256}' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(journal,0)),'hex')
       OR model.binding#>'{scope,web_collection_sha256}' IS DISTINCT FROM web_hashes
       OR model.binding->>'records_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(value#>'{artifact,records}',0)),'hex')
       OR completion IS NULL OR NOT model.closed OR NOT model.slot_released
       OR model.extraction_state IS DISTINCT FROM 'settled' OR model.synthesis_state IS DISTINCT FROM 'settled'
       OR completion->'binding' IS DISTINCT FROM model.binding
       OR completion->>'artifact_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(value->'artifact',0)),'hex')
       OR completion->'observations' IS DISTINCT FROM observations OR jsonb_array_length(observations) IS DISTINCT FROM 2
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(observations) o WHERE o->>'status' IS DISTINCT FROM 'completed')
       OR completion->'spent_usd_nano' IS DISTINCT FROM jsonb_build_array(model.extraction_spent,model.synthesis_spent)
       OR (completion->>'completed_at')::timestamptz IS DISTINCT FROM saved.completed_at
       OR (value->>'completed_at')::timestamptz IS DISTINCT FROM saved.completed_at
       OR model.closed_at>saved.completed_at OR state->>'news_absence' IS NOT NULL
       OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations o WHERE o.owner_user_id=p_owner
            AND o.attempt_id=p_attempt AND o.kind='news' AND o.operation_id=model.operation_id)
       OR (SELECT count(*) FROM jsonb_array_elements(state->'stages') s
            WHERE s->>'stage' IN('news_research','news_review') AND s->>'state'='settled'
              AND s#>>'{execution,kind}'='news' AND s#>>'{execution,request,operation_id}'=model.operation_id::text
              AND s->'cost_policy'=model.policy AND (s->>'actual_units')::bigint=CASE s->>'stage'
                WHEN 'news_research' THEN model.extraction_spent ELSE model.synthesis_spent END)<>2
    THEN RAISE EXCEPTION 'Reviewed event reference lacks sealed completion.'; END IF;
    PERFORM gmi.validate_official_web_product_sources(state);
    RETURN jsonb_build_object('kind','news','report_id',saved.report_id,'content_sha256',saved.sha256,'operation_id',saved.run_id);
END;
$reviewed_event_reference$;
"""
)

ROUTER = replace_once(
    absence.ROUTER,
    "\nBEGIN\n",
    """
BEGIN
    IF EXISTS(SELECT 1 FROM gmi.saved_news_outcomes s WHERE s.owner_user_id=j.owner_user_id
        AND s.attempt_id=j.request_id AND s.seal->>'version'='news-journal-seal-v2') THEN
        RETURN gmi.reviewed_event_reference_internal(j.owner_user_id,j.request_id,p_at);
    END IF;
""",
)

READ_SIGNATURE = "read_saved_reviewed_events_internal(uuid,text,uuid)"
READ = absence.READ
for old, new in (
    ("read_saved_event_absence_internal(", "read_saved_reviewed_events_internal("),
    (
        "saved.seal#>>'{proof,original,content_sha256}'",
        "saved.seal#>>'{original,content_sha256}'",
    ),
    ("gmi.event_absence_reference_internal(", "gmi.reviewed_event_reference_internal("),
    (
        "    RETURN QUERY SELECT saved.content,saved.seal,saved.model_completion;",
        """    -- Stored execution permits are historical; real external retention remains binding.
    IF EXISTS(SELECT 1 FROM jsonb_array_elements(convert_from(saved.content,'UTF8')::jsonb#>'{artifact,records}') r
        WHERE r#>>'{use,owner_user_id}' IS DISTINCT FROM p_owner::text
            OR (r->>'retrieved_at')::timestamptz>clock_timestamp()
            OR (r#>>'{use,retention_until}')::timestamptz<=clock_timestamp())
    THEN RAISE EXCEPTION 'Saved event source retention unavailable.'; END IF;
    RETURN QUERY SELECT saved.content,saved.seal,saved.model_completion;""",
    ),
):
    READ = replace_once(READ, old, new)


def definitions() -> tuple[tuple[str, str], ...]:
    return (
        (REFERENCE_SIGNATURE, REFERENCE),
        (news_saved_reference.SIGNATURE, ROUTER),
        (PUBLISH_SIGNATURE, PUBLISH),
        (READ_SIGNATURE, READ),
    )
