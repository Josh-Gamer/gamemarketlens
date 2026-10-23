"""SC42 candidate artwork receipts and task/original fences; no runtime DDL.

Only the successor installer may apply these fixed statements. Existing image
claims and acquisition/custody deadlines are neither reset nor extended.
"""

# Reviewed SQL literals, not request-built identifiers.
# ruff: noqa: E501
GUARD_SIGNATURE = "require_saved_artwork_original(text,text,boolean)"
STATUS_SIGNATURE = "read_saved_artwork_status(uuid,text,text,integer,text)"
RECORD_SIGNATURE = "record_saved_artwork_outcome(jsonb,text,uuid,text)"

DDL = """
ALTER TABLE gmi.saved_report_visual_admissions
 ADD COLUMN web_outcome jsonb CHECK(web_outcome IS NULL OR (
    jsonb_typeof(web_outcome)='object' AND octet_length(web_outcome::text)<=512
    AND web_outcome ?& ARRAY['state','at','claim']
    AND jsonb_typeof(web_outcome->'state')='string'
    AND jsonb_typeof(web_outcome->'at')='string'
    AND jsonb_typeof(web_outcome->'claim')='string'
    AND web_outcome->>'claim' ~ '^[0-9a-f-]{36}$'
    AND CASE WHEN web_outcome->>'state'='preparing' THEN
        web_outcome ? 'deadline' AND jsonb_typeof(web_outcome->'deadline')='string'
        ELSE NOT web_outcome ? 'deadline' END
    AND web_outcome-ARRAY['state','at','claim','deadline']='{}'::jsonb
    AND web_outcome->>'state' IN ('preparing','ready','no_suitable_image','fetch_failed','save_failed'))),
 ADD COLUMN pdf_outcome jsonb CHECK(pdf_outcome IS NULL OR (
    jsonb_typeof(pdf_outcome)='object' AND octet_length(pdf_outcome::text)<=512
    AND pdf_outcome ?& ARRAY['state','at','claim']
    AND jsonb_typeof(pdf_outcome->'state')='string'
    AND jsonb_typeof(pdf_outcome->'at')='string'
    AND jsonb_typeof(pdf_outcome->'claim')='string'
    AND pdf_outcome->>'claim' ~ '^[0-9a-f-]{36}$'
    AND CASE WHEN pdf_outcome->>'state'='preparing' THEN
        pdf_outcome ? 'deadline' AND jsonb_typeof(pdf_outcome->'deadline')='string'
        ELSE NOT pdf_outcome ? 'deadline' END
    AND pdf_outcome-ARRAY['state','at','claim','deadline']='{}'::jsonb
    AND pdf_outcome->>'state' IN ('preparing','ready','no_suitable_image','fetch_failed','save_failed')));
"""

GUARD = """
CREATE FUNCTION gmi.require_saved_artwork_original(p_report text,p_digest text,p_execution boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $artwork_original$
DECLARE owner_id uuid; worker uuid; job gmi.product_jobs%ROWTYPE;
BEGIN
    owner_id:=NULLIF(current_setting('app.current_user_id',true),'')::uuid;
    worker:=NULLIF(current_setting('app.product_job_worker',true),'')::uuid;
    IF owner_id IS NULL OR p_execution IS NULL
       OR p_report IS NULL OR p_report !~ '^report-[0-9a-f]{12}$'
       OR p_digest IS NULL OR p_digest !~ '^[0-9a-f]{64}$'
       OR gmi.password_business_guard(owner_id) IS DISTINCT FROM true
    THEN RETURN false; END IF;
    IF p_execution THEN
        -- Same ordering as source dispatch; never take the shared model-fee lock.
        PERFORM gmi.password_policy_lock();
        PERFORM user_id FROM gmi.users WHERE user_id=owner_id FOR UPDATE;
        IF NOT FOUND THEN RETURN false; END IF;
    END IF;
    IF NOT EXISTS(SELECT 1 FROM gmi.automatic_reports r
        JOIN gmi.automatic_report_artifacts a USING(owner_user_id,report_id)
        WHERE r.owner_user_id=owner_id AND r.report_id=p_report
            AND r.lifecycle_state='active' AND a.artifact_kind='json' AND a.sha256=p_digest)
    THEN RETURN false; END IF;
    IF NOT p_execution THEN RETURN true; END IF;
    IF worker IS NOT NULL THEN
        SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=owner_id
            AND worker_id=worker AND closed_at IS NULL FOR UPDATE;
        IF job.request_id IS NULL OR job.kind<>'report' OR job.report_id IS DISTINCT FROM p_report
           OR gmi.automatic_product_original(owner_id,job.request_id,p_report,p_digest)
                IS DISTINCT FROM true
        THEN RETURN false; END IF;
        RETURN gmi.require_product_job_lease(job,true);
    END IF;
    -- A browser cannot race the worker's first preparation or reuse its claim.
    IF NULLIF(current_setting('app.product_job_fence',true),'') IS NOT NULL
       OR EXISTS(SELECT 1 FROM gmi.product_jobs WHERE owner_user_id=owner_id
            AND report_id=p_report AND closed_at IS NULL)
    THEN RETURN false; END IF;
    RETURN gmi.password_business_guard(owner_id);
END;
$artwork_original$;
"""

STATUS = """
CREATE FUNCTION gmi.read_saved_artwork_status(
    p_trial uuid,p_report text,p_digest text,p_game integer,p_use text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $artwork_status$
DECLARE owner_id uuid; item gmi.saved_report_visual_admissions%ROWTYPE;
    receipt jsonb; bytes bytea; state text; eligible boolean:=false;
BEGIN
    owner_id:=NULLIF(current_setting('app.current_user_id',true),'')::uuid;
    IF p_trial IS NULL OR p_game IS NULL OR p_game<1 OR p_use IS NULL OR p_use NOT IN ('web','pdf')
       OR gmi.require_saved_artwork_original(p_report,p_digest,false) IS DISTINCT FROM true
       OR gmi.private_research_member(owner_id,p_trial) IS DISTINCT FROM true
    THEN RETURN jsonb_build_object('state','unavailable','can_prepare',false); END IF;
    -- No admission/claim creation, row lock, provider IO or deadline extension.
    SELECT * INTO item FROM gmi.saved_report_visual_admissions
        WHERE owner_user_id=owner_id AND report_id=p_report AND NOT closed;
    IF NOT FOUND THEN
        IF EXISTS(SELECT 1 FROM gmi.saved_report_visual_admissions
            WHERE owner_user_id=owner_id AND report_id=p_report)
        THEN state:='revoked'; ELSE state:='not_started'; eligible:=true; END IF;
    ELSIF item.configuration->>'canonical_sha256' IS DISTINCT FROM p_digest
       OR item.configuration->>'game_id' IS DISTINCT FROM p_game::text
    THEN state:='unavailable';
    ELSIF item.display_ends_at<=clock_timestamp() THEN state:='expired';
    ELSE
        bytes:=CASE WHEN p_use='web' THEN item.web_cache ELSE item.pdf_cache END;
        receipt:=CASE WHEN p_use='web' THEN item.web_outcome ELSE item.pdf_outcome END;
        IF bytes IS NOT NULL AND item.claims ? p_use THEN state:='ready';
        ELSIF item.claims ? p_use THEN
            -- Legacy consumed claims and interrupted/ambiguous commits stay unknown.
            IF receipt->>'claim' IS DISTINCT FROM item.claims->p_use->>'claim'
            THEN state:='unknown';
            ELSIF receipt->>'state'='preparing' THEN
                state:=CASE WHEN (receipt->>'deadline')::timestamptz>clock_timestamp()
                    THEN 'preparing' ELSE 'unknown' END;
            ELSIF receipt->>'state' IN ('no_suitable_image','fetch_failed','save_failed')
            THEN state:=receipt->>'state'; ELSE state:='unknown'; END IF;
        ELSIF item.ends_at<=clock_timestamp() OR item.starts_at>clock_timestamp()
        THEN state:='expired';
        ELSIF item.configuration->>(p_use || '_preparations')='1'
        THEN state:='not_started'; eligible:=true;
        ELSE state:='unavailable'; END IF;
    END IF;
    IF eligible THEN
        eligible:=EXISTS(SELECT 1 FROM gmi.joint_identity_manifests m
            JOIN gmi.research_trial_manifests t USING(manifest_id)
            WHERE t.trial_id=p_trial AND m.owner_user_id=owner_id AND NOT m.revoked AND (
                (m.scope->'research_object'->>'canonical_source'='IGDB'
                 AND m.scope->'research_object'->>'canonical_source_id'=p_game::text)
                OR (m.scope->'research_object'->>'canonical_source' IN ('Wikidata','Steam')
                    AND EXISTS(SELECT 1 FROM jsonb_array_elements(m.scope->'bindings') b
                        WHERE b->>'stream'='igdb' AND b->>'provider_id'=p_game::text
                            AND b->>'method'='official_cross_id'))))
            AND NOT EXISTS(SELECT 1 FROM gmi.product_jobs WHERE owner_user_id=owner_id
                AND report_id=p_report AND closed_at IS NULL);
    END IF;
    RETURN jsonb_build_object('state',state,'can_prepare',eligible);
END;
$artwork_status$;
"""

RECORD = """
CREATE FUNCTION gmi.record_saved_artwork_outcome(
    p_document jsonb,p_use text,p_claim uuid,p_state text)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $artwork_outcome$
DECLARE item gmi.saved_report_visual_admissions%ROWTYPE; prior jsonb; receipt jsonb; bytes bytea;
BEGIN
    IF p_state IS NULL OR p_state NOT IN ('ready','no_suitable_image','fetch_failed','save_failed')
       OR gmi.saved_report_visual_command(p_document,p_use,p_claim,false) IS DISTINCT FROM true
    THEN RETURN false; END IF;
    SELECT * INTO item FROM gmi.saved_report_visual_admissions
        WHERE admission_id=(p_document->>'admission_id')::uuid FOR UPDATE;
    prior:=CASE WHEN p_use='web' THEN item.web_outcome ELSE item.pdf_outcome END;
    bytes:=CASE WHEN p_use='web' THEN item.web_cache ELSE item.pdf_cache END;
    IF prior->>'state' IS DISTINCT FROM 'preparing' THEN
        RETURN prior->>'state'=p_state AND prior->>'claim'=p_claim::text;
    END IF;
    IF prior->>'claim' IS DISTINCT FROM p_claim::text
       OR (p_state='ready') IS DISTINCT FROM (bytes IS NOT NULL)
    THEN RETURN false; END IF;
    receipt:=jsonb_build_object('state',p_state,'at',clock_timestamp(),'claim',p_claim);
    UPDATE gmi.saved_report_visual_admissions SET
        web_outcome=CASE WHEN p_use='web' THEN receipt ELSE web_outcome END,
        pdf_outcome=CASE WHEN p_use='pdf' THEN receipt ELSE pdf_outcome END
        WHERE admission_id=item.admission_id;
    RETURN true;
END;
$artwork_outcome$;
"""
