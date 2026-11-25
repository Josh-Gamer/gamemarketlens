CREATE FUNCTION gmi.price_refresh_eligible(who uuid) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path = pg_catalog,gmi,pg_temp AS $eligible$
DECLARE
    today date := (clock_timestamp() AT TIME ZONE 'UTC')::date;
    limits jsonb;
BEGIN
    IF who IS NULL OR who IS DISTINCT FROM nullif(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(who) IS DISTINCT FROM true THEN RETURN false; END IF;
    SELECT gmi.read_owned_daily_product_allowance(who,today,c.active_version)->'limits' INTO limits
        FROM gmi.daily_product_control c WHERE singleton=1;
    IF jsonb_typeof(limits->'risk_units') IS DISTINCT FROM 'number' THEN RETURN false; END IF;
    RETURN EXISTS (SELECT FROM gmi.users u WHERE u.user_id=who AND u.status='active' AND u.deleted_at IS NULL)
       AND EXISTS (SELECT FROM gmi.private_research_members m WHERE m.owner_user_id=who
                   AND gmi.private_research_member(who,m.trial_id))
       AND EXISTS (SELECT FROM gmi.uniform_research_control c JOIN gmi.uniform_research_policies p USING(revision)
                   WHERE c.singleton=1 AND c.enabled AND p.sha256=encode(sha256(p.content),'hex')
                     AND p.policy->>'audience'='all_admitted'
                     AND (p.policy->>'expires_at' IS NULL OR (p.policy->>'expires_at')::timestamptz>clock_timestamp()))
       AND EXISTS (SELECT FROM gmi.product_queue_control WHERE singleton=1 AND accepting AND claiming)
       AND EXISTS (SELECT FROM gmi.research_cost_control c WHERE c.singleton=1 AND c.enabled
                   AND (c.limit_units IS NULL OR c.held_units+c.spent_units+c.assessed_units<=c.limit_units))
       AND EXISTS (SELECT FROM gmi.research_cost_owners o WHERE o.owner_user_id=who AND o.eligible
                   AND (o.limit_units IS NULL OR o.held_units+o.spent_units+o.assessed_units<=o.limit_units))
       AND NOT EXISTS (SELECT FROM gmi.daily_product_days d WHERE d.owner_user_id=who AND d.day=today
                   AND (d.usage->>'spent_units')::bigint+(d.usage->>'held_units')::bigint+
                       coalesce((d.usage->>'assessed_units')::bigint,0)>(limits->>'risk_units')::bigint);
END;
$eligible$;
REVOKE ALL ON FUNCTION gmi.price_refresh_eligible(uuid) FROM PUBLIC;
