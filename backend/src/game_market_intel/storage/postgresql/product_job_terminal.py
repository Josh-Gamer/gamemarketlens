"""Project a fenced daily-journal closure into its durable task atomically.

This trigger never closes a fee operation, releases money, declares zero cost,
reopens publication or creates a result receipt. Existing journal/recovery owners
must establish closure first; late cost observations cannot reopen a closed job.
"""

# Reviewed fixed SQL literals. The trigger is not a runtime-callable endpoint.
# ruff: noqa: E501
SIGNATURE = "product_job_terminal_projection()"

PROJECT = """
CREATE FUNCTION gmi.product_job_terminal_projection()
RETURNS trigger LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_terminal$
DECLARE job gmi.product_jobs%ROWTYPE; report gmi.automatic_reports%ROWTYPE;
    original jsonb; receipt jsonb; command jsonb; saved_hash text; selected_report text;
    artifacts integer; valid_artifacts boolean; usable boolean:=false; produced boolean:=false;
    stamp timestamptz; closed timestamptz; chosen text; why text; prior_owner text;
BEGIN
    -- The journal caller already serializes shared accounting before the owner.
    -- Do not add a late global lock to unrelated historical journal writes.
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=NEW.owner_user_id AND request_id=NEW.attempt_id FOR UPDATE;
    IF job.request_id IS NULL OR job.closed_at IS NOT NULL THEN RETURN NEW; END IF;
    closed:=(NEW.state->>'closed_at')::timestamptz;
    stamp:=clock_timestamp();
    IF closed IS NULL OR NOT isfinite(closed) OR closed>stamp
       OR job.execution_started_at IS NULL OR closed<job.execution_started_at
       OR NEW.created_at IS DISTINCT FROM job.execution_started_at
       OR NEW.state->>'owner_user_id' IS DISTINCT FROM job.owner_user_id::text
       OR NEW.state->>'attempt_id' IS DISTINCT FROM job.request_id::text
       OR NEW.state->>'request_sha256' IS DISTINCT FROM job.request_sha256
       OR NEW.state->>'kind' IS DISTINCT FROM job.kind
       OR jsonb_typeof(NEW.state->'stages') IS DISTINCT FROM 'array'
       OR jsonb_array_length(NEW.state->'stages') NOT BETWEEN 1 AND 7
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(NEW.state->'stages') s
            WHERE s->>'state' IS NULL OR s->>'state' NOT IN(
                'settled','native_language','no_evidence','cancelled','unconfirmed','uncertain'))
       OR NOT gmi.daily_product_operations_fenced(job.owner_user_id,job.request_id)
    THEN RAISE EXCEPTION 'Product job needs its fenced closed journal.'; END IF;
    -- Global recovery has no request owner. Scope saved-byte reads to the
    -- already fenced journal owner, then restore the caller's ambient context.
    prior_owner:=current_setting('app.current_user_id',true);
    PERFORM set_config('app.current_user_id',job.owner_user_id::text,true);
    original:=NEW.state->'original'; receipt:=NEW.state->'result';
    command:=convert_from(job.command_content,'UTF8')::jsonb;
    IF jsonb_typeof(original)='object' THEN
        selected_report:=original->>'report_id';
        IF selected_report IS NULL OR selected_report !~ '^report-[0-9a-f]{12}$'
           OR (job.report_id IS NOT NULL AND job.report_id<>selected_report)
        THEN RAISE EXCEPTION 'Product job saved reference differs.'; END IF;
        SELECT * INTO report FROM gmi.automatic_reports
            WHERE owner_user_id=job.owner_user_id AND report_id=selected_report;
        -- An explicitly deleted original does not become a usable partial result.
        -- A previously exposed reference remains immutable and follows read ACLs.
        IF report.report_id IS NOT NULL AND report.lifecycle_state='active' THEN
            SELECT count(*),bool_and(sha256=encode(sha256(content),'hex')
                AND byte_count=octet_length(content)) INTO artifacts,valid_artifacts
                FROM gmi.automatic_report_artifacts
                WHERE owner_user_id=job.owner_user_id AND report_id=selected_report;
            SELECT sha256 INTO saved_hash FROM gmi.automatic_report_artifacts
                WHERE owner_user_id=job.owner_user_id AND report_id=selected_report AND artifact_kind='json';
            IF artifacts<>2 OR valid_artifacts IS DISTINCT FROM true OR saved_hash IS NULL
               OR original->>'content_sha256' IS DISTINCT FROM saved_hash
            THEN RAISE EXCEPTION 'Product job saved artifact integrity differs.'; END IF;
            IF job.kind='report' THEN
                IF report.report_family<>'joint_game_evidence'
                   OR report.safe_operation_metadata->>'manifest_id' IS DISTINCT FROM
                        command#>>'{command,identity,manifest_id}'
                   OR report.regeneration_descriptor->'scope' IS DISTINCT FROM
                        command#>'{command,identity,scope}'
                   OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations o
                        WHERE o.owner_user_id=job.owner_user_id AND o.attempt_id=job.request_id
                            AND o.kind='research' AND o.operation_id::text=report.safe_operation_metadata->>'run_id')
                THEN RAISE EXCEPTION 'Product job original execution differs.'; END IF;
            ELSIF job.kind='translation' THEN
                IF selected_report IS DISTINCT FROM command#>>'{command,report_id}'
                   OR saved_hash IS DISTINCT FROM command#>>'{command,original_sha256}'
                THEN RAISE EXCEPTION 'Product job translation original differs.'; END IF;
            ELSE
                IF selected_report IS DISTINCT FROM command#>>'{command,request,selections,0,report_id}'
                   OR saved_hash IS DISTINCT FROM command#>>'{command,request,selections,0,original_sha256}'
                THEN RAISE EXCEPTION 'Product job strategy original differs.'; END IF;
            END IF;
            usable:=true;
        END IF;
    ELSIF job.report_id IS NOT NULL THEN
        RAISE EXCEPTION 'Product job checkpoint lacks its journal original.';
    END IF;
    -- A parent alone is not new work. Only a saved artifact bound to this
    -- request's settled operation can make an extension partially complete.
    IF usable AND job.kind='translation' THEN
        SELECT EXISTS(SELECT 1 FROM gmi.daily_product_operations o
            JOIN gmi.report_translation_attempts t ON t.owner_user_id=o.owner_user_id
                AND t.attempt_id=o.operation_id AND t.report_id=selected_report
            JOIN gmi.report_translation_artifacts b ON b.owner_user_id=t.owner_user_id
                AND b.report_id=t.report_id AND b.attempt_id=t.attempt_id
            CROSS JOIN LATERAL jsonb_array_elements(NEW.state->'stages') s
            WHERE o.owner_user_id=job.owner_user_id AND o.attempt_id=job.request_id AND o.kind='translation'
                AND s->>'stage'='language' AND s->>'state'='settled'
                AND s#>>'{execution,request,operation_id}'=o.operation_id::text
                AND t.progress='completed' AND t.slot_released
                AND t.created_at>=job.execution_started_at AND t.updated_at<=closed
                AND t.settled_usd_nano=(s->>'actual_units')::bigint
                AND t.binding->>'owner_user_id'=job.owner_user_id::text
                AND t.binding->>'report_id'=selected_report AND t.binding->>'canonical_sha256'=saved_hash
                AND t.binding->>'language'=command#>>'{command,language}'
                AND t.artifact_sha256=b.sha256 AND b.sha256=encode(sha256(b.content),'hex')
                AND convert_from(b.content,'UTF8')::jsonb->'binding'=t.binding
                AND convert_from(b.content,'UTF8')::jsonb->>'attempt_id'=t.attempt_id::text
                AND jsonb_array_length(convert_from(b.content,'UTF8')::jsonb#>'{presentation,translations}')>0)
            INTO produced;
    ELSIF usable AND job.kind='strategy' THEN
        SELECT EXISTS(SELECT 1 FROM gmi.daily_product_operations o
            JOIN gmi.strategy_attempts t ON t.owner_user_id=o.owner_user_id AND t.run_id=o.operation_id
            JOIN gmi.strategy_artifacts b ON b.owner_user_id=t.owner_user_id AND b.run_id=t.run_id
            WHERE o.owner_user_id=job.owner_user_id AND o.attempt_id=job.request_id AND o.kind='strategy'
                AND t.report_id=selected_report AND t.state='completed' AND t.slot_released
                AND t.created_at>=job.execution_started_at AND t.updated_at<=closed
                AND t.artifact_sha256=b.sha256 AND b.sha256=encode(sha256(b.content),'hex')
                AND (SELECT count(*) FROM jsonb_array_elements(NEW.state->'stages') s
                    WHERE s->>'stage' IN('strategic_synthesis','strategic_review') AND s->>'state'='settled'
                        AND s#>>'{execution,request,operation_id}'=o.operation_id::text
                        AND (s->>'actual_units')::bigint=CASE s->>'stage'
                            WHEN 'strategic_synthesis' THEN t.synthesis_spent ELSE t.review_spent END)=2
                AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(command#>'{command,request,selections}') p
                    WHERE NOT EXISTS(SELECT 1 FROM gmi.strategy_inputs i
                        JOIN gmi.automatic_reports r ON r.owner_user_id=i.owner_user_id AND r.report_id=i.report_id
                        JOIN gmi.automatic_report_artifacts a ON a.owner_user_id=i.owner_user_id
                            AND a.report_id=i.report_id AND a.artifact_kind='json'
                        WHERE i.owner_user_id=t.owner_user_id AND i.run_id=t.run_id
                            AND i.report_id=p->>'report_id' AND i.original_sha256=p->>'original_sha256'
                            AND r.lifecycle_state='active' AND a.sha256=i.original_sha256
                            AND a.sha256=encode(sha256(a.content),'hex')))) INTO produced;
    END IF;
    IF NEW.state->>'result' IS NOT NULL THEN
        IF NOT usable OR jsonb_typeof(receipt) IS DISTINCT FROM 'object'
           OR receipt->>'owner_user_id' IS DISTINCT FROM job.owner_user_id::text
           OR receipt->>'attempt_id' IS DISTINCT FROM job.request_id::text
           OR receipt->>'report_id' IS DISTINCT FROM selected_report
           OR receipt->>'content_sha256' IS DISTINCT FROM saved_hash
           OR receipt->>'verified_at' IS NULL
           OR NOT isfinite((receipt->>'verified_at')::timestamptz)
           OR (receipt->>'verified_at')::timestamptz<(original->>'bound_at')::timestamptz
           OR (receipt->>'verified_at')::timestamptz>closed
           OR closed>=job.execution_deadline OR job.cancellation_requested_at IS NOT NULL
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(NEW.state->'stages') s
                WHERE s->>'state' NOT IN('settled','native_language','no_evidence'))
        THEN RAISE EXCEPTION 'Product job success lacks its complete saved receipt.'; END IF;
        chosen:='completed'; why:='known_result';
    ELSE
        -- An existing parent alone is not a newly produced translation/strategy.
        chosen:=CASE WHEN usable AND (job.kind='report' OR produced) THEN 'partial'
            WHEN job.cancellation_requested_at IS NOT NULL THEN 'cancelled'
            WHEN closed>=job.execution_deadline THEN 'expired' ELSE 'failed' END;
        why:=CASE WHEN EXISTS(SELECT 1 FROM jsonb_array_elements(NEW.state->'stages') s
                WHERE s->>'state' IN('unconfirmed','uncertain')) THEN 'unconfirmed_dispatch'
            WHEN job.cancellation_requested_at IS NOT NULL THEN 'user_request'
            WHEN closed>=job.execution_deadline THEN 'execution_expired'
            WHEN chosen='partial' THEN 'known_result' ELSE 'failed' END;
    END IF;
    UPDATE gmi.product_jobs SET revision=revision+1,state=chosen,closed_at=stamp,
        fence=fence+CASE WHEN worker_id IS NULL THEN 0 ELSE 1 END,
        worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL,reservation_pending=false,
        command_content=NULL,quote_content=NULL,credential_digest=NULL,
        report_id=CASE WHEN usable THEN selected_report ELSE report_id END
        WHERE owner_user_id=job.owner_user_id AND request_id=job.request_id RETURNING * INTO job;
    INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
        VALUES(gen_random_uuid(),job.owner_user_id,job.request_id,job.revision,stamp,chosen,chosen,job.phase,why);
    PERFORM set_config('app.current_user_id',COALESCE(prior_owner,''),true);
    RETURN NEW;
END;
$job_terminal$;
"""

TRIGGER = """
CREATE TRIGGER product_job_terminal_projection AFTER UPDATE ON gmi.daily_product_attempts
FOR EACH ROW WHEN (NEW.state->>'closed_at' IS NOT NULL)
EXECUTE FUNCTION gmi.product_job_terminal_projection();
"""
