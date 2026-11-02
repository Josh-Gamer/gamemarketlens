"""Bounded local recovery of fenced, provably unsent web registrations.

Private SC47 successor only. It cannot dispatch, retry, publish or settle money.
The journal and daily/shared projections change atomically through their existing
owner. Dispatched, ambiguous and still-owned work retains its original custody.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed reviewed SQL; no request-supplied identifiers.
# ruff: noqa: E501
SIGNATURE = "reap_official_web_unsent_internal()"
REAP = """
CREATE FUNCTION gmi.reap_official_web_unsent_internal()
RETURNS integer LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_unsent_reap$
DECLARE candidate record; item gmi.official_web_collection_records%ROWTYPE;
    origin gmi.official_web_completion_authority%ROWTYPE;
    job gmi.product_jobs%ROWTYPE; attempt gmi.daily_product_attempts%ROWTYPE;
    before_owner text:=current_setting('app.current_user_id',true);
    revised jsonb; next_attempt jsonb; content bytea; stamp timestamptz; stamp_text text;
    source_index integer; changed integer:=0;
BEGIN
    IF current_user<>'gmi_auth_function_owner'
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Web unsent maintenance unavailable.'; END IF;
    -- This is only a hint. Current job, origin and journal are all rechecked
    -- under the same global-money -> owner -> job/attempt/journal lock order.
    FOR candidate IN
        SELECT r.owner_user_id,r.operation_id FROM gmi.official_web_collection_records r
        JOIN gmi.product_jobs j ON j.owner_user_id=r.owner_user_id AND j.request_id=r.attempt_id
        WHERE r.record->>'state'='reserved' AND r.record->>'dispatched_at' IS NULL
          AND j.worker_id IS NULL AND j.fence>(r.record#>>'{binding,fence}')::bigint
          AND (j.state='recovering' OR j.closed_at IS NOT NULL)
        ORDER BY j.accepted_at,r.owner_user_id,r.operation_id LIMIT 32
    LOOP
        PERFORM set_config('app.current_user_id',candidate.owner_user_id::text,true);
        PERFORM gmi.lock_official_web_money_internal(candidate.owner_user_id);
        PERFORM user_id FROM gmi.users WHERE user_id=candidate.owner_user_id FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'Web unsent owner unavailable.'; END IF;
        SELECT j.* INTO job FROM gmi.product_jobs j
            JOIN gmi.official_web_collection_records r ON r.owner_user_id=j.owner_user_id AND r.attempt_id=j.request_id
            WHERE r.owner_user_id=candidate.owner_user_id AND r.operation_id=candidate.operation_id
            FOR UPDATE OF j;
        SELECT * INTO attempt FROM gmi.daily_product_attempts
            WHERE owner_user_id=job.owner_user_id AND attempt_id=job.request_id FOR UPDATE;
        SELECT * INTO item FROM gmi.official_web_collection_records
            WHERE owner_user_id=candidate.owner_user_id AND operation_id=candidate.operation_id FOR UPDATE;
        SELECT * INTO origin FROM gmi.official_web_completion_authority
            WHERE owner_user_id=item.owner_user_id AND operation_id=item.operation_id;
        -- An acquired successor, an authentication pause, or committed dispatch
        -- wins the race. No released fee/credit is inferred from an HTTP timeout.
        IF item.record->>'state'<>'reserved' OR item.record->>'dispatched_at' IS NOT NULL
           OR job.worker_id IS NOT NULL OR job.state='awaiting_auth'
           OR NOT (job.state='recovering' OR job.closed_at IS NOT NULL)
           OR job.fence<=(item.record#>>'{binding,fence}')::bigint
        THEN CONTINUE; END IF;
        IF item.operation_id IS NULL OR attempt.attempt_id IS NULL OR origin.operation_id IS NULL
           OR item.revision<>1 OR job.kind<>'report' OR job.reservation_pending
           OR job.request_sha256 IS DISTINCT FROM item.record#>>'{binding,request_sha256}'
           OR job.execution_started_at IS DISTINCT FROM attempt.created_at
           OR attempt.state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v6'
           OR origin.binding_sha256 IS DISTINCT FROM item.binding_sha256
           OR origin.session_id::text IS DISTINCT FROM item.record#>>'{binding,session_id}'
           OR origin.worker_id::text IS DISTINCT FROM item.record#>>'{binding,worker_id}'
           OR origin.fence::text IS DISTINCT FROM item.record#>>'{binding,fence}'
           OR EXISTS(SELECT 1 FROM gmi.official_web_money_receipts WHERE operation_id=item.operation_id)
        THEN RAISE EXCEPTION 'Web unsent recovery custody differs.'; END IF;
        PERFORM gmi.validate_official_web_product_sources(attempt.state);
        stamp:=clock_timestamp();
        stamp_text:=to_char(stamp AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS')
            ||CASE WHEN extract(microseconds FROM stamp)::bigint%1000000=0 THEN ''
                ELSE to_char(stamp AT TIME ZONE 'UTC','.US') END||'Z';
        revised:=item.record || jsonb_build_object('state','released','revision',2,
            'release_reason','cancelled_before_dispatch','updated_at',stamp_text,'completed_at',stamp_text);
        content:=gmi.news_binding_canonical(revised,0);
        source_index:=CASE item.record#>>'{binding,request,version}'
            WHEN 'official-web-search-v1' THEN 0 ELSE 1 END;
        next_attempt:=jsonb_set(attempt.state,ARRAY['source_charges',source_index::text,'receipt'],
            gmi.official_web_product_receipt_internal(content),false);
        PERFORM gmi.official_web_product_command_internal(item.owner_user_id,attempt.revision,
            gmi.news_binding_canonical(attempt.state,0),gmi.news_binding_canonical(next_attempt,0),
            item.revision,'release',content);
        changed:=changed+1;
    END LOOP;
    PERFORM set_config('app.current_user_id',COALESCE(before_owner,''),true);
    RETURN changed;
EXCEPTION WHEN OTHERS THEN
    -- The enclosing statement is atomic. Restore context as well as rolling
    -- back any partial receipt/day/global updates before propagating failure.
    PERFORM set_config('app.current_user_id',COALESCE(before_owner,''),true);
    RAISE;
END;
$web_unsent_reap$;
"""


def reconcile(previous: str) -> str:
    """Use the existing bounded queue maintenance, including idle passes."""
    value = replace_once(
        previous,
        "    THEN RETURN 0; END IF;\n    PERFORM pg_advisory_xact_lock(18413,14);",
        """    THEN
        PERFORM gmi.reap_official_web_unsent_internal();
        RETURN 0;
    END IF;
    PERFORM pg_advisory_xact_lock(18413,14);""",
    )
    return replace_once(
        value,
        "    RETURN changed;\nEND;",
        """    PERFORM gmi.reap_official_web_unsent_internal();
    RETURN changed;
END;""",
    )


def expiry(previous: str) -> str:
    """Cancel only unregistered source reservations when the product closes."""
    value = replace_once(
        previous,
        "    stamp timestamptz; released bigint; count_expired integer:=0;",
        """    source_charge jsonb; source_items jsonb;
    stamp timestamptz; released bigint; count_expired integer:=0;""",
    )
    value = replace_once(
        value,
        """        revised:=attempt.state || jsonb_build_object('stages',stages,'closed_at',stamp);
        SELECT d.usage INTO daily_usage""",
        """        revised:=attempt.state || jsonb_build_object('stages',stages,'closed_at',stamp);
        IF attempt.state#>>'{execution_budget,version}'='automatic-product-v6' THEN
            PERFORM gmi.validate_official_web_product_sources(attempt.state);
            source_items:='[]'::jsonb;
            FOR source_charge IN SELECT value FROM jsonb_array_elements(attempt.state->'source_charges') LOOP
                IF source_charge#>>'{receipt,dispatched_at}' IS NOT NULL THEN dispatched:=true; END IF;
                IF source_charge->'receipt'='null'::jsonb AND source_charge->'cancelled_at'='null'::jsonb THEN
                    -- The exact saved inventory check above proves no registered
                    -- call exists for this reservation. No supplier bill is set.
                    released:=released+(source_charge#>>'{reservation,reserved_units}')::bigint;
                    source_charge:=source_charge || jsonb_build_object('cancelled_at',stamp);
                END IF;
                source_items:=source_items || jsonb_build_array(source_charge);
            END LOOP;
            revised:=revised || jsonb_build_object('source_charges',source_items);
        END IF;
        SELECT d.usage INTO daily_usage""",
    )
    return value
