"""Admission and receipt transactions for the frozen, sequential reviewer study."""

from game_market_intel.storage.postgresql.quality_study_schema import (
    ACTIVE_POLICY,
    CONSUME_HOLD,
)

# A confirmation is returned only by the operator's committed ledger read. The
# authenticated runtime cannot dispatch by itself after claiming a reservation.
# ruff: noqa: E501
CLAIM_SQL = f"""
CREATE FUNCTION gmi.quality_study_claim(p_owner uuid,p_op uuid,p_hash text,p_confirmation uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE r gmi.quality_study_cases%ROWTYPE; due constant bigint:=236644000; stamp timestamptz; d date;
    session_id uuid; ver text; limits jsonb;
BEGIN
    IF gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
        OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Study identity unavailable'; END IF;
    session_id:=nullif(current_setting('app.password_session_id',true),'')::uuid;
    SELECT * INTO STRICT r FROM gmi.quality_study_cases WHERE owner_id=p_owner AND operation_id=p_op FOR UPDATE;
    IF r.request_hash IS DISTINCT FROM p_hash OR session_id IS NULL THEN RAISE EXCEPTION 'Study request differs'; END IF;
    IF r.reserved_at IS NOT NULL AND p_confirmation IS NULL THEN
        RETURN jsonb_build_object('state',CASE
            WHEN r.invoked_at IS NOT NULL AND r.response_id IS NULL THEN 'unknown_dispatch'
            WHEN r.deadline<=clock_timestamp() THEN 'closed'
            WHEN r.settled_at IS NOT NULL THEN 'settled' WHEN r.response_id IS NOT NULL THEN 'bound'
            WHEN r.stopped_at IS NOT NULL THEN 'closed' ELSE 'reserved' END,
            'deadline',r.deadline,'response_id',r.response_id);
    END IF;
    IF p_confirmation IS NOT NULL AND (r.confirmation IS DISTINCT FROM p_confirmation OR r.reserved_session IS DISTINCT FROM session_id)
        THEN RAISE EXCEPTION 'Study reservation confirmation differs'; END IF;
    IF r.invoked_at IS NOT NULL THEN RETURN jsonb_build_object('state','already_invoked','deadline',r.deadline); END IF;
    stamp:=clock_timestamp(); d:=(stamp AT TIME ZONE 'UTC')::date;
    IF r.stopped_at IS NOT NULL OR stamp<r.opened_at OR stamp>=r.deadline OR r.released_at IS NOT NULL
        OR EXISTS(SELECT 1 FROM gmi.quality_study_cases WHERE ordinal<r.ordinal AND actual_units IS NULL)
        OR NOT ({ACTIVE_POLICY})
        OR NOT EXISTS(SELECT 1 FROM gmi.product_queue_control WHERE singleton=1 AND accepting AND claiming)
        OR EXISTS(SELECT 1 FROM gmi.model_queue WHERE state IN ('waiting','ready','running','recovering'))
        OR EXISTS(SELECT 1 FROM gmi.product_jobs WHERE closed_at IS NULL)
        OR EXISTS(SELECT 1 FROM gmi.source_turns WHERE state IN ('waiting','running'))
    THEN RAISE EXCEPTION 'Study dispatch unavailable'; END IF;
    SELECT active_version INTO STRICT ver FROM gmi.daily_product_control WHERE singleton=1;
    limits:=gmi.read_owned_daily_product_allowance(p_owner,d,ver)->'limits';
    IF jsonb_typeof(limits->'risk_units') IS DISTINCT FROM 'number' THEN RAISE EXCEPTION 'Missing daily study budget'; END IF;
    IF p_confirmation IS NOT NULL THEN
        IF d IS DISTINCT FROM r.account_day
            OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_control c JOIN gmi.model_risk_control m USING(singleton)
                WHERE c.singleton=1 AND c.enabled AND m.enabled AND c.active_count BETWEEN 1 AND c.max_active
                AND c.max_active=m.max_active AND c.held_units BETWEEN due AND m.max_held_units AND
                (c.limit_units IS NULL OR c.held_units+c.assessed_units+c.spent_units<=c.limit_units)
                AND c.active_count+(SELECT count(*) FROM gmi.model_risk_isolations WHERE resolved_at IS NULL)<=m.max_unresolved)
            OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE owner_user_id=p_owner AND eligible AND held_units>=due
                AND active_count=1 AND (limit_units IS NULL OR spent_units+assessed_units+held_units<=limit_units))
            OR EXISTS(SELECT 1 FROM gmi.model_risk_isolations WHERE owner_user_id=p_owner AND resolved_at IS NULL)
            OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_days WHERE owner_user_id=p_owner AND day=d AND (usage->>'held_units')::bigint>=due
                AND (usage->>'held_units')::bigint+(usage->>'spent_units')::bigint+coalesce((usage->>'assessed_units')::bigint,0)
                    <=(limits->>'risk_units')::bigint)
        THEN RAISE EXCEPTION 'Study reservation no longer available'; END IF;
        UPDATE gmi.quality_study_cases SET invoked_at=stamp WHERE ordinal=r.ordinal;
        RETURN jsonb_build_object('state','dispatch','deadline',r.deadline);
    END IF;
    IF gmi.research_cost_availability(p_owner) IS DISTINCT FROM 'available' OR gmi.model_risk_availability(p_owner,due) IS DISTINCT FROM 'available'
    THEN RAISE EXCEPTION 'Study execution capacity unavailable'; END IF;
    INSERT INTO gmi.daily_product_days(owner_user_id,day,usage)
        VALUES(p_owner,d,jsonb_build_object('owner_user_id',p_owner,'window',jsonb_build_object('day',d,
            'starts_at',to_char(d,'YYYY-MM-DD')||'T00:00:00Z','resets_at',to_char(d+1,'YYYY-MM-DD')||'T00:00:00Z'),
            'paid_attempts',0,'reserved_attempts',0,'successful_reports',0,'reserved_reports',0,'held_units',0,'spent_units',0))
        ON CONFLICT DO NOTHING;
    UPDATE gmi.daily_product_days SET usage=jsonb_set(usage,'{{held_units}}',to_jsonb((usage->>'held_units')::bigint+due))
        WHERE owner_user_id=p_owner AND day=d AND (usage->>'held_units')::bigint+(usage->>'spent_units')::bigint+
            coalesce((usage->>'assessed_units')::bigint,0)+due<=(limits->>'risk_units')::bigint;
    IF NOT FOUND THEN RAISE EXCEPTION 'Study daily budget unavailable'; END IF;
    UPDATE gmi.research_cost_control SET held_units=held_units+due,active_count=active_count+1
        WHERE singleton=1 AND enabled AND active_count<max_active AND
            (limit_units IS NULL OR spent_units+held_units+assessed_units+due<=limit_units);
    IF NOT FOUND THEN RAISE EXCEPTION 'Study shared budget unavailable'; END IF;
    UPDATE gmi.research_cost_owners SET held_units=held_units+due,active_count=active_count+1
        WHERE owner_user_id=p_owner AND eligible AND active_count<max_active AND
            (limit_units IS NULL OR spent_units+held_units+assessed_units+due<=limit_units);
    IF NOT FOUND THEN RAISE EXCEPTION 'Study account budget unavailable'; END IF;
    UPDATE gmi.quality_study_cases SET reserved_at=stamp,account_day=d,reserved_session=session_id,confirmation=gen_random_uuid()
        WHERE ordinal=r.ordinal;
    RETURN jsonb_build_object('state','reserved','deadline',r.deadline,'response_id',NULL);
END;
$f$;
"""

RECEIPT_SQL = f"""
CREATE FUNCTION gmi.quality_study_receipt(p_owner uuid,p_op uuid,p_obs jsonb,p_billing jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE r gmi.quality_study_cases%ROWTYPE; due constant bigint:=236644000; amount bigint;
    rid text:=p_obs->>'response_id'; data jsonb;
BEGIN
    IF gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Study identity unavailable'; END IF;
    SELECT * INTO STRICT r FROM gmi.quality_study_cases WHERE owner_id=p_owner AND operation_id=p_op FOR UPDATE;
    IF r.invoked_at IS NULL OR jsonb_typeof(p_obs) IS DISTINCT FROM 'object' OR octet_length(p_obs::text)>1536
        OR (SELECT array_agg(k ORDER BY k COLLATE "C") FROM jsonb_object_keys(p_obs) k)
        IS DISTINCT FROM ARRAY['model','operation','request_sha256','response_id','response_sha256','status']
        OR p_obs->>'operation' IS DISTINCT FROM p_op::text OR p_obs->>'request_sha256' IS DISTINCT FROM r.request_hash
        OR p_obs->>'model' IS DISTINCT FROM 'gpt-6-luna' OR rid IS NULL OR rid !~ '^resp_[A-Za-z0-9_-]{{1,160}}$'
        OR coalesce(p_obs->>'response_sha256','') !~ '^[a-f0-9]{{64}}$'
        OR coalesce(p_obs->>'status','') NOT IN ('queued','in_progress','completed','incomplete','failed','cancelled')
        OR (r.response_id IS NOT NULL AND r.response_id<>rid)
    THEN RAISE EXCEPTION 'Study response binding differs'; END IF;
    IF p_billing IS NULL THEN
        IF r.response_id IS NOT NULL THEN RETURN false; END IF;
        UPDATE gmi.quality_study_cases SET response_id=rid WHERE ordinal=r.ordinal;
        RETURN true;
    END IF;
    IF r.response_id IS DISTINCT FROM rid OR p_obs->>'status' NOT IN ('completed','incomplete','failed','cancelled')
        OR octet_length(p_billing::text)>2048 THEN RAISE EXCEPTION 'Study terminal receipt unavailable'; END IF;
    amount:=gmi.saved_event_review_charge(p_billing);
    IF amount IS NULL OR amount>due OR (p_billing#>>'{{usage,output_tokens}}')::bigint>8192
    THEN RAISE EXCEPTION 'Study usage unavailable'; END IF;
    data:=jsonb_build_object('observation',p_obs,'billing',p_billing);
    IF r.settled_at IS NOT NULL THEN
        IF r.receipt IS DISTINCT FROM data OR r.actual_units IS DISTINCT FROM amount THEN RAISE EXCEPTION 'Study receipt conflict'; END IF;
        RETURN false;
    END IF;
    {CONSUME_HOLD}
    UPDATE gmi.quality_study_cases SET receipt=data,actual_units=amount,settled_at=clock_timestamp() WHERE ordinal=r.ordinal;
    RETURN true;
END;
$f$;
"""
