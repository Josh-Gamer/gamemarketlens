CREATE FUNCTION gmi.paired_report_control(p_owner uuid,p_action text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE stamp timestamptz; r gmi.paired_report_cases%ROWTYPE; amount bigint:=0; due bigint;
BEGIN
    IF p_owner IS NULL OR encode(sha256(convert_to(p_owner::text,'UTF8')),'hex')<>'e0794eb8449ac3660678f985071a6847ee03f6cdcdb9ccc29a1ca8e33bea3ffd'
        OR p_action IS NULL OR p_action NOT IN ('open','stop','read')
    THEN RAISE EXCEPTION 'Invalid quality study scope'; END IF;
    IF p_action<>'read' THEN
        PERFORM gmi.password_policy_lock();
        PERFORM pg_advisory_xact_lock(18413,14);
        PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
        PERFORM 1 FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    END IF;
    IF p_action='open' AND NOT EXISTS(SELECT 1 FROM gmi.paired_report_cases) THEN
        IF EXISTS (SELECT 1 FROM gmi.quality_study_cases WHERE stopped_at IS NULL OR
            (invoked_at IS NOT NULL AND settled_at IS NULL) OR
            (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
           OR NOT EXISTS(SELECT 1 FROM gmi.quality_study_cases)
           OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true OR NOT (
    EXISTS(SELECT 1 FROM gmi.uniform_research_control c JOIN gmi.uniform_research_policies p USING(revision)
        WHERE c.enabled AND p.revision=38 AND p.sha256='546661cc5f5332e81ba24ea0e4b4399eb8f3340b94c057a05302ff32cbb2bc65' AND p.sha256=encode(sha256(p.content),'hex')
        AND p.policy->>'audience'='all_admitted' AND (p.policy->>'expires_at' IS NULL
        OR (p.policy->>'expires_at')::timestamptz>clock_timestamp()))
)
        THEN RAISE EXCEPTION 'Quality study owner or policy unavailable'; END IF;
        stamp:=clock_timestamp();
        INSERT INTO gmi.paired_report_cases(ordinal,owner_id,operation_id,arm,purpose,language,output_cap,due_units,gate,trigger_verdict,edition_hash,opened_at,deadline)
        SELECT i,p_owner,(v->>0)::uuid,v->>1,v->>2,v->>3,(v->>4)::integer,(v->>5)::bigint,(v->>6)::smallint,v->>7,
        '07dc629bbd205b6eec97c71ff6d82c75fce609e396826b109cd302be6d9a0efc',stamp,stamp+interval '3 hours' FROM jsonb_array_elements('[["2aca6293-7740-54b4-a7bd-0768e64f5d02","shared","extraction",null,4096,233572000,null,null],["9b54b163-876c-5223-a1bf-9e2890a63911","shared","synthesis",null,6144,235108000,null,null],["7e58560d-4e1a-5d5b-bf3c-f1fd3ea7c202","shared","strategy_draft",null,16384,242788000,null,null],["618a6971-5a1d-5222-a391-28a82b14d874","baseline","strategy_review",null,8192,236644000,null,null],["9be2ff61-8078-509c-b5d8-200d11d6bdd3","baseline","language","en",32768,255076000,null,null],["203cae3f-9968-5237-90cc-eddae6199049","baseline","language","zh-CN",32768,255076000,null,null],["ebbe824d-5a11-553c-a20f-b57fef83f324","baseline","language","zh-TW",32768,255076000,null,null],["819fd23d-45ae-53d1-a6d4-3c37eda627de","candidate","content_review",null,8192,236644000,null,null],["991f14fd-be25-55fd-9c7b-5478b28538a9","candidate","content_revision",null,22528,247396000,8,"revise"],["4662bfa4-5d36-5c3b-8416-8d20a8e18ac1","candidate","content_review",null,8192,236644000,9,"patched"],["b6d86165-8773-56e4-b2a0-6667267043a6","candidate","language","en",32768,255076000,null,null],["b3a490b7-949f-5a38-a3ce-c70eeb3afa49","candidate","final_review","en",8192,236644000,null,null],["13249315-b4a6-5f17-b40c-f67f8322b28e","candidate","language_revision","en",32768,255076000,12,"revise"],["eb28e01a-d884-5cbd-9fbc-267c0843704b","candidate","final_review","en",8192,236644000,13,"patched"],["1fc2a947-60d5-5687-9f44-ecba7433ec4c","candidate","language","zh-CN",32768,255076000,null,null],["57d0fd7b-87c6-5c15-b060-e0992e22a8c9","candidate","final_review","zh-CN",8192,236644000,null,null],["abd889a3-f85d-54cb-a176-79c54458bcdd","candidate","language_revision","zh-CN",32768,255076000,16,"revise"],["45b7df7c-7bb8-5c39-93fd-969c9af0dd21","candidate","final_review","zh-CN",8192,236644000,17,"patched"],["2b026b0d-fdf0-576b-9bb3-fddead76d581","candidate","language","zh-TW",32768,255076000,null,null],["8612fcb3-ea31-5959-b6c8-eba9310e1a41","candidate","final_review","zh-TW",8192,236644000,null,null],["b77d2662-77ce-5742-9c55-ff2f6b683c35","candidate","language_revision","zh-TW",32768,255076000,20,"revise"],["ba5fbf8f-dd08-5d1a-b531-ea81515d7876","candidate","final_review","zh-TW",8192,236644000,21,"patched"]]'::jsonb) WITH ORDINALITY AS x(v,i);
    ELSIF p_action='stop' THEN
        UPDATE gmi.paired_report_cases SET stopped_at=clock_timestamp() WHERE owner_id=p_owner AND stopped_at IS NULL;
        FOR r IN SELECT * FROM gmi.paired_report_cases WHERE owner_id=p_owner AND reserved_at IS NOT NULL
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

            UPDATE gmi.paired_report_cases SET released_at=clock_timestamp() WHERE ordinal=r.ordinal;
        END LOOP;
    END IF;
    RETURN jsonb_build_object(
        'lineage',(SELECT encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(p.ordinal,p.request_hash,
        p.response_id,p.receipt#>>'{observation,response_sha256}',p.parsed_sha256,p.verdict) ORDER BY p.ordinal)::text,'[]'),'UTF8')),'hex')
        FROM gmi.paired_report_cases p WHERE p.settled_at IS NOT NULL AND p.owner_id=p_owner),'cases',coalesce((SELECT jsonb_agg(jsonb_build_object('ordinal',ordinal,'operation',operation_id,'request_sha256',request_hash,
            'purpose',purpose,'arm',arm,'language',language,'reserve',due_units,'verdict',verdict,'parsed_sha256',parsed_sha256,'lineage',lineage,'opened_at',opened_at,'deadline',deadline,'stopped_at',stopped_at,'reserved_at',reserved_at,
            'account_day',account_day,'invoked_at',invoked_at,'released_at',released_at,'response_id',response_id,
            'receipt',receipt,'actual_units',actual_units,'settled_at',settled_at,
            'confirmation',CASE WHEN p_action='read' AND invoked_at IS NULL AND stopped_at IS NULL AND deadline>clock_timestamp()
                THEN confirmation END) ORDER BY ordinal) FROM gmi.paired_report_cases WHERE owner_id=p_owner),'[]'::jsonb),
        'account',(SELECT jsonb_build_array(held_units,spent_units,assessed_units,active_count) FROM gmi.research_cost_owners WHERE owner_user_id=p_owner),
        'shared',(SELECT jsonb_build_array(held_units,spent_units,assessed_units,active_count) FROM gmi.research_cost_control WHERE singleton=1),
        'days',(SELECT coalesce(jsonb_object_agg(day::text,usage-'owner_user_id'),'{}'::jsonb)
            FROM gmi.daily_product_days WHERE owner_user_id=p_owner AND (day=(now() AT TIME ZONE 'UTC')::date
            OR day IN (SELECT account_day FROM gmi.paired_report_cases WHERE owner_id=p_owner AND account_day IS NOT NULL))));
END;
$f$;
