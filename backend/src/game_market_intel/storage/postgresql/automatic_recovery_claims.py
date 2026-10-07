"""Durable single-flight claims; missed checks never create a catch-up request burst."""

# ruff: noqa: E501

CLAIM = """
CREATE FUNCTION gmi.claim_model_recovery(p_lease uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $auto_claim$
DECLARE candidate record; job gmi.model_recovery_jobs%ROWTYPE;
    execution gmi.model_executions%ROWTYPE; item jsonb; policy jsonb;
    stamp timestamptz; next_check timestamptz; expiry timestamptz;
BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT EXISTS(SELECT 1 FROM gmi.model_recovery_control WHERE singleton=1 AND enabled)
    THEN RETURN NULL; END IF;
    IF p_lease IS NULL OR p_lease='00000000-0000-0000-0000-000000000000'::uuid
       OR EXISTS(SELECT 1 FROM gmi.model_recovery_checks WHERE lease_id=p_lease)
    THEN RAISE EXCEPTION 'Model recovery claim unavailable.'; END IF;
    PERFORM gmi.reap_model_queue();
    FOR candidate IN
        SELECT pending.* FROM (
            SELECT 'research'::text AS kind,operation_id FROM gmi.research_cost_operations
                WHERE closed AND slot_released
                    AND (extraction_state='dispatched' OR synthesis_state='dispatched')
            UNION ALL
            SELECT 'translation',attempt_id FROM gmi.report_translation_attempts
                WHERE slot_released AND progress='uncertain'
            UNION ALL
            SELECT 'strategy',run_id FROM gmi.strategy_attempts
                WHERE slot_released AND state='uncertain') pending
        WHERE NOT EXISTS(SELECT 1 FROM gmi.model_recovery_jobs j
            WHERE j.kind=pending.kind AND j.operation_id=pending.operation_id)
          AND (EXISTS(SELECT 1 FROM gmi.model_risk_isolations i
                WHERE i.kind=pending.kind AND i.operation_id=pending.operation_id)
            OR EXISTS(SELECT 1 FROM gmi.model_execution_releases e
                WHERE e.kind=pending.kind AND e.operation_id=pending.operation_id))
        ORDER BY pending.operation_id LIMIT 32
    LOOP
        PERFORM gmi.enqueue_model_recovery(candidate.kind,candidate.operation_id);
    END LOOP;
    stamp:=clock_timestamp();
    -- Manual/late confirmed settlement is discovered without changing its receipt.
    UPDATE gmi.model_recovery_jobs j SET state='settled',settled_at=stamp,
        lease_id=NULL,lease_expires=NULL
    WHERE j.state<>'settled' AND EXISTS(SELECT 1 FROM gmi.model_cost_recoveries r
        WHERE r.kind=j.kind AND r.operation_id=j.operation_id AND r.stage=j.stage);
    -- Expired leases are consumed attempts, never replayed with the same authority.
    UPDATE gmi.model_recovery_jobs SET state='waiting',lease_id=NULL,lease_expires=NULL
        WHERE state='leased' AND lease_expires<=stamp;
    -- Full held liability remains in BOTH frozen operation and platform accounting.
    -- Provision is an explicit risk classification, never invented usage or a refund.
    UPDATE gmi.model_recovery_jobs SET state='provisioned',
        provisioned_at=stamp,provisioned_units=held_units,lease_id=NULL,lease_expires=NULL
        WHERE state='waiting' AND deadline<=stamp;
    IF EXISTS(SELECT 1 FROM gmi.model_recovery_jobs WHERE state='leased')
    THEN RETURN NULL; END IF;
    FOR job IN SELECT * FROM gmi.model_recovery_jobs
        WHERE state='waiting' AND next_at<=stamp AND deadline>stamp
        ORDER BY next_at,isolated_at,operation_id,stage LIMIT 32 FOR UPDATE
    LOOP
        IF job.attempts>=4 THEN
            UPDATE gmi.model_recovery_jobs SET next_at=deadline
                WHERE kind=job.kind AND operation_id=job.operation_id AND stage=job.stage;
            CONTINUE;
        END IF;
        SELECT * INTO execution FROM gmi.model_executions
            WHERE kind=job.kind AND operation_id=job.operation_id AND stage=job.stage;
        IF execution.response_id IS NULL OR execution.owner_user_id<>job.owner_user_id THEN
            UPDATE gmi.model_recovery_jobs SET next_at=deadline
                WHERE kind=job.kind AND operation_id=job.operation_id AND stage=job.stage;
            CONTINUE;
        END IF;
        item:=gmi.inspect_model_cost_recovery(job.kind,job.operation_id)->'state';
        IF item->>'slot_released' IS DISTINCT FROM 'true'
           OR item->>'owner_user_id' IS DISTINCT FROM job.owner_user_id::text
        THEN RAISE EXCEPTION 'Model recovery execution fence unavailable.'; END IF;
        policy:=CASE WHEN job.kind='strategy' THEN item->'plan'->'cost' ELSE item->'policy' END;
        IF execution.binding->>'model' IS DISTINCT FROM policy->>'model'
        THEN RAISE EXCEPTION 'Model recovery policy unavailable.'; END IF;
        SELECT min(job.isolated_at+make_interval(secs=>seconds)) INTO next_check
            FROM unnest(ARRAY[60,300,1800,7200]) AS seconds
            WHERE job.isolated_at+make_interval(secs=>seconds)>stamp;
        expiry:=least(stamp+interval '60 seconds',job.deadline);
        UPDATE gmi.model_recovery_jobs SET state='leased',attempts=attempts+1,
            lease_id=p_lease,lease_expires=expiry,next_at=coalesce(next_check,deadline)
            WHERE kind=job.kind AND operation_id=job.operation_id AND stage=job.stage;
        INSERT INTO gmi.model_recovery_checks(lease_id,kind,operation_id,stage,
            attempt,issued_at,expires_at)
        VALUES(p_lease,job.kind,job.operation_id,job.stage,job.attempts+1,stamp,expiry);
        RETURN jsonb_build_object('lease_id',p_lease,'kind',job.kind,
            'binding',execution.binding,'policy',policy,'response_id',execution.response_id,
            'attempt',job.attempts+1,'expires_at',expiry,'deadline',job.deadline);
    END LOOP;
    RETURN NULL;
END;
$auto_claim$;
"""

NEXT = """
CREATE FUNCTION gmi.next_model_recovery() RETURNS timestamptz
LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $auto_next$
    SELECT CASE WHEN EXISTS(SELECT 1 FROM gmi.model_recovery_control WHERE enabled)
    THEN (SELECT min(due) FROM (
        SELECT CASE WHEN state='leased' THEN lease_expires ELSE next_at END AS due
            FROM gmi.model_recovery_jobs WHERE state IN ('waiting','leased')
        UNION ALL
        SELECT deadline FROM gmi.model_queue WHERE state IN ('waiting','ready','running')
        UNION ALL
        SELECT clock_timestamp() FROM (
            SELECT 'research'::text AS kind,operation_id FROM gmi.research_cost_operations
                WHERE closed AND slot_released
                    AND (extraction_state='dispatched' OR synthesis_state='dispatched')
            UNION ALL
            SELECT 'translation',attempt_id FROM gmi.report_translation_attempts
                WHERE slot_released AND progress='uncertain'
            UNION ALL
            SELECT 'strategy',run_id FROM gmi.strategy_attempts
                WHERE slot_released AND state='uncertain') pending
        WHERE NOT EXISTS(SELECT 1 FROM gmi.model_recovery_jobs j
            WHERE j.kind=pending.kind AND j.operation_id=pending.operation_id)
          AND (EXISTS(SELECT 1 FROM gmi.model_risk_isolations i
                WHERE i.kind=pending.kind AND i.operation_id=pending.operation_id)
            OR EXISTS(SELECT 1 FROM gmi.model_execution_releases e
                WHERE e.kind=pending.kind AND e.operation_id=pending.operation_id))) deadlines)
    ELSE NULL END
$auto_next$;
"""
