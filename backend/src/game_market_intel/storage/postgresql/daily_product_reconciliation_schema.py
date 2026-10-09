"""Attach independently retained late evidence to a fenced product journal.

Only existing bound observations and verified cost-recovery receipts are inputs.
No caller-supplied amount, dispatch timestamp, publication or provider IO.
"""
# Keep reviewed PostgreSQL literals exact.
# ruff: noqa: E501

SIGNATURE = "reconcile_daily_product(text,uuid,text)"

RECONCILE = """
CREATE FUNCTION gmi.reconcile_daily_product(p_kind text,p_operation uuid,p_stage text)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $daily_late$
DECLARE execution gmi.model_executions%ROWTYPE; receipt gmi.model_cost_recoveries%ROWTYPE;
    attempt gmi.daily_product_attempts%ROWTYPE; candidate record;
    charge jsonb; revised jsonb; stages jsonb; daily_usage jsonb; needle jsonb;
    stamp timestamptz; matches integer:=0; selected integer:=-1; i integer;
    paid_before boolean; released bigint:=0; amount bigint:=0; action_name text;
BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO execution FROM gmi.model_executions
        WHERE kind=p_kind AND operation_id=p_operation AND stage=p_stage;
    -- Historical operations without a daily-product claim remain historical.
    IF execution.operation_id IS NULL THEN RETURN false; END IF;
    SELECT * INTO receipt FROM gmi.model_cost_recoveries
        WHERE kind=p_kind AND operation_id=p_operation AND stage=p_stage;
    IF execution.observation IS NULL AND receipt.operation_id IS NULL THEN RETURN false; END IF;
    PERFORM user_id FROM gmi.users WHERE user_id=execution.owner_user_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Late product owner unavailable.'; END IF;
    needle:=jsonb_build_object('stages',jsonb_build_array(jsonb_build_object(
        'execution',jsonb_build_object('kind',p_kind,'request',execution.binding))));
    FOR candidate IN SELECT a.attempt_id FROM gmi.daily_product_attempts a
        WHERE a.owner_user_id=execution.owner_user_id AND a.state @> needle
        ORDER BY a.attempt_id LIMIT 2
    LOOP
        matches:=matches+1;
        SELECT * INTO attempt FROM gmi.daily_product_attempts
            WHERE owner_user_id=execution.owner_user_id AND attempt_id=candidate.attempt_id
            FOR UPDATE;
    END LOOP;
    IF matches=0 THEN RETURN false; END IF;
    IF matches<>1 THEN RAISE EXCEPTION 'Ambiguous late product binding.'; END IF;
    -- Ordinary workers own open execution. Expiry calls this again after fencing.
    IF attempt.state->>'closed_at' IS NULL THEN RETURN false; END IF;
    stages:=attempt.state->'stages'; paid_before:=false;
    FOR i IN 0..jsonb_array_length(stages)-1 LOOP
        charge:=stages->i;
        IF charge->>'dispatched_at' IS NOT NULL OR charge->>'late_invocation_observed_at' IS NOT NULL
        THEN paid_before:=true; END IF;
        IF charge#>>'{execution,kind}'=p_kind
           AND charge#>'{execution,request}'=execution.binding
        THEN
            IF selected<>-1 THEN RAISE EXCEPTION 'Duplicate late product stage.'; END IF;
            selected:=i;
        END IF;
    END LOOP;
    IF selected<0 THEN RAISE EXCEPTION 'Late product stage unavailable.'; END IF;
    charge:=stages->selected;
    IF charge->>'state' NOT IN ('unconfirmed','uncertain','settled')
       OR charge->>'claimed_at' IS NULL
       OR (charge->>'claimed_at')::timestamptz<(execution.created_at)
       OR (charge->>'claimed_at')::timestamptz>(attempt.state->>'closed_at')::timestamptz
    THEN RAISE EXCEPTION 'Late product claim unavailable.'; END IF;
    IF receipt.operation_id IS NOT NULL AND (
        receipt.owner_user_id<>attempt.owner_user_id
        OR receipt.evidence->>'request_sha256' IS DISTINCT FROM execution.binding->>'request_sha256'
        OR receipt.evidence->'policy' IS DISTINCT FROM charge->'cost_policy'
        OR receipt.evidence->>'model' IS DISTINCT FROM execution.binding->>'model'
        OR receipt.settled_usd_nano>(charge->>'reserved_units')::bigint
        OR (execution.response_id IS NOT NULL AND execution.response_id<>receipt.response_id))
    THEN RAISE EXCEPTION 'Late product settlement differs from its claim.'; END IF;
    IF charge->>'state'='settled' THEN
        IF receipt.operation_id IS NOT NULL
           AND (charge->>'actual_units')::bigint<>receipt.settled_usd_nano
        THEN RAISE EXCEPTION 'Late product settlement changed.'; END IF;
        RETURN false;
    END IF;
    IF attempt.state->>'result' IS NOT NULL
    THEN RAISE EXCEPTION 'Late product cannot reopen publication.'; END IF;
    stamp:=clock_timestamp(); action_name:='late';
    IF charge->>'state'='unconfirmed' THEN
        IF charge->>'dispatched_at' IS NOT NULL OR charge->>'late_invocation_observed_at' IS NOT NULL
        THEN RAISE EXCEPTION 'Late product invocation changed.'; END IF;
        charge:=charge || jsonb_build_object(
            'state','uncertain','late_invocation_observed_at',stamp);
    ELSIF receipt.operation_id IS NULL THEN
        RETURN false;
    END IF;
    IF receipt.operation_id IS NOT NULL THEN
        -- The immutable global receipt retains actual recovery time and proof.
        -- This separate timestamp is when that receipt reaches the daily ledger.
        amount:=receipt.settled_usd_nano; released:=(charge->>'reserved_units')::bigint;
        charge:=charge || jsonb_build_object('state','settled','actual_units',amount,
            'settled_at',stamp,'reconciled_at',stamp);
        action_name:='reconcile';
    END IF;
    stages:=jsonb_set(stages,ARRAY[selected::text],charge,false);
    revised:=jsonb_set(attempt.state,'{stages}',stages,false);
    SELECT d.usage INTO daily_usage FROM gmi.daily_product_days d
        WHERE d.owner_user_id=attempt.owner_user_id AND d.day=attempt.day FOR UPDATE;
    IF daily_usage IS NULL OR (daily_usage->>'held_units')::bigint<released
    THEN RAISE EXCEPTION 'Late product accounting unavailable.'; END IF;
    daily_usage:=daily_usage || jsonb_build_object(
        'paid_attempts',(daily_usage->>'paid_attempts')::bigint+CASE WHEN paid_before THEN 0 ELSE 1 END,
        'spent_units',(daily_usage->>'spent_units')::bigint+amount,
        'held_units',(daily_usage->>'held_units')::bigint-released);
    UPDATE gmi.daily_product_days SET usage=daily_usage
        WHERE owner_user_id=attempt.owner_user_id AND day=attempt.day;
    UPDATE gmi.daily_product_attempts SET state=revised,revision=attempt.revision+1,updated_at=stamp
        WHERE owner_user_id=attempt.owner_user_id AND attempt_id=attempt.attempt_id;
    INSERT INTO gmi.daily_product_events(owner_user_id,attempt_id,revision,action,state,occurred_at)
        VALUES(attempt.owner_user_id,attempt.attempt_id,attempt.revision+1,action_name,revised,stamp);
    RETURN true;
END;
$daily_late$;
"""
