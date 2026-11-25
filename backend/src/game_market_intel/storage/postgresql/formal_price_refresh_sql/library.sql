-- One private library command. Preview/reopen perform no writes; only an explicit
-- request can create an operation. Bind browser retries to the original offer.
CREATE FUNCTION gmi.price_refresh_library(who uuid, baseline text, chosen text, intent text, key_id uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog,gmi,pg_temp AS $library$
DECLARE
    origin jsonb;
    item gmi.price_refresh_allowance%ROWTYPE;
    projection jsonb;
    history jsonb;
    selected jsonb;
    availability text := 'unavailable';
    retry_at timestamptz;
    offer uuid;
    earlier_offer uuid;
    period bigint;
    offer_seed text;
    claim_id uuid;
    claim_key uuid;
BEGIN
    IF who IS NULL OR who IS DISTINCT FROM nullif(current_setting('app.current_user_id',true),'')::uuid
       OR baseline IS NULL OR chosen IS NULL OR chosen NOT IN ('analysis','chart')
       OR intent IS NULL OR intent NOT IN ('status','request','open')
       OR (intent='status') IS DISTINCT FROM (key_id IS NULL)
       OR gmi.password_saved_read_guard(who) IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'Price library selection unavailable';
    END IF;
    IF intent='request' THEN
        IF gmi.password_business_guard(who) IS DISTINCT FROM true THEN
            RAISE EXCEPTION 'Price library request unavailable';
        END IF;
        -- Same order as the existing start, cancel and dispatch code.
        PERFORM user_id FROM gmi.users WHERE user_id=who AND status='active' AND deleted_at IS NULL FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'Price library account unavailable'; END IF;
    END IF;

    SELECT a.* INTO item FROM gmi.price_refresh_allowance a
      WHERE a.owner_id=who AND a.report_id=baseline AND a.permitted_scope=chosen
        AND a.op=key_id AND NOT a.withdrawn AND a.keep_until>clock_timestamp();
    IF NOT FOUND AND intent='open' THEN
        RETURN jsonb_build_object('refresh',NULL,'availability','unavailable','retry_at',NULL,
                                  'offer',NULL,'versions','[]'::jsonb);
    END IF;
    IF gmi.price_refresh_eligible(who) IS true THEN
        origin := gmi.price_refresh_origin(who,baseline,chosen);
    END IF;
    IF origin IS NOT NULL THEN
        period := floor(extract(epoch FROM clock_timestamp()) / 900)::bigint;
        offer_seed := concat_ws('|','gml-d-price-v1',who,baseline,chosen,origin->>'original',origin->>'run',origin->>'analysis');
        offer := substr(encode(sha256(convert_to(offer_seed || '|' || period,'UTF8')),'hex'),1,32)::uuid;
        earlier_offer := substr(encode(sha256(convert_to(offer_seed || '|' || (period-1),'UTF8')),'hex'),1,32)::uuid;
        SELECT q.outcome,q.retry_at INTO availability,retry_at
          FROM gmi.price_refresh_quota(who,offer,'check',NULL) q;
        IF availability IN ('reserved','dispatched') THEN
            -- There is already an operation from this preview. Reopen by identifier.
            availability := 'limited';
            SELECT c.available_at INTO retry_at FROM gmi.price_refresh_capacity c
                WHERE c.owner_id=who AND c.operation=offer;
        END IF;
    END IF;
    IF intent='request' AND item.op IS NULL THEN
        IF origin IS NULL OR (key_id IS DISTINCT FROM offer AND key_id IS DISTINCT FROM earlier_offer) THEN
            availability := 'offer_expired';
            offer := NULL;
        ELSE
            -- A double-click across two preview windows must find the earlier request.
            SELECT a.* INTO item FROM gmi.price_refresh_allowance a JOIN gmi.price_refresh_capacity c
              ON c.operation=a.op AND c.owner_id=a.owner_id
              WHERE a.owner_id=who AND a.report_id=baseline AND a.permitted_scope=chosen
                AND a.formal AND NOT a.withdrawn AND a.keep_until>clock_timestamp()
                AND c.available_at>clock_timestamp() AND c.dispatched_at IS NULL;
            IF item.op IS NULL THEN
                SELECT q.outcome,q.retry_at INTO availability,retry_at
                    FROM gmi.price_refresh_quota(who,key_id,'reserve',(origin#>>'{use,expires_at}')::timestamptz) q;
                IF availability='reserved' THEN
                    INSERT INTO gmi.price_refresh_allowance(op,owner_id,report_id,base_hash,run_id,analysis_hash,
                        old_history,subject,permitted_scope,request_data,use_data,valid_until,keep_until,formal)
                    VALUES(key_id,who,baseline,origin->>'original',(origin->>'run')::uuid,origin->>'analysis',
                        origin->>'old_history',origin->>'subject',chosen,origin->'request',origin->'use',
                        (origin#>>'{use,expires_at}')::timestamptz,(origin#>>'{use,retention_until}')::timestamptz,true)
                    RETURNING * INTO item;
                END IF;
            END IF;
        END IF;
    END IF;
    IF intent='request' AND item.op IS NOT NULL THEN
        SELECT p.request_key INTO claim_key FROM gmi.price_refresh p WHERE p.op=item.op AND p.owner_id=who;
        IF NOT FOUND THEN
            INSERT INTO gmi.price_refresh(owner_id,report_id,base_hash,run_id,analysis_hash,old_history,op,scope,subject,
                request_data,use_data,valid_until,keep_until)
            VALUES(who,baseline,item.base_hash,item.run_id,item.analysis_hash,item.old_history,item.op,chosen,item.subject,
                item.request_data,item.use_data,item.valid_until,item.keep_until);
        END IF;
        IF claim_key IS NULL THEN PERFORM gmi.price_refresh_command(who,item.op,'start',item.op,NULL,NULL,NULL); END IF;
    END IF;

    -- List only versions still readable by the caller. Normalized content is loaded for one version at a time.
    SELECT coalesce(jsonb_agg(jsonb_build_object('operation',h.op,'observed_at',h.observed_at)
               ORDER BY h.observed_at DESC,h.op DESC),'[]'::jsonb) INTO history
      FROM (
        SELECT candidates.op,candidates.observed_at FROM (
            SELECT p.op,(a.request_data->>'window_end')::timestamptz AS observed_at,p.state,
                   row_number() OVER (PARTITION BY (p.state='saved')
                       ORDER BY (a.request_data->>'window_end')::timestamptz DESC,p.op DESC) AS recency
            FROM gmi.price_refresh p JOIN gmi.price_refresh_allowance a USING(op,owner_id,report_id)
            JOIN gmi.automatic_report_artifacts original ON original.owner_user_id=who AND original.report_id=baseline
                 AND original.artifact_kind='json' AND original.sha256=p.base_hash
            JOIN gmi.automatic_reports r ON r.owner_user_id=who AND r.report_id=baseline
            JOIN gmi.strategy_attempts s ON s.owner_user_id=who AND s.report_id=baseline AND s.run_id=p.run_id
            JOIN gmi.competition_collection_artifacts b ON b.owner_user_id=who AND b.run_id=p.run_id
            WHERE p.owner_id=who AND p.report_id=baseline AND r.lifecycle_state='active' AND p.scope=chosen
              AND NOT p.revoked AND NOT a.withdrawn AND least(p.keep_until,a.keep_until)>clock_timestamp()
              AND s.state='completed' AND s.artifact_sha256=p.analysis_hash
              AND (b.retention_until IS NULL OR b.retention_until>clock_timestamp())
              AND p.state<>'retired'
        ) candidates
        -- A series of expired attempts must not hide the owner's saved versions.
        WHERE (state='saved' AND recency<=8) OR (state<>'saved' AND recency=1)
        ORDER BY observed_at DESC,op DESC LIMIT 9
      ) h;
    claim_id := coalesce(item.op,CASE WHEN intent='status' THEN (history#>>'{0,operation}')::uuid END);
    IF claim_id IS NOT NULL THEN
        projection := gmi.price_refresh_read(who,claim_id);
        selected := jsonb_build_object('operation',claim_id,'scope',chosen,'state',
            CASE WHEN projection->>'state'='waiting' AND (projection->>'valid_until')::timestamptz<=clock_timestamp()
                THEN 'expired' ELSE projection->>'state' END,'original',projection->>'base_hash',
            'snapshot',projection->>'snapshot_hash','version',projection->>'result_hash');
    END IF;
    IF availability IN ('reserved','dispatched') THEN
        availability := 'limited';
        SELECT c.available_at INTO retry_at FROM gmi.price_refresh_capacity c
            WHERE c.owner_id=who AND c.operation=claim_id;
    END IF;
    RETURN jsonb_build_object('refresh',selected,'availability',availability,'retry_at',retry_at,
        'offer',CASE WHEN availability='eligible' THEN offer END,'versions',history);
END;
$library$;
REVOKE ALL ON FUNCTION gmi.price_refresh_library(uuid,text,text,text,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.price_refresh_library(uuid,text,text,text,uuid) TO gmi_authenticated_runtime;
