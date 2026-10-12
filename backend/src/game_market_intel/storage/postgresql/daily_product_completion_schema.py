"""SC30: exact-bound invocation and fee journal updates without fresh admission.

No caller-supplied result, publication, dispatch permit, policy change or provider IO.
The fee ledger and daily journal still commit in the same owning transaction.
"""
# Keep reviewed PostgreSQL literals exact.
# ruff: noqa: E501

SIGNATURE = "record_bound_daily_product(uuid,uuid,text,text,uuid,text,jsonb,bigint)"

RECORD = """
CREATE FUNCTION gmi.record_bound_daily_product(
    p_owner uuid,p_attempt uuid,p_request text,p_kind text,p_operation uuid,
    p_stage text,p_binding jsonb,p_amount bigint)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $daily_completion$
DECLARE attempt gmi.daily_product_attempts%ROWTYPE;
    execution gmi.model_executions%ROWTYPE; item jsonb; policy jsonb;
    charge jsonb; stages jsonb; revised jsonb; daily_usage jsonb;
    selected integer:=-1; i integer; stamp timestamptz; stamp_text text;
    paid_before boolean:=false;
    reserved_before integer; reserved_after integer;
    released bigint:=0; amount bigint:=0; fee_state text; fee_amount bigint;
    action_name text:='dispatch';
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_operation IS NULL
       OR p_kind IS NULL OR p_kind NOT IN ('research','translation','strategy')
       OR p_stage IS NULL OR p_stage NOT IN ('extraction','synthesis','translation')
       OR p_request IS NULL OR p_request !~ '^[a-f0-9]{64}$'
       OR (p_amount IS NOT NULL AND (p_amount<0 OR p_binding IS NOT NULL))
       OR (p_amount IS NULL AND p_binding IS NULL)
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Bound product completion unavailable.'; END IF;
    -- This exact original session/digest/policy check grants no fresh authority.
    -- It intentionally survives cache expiry, logout or a later password change.
    item:=gmi.model_execution_item(p_owner,p_kind,p_operation);
    SELECT * INTO execution FROM gmi.model_executions
        WHERE kind=p_kind AND operation_id=p_operation AND stage=p_stage FOR UPDATE;
    IF execution.operation_id IS NULL OR execution.owner_user_id<>p_owner
       OR (p_binding IS NOT NULL AND p_binding IS DISTINCT FROM execution.binding)
       OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations
           WHERE owner_user_id=p_owner AND attempt_id=p_attempt
               AND kind=p_kind AND operation_id=p_operation)
    THEN RAISE EXCEPTION 'Bound product execution differs.'; END IF;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt FOR UPDATE;
    IF attempt.attempt_id IS NULL
       OR attempt.state->>'request_sha256' IS DISTINCT FROM p_request
       OR jsonb_typeof(attempt.state->'stages') IS DISTINCT FROM 'array'
       OR jsonb_array_length(attempt.state->'stages') NOT BETWEEN 1 AND 5
    THEN RAISE EXCEPTION 'Bound product request differs.'; END IF;
    stages:=attempt.state->'stages';
    FOR i IN 0..jsonb_array_length(stages)-1 LOOP
        charge:=stages->i;
        IF charge->>'dispatched_at' IS NOT NULL OR charge->>'late_invocation_observed_at' IS NOT NULL
        THEN paid_before:=true; END IF;
        IF charge#>>'{execution,kind}'=p_kind
           AND charge#>'{execution,request}'=execution.binding
        THEN
            IF selected<>-1 THEN RAISE EXCEPTION 'Duplicate bound product stage.'; END IF;
            selected:=i;
        END IF;
    END LOOP;
    IF selected<0 THEN RAISE EXCEPTION 'Bound product stage unavailable.'; END IF;
    charge:=stages->selected;
    policy:=CASE WHEN p_kind='strategy' THEN item->'plan'->'cost' ELSE item->'policy' END;
    IF charge->>'claimed_at' IS NULL
       OR (charge->>'claimed_at')::timestamptz<execution.created_at
       OR charge->'cost_policy' IS DISTINCT FROM policy
    THEN RAISE EXCEPTION 'Bound product claim differs.'; END IF;
    stamp:=greatest(clock_timestamp(),attempt.updated_at);
    -- Match the retained Python JSON spelling: immutable evidence compares bytes.
    stamp_text:=to_char(stamp AT TIME ZONE 'UTC',
        CASE WHEN date_trunc('second',stamp)=stamp THEN 'YYYY-MM-DD"T"HH24:MI:SS"Z"'
        ELSE 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"' END);
    IF p_amount IS NOT NULL THEN
        fee_state:=CASE WHEN p_kind='translation' THEN item->>'progress'
            WHEN p_kind='research' THEN item->>(p_stage || '_state')
            WHEN p_stage='extraction' THEN item->>'synthesis_state'
            ELSE item->>'review_state' END;
        fee_amount:=CASE WHEN p_kind='translation' THEN (item->>'settled_usd_nano')::bigint
            WHEN p_kind='research' THEN (item->>(p_stage || '_spent'))::bigint
            WHEN p_stage='extraction' THEN (item->>'synthesis_spent')::bigint
            ELSE (item->>'review_spent')::bigint END;
        IF fee_state IS NULL OR fee_state NOT IN ('settled','completed','failed_after_settlement')
           OR fee_amount IS DISTINCT FROM p_amount OR p_amount>(charge->>'reserved_units')::bigint
        THEN RAISE EXCEPTION 'Bound product settlement differs.'; END IF;
        IF charge->>'state'='settled' THEN
            IF (charge->>'actual_units')::bigint IS DISTINCT FROM p_amount
            THEN RAISE EXCEPTION 'Bound product settlement changed.'; END IF;
            RETURN attempt.state;
        END IF;
        IF attempt.state->>'closed_at' IS NOT NULL
           OR charge->>'state' NOT IN ('claimed','dispatched')
        THEN RAISE EXCEPTION 'Bound product settlement is not open.'; END IF;
        amount:=p_amount; released:=(charge->>'reserved_units')::bigint;
        charge:=charge || jsonb_build_object('state','settled','actual_units',amount,
            'settled_at',stamp_text,'dispatched_at',coalesce(charge->>'dispatched_at',stamp_text));
        action_name:='settle';
    ELSIF attempt.state->>'closed_at' IS NOT NULL THEN
        IF charge->>'state' IN ('uncertain','settled') THEN RETURN attempt.state; END IF;
        IF charge->>'state' IS DISTINCT FROM 'unconfirmed' OR attempt.state->>'result' IS NOT NULL
        THEN RAISE EXCEPTION 'Closed product cannot accept invocation.'; END IF;
        charge:=charge || jsonb_build_object('state','uncertain','late_invocation_observed_at',stamp_text);
        action_name:='late';
    ELSE
        IF charge->>'state' IN ('dispatched','settled') THEN RETURN attempt.state; END IF;
        IF charge->>'state' IS DISTINCT FROM 'claimed'
        THEN RAISE EXCEPTION 'Product invocation requires a registered claim.'; END IF;
        charge:=charge || jsonb_build_object('state','dispatched','dispatched_at',stamp_text);
    END IF;
    reserved_before:=CASE WHEN NOT paid_before AND attempt.state->>'closed_at' IS NULL THEN 1 ELSE 0 END;
    reserved_after:=0;
    stages:=jsonb_set(stages,ARRAY[selected::text],charge,false);
    revised:=jsonb_set(attempt.state,'{stages}',stages,false);
    SELECT d.usage INTO daily_usage FROM gmi.daily_product_days d
        WHERE d.owner_user_id=p_owner AND d.day=attempt.day FOR UPDATE;
    IF daily_usage IS NULL OR (daily_usage->>'held_units')::bigint<released
       OR (daily_usage->>'reserved_attempts')::bigint<reserved_before
    THEN RAISE EXCEPTION 'Bound product accounting unavailable.'; END IF;
    daily_usage:=daily_usage || jsonb_build_object(
        'paid_attempts',(daily_usage->>'paid_attempts')::bigint+CASE WHEN paid_before THEN 0 ELSE 1 END,
        'reserved_attempts',(daily_usage->>'reserved_attempts')::bigint-reserved_before+reserved_after,
        'spent_units',(daily_usage->>'spent_units')::bigint+amount,
        'held_units',(daily_usage->>'held_units')::bigint-released);
    UPDATE gmi.daily_product_days SET usage=daily_usage
        WHERE owner_user_id=p_owner AND day=attempt.day;
    UPDATE gmi.daily_product_attempts SET state=revised,revision=attempt.revision+1,updated_at=stamp
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    INSERT INTO gmi.daily_product_events(owner_user_id,attempt_id,revision,action,state,occurred_at)
        VALUES(p_owner,p_attempt,attempt.revision+1,action_name,revised,stamp);
    RETURN revised;
END;
$daily_completion$;
"""
