"""Single-use work after ordinary automatic recovery; no transaction spans HTTP."""

# ruff: noqa: E501

CLAIM = """
CREATE FUNCTION gmi.claim_model_followup(p_lease uuid) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $follow$
DECLARE f gmi.model_followups%ROWTYPE; x record; stamp timestamptz; scope jsonb;
    action_name text; terminal boolean; matched boolean; opened timestamptz;
BEGIN
    IF NOT coalesce(gmi.next_model_followup()<=clock_timestamp(),false) THEN RETURN NULL; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT enabled_from INTO opened FROM gmi.model_followup_control WHERE singleton=1 AND enabled;
    IF opened IS NULL OR NOT EXISTS(SELECT 1 FROM gmi.model_recovery_control WHERE enabled)
    THEN RETURN NULL; END IF;
    stamp:=clock_timestamp();
    IF p_lease IS NULL OR p_lease='00000000-0000-0000-0000-000000000000'::uuid
       OR EXISTS(SELECT 1 FROM gmi.model_followup_reads WHERE lease_id=p_lease)
    THEN RAISE EXCEPTION 'Invalid follow-up lease.'; END IF;
    INSERT INTO gmi.model_followups(kind,operation_id,stage,owner_user_id,attempt_id,original_units,state)
    SELECT r.kind,r.operation_id,r.stage,r.owner_user_id,o.attempt_id,r.held_units,'inspect'
    FROM gmi.model_recovery_jobs r JOIN gmi.daily_product_operations o USING(kind,operation_id,owner_user_id)
    JOIN gmi.product_jobs j ON j.owner_user_id=o.owner_user_id AND j.request_id=o.attempt_id
    WHERE r.isolated_at>=opened AND (r.attempts=4 OR r.state='provisioned')
      AND r.state IN ('waiting','provisioned') AND j.closed_at IS NOT NULL
      AND NOT EXISTS(SELECT 1 FROM gmi.model_followups c WHERE (c.kind,c.operation_id,c.stage)=(r.kind,r.operation_id,r.stage))
      AND NOT EXISTS(SELECT 1 FROM gmi.model_cost_recoveries c WHERE (c.kind,c.operation_id,c.stage)=(r.kind,r.operation_id,r.stage))
    ORDER BY r.isolated_at,r.operation_id,r.stage LIMIT 16 ON CONFLICT(kind,operation_id,stage) DO NOTHING;
    -- Manual and late settlements close the case in their own transaction.
    -- An expired lease consumes the action even if its acknowledgement was lost.
    FOR x IN SELECT q.*,c.state FROM gmi.model_followup_reads q JOIN gmi.model_followups c USING(case_id)
        WHERE q.finished_at IS NULL AND q.expires_at<=stamp ORDER BY q.expires_at LIMIT 16 LOOP
        UPDATE gmi.model_followup_reads SET result=jsonb_build_object('expired',true),finished_at=stamp WHERE lease_id=x.lease_id;
        IF x.state NOT IN ('settled','assessed','financial_exception') THEN
            IF x.action='inspect' AND EXISTS(SELECT 1 FROM gmi.model_followups WHERE case_id=x.case_id AND cancel_lease IS NOT NULL) THEN
                UPDATE gmi.model_followups SET state='confirm' WHERE case_id=x.case_id;
            ELSIF x.action='final_read' THEN
                -- The GET might have reached the provider. A restart cannot issue it again.
                IF NOT gmi.assess_model_followup(x.case_id,stamp) THEN
                    UPDATE gmi.model_followups SET state='financial_exception',reason='check_interrupted'
                        WHERE case_id=x.case_id;
                END IF;
            ELSE
                UPDATE gmi.model_followups SET state='manual',reason='check_interrupted',
                    manual_at=stamp,due_at=stamp+interval '24 hours' WHERE case_id=x.case_id;
            END IF;
        END IF;
    END LOOP;
    WITH due AS (
        SELECT case_id FROM gmi.model_followups WHERE state='manual' AND due_at<=stamp AND escalated_at IS NULL
        ORDER BY due_at,case_id LIMIT 16 FOR UPDATE
    )
    UPDATE gmi.model_followups c SET state='overdue',escalated_at=stamp FROM due WHERE c.case_id=due.case_id;
    IF EXISTS(SELECT 1 FROM gmi.model_followup_reads WHERE finished_at IS NULL AND expires_at>stamp)
       OR EXISTS(SELECT 1 FROM gmi.model_recovery_jobs WHERE state='leased' AND lease_expires>stamp)
       OR EXISTS(SELECT 1 FROM gmi.administration_recovery_checks WHERE result IS NULL AND expires_at>stamp)
    THEN RETURN NULL; END IF;
    FOR f IN SELECT * FROM gmi.model_followups c WHERE
        (c.state IN ('inspect','confirm') OR (c.state='overdue' AND c.escalated_at+interval '168 hours'<=stamp))
        AND NOT EXISTS(SELECT 1 FROM gmi.model_followup_reads q WHERE q.case_id=c.case_id AND
            q.action=CASE c.state WHEN 'overdue' THEN 'final_read' ELSE c.state END)
        ORDER BY c.opened_at,c.case_id LIMIT 16 FOR UPDATE LOOP
        action_name:=CASE f.state WHEN 'overdue' THEN 'final_read' ELSE f.state END;
        scope:=gmi.model_followup_scope(f.kind,f.operation_id,f.stage);
        terminal:=COALESCE((scope->>'product_ended')::boolean,false);
        matched:=COALESCE((scope->>'matched')::boolean,false) AND scope->>'owner_user_id'=f.owner_user_id::text
            AND scope->>'product_request_id'=f.attempt_id::text;
        IF NOT terminal OR NOT matched OR f.conflict THEN
            UPDATE gmi.model_followups SET state='financial_exception',conflict=true,
                reason=CASE WHEN scope IS NOT NULL AND scope->>'response_id' IS NULL THEN 'missing_response_id'
                    WHEN scope->>'release_verified'='false' THEN 'release_evidence_missing'
                    WHEN f.conflict THEN coalesce(f.reason,'identity_conflict') ELSE 'identity_conflict' END
                WHERE case_id=f.case_id;
            CONTINUE;
        ELSIF action_name='inspect' AND scope->>'checks_complete' IS DISTINCT FROM 'true' THEN
            -- The provision deadline can pass with unused or unacknowledged checks.
            UPDATE gmi.model_followups SET state='manual',reason='check_interrupted',
                manual_at=stamp,due_at=stamp+interval '24 hours' WHERE case_id=f.case_id;
            CONTINUE;
        END IF;
        INSERT INTO gmi.model_followup_reads(case_id,action,lease_id,issued_at,expires_at)
            VALUES(f.case_id,action_name,p_lease,stamp,stamp+interval '60 seconds');
        RETURN (scope-ARRAY['product_ended','matched','checks_complete','release_verified']) || jsonb_build_object('lease_id',p_lease,
            'action',action_name,'expires_at',stamp+interval '60 seconds',
            'deadline',stamp+interval '60 seconds','previously_matched',f.scope_matched,'financial_conflict',f.conflict);
    END LOOP;
    RETURN NULL;
END $follow$;
"""

CANCEL = """
CREATE FUNCTION gmi.claim_model_followup_cancel(p_lease uuid,p_result jsonb) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $cancel$
DECLARE f gmi.model_followups%ROWTYPE; q gmi.model_followup_reads%ROWTYPE; scope jsonb; obs jsonb;
BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO q FROM gmi.model_followup_reads WHERE lease_id=p_lease FOR UPDATE;
    IF q.lease_id IS NULL OR q.action<>'inspect' OR q.result IS NOT NULL OR q.expires_at<=clock_timestamp()
       OR NOT EXISTS(SELECT 1 FROM gmi.model_followup_control WHERE enabled)
       OR NOT EXISTS(SELECT 1 FROM gmi.model_recovery_control WHERE enabled)
    THEN RETURN false; END IF;
    SELECT * INTO STRICT f FROM gmi.model_followups WHERE case_id=q.case_id FOR UPDATE;
    IF f.cancel_lease IS NOT NULL OR f.state<>'inspect' OR f.conflict THEN RETURN false; END IF;
    scope:=gmi.model_followup_scope(f.kind,f.operation_id,f.stage);
    obs:=p_result#>'{check,observation}';
    IF scope->>'matched' IS DISTINCT FROM 'true' OR scope->>'product_ended' IS DISTINCT FROM 'true'
       OR scope->>'checks_complete' IS DISTINCT FROM 'true'
       OR scope->>'owner_user_id' IS DISTINCT FROM f.owner_user_id::text
       OR scope->>'product_request_id' IS DISTINCT FROM f.attempt_id::text
       OR p_result->'background_queued' IS DISTINCT FROM 'true'::jsonb
       OR p_result->>'cost_bound' IS NULL OR p_result->>'cost_bound' NOT IN ('matched','unknown')
       OR NOT EXISTS(SELECT 1 FROM gmi.model_executions e WHERE (e.kind,e.operation_id,e.stage,e.owner_user_id)=
             (f.kind,f.operation_id,f.stage,f.owner_user_id) AND (e.remote_status IS NULL OR e.remote_status='queued'))
       OR p_result#>>'{check,result}' IS DISTINCT FROM 'pending'
       OR obs->>'status' IS DISTINCT FROM 'queued'
       OR obs->'binding' IS DISTINCT FROM scope->'binding' OR obs->>'response_id' IS DISTINCT FROM scope->>'response_id'
       OR COALESCE(obs->>'response_sha256','') !~ '^[0-9a-f]{64}$'
       OR EXISTS(SELECT 1 FROM gmi.model_cost_recoveries t WHERE (t.kind,t.operation_id,t.stage)=(f.kind,f.operation_id,f.stage))
    THEN RETURN false; END IF;
    UPDATE gmi.model_followups SET cancel_lease=p_lease, cancelled_intent_at=clock_timestamp(),
        cancel_observation_sha256=obs->>'response_sha256',
        scope_matched=scope_matched OR p_result->>'cost_bound'='matched' WHERE case_id=f.case_id;
    RETURN true;
END $cancel$;
"""
