"""Finite receipt-wait maintenance; preserved fees and ordinary product recovery.

A ready receipt does not itself claim a product or grant model execution. All
existing admission, session, checkpoint and fee checks still run on continuation.
"""

# Fixed SQL; installer and runtime scheduling are separate mandatory gates.
# ruff: noqa: E501
RECONCILE_SIGNATURE = "reconcile_official_web_accounting_waits()"
RECONCILE = """
CREATE FUNCTION gmi.reconcile_official_web_accounting_waits()
RETURNS integer LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_reconcile$
DECLARE candidate record; j gmi.product_jobs%ROWTYPE; w gmi.official_web_accounting_waits%ROWTYPE;
    last_lookup gmi.official_web_accounting_lookups%ROWTYPE; a jsonb; stamp timestamptz;
    why text; old_owner text; ready boolean; changed integer:=0;
BEGIN
    PERFORM gmi.password_policy_lock();
    FOR candidate IN SELECT owner_user_id,request_id FROM gmi.official_web_accounting_waits
        WHERE closed_at IS NULL ORDER BY opened_at,owner_user_id,request_id
        LIMIT (SELECT recovery_batch FROM gmi.product_queue_control WHERE singleton=1)
    LOOP
        PERFORM user_id FROM gmi.users WHERE user_id=candidate.owner_user_id FOR UPDATE SKIP LOCKED;
        IF NOT FOUND THEN CONTINUE; END IF;
        SELECT * INTO j FROM gmi.product_jobs WHERE owner_user_id=candidate.owner_user_id
            AND request_id=candidate.request_id FOR UPDATE;
        SELECT * INTO w FROM gmi.official_web_accounting_waits
            WHERE owner_user_id=candidate.owner_user_id AND request_id=candidate.request_id FOR UPDATE;
        IF w.closed_at IS NOT NULL THEN CONTINUE; END IF;
        stamp:=clock_timestamp(); why:=NULL; ready:=false;
        UPDATE gmi.official_web_accounting_lookups SET finished_at=stamp,outcome='abandoned'
            WHERE owner_user_id=w.owner_user_id AND request_id=w.request_id
                AND finished_at IS NULL AND lease_expires_at<=stamp;
        -- A lookup still running may return accounting evidence after a user
        -- cancellation. Let its fixed lease drain; never erase or reissue it.
        IF EXISTS(SELECT 1 FROM gmi.official_web_accounting_lookups
            WHERE owner_user_id=w.owner_user_id AND request_id=w.request_id AND finished_at IS NULL)
        THEN CONTINUE; END IF;
        SELECT * INTO last_lookup FROM gmi.official_web_accounting_lookups
            WHERE owner_user_id=w.owner_user_id AND request_id=w.request_id ORDER BY ordinal DESC LIMIT 1;
        IF j.cancellation_requested_at IS NOT NULL OR j.closed_at IS NOT NULL THEN why:='cancelled';
        ELSIF w.deadline_at<=stamp OR j.execution_deadline<=stamp THEN why:='expired';
        ELSIF NOT EXISTS(SELECT 1 FROM gmi.automatic_research_plans e
            JOIN gmi.uniform_research_policies p ON p.sha256=encode(sha256(gmi.news_binding_canonical(e.plan->'policy',0)),'hex')
            JOIN gmi.uniform_research_control c ON c.singleton=1 AND c.enabled AND c.revision=p.revision
            WHERE e.owner_user_id=w.owner_user_id AND e.attempt_id=w.request_id
                AND e.sha256=w.scope->>'plan_sha256'
                AND p.policy#>>'{official_web,accounting_wait}'='official-web-accounting-wait-v1'
                AND (p.policy->'expires_at'='null'::jsonb OR (p.policy->>'expires_at')::timestamptz>stamp)
                AND (p.policy#>'{official_web,provider_permission,expires_at}'='null'::jsonb
                    OR (p.policy#>>'{official_web,provider_permission,expires_at}')::timestamptz>stamp))
        THEN why:='unavailable';
        ELSE
            SELECT state INTO a FROM gmi.daily_product_attempts
                WHERE owner_user_id=w.owner_user_id AND attempt_id=w.request_id;
            IF a IS NULL OR a->>'closed_at' IS NOT NULL THEN why:='unavailable';
            ELSIF NOT EXISTS(SELECT 1 FROM jsonb_array_elements(w.scope->'sources') s
                WHERE NOT EXISTS(SELECT 1 FROM gmi.official_web_accounting_lookups l
                    WHERE l.owner_user_id=w.owner_user_id AND l.request_id=w.request_id
                        AND l.outcome='matched' AND (s->>'operation_id')::uuid=ANY(l.matched_operations))) THEN
                -- This scoped owner is only for existing read-only ledger
                -- verification. No session, credential or old worker is restored.
                old_owner:=COALESCE(current_setting('app.current_user_id',true),'');
                PERFORM set_config('app.current_user_id',w.owner_user_id::text,true);
                BEGIN
                    ready:=gmi.product_job_official_web_calls_ready(a);
                EXCEPTION WHEN OTHERS THEN
                    PERFORM set_config('app.current_user_id',old_owner,true);
                    RAISE;
                END;
                PERFORM set_config('app.current_user_id',old_owner,true);
                IF ready IS TRUE
                   AND gmi.official_web_wait_checkpoint_internal(j)=w.scope->>'checkpoint_sha256'
                THEN why:='ready';
                ELSE why:='unavailable'; END IF;
            END IF;
            IF why IS NULL AND last_lookup.ordinal=4 THEN why:='unavailable'; END IF;
        END IF;
        IF why IS NOT NULL THEN
            UPDATE gmi.official_web_accounting_waits SET closed_at=stamp,close_reason=why
                WHERE owner_user_id=w.owner_user_id AND request_id=w.request_id;
            -- Fresh authentication may have been requested during the wait.
            -- Unavailable/expired work must enter ordinary terminal recovery;
            -- ready work remains subject to that authentication before claiming.
            IF why<>'ready' AND j.closed_at IS NULL AND j.state='awaiting_auth' THEN
                UPDATE gmi.product_jobs SET revision=revision+1,state='recovering'
                    WHERE owner_user_id=w.owner_user_id AND request_id=w.request_id RETURNING * INTO j;
                INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
                VALUES(gen_random_uuid(),w.owner_user_id,w.request_id,j.revision,stamp,'recovering','recovering',j.phase,'progress');
            END IF;
            changed:=changed+1;
        END IF;
    END LOOP;
    RETURN changed;
END;
$web_wait_reconcile$;
"""

NEXT_SIGNATURE = "next_official_web_accounting_lookup()"
NEXT = """
CREATE FUNCTION gmi.next_official_web_accounting_lookup()
RETURNS timestamptz LANGUAGE sql STABLE PARALLEL SAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_next$
    SELECT min(moment) FROM (
        SELECT w.deadline_at AS moment FROM gmi.official_web_accounting_waits w WHERE w.closed_at IS NULL
        UNION ALL
        SELECT l.lease_expires_at FROM gmi.official_web_accounting_lookups l
            JOIN gmi.official_web_accounting_waits w USING(owner_user_id,request_id)
            WHERE w.closed_at IS NULL AND l.finished_at IS NULL
        UNION ALL
        SELECT greatest(w.opened_at+make_interval(secs=>(ARRAY[0,300,900,1500])[COALESCE(l.ordinal,0)+1]),
            COALESCE(l.finished_at+interval '300 seconds',w.opened_at))
        FROM gmi.official_web_accounting_waits w JOIN gmi.product_jobs j USING(owner_user_id,request_id)
        LEFT JOIN LATERAL (SELECT ordinal,finished_at FROM gmi.official_web_accounting_lookups lookup
            WHERE lookup.owner_user_id=w.owner_user_id AND lookup.request_id=w.request_id
            ORDER BY ordinal DESC LIMIT 1) l ON true
        WHERE w.closed_at IS NULL AND w.deadline_at>statement_timestamp()+interval '10 seconds'
            AND j.closed_at IS NULL AND j.state='recovering'
            AND j.cancellation_requested_at IS NULL AND COALESCE(l.ordinal,0)<4
            AND (l.ordinal IS NULL OR l.finished_at IS NOT NULL)
            AND EXISTS(SELECT 1 FROM gmi.product_queue_control WHERE singleton=1 AND claiming)
            AND EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE singleton=1 AND enabled)
    ) schedule(moment);
$web_wait_next$;
"""
FUNCTIONS = ((RECONCILE_SIGNATURE, RECONCILE), (NEXT_SIGNATURE, NEXT))
RUNTIME_SIGNATURES = tuple(signature for signature, _ in FUNCTIONS)
