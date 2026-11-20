"""Independent provider observation finishes a durable, single-use action."""

# ruff: noqa: E501

FINISH = """
CREATE FUNCTION gmi.finish_model_followup(p_lease uuid,p_result jsonb) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $finish$
DECLARE q gmi.model_followup_reads%ROWTYPE; f gmi.model_followups%ROWTYPE;
    e gmi.model_executions%ROWTYPE; scope jsonb; chk jsonb; obs jsonb; evidence jsonb;
    stamp timestamptz; status text; outcome text; wire_bound text; has_conflict boolean; matched boolean;
    review jsonb;
BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO q FROM gmi.model_followup_reads WHERE lease_id=p_lease FOR UPDATE;
    IF q.lease_id IS NULL THEN RETURN false; END IF;
    IF q.result IS NOT NULL THEN RETURN COALESCE(q.result->>'result_sha256'=
        encode(sha256(convert_to(p_result::text,'UTF8')),'hex'),false); END IF;
    stamp:=clock_timestamp();
    IF q.expires_at<=stamp OR NOT EXISTS(SELECT 1 FROM gmi.model_followup_control WHERE enabled)
       OR NOT EXISTS(SELECT 1 FROM gmi.model_recovery_control WHERE enabled) THEN RETURN false; END IF;
    SELECT * INTO STRICT f FROM gmi.model_followups WHERE case_id=q.case_id FOR UPDATE;
    IF f.state='settled' OR EXISTS(SELECT 1 FROM gmi.model_cost_recoveries t WHERE (t.kind,t.operation_id,t.stage)=(f.kind,f.operation_id,f.stage)) THEN
        UPDATE gmi.model_followups SET state='settled',settled_at=COALESCE(settled_at,stamp) WHERE case_id=f.case_id;
        UPDATE gmi.model_followup_reads SET result=jsonb_build_object('already_settled',true),finished_at=stamp WHERE lease_id=p_lease;
        RETURN true;
    END IF;
    IF f.state<>(CASE q.action WHEN 'final_read' THEN 'overdue' ELSE q.action END) THEN RETURN false; END IF;
    scope:=gmi.model_followup_scope(f.kind,f.operation_id,f.stage);
    chk:=p_result->'check'; obs:=chk->'observation'; evidence:=chk->'evidence';
    outcome:=chk->>'result'; wire_bound:=p_result->>'cost_bound'; status:=obs->>'status';
    IF jsonb_typeof(p_result) IS DISTINCT FROM 'object' OR octet_length(p_result::text)>16384
       OR p_result-ARRAY['check','background_queued','cost_bound']<>'{}'
       OR jsonb_typeof(p_result->'background_queued') IS DISTINCT FROM 'boolean'
       OR wire_bound IS NULL OR wire_bound NOT IN ('matched','conflict','unknown')
       OR chk->>'version' IS DISTINCT FROM 'bound-model-recovery-v1'
       OR jsonb_typeof(chk) IS DISTINCT FROM 'object'
       OR chk-ARRAY['version','result','observation','evidence']<>'{}' OR NOT chk ?& ARRAY['observation','evidence']
       OR outcome IS NULL OR outcome NOT IN ('terminal_usage','terminal_usage_missing','pending',
        'binding_mismatch','not_found','transport_unavailable','invalid_response','local_deadline')
       OR (outcome='terminal_usage') IS DISTINCT FROM (jsonb_typeof(evidence)='object')
       OR (outcome IN ('pending','terminal_usage','terminal_usage_missing')) IS DISTINCT FROM (jsonb_typeof(obs)='object')
       OR (wire_bound='matched' AND jsonb_typeof(obs) IS DISTINCT FROM 'object')
    THEN RAISE EXCEPTION 'Invalid stored follow-up result.'; END IF;
    has_conflict:=f.conflict OR outcome='binding_mismatch' OR wire_bound='conflict'
        OR scope->>'matched' IS DISTINCT FROM 'true' OR scope->>'product_ended' IS DISTINCT FROM 'true'
        OR scope->>'owner_user_id' IS DISTINCT FROM f.owner_user_id::text OR scope->>'product_request_id' IS DISTINCT FROM f.attempt_id::text;
    IF jsonb_typeof(obs)='object' AND NOT has_conflict THEN
        SELECT * INTO STRICT e FROM gmi.model_executions WHERE (kind,operation_id,stage)=(f.kind,f.operation_id,f.stage) FOR UPDATE;
        IF obs-ARRAY['binding','response_id','status','response_sha256']<>'{}'
           OR obs->'binding' IS DISTINCT FROM e.binding OR obs->>'response_id' IS DISTINCT FROM e.response_id
           OR e.owner_user_id<>f.owner_user_id OR COALESCE(obs->>'response_sha256','') !~ '^[0-9a-f]{64}$'
           OR status IS NULL OR status NOT IN ('queued','in_progress','completed','failed','incomplete','cancelled')
           OR (outcome='pending') IS DISTINCT FROM (status IN ('queued','in_progress'))
           OR (e.remote_status IN ('completed','failed','incomplete','cancelled') AND e.remote_status<>status)
           OR (e.remote_status='in_progress' AND status='queued')
        THEN has_conflict:=true;
        ELSE
            UPDATE gmi.model_executions SET observation=obs,remote_status=status,updated_at=greatest(stamp,updated_at)
               WHERE (kind,operation_id,stage)=(f.kind,f.operation_id,f.stage);
            PERFORM gmi.refresh_model_risk(f.kind,f.operation_id);
        END IF;
    END IF;
    matched:=f.scope_matched OR (wire_bound='matched' AND NOT has_conflict);
    UPDATE gmi.model_followup_reads SET result=jsonb_build_object('outcome',outcome,'cost_bound',wire_bound,
        'result_sha256',encode(sha256(convert_to(p_result::text,'UTF8')),'hex')),finished_at=stamp WHERE lease_id=p_lease;
    UPDATE gmi.model_followups SET scope_matched=matched,conflict=has_conflict WHERE case_id=f.case_id;
    IF has_conflict THEN
        UPDATE gmi.model_followups SET state='financial_exception',
            reason=CASE WHEN scope->>'release_verified'='false' THEN 'release_evidence_missing'
                WHEN wire_bound='conflict' AND outcome<>'binding_mismatch'
                THEN 'unknown_risk_bound' ELSE 'identity_conflict' END WHERE case_id=f.case_id;
    ELSIF outcome='terminal_usage' THEN
        IF evidence->>'response_sha256' IS DISTINCT FROM obs->>'response_sha256'
           OR evidence->>'response_id' IS DISTINCT FROM e.response_id OR evidence->>'status' IS DISTINCT FROM status
           OR evidence->>'request_sha256' IS DISTINCT FROM e.binding->>'request_sha256'
        THEN RAISE EXCEPTION 'Follow-up settlement differs from observation.'; END IF;
        review:=gmi.inspect_model_cost_recovery(f.kind,f.operation_id);
        PERFORM gmi.reconcile_bound_model_cost(f.kind,f.operation_id,f.stage,review->>'sha256',evidence);
        UPDATE gmi.model_recovery_jobs SET state='settled',settled_at=stamp,lease_id=NULL,lease_expires=NULL
            WHERE (kind,operation_id,stage)=(f.kind,f.operation_id,f.stage);
        -- The settlement receipt closes the case and appends its incident atomically.
    ELSIF q.action='inspect' AND f.cancel_lease=p_lease THEN
        UPDATE gmi.model_followups SET state='confirm' WHERE case_id=f.case_id;
    ELSIF q.action='final_read' THEN
        IF NOT matched OR NOT gmi.assess_model_followup(f.case_id,stamp) THEN
            UPDATE gmi.model_followups SET state='financial_exception',reason='unknown_risk_bound'
                WHERE case_id=f.case_id;
        END IF;
    ELSE
        UPDATE gmi.model_followups SET state='manual',manual_at=stamp,due_at=stamp+interval '24 hours',
            reason=CASE outcome WHEN 'terminal_usage_missing' THEN 'usage_missing'
                WHEN 'pending' THEN 'response_pending' WHEN 'local_deadline' THEN 'check_interrupted'
                ELSE 'lookup_unavailable' END WHERE case_id=f.case_id;
    END IF;
    RETURN true;
END $finish$;
"""
