"""Fence root publication and record a saved checkpoint without declaring success.

The canonical report/journal transaction still validates content and accounting.
This checkpoint only exposes the owned saved result; it cannot complete a task,
release risk, erase unknown costs or authorize another model/source operation.
"""

# Reviewed SQL literals; no request-controlled SQL identifiers.
# ruff: noqa: E501
REQUIRE_SIGNATURE = "require_product_job_report(gmi.automatic_reports)"
GUARD_SIGNATURE = "product_job_report_write_guard()"
CHECKPOINT_SIGNATURE = "checkpoint_product_job(uuid,uuid,text,text)"

REQUIRE = """
CREATE FUNCTION gmi.require_product_job_report(r gmi.automatic_reports)
RETURNS uuid LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_report$
DECLARE linked uuid; job gmi.product_jobs%ROWTYPE; command jsonb; run uuid;
BEGIN
    IF r.owner_user_id IS NULL THEN RAISE EXCEPTION 'Product publication owner unavailable.'; END IF;
    IF r.report_family='joint_game_evidence' THEN
        run:=(r.safe_operation_metadata->>'run_id')::uuid;
        SELECT j.request_id INTO linked FROM gmi.daily_product_operations o
            JOIN gmi.product_jobs j ON j.owner_user_id=o.owner_user_id AND j.request_id=o.attempt_id
            WHERE o.owner_user_id=r.owner_user_id AND o.kind='research' AND o.operation_id=run;
    END IF;
    IF linked IS NULL THEN
        IF EXISTS(SELECT 1 FROM gmi.product_jobs WHERE owner_user_id=r.owner_user_id AND closed_at IS NULL)
        THEN RAISE EXCEPTION 'Accepted product job requires a bound operation.'; END IF;
        -- Legacy publication already holds its owner lock. Do not introduce a
        -- later global fee lock into that unchanged path. Queue admission also
        -- locks the owner, so it cannot race an accepted job past this check.
        RETURN NULL;
    END IF;
    PERFORM gmi.require_product_job_execution(r.owner_user_id,linked,true);
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=r.owner_user_id AND request_id=linked FOR UPDATE;
    command:=convert_from(job.command_content,'UTF8')::jsonb;
    IF job.kind<>'report' OR r.lifecycle_state<>'active'
       OR r.safe_operation_metadata->>'manifest_id' IS DISTINCT FROM
            command#>>'{command,identity,manifest_id}'
       OR r.regeneration_descriptor->'scope' IS DISTINCT FROM command#>'{command,identity,scope}'
       OR r.parent_report_id IS DISTINCT FROM command#>>'{command,parent,report_id}'
       OR r.refinement_kind IS DISTINCT FROM (CASE WHEN command#>>'{command,parent,report_id}' IS NULL
            THEN 'initial' ELSE 'rerun_same_scope' END)
       OR r.regeneration_descriptor->>'report_language'
            IS DISTINCT FROM command#>>'{command,report_language}'
       OR NULLIF(r.regeneration_descriptor->'steam_supplement','null'::jsonb) IS DISTINCT FROM
            (CASE WHEN command->>'steam_projection' IS NULL THEN NULL
                ELSE command#>'{steam_projection,provenance}' END)
       OR (job.report_id IS NOT NULL AND job.report_id<>r.report_id)
    THEN RAISE EXCEPTION 'Saved report differs from accepted product job.'; END IF;
    IF r.parent_report_id IS NOT NULL AND NOT EXISTS(
        SELECT 1 FROM gmi.automatic_reports parent
            JOIN gmi.automatic_report_artifacts a USING(owner_user_id,report_id)
            WHERE parent.owner_user_id=r.owner_user_id AND parent.report_id=r.parent_report_id
              AND parent.lifecycle_state='active' AND parent.report_family='joint_game_evidence'
              AND parent.regeneration_descriptor=r.regeneration_descriptor
              AND a.artifact_kind='json' AND a.sha256=command#>>'{command,parent,original_sha256}'
              AND a.sha256=encode(sha256(a.content),'hex') AND a.byte_count=octet_length(a.content)
              AND EXISTS(SELECT 1 FROM gmi.automatic_report_artifacts m
                  WHERE m.owner_user_id=parent.owner_user_id AND m.report_id=parent.report_id
                    AND m.artifact_kind='markdown' AND m.sha256=encode(sha256(m.content),'hex')
                    AND m.byte_count=octet_length(m.content)))
    THEN RAISE EXCEPTION 'Regeneration parent changed before publication.'; END IF;
    RETURN linked;
END;
$job_report$;
"""

GUARD = """
CREATE FUNCTION gmi.product_job_report_write_guard()
RETURNS trigger LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_report_write$
DECLARE report gmi.automatic_reports%ROWTYPE;
BEGIN
    IF TG_TABLE_NAME='automatic_reports' THEN
        report:=NEW;
    ELSIF TG_TABLE_NAME='automatic_report_artifacts' THEN
        SELECT * INTO report FROM gmi.automatic_reports
            WHERE owner_user_id=NEW.owner_user_id AND report_id=NEW.report_id;
        IF report.report_id IS NULL THEN RAISE EXCEPTION 'Publication parent unavailable.'; END IF;
    ELSE RAISE EXCEPTION 'Product publication relation unavailable.'; END IF;
    PERFORM gmi.require_product_job_report(report);
    RETURN NEW;
END;
$job_report_write$;
"""

CHECKPOINT = """
CREATE FUNCTION gmi.checkpoint_product_job(p_owner uuid,p_request uuid,p_phase text,p_report text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_checkpoint$
DECLARE job gmi.product_jobs%ROWTYPE; report gmi.automatic_reports%ROWTYPE;
    original jsonb; saved_hash text; artifacts integer; valid_artifacts boolean; stamp timestamptz;
BEGIN
    IF p_phase IS NULL OR p_phase NOT IN(
        'preparation','sources','extraction','synthesis','strategy','translation','publication')
       OR (p_report IS NOT NULL AND p_report !~ '^report-[0-9a-f]{12}$')
       OR gmi.require_product_job_execution(p_owner,p_request,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product checkpoint unavailable.'; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF job.request_id IS NULL THEN RAISE EXCEPTION 'Accepted product job unavailable.'; END IF;
    IF p_report IS NOT NULL THEN
        SELECT * INTO report FROM gmi.automatic_reports
            WHERE owner_user_id=p_owner AND report_id=p_report;
        IF report.report_id IS NULL OR report.lifecycle_state<>'active' OR job.kind<>'report'
           OR gmi.require_product_job_report(report) IS DISTINCT FROM p_request
        THEN RAISE EXCEPTION 'Owned product report checkpoint unavailable.'; END IF;
        SELECT count(*),bool_and(sha256=encode(sha256(content),'hex') AND byte_count=octet_length(content))
            INTO artifacts,valid_artifacts FROM gmi.automatic_report_artifacts
            WHERE owner_user_id=p_owner AND report_id=p_report;
        SELECT sha256 INTO saved_hash FROM gmi.automatic_report_artifacts
            WHERE owner_user_id=p_owner AND report_id=p_report AND artifact_kind='json';
        SELECT state->'original' INTO original FROM gmi.daily_product_attempts
            WHERE owner_user_id=p_owner AND attempt_id=p_request;
        IF artifacts<>2 OR valid_artifacts IS DISTINCT FROM true OR saved_hash IS NULL
           OR original->>'report_id' IS DISTINCT FROM p_report
           OR original->>'content_sha256' IS DISTINCT FROM saved_hash
           OR (job.report_id IS NOT NULL AND job.report_id<>p_report)
        THEN RAISE EXCEPTION 'Saved product artifacts or journal differ.'; END IF;
    END IF;
    IF job.phase=p_phase AND (p_report IS NULL OR job.report_id=p_report)
    THEN RETURN gmi.product_job_public(job); END IF;
    stamp:=clock_timestamp();
    UPDATE gmi.product_jobs SET revision=revision+1,phase=p_phase,
        report_id=COALESCE(p_report,report_id)
        WHERE owner_user_id=p_owner AND request_id=p_request RETURNING * INTO job;
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
        VALUES(gen_random_uuid(),p_owner,p_request,job.revision,stamp,'phase',job.state,p_phase,
            CASE WHEN p_report IS NULL THEN 'progress' ELSE 'known_result' END);
    RETURN gmi.product_job_public(job);
END;
$job_checkpoint$;
"""

TRIGGER = """
CREATE TRIGGER product_job_report_write_guard BEFORE INSERT ON gmi.automatic_reports
FOR EACH ROW EXECUTE FUNCTION gmi.product_job_report_write_guard();
CREATE TRIGGER product_job_artifact_write_guard BEFORE INSERT ON gmi.automatic_report_artifacts
FOR EACH ROW EXECUTE FUNCTION gmi.product_job_report_write_guard();
"""
