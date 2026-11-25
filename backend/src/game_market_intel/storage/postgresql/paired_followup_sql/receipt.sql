CREATE FUNCTION gmi.paired_followup_receipt(p_owner uuid,p_op uuid,p_obs jsonb,p_billing jsonb,p_verdict text,p_parsed text,p_next smallint) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE r gmi.paired_followup_cases%ROWTYPE; due bigint; amount bigint;
    rid text:=p_obs->>'response_id'; data jsonb;
BEGIN
    IF gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Study identity unavailable'; END IF;
    SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND operation_id=p_op FOR UPDATE;
    due:=r.due_units;
    IF r.invoked_at IS NULL OR jsonb_typeof(p_obs) IS DISTINCT FROM 'object' OR octet_length(p_obs::text)>1536
        OR (SELECT array_agg(k ORDER BY k COLLATE "C") FROM jsonb_object_keys(p_obs) k)
        IS DISTINCT FROM ARRAY['model','operation','request_sha256','response_id','response_sha256','status']
        OR p_obs->>'operation' IS DISTINCT FROM p_op::text OR p_obs->>'request_sha256' IS DISTINCT FROM r.request_hash
        OR p_obs->>'model' IS DISTINCT FROM 'gpt-6-luna' OR rid IS NULL OR rid !~ '^resp_[A-Za-z0-9_-]{1,160}$'
        OR coalesce(p_obs->>'response_sha256','') !~ '^[a-f0-9]{64}$'
        OR coalesce(p_obs->>'status','') NOT IN ('queued','in_progress','completed','incomplete','failed','cancelled')
        OR (r.response_id IS NOT NULL AND r.response_id<>rid)
        OR EXISTS(SELECT 1 FROM gmi.paired_report_cases WHERE response_id=rid)
        OR EXISTS(SELECT 1 FROM gmi.quality_study_cases WHERE response_id=rid)
    THEN RAISE EXCEPTION 'Study response binding differs'; END IF;
    IF p_billing IS NULL THEN
        IF p_verdict IS NOT NULL OR p_parsed IS NOT NULL OR p_next IS NOT NULL THEN RAISE EXCEPTION 'Premature analysis'; END IF;
        IF r.response_id IS NOT NULL THEN RETURN false; END IF;
        UPDATE gmi.paired_followup_cases SET response_id=rid WHERE ordinal=r.ordinal;
        RETURN true;
    END IF;
    IF r.response_id IS DISTINCT FROM rid OR p_obs->>'status' NOT IN ('completed','incomplete','failed','cancelled')
        OR octet_length(p_billing::text)>2048 THEN RAISE EXCEPTION 'Study terminal receipt unavailable'; END IF;
    IF p_verdict IS NULL OR p_verdict NOT IN ('invalid','usable') OR p_parsed IS NULL OR p_parsed !~ '^[a-f0-9]{64}$'
        OR (p_obs->>'status'<>'completed' AND p_verdict<>'invalid')
        OR (p_verdict='invalid' AND p_next IS NOT NULL)
        OR (p_verdict='usable' AND p_next IS NULL AND r.ordinal NOT IN (2,8))
        OR (p_verdict='usable' AND p_next IS NOT NULL AND NOT (
            (r.ordinal=1 AND p_next=2) OR (r.ordinal=2 AND p_next IN (3,4))
            OR (r.ordinal=3 AND p_next=4) OR (r.ordinal=4 AND p_next IN (5,6))
            OR (r.ordinal=5 AND p_next=6) OR (r.ordinal=6 AND p_next IN (7,8))
            OR (r.ordinal=7 AND p_next=8)))
    THEN RAISE EXCEPTION 'Invalid continuation branch'; END IF;
    amount:=gmi.paired_report_charge(p_billing,r.output_cap);
    IF amount IS NULL OR amount>due OR (p_billing#>>'{usage,output_tokens}')::bigint>r.output_cap
    THEN RAISE EXCEPTION 'Study usage unavailable'; END IF;
    data:=jsonb_build_object('observation',p_obs,'billing',p_billing);
    IF r.settled_at IS NOT NULL THEN
        IF r.next_ordinal IS DISTINCT FROM p_next OR r.verdict IS DISTINCT FROM p_verdict OR r.parsed_sha256 IS DISTINCT FROM p_parsed OR r.receipt IS DISTINCT FROM data OR r.actual_units IS DISTINCT FROM amount THEN RAISE EXCEPTION 'Study receipt conflict'; END IF;
        RETURN false;
    END IF;

    UPDATE gmi.research_cost_control SET held_units=held_units-due,active_count=active_count-1,spent_units=spent_units+amount
        WHERE singleton=1 AND held_units>=due AND active_count>0;
    IF NOT FOUND THEN RAISE EXCEPTION 'Missing shared study reservation'; END IF;
    UPDATE gmi.research_cost_owners SET held_units=held_units-due,active_count=active_count-1,spent_units=spent_units+amount
        WHERE owner_user_id=p_owner AND held_units>=due AND active_count>0;
    IF NOT FOUND THEN RAISE EXCEPTION 'Missing account study reservation'; END IF;
    UPDATE gmi.daily_product_days SET usage=jsonb_set(jsonb_set(usage,'{held_units}',to_jsonb((usage->>'held_units')::bigint-due)),
        '{spent_units}',to_jsonb((usage->>'spent_units')::bigint+amount))
        WHERE owner_user_id=p_owner AND day=r.account_day AND (usage->>'held_units')::bigint>=due
        AND jsonb_typeof(usage->'spent_units')='number';
    IF NOT FOUND THEN RAISE EXCEPTION 'Missing daily study reservation'; END IF;

    UPDATE gmi.paired_followup_cases SET next_ordinal=p_next,verdict=p_verdict,parsed_sha256=p_parsed,receipt=data,actual_units=amount,settled_at=clock_timestamp() WHERE ordinal=r.ordinal;
    RETURN true;
END;
$f$;
