"""Bounded product expiry, independent of provider lookup and personal quotas.

Only internal SQL or the authenticated owner's reservation path can maintain
this ledger. Reads/PDF never sweep. No provider call, zero-cost assertion or
publication occurs. Global fee expiry remains the existing queue authority.
"""

# Keep reviewed PostgreSQL literals exact.
# ruff: noqa: E501

FUNCTIONS = ("reap_daily_products", "maintain_owned_daily_products")
SIGNATURES = ("reap_daily_products(uuid)", "maintain_owned_daily_products(uuid)")

REAP = """
CREATE FUNCTION gmi.reap_daily_products(p_owner uuid) RETURNS integer
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $daily_reap$
DECLARE candidate record; attempt gmi.daily_product_attempts%ROWTYPE;
    charge jsonb; revised jsonb; stages jsonb; daily_usage jsonb; item jsonb;
    execution gmi.model_executions%ROWTYPE; ticket gmi.model_queue%ROWTYPE;
    stamp timestamptz; released bigint; count_expired integer:=0;
    blocked boolean; dispatched boolean; kind_name text; operation uuid;
BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    -- Finite global queue cleanup owns local execution fencing and fee refunds.
    PERFORM gmi.reap_model_queue();
    FOR candidate IN SELECT a.owner_user_id,a.attempt_id FROM gmi.daily_product_attempts a
        WHERE a.state->>'closed_at' IS NULL
            AND a.created_at+interval '30 minutes'<=clock_timestamp()
            AND (p_owner IS NULL OR a.owner_user_id=p_owner)
        ORDER BY a.created_at,a.owner_user_id,a.attempt_id LIMIT 32
    LOOP
        -- Same user row as authenticated journal/publication serialization.
        -- Maintenance still works for revoked sessions and disabled accounts.
        PERFORM user_id FROM gmi.users WHERE user_id=candidate.owner_user_id FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'Product owner unavailable.'; END IF;
        SELECT * INTO attempt FROM gmi.daily_product_attempts
            WHERE owner_user_id=candidate.owner_user_id AND attempt_id=candidate.attempt_id
            FOR UPDATE;
        IF attempt.state->>'closed_at' IS NOT NULL THEN CONTINUE; END IF;
        IF NOT gmi.daily_product_operations_fenced(attempt.owner_user_id,attempt.attempt_id)
        THEN CONTINUE; END IF;
        blocked:=false; released:=0; dispatched:=false; stages:='[]'::jsonb;
        FOR charge IN SELECT value FROM jsonb_array_elements(attempt.state->'stages') LOOP
            IF charge->>'state' IS NULL OR charge->>'state' NOT IN ('planned','claimed','dispatched','settled','native_language')
            THEN RAISE EXCEPTION 'Open product stage unavailable.'; END IF;
            IF charge->>'dispatched_at' IS NOT NULL THEN dispatched:=true; END IF;
            IF jsonb_typeof(charge->'execution')='object' THEN
                kind_name:=charge#>>'{execution,kind}';
                operation:=(charge#>>'{execution,request,operation_id}')::uuid;
                SELECT * INTO execution FROM gmi.model_executions
                    WHERE kind=kind_name AND operation_id=operation
                        AND stage=charge#>>'{execution,request,stage}';
                SELECT * INTO ticket FROM gmi.model_queue
                    WHERE kind=kind_name AND operation_id=operation;
                IF execution.operation_id IS NULL
                   OR execution.owner_user_id<>attempt.owner_user_id
                   OR execution.binding IS DISTINCT FROM charge#>'{execution,request}'
                   OR ticket.operation_id IS NULL OR ticket.owner_user_id<>attempt.owner_user_id
                THEN RAISE EXCEPTION 'Product execution binding unavailable.'; END IF;
                IF kind_name='research' THEN
                    SELECT to_jsonb(t) INTO item FROM gmi.research_cost_operations t
                        WHERE operation_id=operation;
                ELSIF kind_name='translation' THEN
                    SELECT to_jsonb(t) INTO item FROM gmi.report_translation_attempts t
                        WHERE attempt_id=operation;
                ELSIF kind_name='strategy' THEN
                    SELECT to_jsonb(t) INTO item FROM gmi.strategy_attempts t
                        WHERE run_id=operation;
                ELSE RAISE EXCEPTION 'Product execution kind unavailable.'; END IF;
                IF item IS NULL OR item->>'owner_user_id' IS DISTINCT FROM attempt.owner_user_id::text
                THEN RAISE EXCEPTION 'Product fee binding unavailable.'; END IF;
                IF item->>'slot_released' IS DISTINCT FROM 'true'
                   OR ticket.state NOT IN ('finished','cancelled','expired')
                THEN blocked:=true; EXIT; END IF;
            ELSIF charge->>'state' IN ('claimed','dispatched') THEN
                RAISE EXCEPTION 'Product stage has no execution binding.';
            END IF;
            IF charge->>'state'='planned' THEN
                released:=released+(charge->>'reserved_units')::bigint;
                charge:=charge || jsonb_build_object('state','cancelled');
            ELSIF charge->>'state'='claimed' THEN
                -- Registration is not proof of invocation or zero remote cost.
                charge:=charge || jsonb_build_object('state','unconfirmed');
            ELSIF charge->>'state'='dispatched' THEN
                charge:=charge || jsonb_build_object('state','uncertain');
            END IF;
            stages:=stages || jsonb_build_array(charge);
        END LOOP;
        IF blocked THEN CONTINUE; END IF;
        stamp:=clock_timestamp();
        revised:=attempt.state || jsonb_build_object('stages',stages,'closed_at',stamp);
        SELECT d.usage INTO daily_usage FROM gmi.daily_product_days d
            WHERE d.owner_user_id=attempt.owner_user_id AND d.day=attempt.day FOR UPDATE;
        IF daily_usage IS NULL OR (daily_usage->>'held_units')::bigint<released
           OR (daily_usage->>'reserved_reports')::bigint<(CASE WHEN attempt.state->>'kind'='report' THEN 1 ELSE 0 END)
           OR (daily_usage->>'reserved_attempts')::bigint<(CASE WHEN dispatched THEN 0 ELSE 1 END)
        THEN RAISE EXCEPTION 'Product expiry accounting unavailable.'; END IF;
        daily_usage:=daily_usage || jsonb_build_object(
            'held_units',(daily_usage->>'held_units')::bigint-released,
            'reserved_reports',(daily_usage->>'reserved_reports')::bigint-CASE WHEN attempt.state->>'kind'='report' THEN 1 ELSE 0 END,
            'reserved_attempts',(daily_usage->>'reserved_attempts')::bigint-CASE WHEN dispatched THEN 0 ELSE 1 END);
        UPDATE gmi.daily_product_days SET usage=daily_usage
            WHERE owner_user_id=attempt.owner_user_id AND day=attempt.day;
        UPDATE gmi.daily_product_attempts SET state=revised,revision=attempt.revision+1,updated_at=stamp
            WHERE owner_user_id=attempt.owner_user_id AND attempt_id=attempt.attempt_id;
        INSERT INTO gmi.daily_product_events(owner_user_id,attempt_id,revision,action,state,occurred_at)
            VALUES(attempt.owner_user_id,attempt.attempt_id,attempt.revision+1,'expire',revised,stamp);
        FOR charge IN SELECT value FROM jsonb_array_elements(stages) LOOP
            IF jsonb_typeof(charge->'execution')='object' THEN
                PERFORM gmi.reconcile_daily_product(charge#>>'{execution,kind}',
                    (charge#>>'{execution,request,operation_id}')::uuid,
                    charge#>>'{execution,request,stage}');
            END IF;
        END LOOP;
        count_expired:=count_expired+1;
    END LOOP;
    RETURN count_expired;
END;
$daily_reap$;
"""

OWNED = """
CREATE FUNCTION gmi.maintain_owned_daily_products(p_owner uuid) RETURNS integer
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $daily_owned$
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_owner IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product maintenance authorization unavailable.'; END IF;
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product maintenance identity unavailable.'; END IF;
    RETURN gmi.reap_daily_products(p_owner);
END;
$daily_owned$;
"""

NEXT_DEADLINES = """
        SELECT greatest(a.created_at+interval '30 minutes',coalesce((
            SELECT max(q.deadline) FROM jsonb_array_elements(a.state->'stages') s
            JOIN gmi.model_queue q ON q.kind=s#>>'{execution,kind}'
                AND q.operation_id=(s#>>'{execution,request,operation_id}')::uuid
            WHERE q.state IN ('waiting','ready','running','recovering')),
            a.created_at+interval '30 minutes'),coalesce((
            SELECT max(q.deadline) FROM gmi.daily_product_operations o
            JOIN gmi.model_queue q ON q.kind=o.kind AND q.operation_id=o.operation_id
            WHERE o.owner_user_id=a.owner_user_id AND o.attempt_id=a.attempt_id
                AND q.state IN ('waiting','ready','running','recovering')),
            a.created_at+interval '30 minutes'))
        FROM gmi.daily_product_attempts a WHERE a.state->>'closed_at' IS NULL
"""


def security_statements() -> tuple[str, ...]:
    statements: list[str] = []
    for table in (
        "daily_product_days",
        "daily_product_attempts",
        "daily_product_events",
    ):
        rights = "SELECT,INSERT" if table == "daily_product_events" else "SELECT,UPDATE"
        statements.extend(
            (
                f"GRANT {rights} ON gmi.{table} TO gmi_auth_function_owner",
                f"CREATE POLICY {table}_functions ON gmi.{table} "
                "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
            )
        )
    return tuple(statements)
