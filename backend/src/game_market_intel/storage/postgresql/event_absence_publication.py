"""Atomic mixed-source absence and retained readback, inactive until adoption.

Reuse the existing saved table and handoff; no new dispatch, permission, fee
settlement or execution clock. Private functions receive no runtime grants here.
"""

from game_market_intel.research_reports.saved_events import MAX_SAVED_EVENTS_BYTES
from game_market_intel.storage.postgresql import event_model_records as mixed
from game_market_intel.storage.postgresql import news_absence_publication as legacy
from game_market_intel.storage.postgresql import news_saved_reference
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed successor SQL only.
# ruff: noqa: E501

INPUT_SIGNATURE = "read_event_absence_input_internal(uuid,uuid)"
INPUT = mixed.READ
for old, new in (
    (
        "read_event_model_input_internal(p_owner uuid,p_attempt uuid,p_seconds integer)",
        "read_event_absence_input_internal(p_owner uuid,p_attempt uuid)",
    ),
    (
        "IF p_owner IS NULL OR p_attempt IS NULL OR p_seconds IS NULL OR p_seconds NOT IN(0,300,630)",
        "IF p_owner IS NULL OR p_attempt IS NULL",
    ),
    (
        "read_event_steam_input_internal(p_owner,p_attempt,p_seconds=0)",
        "read_event_steam_input_internal(p_owner,p_attempt,false)",
    ),
    (
        "OR started>stamp OR deadline<=stamp OR deadline<stamp+make_interval(secs=>p_seconds)",
        "OR started>stamp OR deadline<=stamp",
    ),
    (
        "IF jsonb_array_length(records) NOT BETWEEN 1 AND 23",
        "IF jsonb_array_length(records)<>0",
    ),
    (
        "SELECT jsonb_agg(r ORDER BY encode(sha256(gmi.news_binding_canonical(r,0)),'hex'))",
        "SELECT COALESCE(jsonb_agg(r ORDER BY encode(sha256(gmi.news_binding_canonical(r,0)),'hex')),'[]'::jsonb)",
    ),
    (
        "'scope',scope,'records',records,",
        "'scope',scope,'records',records,'collection',journal_value,",
    ),
):
    INPUT = replace_once(INPUT, old, new)

# Mixed v2 keeps its typed envelope; legacy v1 and seal ceilings stay unchanged.
# The seal selects the format after the publication owner validates its content.
CONTENT_LIMIT = (
    "CHECK(octet_length(content) BETWEEN 1 AND CASE WHEN seal->>'version' "
    "IN('news-journal-seal-v2','event-absence-seal-v1') "
    f"THEN {MAX_SAVED_EVENTS_BYTES} ELSE 1048576 END)"
)
DDL = replace_once(
    legacy.DDL,
    "CHECK(octet_length(content) BETWEEN 1 AND 1048576)",
    CONTENT_LIMIT,
)
for field, nested in (
    ("owner_user_id", "owner_user_id"),
    ("attempt_id", "attempt_id"),
):
    DDL = replace_once(
        DDL,
        f"CHECK(seal->>'{field}' IS NOT DISTINCT FROM {field}::text)",
        f"""CHECK(CASE WHEN seal->>'version'='event-absence-seal-v1'
            THEN seal#>>'{{proof,{nested}}}' ELSE seal->>'{field}' END
            IS NOT DISTINCT FROM {field}::text)""",
    )
DDL = replace_once(
    DDL,
    "CHECK((seal->>'completed_at')::timestamptz IS NOT DISTINCT FROM completed_at)",
    """CHECK((CASE WHEN seal->>'version'='event-absence-seal-v1'
        THEN seal#>>'{proof,verified_at}' ELSE seal->>'completed_at' END)::timestamptz
        IS NOT DISTINCT FROM completed_at)""",
)

WEB_SIGNATURE = "saved_event_web_metadata_internal(uuid,uuid)"
WEB = """
CREATE FUNCTION gmi.saved_event_web_metadata_internal(p_owner uuid,p_attempt uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $event_web_metadata$
DECLARE row gmi.official_web_collection_records%ROWTYPE;
    v jsonb; snapshot jsonb; pages jsonb; digest text; result jsonb:='[]'::jsonb;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Saved event metadata owner unavailable.'; END IF;
    FOR row IN SELECT * FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt
        ORDER BY CASE record#>>'{binding,request,version}' WHEN 'official-web-search-v1' THEN 0 ELSE 1 END,operation_id LOOP
        v:=row.record; snapshot:=v->'snapshot';
        PERFORM gmi.validate_official_web_journal_internal(v);
        IF v->>'state' NOT IN('finished','released')
           OR row.content IS DISTINCT FROM gmi.news_binding_canonical(v,0)
           OR row.binding_sha256 IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(v->'binding',0)),'hex')
           OR v#>>'{binding,owner_user_id}' IS DISTINCT FROM p_owner::text
           OR v#>>'{binding,attempt_id}' IS DISTINCT FROM p_attempt::text
        THEN RAISE EXCEPTION 'Saved event metadata custody differs.'; END IF;
        IF snapshot='null'::jsonb THEN
            digest:=encode(sha256(gmi.news_binding_canonical(jsonb_build_array(row.binding_sha256,v->'state',
                replace(gmi.news_binding_time((v->>'completed_at')::timestamptz),'Z','+00:00'),
                v->'failure',v->'release_reason'),0)),'hex');
        ELSE
            digest:=encode(sha256(gmi.news_binding_canonical(jsonb_build_array(row.binding_sha256,snapshot),0)),'hex');
        END IF;
        SELECT COALESCE(jsonb_agg(jsonb_build_object('candidate',p->'candidate','status',p->'status',
            'excerpt_sha256',p->'excerpt_sha256','locally_truncated',p->'locally_truncated') ORDER BY ord),'[]'::jsonb)
            INTO pages FROM jsonb_array_elements(COALESCE(snapshot->'pages','[]'::jsonb)) WITH ORDINALITY s(p,ord);
        result:=result||jsonb_build_array(jsonb_build_object('operation_id',row.operation_id,
            'kind',CASE v#>>'{binding,request,version}' WHEN 'official-web-search-v1' THEN 'search' ELSE 'extract' END,
            'binding_sha256',row.binding_sha256,'content_sha256',digest,'state',v->'state',
            'failure',v->'failure','release_reason',v->'release_reason',
            'candidate_count',CASE WHEN v#>>'{binding,request,version}'='official-web-search-v1' AND snapshot<>'null'::jsonb
                THEN to_jsonb(jsonb_array_length(snapshot->'candidates')) ELSE 'null'::jsonb END,
            'pages',pages,'money',v->'money') || CASE WHEN v ? 'budget_assessment'
                THEN jsonb_build_object('budget_assessment',v->'budget_assessment') ELSE '{}'::jsonb END);
    END LOOP;
    RETURN result;
END;
$event_web_metadata$;
"""

PUBLISH_SIGNATURE = "publish_event_absence_internal(uuid,uuid,integer,bytea)"
PUBLISH = """
CREATE FUNCTION gmi.publish_event_absence_internal(p_owner uuid,p_run uuid,p_revision integer,p_payload bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $event_absence_publish$
DECLARE item gmi.news_collection_runs%ROWTYPE; job gmi.product_jobs%ROWTYPE;
    attempt gmi.daily_product_attempts%ROWTYPE; saved gmi.saved_news_outcomes%ROWTYPE;
    input jsonb; value jsonb; proof jsonb; expected jsonb; seal_value jsonb; scope jsonb;
    stages jsonb; revised jsonb; usage_value jsonb; finished timestamptz; stamp timestamptz;
    released bigint; digest text;
BEGIN
    IF p_owner IS NULL OR p_run IS NULL OR p_revision IS NULL OR p_payload IS NULL
       OR octet_length(p_payload) NOT BETWEEN 1 AND 1048576
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Mixed absence publication unavailable.'; END IF;
    -- The execution guard owns policy -> owner -> job locking. No new global
    -- money lock: this path can only release two never-dispatched holds.
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run;
    IF item.run_id IS NULL OR gmi.require_product_job_execution(p_owner,item.attempt_id,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Mixed absence execution unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=item.attempt_id FOR UPDATE;
    IF job.request_id IS NULL THEN RAISE EXCEPTION 'Mixed absence job unavailable.'; END IF;
    SELECT * INTO attempt FROM gmi.daily_product_attempts WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id FOR UPDATE;
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run FOR UPDATE;
    SELECT * INTO saved FROM gmi.saved_news_outcomes WHERE owner_user_id=p_owner AND run_id=p_run;
    IF saved.run_id IS NOT NULL THEN
        IF saved.content IS DISTINCT FROM p_payload OR item.revision IS DISTINCT FROM p_revision
           OR gmi.event_absence_reference_internal(p_owner,item.attempt_id,clock_timestamp()) IS NULL
        THEN RAISE EXCEPTION 'Mixed absence replay differs.'; END IF;
        RETURN jsonb_build_object('seal',saved.seal,'checkpoint',convert_from(job.execution_checkpoint_content,'UTF8')::jsonb);
    END IF;
    PERFORM operation_id FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id ORDER BY operation_id FOR SHARE;
    IF item.revision IS DISTINCT FROM p_revision OR item.state IS DISTINCT FROM 'known'
       OR attempt.state->>'news_absence' IS NOT NULL OR attempt.state->>'closed_at' IS NOT NULL
       OR (SELECT count(*) FROM jsonb_array_elements(attempt.state->'stages') s
            WHERE s->>'stage' IN('news_research','news_review') AND s->>'state'='planned'
                AND s->>'execution' IS NULL AND s->>'actual_units' IS NULL
                AND s->>'claimed_at' IS NULL AND s->>'dispatched_at' IS NULL AND s->>'settled_at' IS NULL)<>2
       OR EXISTS(SELECT 1 FROM gmi.daily_product_operations
            WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id AND kind='news')
       OR EXISTS(SELECT 1 FROM gmi.news_model_operations
            WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id)
    THEN RAISE EXCEPTION 'Mixed absence cannot erase attempted work.'; END IF;
    input:=convert_from(gmi.read_event_absence_input_internal(p_owner,item.attempt_id),'UTF8')::jsonb;
    scope:=input->'scope'; stamp:=clock_timestamp(); value:=convert_from(p_payload,'UTF8')::jsonb;
    IF jsonb_typeof(value#>'{proof,verified_at}') IS DISTINCT FROM 'string'
       OR COALESCE(value#>>'{proof,verified_at}','') !~ '(Z|[+]00:00)$'
    THEN RAISE EXCEPTION 'Mixed absence completion time unavailable.'; END IF;
    finished:=(value#>>'{proof,verified_at}')::timestamptz;
    IF NOT isfinite(finished) OR finished<item.updated_at OR finished>stamp
       OR finished<(scope->>'phase_started_at')::timestamptz
       OR stamp>=(scope->>'phase_deadline_at')::timestamptz
       OR EXISTS(SELECT 1 FROM gmi.official_web_collection_records
            WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id AND (record->>'updated_at')::timestamptz>finished)
    THEN RAISE EXCEPTION 'Mixed absence original clock differs.'; END IF;
    proof:=jsonb_build_object('version','verified-event-absence-v1','owner_user_id',p_owner,
        'attempt_id',item.attempt_id,'request_sha256',item.request_sha256,
        'execution_sha256',item.execution_sha256,'news_plan_sha256',scope->'news_binding_sha256',
        'collection_sha256',scope->'news_collection_sha256','original',attempt.state->'original',
        'reason','no_usable_news_evidence','verified_at',gmi.news_binding_time(finished),'scope',scope);
    expected:=jsonb_build_object('schema_version','saved-news-outcome-v2','kind','no_evidence',
        'proof',proof,'collection',input->'collection','web',gmi.saved_event_web_metadata_internal(p_owner,item.attempt_id));
    IF value IS DISTINCT FROM expected THEN RAISE EXCEPTION 'Mixed absence differs from independent capture.'; END IF;
    digest:=encode(sha256(p_payload),'hex');
    seal_value:=jsonb_build_object('version','event-absence-seal-v1','outcome_sha256',digest,'proof',proof);
    SELECT jsonb_agg(CASE WHEN s->>'stage' IN('news_research','news_review')
        THEN s||'{"state":"no_evidence"}'::jsonb ELSE s END ORDER BY ordinal),
        sum(CASE WHEN s->>'stage' IN('news_research','news_review') THEN (s->>'reserved_units')::bigint ELSE 0 END)
        INTO stages,released FROM jsonb_array_elements(attempt.state->'stages') WITH ORDINALITY r(s,ordinal);
    revised:=attempt.state||jsonb_build_object('stages',stages,'news_absence',proof);
    PERFORM gmi.validate_automatic_product_state(revised);
    PERFORM gmi.validate_official_web_product_sources(revised);
    SELECT usage INTO usage_value FROM gmi.daily_product_days
        WHERE owner_user_id=p_owner AND day=attempt.day FOR UPDATE;
    IF usage_value IS NULL OR released IS NULL OR released<=0
       OR NOT usage_value ? 'held_units' OR (usage_value->>'held_units')::bigint<released
    THEN RAISE EXCEPTION 'Mixed absence accounting unavailable.'; END IF;
    INSERT INTO gmi.saved_news_outcomes(owner_user_id,attempt_id,run_id,report_id,content,sha256,seal,completed_at)
        VALUES(p_owner,item.attempt_id,p_run,item.report_id,p_payload,digest,seal_value,finished);
    UPDATE gmi.daily_product_days SET usage=jsonb_set(usage_value,'{held_units}',
        to_jsonb((usage_value->>'held_units')::bigint-released),false)
        WHERE owner_user_id=p_owner AND day=attempt.day;
    UPDATE gmi.daily_product_attempts SET state=revised,revision=revision+1,updated_at=stamp
        WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id RETURNING * INTO attempt;
    INSERT INTO gmi.daily_product_events VALUES(p_owner,item.attempt_id,attempt.revision,'publish',revised,stamp);
    RETURN jsonb_build_object('seal',seal_value,'checkpoint',convert_from(
        gmi.handoff_product_job_news(p_owner,item.attempt_id),'UTF8')::jsonb);
END;
$event_absence_publish$;
"""
PUBLISH = replace_once(
    PUBLISH,
    "octet_length(p_payload) NOT BETWEEN 1 AND 1048576",
    f"octet_length(p_payload) NOT BETWEEN 1 AND {MAX_SAVED_EVENTS_BYTES}",
)

REFERENCE_SIGNATURE = (
    "event_absence_reference_internal(uuid,uuid,timestamp with time zone)"
)
REFERENCE = """
CREATE FUNCTION gmi.event_absence_reference_internal(p_owner uuid,p_attempt uuid,p_at timestamptz)
RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $event_absence_reference$
DECLARE saved gmi.saved_news_outcomes%ROWTYPE; run gmi.news_collection_runs%ROWTYPE;
    a jsonb; value jsonb; proof jsonb; journal jsonb;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_at IS NULL OR NOT isfinite(p_at)
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Mixed absence reference unavailable.'; END IF;
    SELECT * INTO saved FROM gmi.saved_news_outcomes WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT * INTO run FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=saved.run_id;
    SELECT state INTO a FROM gmi.daily_product_attempts WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    value:=convert_from(saved.content,'UTF8')::jsonb; proof:=value->'proof';
    journal:=(to_jsonb(run)-ARRAY['binding_content','session_id','credential_digest','session_policy'])
        ||jsonb_build_object('version','news-collection-run-v1',
            'created_at',gmi.news_binding_time(run.created_at),'updated_at',gmi.news_binding_time(run.updated_at),
            'source_deadline_at',gmi.news_binding_time(run.source_deadline_at),'closed_at',gmi.news_binding_time(run.closed_at));
    IF saved.run_id IS NULL OR run.run_id IS NULL OR a IS NULL OR saved.completed_at>p_at
       OR saved.sha256 IS DISTINCT FROM encode(sha256(saved.content),'hex')
       OR value->>'schema_version' IS DISTINCT FROM 'saved-news-outcome-v2'
       OR value->>'kind' IS DISTINCT FROM 'no_evidence'
       OR saved.seal IS DISTINCT FROM jsonb_build_object('version','event-absence-seal-v1','outcome_sha256',saved.sha256,'proof',proof)
       OR saved.model_completion IS NOT NULL OR proof IS DISTINCT FROM a->'news_absence'
       OR proof->>'owner_user_id' IS DISTINCT FROM p_owner::text OR proof->>'attempt_id' IS DISTINCT FROM p_attempt::text
       OR proof->>'request_sha256' IS DISTINCT FROM a->>'request_sha256'
       OR proof->'original' IS DISTINCT FROM a->'original' OR saved.report_id IS DISTINCT FROM a#>>'{original,report_id}'
       OR proof->>'execution_sha256' IS DISTINCT FROM a#>>'{execution_budget,plan_sha256}'
       OR (proof->>'verified_at')::timestamptz IS DISTINCT FROM saved.completed_at
       OR value->'collection' IS DISTINCT FROM journal OR run.state IS DISTINCT FROM 'known'
       OR proof->>'collection_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(journal,0)),'hex')
       OR value->'web' IS DISTINCT FROM gmi.saved_event_web_metadata_internal(p_owner,p_attempt)
       OR (SELECT count(*) FROM jsonb_array_elements(a->'stages') s
            WHERE s->>'stage' IN('news_research','news_review') AND s->>'state'='no_evidence'
                AND s->>'execution' IS NULL AND s->>'actual_units' IS NULL)<>2
    THEN RAISE EXCEPTION 'Mixed absence reference lacks sealed custody.'; END IF;
    PERFORM gmi.validate_official_web_product_sources(a);
    RETURN jsonb_build_object('kind','news_absence','report_id',saved.report_id,
        'content_sha256',saved.sha256,'operation_id',saved.run_id);
END;
$event_absence_reference$;
"""

READ_SIGNATURE = "read_saved_event_absence_internal(uuid,text,uuid)"
READ = """
CREATE FUNCTION gmi.read_saved_event_absence_internal(p_owner uuid,p_report text,p_run uuid)
RETURNS TABLE(content bytea,seal jsonb,model_completion jsonb)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $event_absence_read$
DECLARE saved gmi.saved_news_outcomes%ROWTYPE; original bytea;
BEGIN
    IF p_owner IS NULL OR p_report IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Saved mixed absence read unavailable.'; END IF;
    SELECT a.content INTO original FROM gmi.automatic_reports r
        JOIN gmi.automatic_report_artifacts a ON a.owner_user_id=r.owner_user_id AND a.report_id=r.report_id
        WHERE r.owner_user_id=p_owner AND r.report_id=p_report AND r.lifecycle_state='active'
            AND a.artifact_kind='json' AND a.sha256=encode(sha256(a.content),'hex');
    IF original IS NULL THEN RAISE EXCEPTION 'Saved mixed original unavailable.'; END IF;
    SELECT * INTO saved FROM gmi.saved_news_outcomes s
        WHERE s.owner_user_id=p_owner AND s.report_id=p_report AND (p_run IS NULL OR s.run_id=p_run)
        ORDER BY s.completed_at DESC,s.run_id DESC LIMIT 1;
    IF saved.run_id IS NULL THEN
        IF p_run IS NULL THEN RETURN; END IF;
        RAISE EXCEPTION 'Saved mixed absence not found.';
    END IF;
    IF saved.seal#>>'{proof,original,content_sha256}' IS DISTINCT FROM encode(sha256(original),'hex')
       OR gmi.event_absence_reference_internal(p_owner,saved.attempt_id,clock_timestamp()) IS NULL
    THEN RAISE EXCEPTION 'Saved mixed absence original differs.'; END IF;
    RETURN QUERY SELECT saved.content,saved.seal,saved.model_completion;
END;
$event_absence_read$;
"""

ROUTER = replace_once(
    news_saved_reference.REFERENCE,
    "\nBEGIN\n",
    """
BEGIN
    IF EXISTS(SELECT 1 FROM gmi.saved_news_outcomes s WHERE s.owner_user_id=j.owner_user_id
        AND s.attempt_id=j.request_id AND s.seal->>'version'='event-absence-seal-v1') THEN
        RETURN gmi.event_absence_reference_internal(j.owner_user_id,j.request_id,p_at);
    END IF;
""",
)


def immutable(previous: str) -> str:
    return replace_once(
        previous,
        "convert_from(n.content,'UTF8')::jsonb#>'{outcome,proof}'=NEW.state->'news_absence'",
        """(CASE WHEN n.seal->>'version'='event-absence-seal-v1'
                    THEN convert_from(n.content,'UTF8')::jsonb->'proof'
                    ELSE convert_from(n.content,'UTF8')::jsonb#>'{outcome,proof}' END)=NEW.state->'news_absence'""",
    )


def definitions() -> tuple[tuple[str, str], ...]:
    return (
        (INPUT_SIGNATURE, INPUT),
        (WEB_SIGNATURE, WEB),
        (REFERENCE_SIGNATURE, REFERENCE),
        (news_saved_reference.SIGNATURE, ROUTER),
        (PUBLISH_SIGNATURE, PUBLISH),
        (READ_SIGNATURE, READ),
    )
