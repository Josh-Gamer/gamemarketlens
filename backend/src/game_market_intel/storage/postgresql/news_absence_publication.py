"""Inactive atomic no-evidence publication; never infer zero-cost model use.

Only known source custody and two untouched C reservations qualify. Saved root,
other stage fees, product counts and historical unknown costs remain independent.
"""

from game_market_intel.storage.postgresql import news_binding_authority
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed successor SQL; no installation or runtime grant on import.
# ruff: noqa: E501
TABLE = "saved_news_outcomes"
KNOWN_SIGNATURE = "require_known_news_binding(uuid,uuid,uuid,bytea)"
KNOWN = replace_once(
    replace_once(
        news_binding_authority.REQUIRE,
        "CREATE FUNCTION gmi.require_automatic_news_binding(",
        "CREATE FUNCTION gmi.require_known_news_binding(",
    ),
    "OR existing.state<>'collecting'",
    "OR existing.state<>'known'",
)
PUBLISH_SIGNATURE = "publish_news_absence(uuid,uuid,integer,bytea)"
READ_SIGNATURE = "read_saved_news_outcome(uuid,text,uuid)"
DDL = """
CREATE TABLE gmi.saved_news_outcomes (
    owner_user_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    run_id uuid NOT NULL,
    report_id text COLLATE "C" NOT NULL,
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 1048576),
    sha256 text NOT NULL CHECK(sha256=encode(sha256(content),'hex')),
    seal jsonb NOT NULL CHECK(jsonb_typeof(seal)='object' AND octet_length(seal::text)<=4096),
    completed_at timestamptz NOT NULL CHECK(isfinite(completed_at)),
    model_completion jsonb CHECK(jsonb_typeof(model_completion)='object' AND octet_length(model_completion::text)<=16384),
    CHECK((model_completion IS NULL)=(seal->>'model_completion_sha256' IS NULL)),
    PRIMARY KEY(owner_user_id,attempt_id),
    UNIQUE(owner_user_id,run_id),
    FOREIGN KEY(owner_user_id,run_id) REFERENCES gmi.news_collection_runs(owner_user_id,run_id),
    FOREIGN KEY(owner_user_id,report_id) REFERENCES gmi.automatic_reports(owner_user_id,report_id),
    CHECK(seal->>'outcome_sha256' IS NOT DISTINCT FROM sha256),
    CHECK(seal->>'owner_user_id' IS NOT DISTINCT FROM owner_user_id::text),
    CHECK(seal->>'attempt_id' IS NOT DISTINCT FROM attempt_id::text),
    CHECK((seal->>'completed_at')::timestamptz IS NOT DISTINCT FROM completed_at)
);
ALTER TABLE gmi.saved_news_outcomes ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.saved_news_outcomes FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.saved_news_outcomes FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.saved_news_outcomes TO gmi_auth_function_owner;
CREATE POLICY news_internal ON gmi.saved_news_outcomes TO gmi_auth_function_owner
    USING(true) WITH CHECK(true);
"""
PUBLISH = """
CREATE FUNCTION gmi.publish_news_absence(p_owner uuid,p_run uuid,p_revision integer,p_payload bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $news_absence$
DECLARE item gmi.news_collection_runs%ROWTYPE; job gmi.product_jobs%ROWTYPE;
    attempt gmi.daily_product_attempts%ROWTYPE; saved gmi.saved_news_outcomes%ROWTYPE;
    value jsonb; expected jsonb; proof jsonb; receipts jsonb; seal_value jsonb;
    stages jsonb; revised jsonb; usage_value jsonb; checkpoint_value jsonb;
    finished timestamptz; stamp timestamptz; released bigint; digest text;
BEGIN
    IF p_owner IS NULL OR p_run IS NULL OR p_revision IS NULL OR p_payload IS NULL
       OR octet_length(p_payload) NOT BETWEEN 1 AND 1048576
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'News absence publication unavailable.'; END IF;
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run;
    IF item.run_id IS NULL OR gmi.require_product_job_execution(p_owner,item.attempt_id,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'News absence execution unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=item.attempt_id FOR UPDATE;
    SELECT * INTO item FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND run_id=p_run FOR UPDATE;
    SELECT * INTO saved FROM gmi.saved_news_outcomes WHERE owner_user_id=p_owner AND run_id=p_run;
    IF saved.run_id IS NOT NULL THEN
        IF saved.content IS DISTINCT FROM p_payload OR item.revision IS DISTINCT FROM p_revision
           OR saved.sha256 IS DISTINCT FROM encode(sha256(saved.content),'hex')
        THEN RAISE EXCEPTION 'News absence replay differs.'; END IF;
        RETURN jsonb_build_object('seal',saved.seal,
            'checkpoint',convert_from(job.execution_checkpoint_content,'UTF8')::jsonb);
    END IF;
    IF item.revision IS DISTINCT FROM p_revision OR item.state IS DISTINCT FROM 'known'
       OR gmi.require_known_news_binding(p_owner,item.attempt_id,p_run,item.binding_content) IS DISTINCT FROM true
       OR item.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR item.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR item.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
    THEN RAISE EXCEPTION 'News absence current custody unavailable.'; END IF;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id FOR UPDATE;
    IF attempt.state->>'news_absence' IS NOT NULL
       OR EXISTS(SELECT 1 FROM gmi.daily_product_operations o
            JOIN gmi.model_executions m USING(owner_user_id,operation_id)
            WHERE o.owner_user_id=p_owner AND o.attempt_id=item.attempt_id AND o.kind<>'research')
    THEN RAISE EXCEPTION 'News absence cannot erase model execution.'; END IF;
    checkpoint_value:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    stamp:=clock_timestamp(); value:=convert_from(p_payload,'UTF8')::jsonb;
    IF jsonb_typeof(value->'completed_at') IS DISTINCT FROM 'string'
       OR COALESCE(value->>'completed_at','') !~ '(Z|[+]00:00)$'
    THEN RAISE EXCEPTION 'News absence completion unavailable.'; END IF;
    finished:=(value->>'completed_at')::timestamptz;
    IF NOT isfinite(finished) OR finished<item.closed_at OR finished>stamp
       OR stamp>=(checkpoint_value#>>'{current,deadline_at}')::timestamptz
       OR (item.binding->'plan'<>'null'::jsonb AND finished>=gmi.news_plan_deadline(item.binding->'plan'))
       OR value->>'completed_at' IS DISTINCT FROM gmi.news_binding_time(finished)
    THEN RAISE EXCEPTION 'News absence completion clock differs.'; END IF;
    -- Normalize only stored timestamp spelling, exactly as the typed journal does.
    SELECT COALESCE(jsonb_agg(row_value||jsonb_build_object('updated_at',
        gmi.news_binding_time((row_value->>'updated_at')::timestamptz)) ORDER BY ordinal),'[]'::jsonb)
        INTO receipts FROM jsonb_array_elements(item.collection_receipts) WITH ORDINALITY r(row_value,ordinal);
    IF jsonb_array_length(receipts)<>COALESCE(jsonb_array_length(item.binding#>'{plan,sources}'),0)
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(receipts) r WHERE
            r->>'state' NOT IN('settled','released') OR r->'outcome' IS NULL OR r->'outcome'='null'::jsonb
            OR (r#>>'{outcome,kind}'='projection' AND r#>'{outcome,permitted_items}' IS DISTINCT FROM '0'::jsonb))
       OR (SELECT count(*) FROM gmi.news_collection_projections WHERE owner_user_id=p_owner AND run_id=p_run)
            <>(SELECT count(*) FROM jsonb_array_elements(receipts) r WHERE r#>>'{outcome,kind}'='projection')
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(receipts) WITH ORDINALITY r(row_value,ordinal)
            LEFT JOIN gmi.news_collection_projections p ON p.owner_user_id=p_owner AND p.run_id=p_run AND p.source_index=ordinal-1
            WHERE row_value#>>'{outcome,kind}'='projection' AND (
                p.run_id IS NULL OR p.sha256 IS DISTINCT FROM encode(sha256(p.content),'hex')
                OR p.snapshot_sha256 IS DISTINCT FROM row_value#>>'{outcome,snapshot_sha256}'
                OR convert_from(p.content,'UTF8')::jsonb->>'source_sha256' IS DISTINCT FROM row_value->>'source_sha256'
                OR (item.binding#>ARRAY['plan','sources',(ordinal-1)::text,'permission','model_text']='true'::jsonb
                    AND jsonb_array_length(convert_from(p.content,'UTF8')::jsonb->'items')<>0)))
    THEN RAISE EXCEPTION 'News absence lacks complete zero-evidence custody.'; END IF;
    proof:=jsonb_build_object('owner_user_id',p_owner,'attempt_id',item.attempt_id,
        'request_sha256',item.request_sha256,'execution_sha256',item.execution_sha256,
        'news_plan_sha256',CASE WHEN item.binding->'plan'='null'::jsonb THEN item.binding_sha256
            ELSE encode(sha256(gmi.news_binding_canonical(item.binding->'plan',0)),'hex') END,
        'collection_sha256',encode(sha256(gmi.news_binding_canonical(receipts,0)),'hex'),
        'original',attempt.state->'original','verified_at',gmi.news_binding_time(finished),
        'reason',CASE WHEN item.binding->'plan'='null'::jsonb THEN 'no_verified_news_identity' ELSE 'no_usable_news_evidence' END);
    expected:=jsonb_build_object('schema_version','saved-news-outcome-v1','owner_user_id',p_owner,
        'attempt_id',item.attempt_id,'request_sha256',item.request_sha256,'original',attempt.state->'original',
        'binding',item.binding,'collection',receipts,'completed_at',gmi.news_binding_time(finished),
        'outcome',jsonb_build_object('kind','no_evidence','proof',proof));
    IF value IS DISTINCT FROM expected THEN RAISE EXCEPTION 'News absence differs from stored proof.'; END IF;
    digest:=encode(sha256(p_payload),'hex');
    seal_value:=jsonb_build_object('owner_user_id',p_owner,'attempt_id',item.attempt_id,
        'request_sha256',item.request_sha256,'original',attempt.state->'original',
        'outcome_sha256',digest,'automatic_binding_sha256',item.binding_sha256,
        'collection_sha256',proof->'collection_sha256','model_completion_sha256',NULL,
        'completed_at',gmi.news_binding_time(finished));
    SELECT jsonb_agg(CASE WHEN s->>'stage' IN('news_research','news_review')
        THEN s||'{"state":"no_evidence"}'::jsonb ELSE s END ORDER BY ordinal),
        sum(CASE WHEN s->>'stage' IN('news_research','news_review') THEN (s->>'reserved_units')::bigint ELSE 0 END)
        INTO stages,released FROM jsonb_array_elements(attempt.state->'stages') WITH ORDINALITY r(s,ordinal);
    revised:=attempt.state||jsonb_build_object('stages',stages,'news_absence',proof);
    PERFORM gmi.validate_automatic_product_state(revised);
    SELECT usage INTO usage_value FROM gmi.daily_product_days
        WHERE owner_user_id=p_owner AND day=attempt.day FOR UPDATE;
    IF usage_value IS NULL OR released IS NULL OR released<=0
       OR NOT usage_value ? 'held_units' OR (usage_value->>'held_units')::bigint<released
    THEN RAISE EXCEPTION 'News absence daily accounting unavailable.'; END IF;
    INSERT INTO gmi.saved_news_outcomes(owner_user_id,attempt_id,run_id,report_id,content,sha256,seal,completed_at)
        VALUES(p_owner,item.attempt_id,p_run,item.report_id,p_payload,digest,seal_value,finished);
    UPDATE gmi.daily_product_days SET usage=jsonb_set(usage_value,'{held_units}',
        to_jsonb((usage_value->>'held_units')::bigint-released),false)
        WHERE owner_user_id=p_owner AND day=attempt.day;
    UPDATE gmi.daily_product_attempts SET state=revised,revision=revision+1,updated_at=stamp
        WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id RETURNING * INTO attempt;
    INSERT INTO gmi.daily_product_events VALUES(
        p_owner,item.attempt_id,attempt.revision,'publish',revised,stamp);
    RETURN jsonb_build_object('seal',seal_value,'checkpoint',convert_from(
        gmi.handoff_product_job_news(p_owner,item.attempt_id),'UTF8')::jsonb);
END;
$news_absence$;
"""
READ = """
CREATE FUNCTION gmi.read_saved_news_outcome(p_owner uuid,p_report text,p_run uuid)
RETURNS TABLE(content bytea,seal jsonb,model_completion jsonb) LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $saved_news_read$
DECLARE journal jsonb; selected_run uuid:=p_run;
BEGIN
    IF p_owner IS NULL OR p_report IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Saved news read unavailable.'; END IF;
    IF selected_run IS NULL THEN
        -- Absence is meaningful only for an active, owned, intact original.
        IF NOT EXISTS(SELECT 1 FROM gmi.automatic_reports r
            JOIN gmi.automatic_report_artifacts a
              ON a.owner_user_id=r.owner_user_id AND a.report_id=r.report_id
            WHERE r.owner_user_id=p_owner AND r.report_id=p_report
              AND r.lifecycle_state='active' AND a.artifact_kind='json'
              AND a.sha256=encode(sha256(a.content),'hex'))
        THEN RAISE EXCEPTION 'Saved news original unavailable.'; END IF;
        SELECT s.run_id INTO selected_run FROM gmi.saved_news_outcomes s
            WHERE s.owner_user_id=p_owner AND s.report_id=p_report
            ORDER BY s.completed_at DESC,s.run_id DESC LIMIT 1;
        IF selected_run IS NULL THEN RETURN; END IF;
    END IF;
    -- Select before validating; a corrupt latest outcome cannot fall back silently.
    journal:=gmi.read_news_collection(p_owner,p_report,selected_run);
    RETURN QUERY SELECT s.content,s.seal,s.model_completion FROM gmi.saved_news_outcomes s
        WHERE s.owner_user_id=p_owner AND s.report_id=p_report AND s.run_id=selected_run
            AND s.sha256=encode(sha256(s.content),'hex')
            AND s.seal->>'automatic_binding_sha256'=journal->>'binding_sha256'
            AND (s.model_completion IS NULL OR s.seal->>'model_completion_sha256'=
                encode(sha256(gmi.news_binding_canonical(s.model_completion,0)),'hex'));
    IF NOT FOUND THEN RAISE EXCEPTION 'Saved news outcome unavailable.'; END IF;
END;
$saved_news_read$;
"""


def immutable(previous: str) -> str:
    return replace_once(
        previous,
        "    RETURN NEW;\nEND;",
        """    IF OLD.state->>'news_absence' IS NOT NULL AND (
        NEW.state->'news_absence' IS DISTINCT FROM OLD.state->'news_absence'
        OR NEW.state#>'{stages,2}' IS DISTINCT FROM OLD.state#>'{stages,2}'
        OR NEW.state#>'{stages,3}' IS DISTINCT FROM OLD.state#>'{stages,3}')
    THEN RAISE EXCEPTION 'News absence proof is immutable.'; END IF;
    -- Only first publication reads private custody under its definer owner.
    -- Later ordinary journal updates retain exact proof/stages without acquiring
    -- new table privileges or re-reading expired source excerpts.
    IF NEW.state->'news_absence' IS DISTINCT FROM OLD.state->'news_absence'
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(NEW.state->'stages') WITH ORDINALITY r(s,ordinal)
            WHERE s->>'state'='no_evidence' AND
                OLD.state#>>ARRAY['stages',(ordinal-1)::text,'state'] IS DISTINCT FROM 'no_evidence') THEN
        IF NOT EXISTS(SELECT 1 FROM gmi.saved_news_outcomes n
            WHERE n.owner_user_id=NEW.owner_user_id AND n.attempt_id=NEW.attempt_id
                AND n.sha256=encode(sha256(n.content),'hex')
                AND convert_from(n.content,'UTF8')::jsonb#>'{outcome,proof}'=NEW.state->'news_absence')
           OR (SELECT jsonb_agg(s->>'stage' ORDER BY ordinal)
                FROM jsonb_array_elements(NEW.state->'stages') WITH ORDINALITY r(s,ordinal)
                WHERE s->>'state'='no_evidence') IS DISTINCT FROM '["news_research","news_review"]'::jsonb
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(NEW.state->'stages') s WHERE s->>'state'='no_evidence'
                AND (s->>'execution' IS NOT NULL OR s->>'claimed_at' IS NOT NULL OR s->>'dispatched_at' IS NOT NULL
                    OR s->>'actual_units' IS NOT NULL OR s->>'settled_at' IS NOT NULL))
        THEN RAISE EXCEPTION 'News absence requires its sealed unused stages.'; END IF;
    END IF;
    RETURN NEW;
END;""",
    )
