CREATE FUNCTION gmi.paired_followup_claim(p_owner uuid,p_op uuid,p_hash text,p_lineage text,p_confirmation uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE r gmi.paired_followup_cases%ROWTYPE; due bigint; stamp timestamptz; d date;
    session_id uuid; ver text; limits jsonb;
BEGIN
    IF gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
        OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Study identity unavailable'; END IF;
    session_id:=nullif(current_setting('app.password_session_id',true),'')::uuid;
    SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND operation_id=p_op FOR UPDATE;
    due:=r.due_units;
    IF p_hash IS NULL AND p_lineage IS NULL AND p_confirmation IS NULL THEN
        IF session_id IS NULL THEN RAISE EXCEPTION 'Study session unavailable'; END IF;
        RETURN jsonb_build_object('owner',r.owner_id,'deadline',r.deadline,'stopped',r.stopped_at IS NOT NULL,
            'response_bound',r.response_id IS NOT NULL,
            'lineage',(SELECT encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(p.ordinal,p.request_hash,
        p.response_id,p.receipt#>>'{observation,response_sha256}',p.parsed_sha256,p.verdict,p.next_ordinal) ORDER BY p.ordinal)::text,'[]'),'UTF8')),'hex')
        FROM gmi.paired_followup_cases p WHERE p.settled_at IS NOT NULL AND p.owner_id=p_owner AND p.ordinal<r.ordinal),
            'parents',coalesce((SELECT jsonb_agg(jsonb_build_object('ordinal',p.ordinal,'operation',p.operation_id,
                'request',p.request_hash,'response',p.response_id,'observation',p.receipt#>>'{observation,response_sha256}',
                'parsed',p.parsed_sha256,'verdict',p.verdict,'next_ordinal',p.next_ordinal) ORDER BY p.ordinal) FROM gmi.paired_followup_cases p
                WHERE p.owner_id=p_owner AND p.ordinal<r.ordinal AND p.settled_at IS NOT NULL),'[]'::jsonb));
    END IF;
    IF p_hash IS NULL OR p_hash !~ '^[a-f0-9]{64}$' OR p_lineage IS NULL OR p_lineage !~ '^[a-f0-9]{64}$'
       OR (r.ordinal=1 AND p_hash<>r.edition_hash)
       OR (r.request_hash IS NOT NULL AND (r.request_hash<>p_hash OR r.lineage<>p_lineage)) OR session_id IS NULL THEN RAISE EXCEPTION 'Study request differs'; END IF;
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
        OR (SELECT encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(p.ordinal,p.request_hash,
        p.response_id,p.receipt#>>'{observation,response_sha256}',p.parsed_sha256,p.verdict,p.next_ordinal) ORDER BY p.ordinal)::text,'[]'),'UTF8')),'hex')
        FROM gmi.paired_followup_cases p WHERE p.settled_at IS NOT NULL AND p.owner_id=p_owner AND p.ordinal<r.ordinal) IS DISTINCT FROM p_lineage
        OR (r.ordinal>1 AND (SELECT p.next_ordinal FROM gmi.paired_followup_cases p
            WHERE p.owner_id=p_owner AND p.ordinal<r.ordinal AND p.settled_at IS NOT NULL
            ORDER BY p.ordinal DESC LIMIT 1) IS DISTINCT FROM r.ordinal)
        OR EXISTS(SELECT 1 FROM gmi.paired_followup_cases p WHERE p.ordinal<r.ordinal AND p.reserved_at IS NOT NULL AND p.settled_at IS NULL)
        OR EXISTS(SELECT 1 FROM gmi.paired_followup_cases p WHERE p.ordinal>r.ordinal AND p.reserved_at IS NOT NULL)
        OR NOT (
    EXISTS(SELECT 1 FROM gmi.uniform_research_control c JOIN gmi.uniform_research_policies p USING(revision)
        WHERE c.enabled AND p.revision=38 AND p.sha256='546661cc5f5332e81ba24ea0e4b4399eb8f3340b94c057a05302ff32cbb2bc65' AND p.sha256=encode(sha256(p.content),'hex')
        AND p.policy->>'audience'='all_admitted' AND (p.policy->>'expires_at' IS NULL
        OR (p.policy->>'expires_at')::timestamptz>clock_timestamp()))
)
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
        UPDATE gmi.paired_followup_cases SET invoked_at=stamp WHERE ordinal=r.ordinal;
        RETURN jsonb_build_object('state','dispatch','deadline',r.deadline);
    END IF;
    IF (SELECT coalesce(sum(due_units),0) FROM gmi.paired_followup_cases WHERE reserved_at IS NOT NULL)+due>1959200000
    THEN RAISE EXCEPTION 'Paired trial allowance exhausted'; END IF;
    IF gmi.research_cost_availability(p_owner) IS DISTINCT FROM 'available' OR gmi.model_risk_availability(p_owner,due) IS DISTINCT FROM 'available'
    THEN RAISE EXCEPTION 'Study execution capacity unavailable'; END IF;
    INSERT INTO gmi.daily_product_days(owner_user_id,day,usage)
        VALUES(p_owner,d,jsonb_build_object('owner_user_id',p_owner,'window',jsonb_build_object('day',d,
            'starts_at',to_char(d,'YYYY-MM-DD')||'T00:00:00Z','resets_at',to_char(d+1,'YYYY-MM-DD')||'T00:00:00Z'),
            'paid_attempts',0,'reserved_attempts',0,'successful_reports',0,'reserved_reports',0,'held_units',0,'spent_units',0))
        ON CONFLICT DO NOTHING;
    UPDATE gmi.daily_product_days SET usage=jsonb_set(usage,'{held_units}',to_jsonb((usage->>'held_units')::bigint+due))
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
    UPDATE gmi.paired_followup_cases SET request_hash=p_hash,lineage=p_lineage,reserved_at=stamp,account_day=d,reserved_session=session_id,confirmation=gen_random_uuid()
        WHERE ordinal=r.ordinal;
    RETURN jsonb_build_object('state','reserved','deadline',r.deadline,'response_id',NULL);
END;
$f$;
