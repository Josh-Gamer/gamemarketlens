CREATE FUNCTION gmi.paired_followup_control(p_owner uuid,p_action text,p_root text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE stamp timestamptz; r gmi.paired_followup_cases%ROWTYPE; amount bigint:=0; due bigint;
BEGIN
    IF p_owner IS NULL OR encode(sha256(convert_to(p_owner::text,'UTF8')),'hex')<>'e0794eb8449ac3660678f985071a6847ee03f6cdcdb9ccc29a1ca8e33bea3ffd'
        OR p_action IS NULL OR p_action NOT IN ('open','stop','read')
    THEN RAISE EXCEPTION 'Invalid quality study scope'; END IF;
    IF (p_action='open' AND (p_root IS NULL OR p_root !~ '^[0-9a-f]{64}$')) OR
        (p_action<>'open' AND p_root IS NOT NULL) THEN RAISE EXCEPTION 'Invalid follow-up root'; END IF;
    IF p_action<>'read' THEN
        PERFORM gmi.password_policy_lock();
        PERFORM pg_advisory_xact_lock(18413,14);
        PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
        PERFORM 1 FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    END IF;
    IF p_action='open' AND NOT EXISTS(SELECT 1 FROM gmi.paired_followup_cases) THEN
        IF (SELECT gmi.paired_report_control(p_owner,'read')->>'lineage') IS DISTINCT FROM '18bb245b4c6078c0835526350e689067f8a7811262d70c222d5c2644ca8ae387'
           OR (SELECT count(*) FROM gmi.paired_report_cases WHERE owner_id=p_owner AND stopped_at IS NOT NULL)<>22
           OR EXISTS(SELECT 1 FROM gmi.paired_report_cases WHERE owner_id<>p_owner OR stopped_at IS NULL OR
               (invoked_at IS NOT NULL AND settled_at IS NULL) OR
               (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
           OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true OR NOT (
    EXISTS(SELECT 1 FROM gmi.uniform_research_control c JOIN gmi.uniform_research_policies p USING(revision)
        WHERE c.enabled AND p.revision=38 AND p.sha256='546661cc5f5332e81ba24ea0e4b4399eb8f3340b94c057a05302ff32cbb2bc65' AND p.sha256=encode(sha256(p.content),'hex')
        AND p.policy->>'audience'='all_admitted' AND (p.policy->>'expires_at' IS NULL
        OR (p.policy->>'expires_at')::timestamptz>clock_timestamp()))
)
        THEN RAISE EXCEPTION 'Quality study owner or policy unavailable'; END IF;
        stamp:=clock_timestamp();
        INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,output_cap,due_units,edition_hash,opened_at,deadline)
        SELECT i,p_owner,(v->>0)::uuid,'candidate',v->>1,v->>2,(v->>3)::integer,(v->>4)::bigint,
            p_root,stamp,stamp+interval '3 hours' FROM jsonb_array_elements('[["eefe2674-f283-5cf5-a1aa-4aae5b1908ee","content_revision",null,22528,247396000],["5783dc97-4a28-57f0-bd4a-13b8a6c88eb3","content_review",null,8192,236644000],["97d8cc56-5b78-5626-9978-5da3e0539a20","language","en",32768,255076000],["26308664-43db-5685-ac89-03ca316171c8","final_review","en",8192,236644000],["a3c8d6b1-6069-5b2e-9cfb-66def3015a60","language","zh-CN",32768,255076000],["00905915-73c7-5016-9294-02a31e3dec45","final_review","zh-CN",8192,236644000],["fbeae14e-7ee1-59d8-b784-22922cd0a3b9","language","zh-TW",32768,255076000],["7bf1ee38-a63a-5e2d-8f22-f39de648f67d","final_review","zh-TW",8192,236644000]]'::jsonb) WITH ORDINALITY AS x(v,i);
    ELSIF p_action='open' AND EXISTS(SELECT 1 FROM gmi.paired_followup_cases WHERE owner_id<>p_owner OR edition_hash<>p_root OR stopped_at IS NOT NULL) THEN
        RAISE EXCEPTION 'Follow-up already registered or stopped';
    ELSIF p_action='stop' THEN
        UPDATE gmi.paired_followup_cases SET stopped_at=clock_timestamp() WHERE owner_id=p_owner AND stopped_at IS NULL;
        FOR r IN SELECT * FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND reserved_at IS NOT NULL
                AND invoked_at IS NULL AND released_at IS NULL FOR UPDATE LOOP
            due:=r.due_units;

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

            UPDATE gmi.paired_followup_cases SET released_at=clock_timestamp() WHERE ordinal=r.ordinal;
        END LOOP;
    END IF;
    RETURN jsonb_build_object(
        'lineage',(SELECT encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(p.ordinal,p.request_hash,
        p.response_id,p.receipt#>>'{observation,response_sha256}',p.parsed_sha256,p.verdict,p.next_ordinal) ORDER BY p.ordinal)::text,'[]'),'UTF8')),'hex')
        FROM gmi.paired_followup_cases p WHERE p.settled_at IS NOT NULL AND p.owner_id=p_owner),'cases',coalesce((SELECT jsonb_agg(jsonb_build_object('ordinal',ordinal,'operation',operation_id,'request_sha256',request_hash,
            'root',edition_hash,'next_ordinal',next_ordinal,'purpose',purpose,'arm',arm,'language',language,'reserve',due_units,'verdict',verdict,'parsed_sha256',parsed_sha256,'lineage',lineage,'opened_at',opened_at,'deadline',deadline,'stopped_at',stopped_at,'reserved_at',reserved_at,
            'account_day',account_day,'invoked_at',invoked_at,'released_at',released_at,'response_id',response_id,
            'receipt',receipt,'actual_units',actual_units,'settled_at',settled_at,
            'confirmation',CASE WHEN p_action='read' AND invoked_at IS NULL AND stopped_at IS NULL AND deadline>clock_timestamp()
                THEN confirmation END) ORDER BY ordinal) FROM gmi.paired_followup_cases WHERE owner_id=p_owner),'[]'::jsonb),
        'account',(SELECT jsonb_build_array(held_units,spent_units,assessed_units,active_count) FROM gmi.research_cost_owners WHERE owner_user_id=p_owner),
        'shared',(SELECT jsonb_build_array(held_units,spent_units,assessed_units,active_count) FROM gmi.research_cost_control WHERE singleton=1),
        'days',(SELECT coalesce(jsonb_object_agg(day::text,usage-'owner_user_id'),'{}'::jsonb)
            FROM gmi.daily_product_days WHERE owner_user_id=p_owner AND (day=(now() AT TIME ZONE 'UTC')::date
            OR day IN (SELECT account_day FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND account_day IS NOT NULL))));
END;
$f$;
