"""Bounded orphan detection, unused requeue and wait expiry.

Started work is fenced into recovery without dispatch, publication, fee release
or a new execution clock. Recovery of those stages is a separate operation.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL literals and exact predecessor transformations.
# ruff: noqa: E501
SIGNATURE = "reconcile_product_jobs()"
SETTLEMENT_SIGNATURE = "reap_daily_products(uuid)"
WAKEUP_SIGNATURE = "next_model_recovery()"
CLAIM_SIGNATURE = "claim_model_recovery(uuid)"


def claim_body(previous: str) -> str:
    """Skip only empty fee-maintenance polls, never an actual recovery decision."""
    hint = """
    -- A read-only hint avoids locking every publication during an empty poll.
    -- Retain any nonsettled recovery job, even one scheduled for later: manual
    -- settlement/expired-lease cleanup must not depend on the external switch.
    -- Legacy queue expiry and local product expiry remain independent of it.
    IF NOT EXISTS(SELECT 1 FROM gmi.model_recovery_jobs WHERE state<>'settled')
       AND NOT EXISTS(SELECT 1 FROM gmi.model_queue
            WHERE state IN('waiting','ready','running') AND deadline<=clock_timestamp())
       AND NOT EXISTS(SELECT 1 FROM gmi.daily_product_attempts
            WHERE state->>'closed_at' IS NULL
                AND gmi.daily_product_deadline(state)<=clock_timestamp())
       AND NOT COALESCE(gmi.next_model_recovery()<=clock_timestamp(),false)
    THEN
        -- Preserve the enabled claim's invalid/reused lease rejection even
        -- when this poll cannot issue a provider lookup or change local state.
        IF EXISTS(SELECT 1 FROM gmi.model_recovery_control WHERE singleton=1 AND enabled)
           AND (p_lease IS NULL OR p_lease='00000000-0000-0000-0000-000000000000'::uuid
                OR EXISTS(SELECT 1 FROM gmi.model_recovery_checks WHERE lease_id=p_lease))
        THEN RAISE EXCEPTION 'Model recovery claim unavailable.'; END IF;
        RETURN NULL;
    END IF;
"""
    lock = "    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;"
    return replace_once(previous, lock, hint + lock)


def wakeup_body(previous: str) -> str:
    """Schedule local queue fencing even when external cost lookup is disabled.

    Existing legacy deadlines and lookup permission remain unchanged. Active
    queue permits must be considered before an orphan is noticed, because the
    maintenance worker can already be asleep when the product lease expires.
    """
    pending = """
    UNION ALL
    SELECT q.deadline FROM gmi.product_jobs j
        JOIN gmi.daily_product_operations o ON o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id
        JOIN gmi.model_queue q ON q.kind=o.kind AND q.operation_id=o.operation_id
        WHERE j.closed_at IS NULL AND j.execution_started_at IS NOT NULL
            AND q.owner_user_id=j.owner_user_id AND q.state IN('waiting','ready','running')
    UNION ALL
    SELECT clock_timestamp() FROM gmi.product_jobs j
        JOIN gmi.daily_product_attempts a ON a.owner_user_id=j.owner_user_id AND a.attempt_id=j.request_id
        WHERE j.state='recovering' AND j.closed_at IS NULL AND j.worker_id IS NULL
            AND NOT j.reservation_pending AND j.execution_started_at=a.created_at
            AND a.state->>'closed_at' IS NULL
            AND gmi.daily_product_operations_fenced(j.owner_user_id,j.request_id)
            AND NOT gmi.product_job_resumable(j)
"""
    return replace_once(
        previous, "\n) product_deadlines", pending + ") product_deadlines"
    )


def settlement_body(previous: str) -> str:
    """Close only already fenced queue work; preserve every stage/cost guard.

    Legacy requests still require their original deadline. A vanished or cancelled
    queue worker cannot invoke again, but active model operations must independently
    become fenced before the existing reaper releases any unused reservation.
    """
    value = replace_once(
        previous,
        "            AND gmi.daily_product_deadline(a.state)<=clock_timestamp()",
        "            AND (gmi.daily_product_deadline(a.state)<=clock_timestamp()\n"
        "                OR EXISTS(SELECT 1 FROM gmi.product_jobs j\n"
        "                    WHERE j.owner_user_id=a.owner_user_id AND j.request_id=a.attempt_id\n"
        "                        AND j.state='recovering' AND j.closed_at IS NULL\n"
        "                        AND j.worker_id IS NULL AND NOT j.reservation_pending\n"
        "                        AND j.execution_started_at=a.created_at\n"
        "                        AND NOT gmi.product_job_resumable(j)))",
    )
    return replace_once(
        value,
        "VALUES(attempt.owner_user_id,attempt.attempt_id,attempt.revision+1,'expire',revised,stamp)",
        "VALUES(attempt.owner_user_id,attempt.attempt_id,attempt.revision+1,\n"
        "                CASE WHEN gmi.daily_product_deadline(attempt.state)<=stamp\n"
        "                    THEN 'expire' ELSE 'fence' END,revised,stamp)",
    )


RECONCILE = """
CREATE FUNCTION gmi.reconcile_product_jobs()
RETURNS integer LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_reconcile$
DECLARE control gmi.product_queue_control%ROWTYPE; candidate record;
    job gmi.product_jobs%ROWTYPE; updated gmi.product_jobs%ROWTYPE;
    stamp timestamptz; chosen text; why text; terminal boolean; changed integer:=0;
BEGIN
    PERFORM gmi.password_policy_lock();
    -- An empty maintenance pass needs no global fee or queue-control lock.
    -- This is only a hint: every candidate is selected again after those locks,
    -- then its current deadline is rechecked under the exact owner/job locks.
    IF NOT EXISTS(SELECT 1 FROM gmi.product_queue_control WHERE singleton=1
            AND recovery_batch IS NOT NULL)
       OR NOT EXISTS(SELECT 1 FROM gmi.product_jobs WHERE closed_at IS NULL AND (
            (state='processing' AND (
                lease_expires_at<=clock_timestamp()
                OR COALESCE(execution_deadline,wait_deadline)<=clock_timestamp()))
            OR (state IN('queued','awaiting_auth') AND execution_started_at IS NULL
                AND wait_deadline<=clock_timestamp())
            OR (state='awaiting_auth' AND execution_started_at IS NOT NULL
                AND execution_deadline<=clock_timestamp())))
    THEN RETURN 0; END IF;
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO control FROM gmi.product_queue_control WHERE singleton=1 FOR UPDATE;
    -- A disabled installed queue has no inferred capacity. Once configured,
    -- closing admission/claiming does not stop safe expiry and orphan fencing.
    IF control.recovery_batch IS NULL THEN RETURN 0; END IF;
    FOR candidate IN SELECT owner_user_id,request_id FROM gmi.product_jobs
        WHERE closed_at IS NULL AND (
            (state='processing' AND (
                lease_expires_at<=clock_timestamp()
                OR COALESCE(execution_deadline,wait_deadline)<=clock_timestamp()))
            OR (state IN('queued','awaiting_auth') AND execution_started_at IS NULL
                AND wait_deadline<=clock_timestamp())
            OR (state='awaiting_auth' AND execution_started_at IS NOT NULL
                AND execution_deadline<=clock_timestamp()))
        ORDER BY accepted_at,owner_user_id,request_id LIMIT control.recovery_batch
    LOOP
        PERFORM user_id FROM gmi.users WHERE user_id=candidate.owner_user_id FOR UPDATE;
        SELECT * INTO job FROM gmi.product_jobs
            WHERE owner_user_id=candidate.owner_user_id AND request_id=candidate.request_id
            FOR UPDATE;
        stamp:=clock_timestamp(); terminal:=false;
        -- Renewal does not take the global fee lock. It can have committed a
        -- later lease while this pass waited for the owner. Never fence that
        -- still-valid worker using the earlier candidate snapshot.
        IF job.closed_at IS NOT NULL OR NOT COALESCE(
            (job.state='processing' AND (job.lease_expires_at<=stamp
                OR COALESCE(job.execution_deadline,job.wait_deadline)<=stamp))
            OR (job.state IN('queued','awaiting_auth') AND job.execution_started_at IS NULL
                AND job.wait_deadline<=stamp)
            OR (job.state='awaiting_auth' AND job.execution_started_at IS NOT NULL
                AND job.execution_deadline<=stamp),false)
        THEN CONTINUE; END IF;
        IF job.execution_started_at IS NOT NULL THEN
            -- No assertion about remote dispatch or cost is made here. The old
            -- worker loses publication authority; existing ledgers remain intact.
            chosen:='recovering';
            why:=CASE WHEN job.execution_deadline<=stamp
                THEN 'execution_expired' ELSE 'lease_expired' END;
        ELSE
            IF EXISTS(SELECT 1 FROM gmi.daily_product_attempts
                    WHERE owner_user_id=job.owner_user_id AND attempt_id=job.request_id)
               OR EXISTS(SELECT 1 FROM gmi.daily_product_operations
                    WHERE owner_user_id=job.owner_user_id AND attempt_id=job.request_id)
               OR EXISTS(SELECT 1 FROM gmi.automatic_research_plans
                    WHERE owner_user_id=job.owner_user_id AND attempt_id=job.request_id)
            THEN RAISE EXCEPTION 'Unused product recovery has execution evidence.'; END IF;
            IF job.wait_deadline<=stamp THEN
                chosen:='expired'; why:='wait_expired'; terminal:=true;
            ELSIF NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners
                    WHERE owner_user_id=job.owner_user_id AND eligible)
                OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
                    WHERE m.owner_user_id=job.owner_user_id
                        AND gmi.private_research_member(m.owner_user_id,m.trial_id))
            THEN chosen:='failed'; why:='permission'; terminal:=true;
            ELSIF gmi.product_job_authorization_state(job,true) IS DISTINCT FROM 'authorized'
            THEN chosen:='awaiting_auth'; why:='authentication';
            ELSE chosen:='queued'; why:='lease_expired'; END IF;
        END IF;
        UPDATE gmi.product_jobs SET revision=revision+1,state=chosen,
            fence=fence+CASE WHEN worker_id IS NULL THEN 0 ELSE 1 END,
            worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL,
            closed_at=CASE WHEN terminal THEN stamp ELSE NULL END,
            reservation_pending=(execution_started_at IS NULL AND NOT terminal),
            command_content=CASE WHEN terminal THEN NULL ELSE command_content END,
            quote_content=CASE WHEN terminal THEN NULL ELSE quote_content END,
            credential_digest=CASE WHEN terminal THEN NULL ELSE credential_digest END
            WHERE owner_user_id=job.owner_user_id AND request_id=job.request_id
            RETURNING * INTO updated;
        INSERT INTO gmi.product_job_events(
            event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
            VALUES(gen_random_uuid(),job.owner_user_id,job.request_id,updated.revision,
                stamp,CASE WHEN chosen='queued' THEN 'requeued' ELSE chosen END,
                chosen,updated.phase,why);
        changed:=changed+1;
    END LOOP;
    RETURN changed;
END;
$job_reconcile$;
"""
