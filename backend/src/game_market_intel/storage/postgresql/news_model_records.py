"""Inactive C model input recapture from known, permission-filtered custody.

The caller owns the existing execution locks. This function reconstructs every
permitted record, without source IO, input substitution or a model/fee permit.
"""

# Fixed successor SQL; installed only by the isolated candidate verifier.
# ruff: noqa: E501
SIGNATURE = "require_news_model_input(uuid,uuid,integer)"
REQUIRE = """
CREATE FUNCTION gmi.require_news_model_input(p_owner uuid,p_attempt uuid,p_seconds integer)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_model_input$
DECLARE journal gmi.news_collection_runs%ROWTYPE; saved gmi.news_collection_projections%ROWTYPE;
    source jsonb; receipt jsonb; projection jsonb; item jsonb; permission jsonb;
    records jsonb:='[]'::jsonb; value jsonb; stamp timestamptz; source_ordinal integer:=0;
BEGIN
    IF p_seconds IS NULL OR p_seconds NOT IN(300,630)
       OR gmi.require_product_job_model_phase(p_owner,p_attempt,'news') IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'News model phase unavailable.'; END IF;
    SELECT * INTO journal FROM gmi.news_collection_runs
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    IF journal.run_id IS NULL OR journal.state IS DISTINCT FROM 'known'
       OR journal.closed_at IS NULL
       OR gmi.require_known_news_binding(p_owner,p_attempt,journal.run_id,journal.binding_content) IS DISTINCT FROM true
       OR journal.binding->'plan' IS NULL OR journal.binding->'plan'='null'::jsonb
    THEN RAISE EXCEPTION 'News model known source custody unavailable.'; END IF;
    stamp:=clock_timestamp();
    IF journal.updated_at>stamp
       OR gmi.news_plan_deadline(journal.binding->'plan')<stamp+make_interval(secs=>p_seconds)
    THEN RAISE EXCEPTION 'News model remaining time unavailable.'; END IF;
    IF jsonb_array_length(journal.collection_receipts)<>jsonb_array_length(journal.binding#>'{plan,sources}')
       OR (SELECT count(*) FROM gmi.news_collection_projections WHERE owner_user_id=p_owner AND run_id=journal.run_id)
            <>(SELECT count(*) FROM jsonb_array_elements(journal.collection_receipts) r WHERE r#>>'{outcome,kind}'='projection')
    THEN RAISE EXCEPTION 'News model projection inventory differs.'; END IF;
    FOR source IN SELECT s FROM jsonb_array_elements(journal.binding#>'{plan,sources}') s LOOP
        receipt:=journal.collection_receipts->source_ordinal;
        IF receipt->>'source_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(source,0)),'hex')
           OR receipt->>'state' NOT IN('settled','released')
           OR receipt->'outcome' IS NULL OR receipt->'outcome'='null'::jsonb
        THEN RAISE EXCEPTION 'News model source receipt unavailable.'; END IF;
        IF receipt#>>'{outcome,kind}'<>'projection' THEN
            -- Only previously classified ordinary failures and queue omissions
            -- may be omitted. Unknown observations and safety failures cannot.
            IF NOT (
                (receipt#>>'{outcome,kind}'='ordinary_failure' AND receipt->>'state'='settled'
                 AND receipt#>>'{outcome,reason}' IN('news_timeout','news_rate_limited','news_unavailable','news_upstream','news_response_invalid'))
                OR (receipt#>>'{outcome,kind}'='transport_failure' AND receipt->>'state'='settled'
                 AND receipt->'observation'='null'::jsonb AND receipt->'spent_usd_nano'='0'::jsonb
                 AND source->>'source_charge'='explicitly-included-no-incremental-charge'
                 AND receipt#>>'{outcome,reason}' IN('news_timeout','news_upstream'))
                OR (receipt#>>'{outcome,kind}'='queue_omission' AND receipt->>'state'='released'
                 AND receipt#>>'{outcome,reason}' IN('source_queue_busy','source_wait_expired'))
            ) THEN RAISE EXCEPTION 'News model source omission unavailable.'; END IF;
            source_ordinal:=source_ordinal+1;
            CONTINUE;
        END IF;
        SELECT * INTO saved FROM gmi.news_collection_projections
            WHERE owner_user_id=p_owner AND run_id=journal.run_id
                AND news_collection_projections.source_index=source_ordinal;
        IF saved.run_id IS NULL OR saved.sha256 IS DISTINCT FROM encode(sha256(saved.content),'hex')
           OR saved.snapshot_sha256 IS DISTINCT FROM receipt#>>'{outcome,snapshot_sha256}'
        THEN RAISE EXCEPTION 'News model projection seal differs.'; END IF;
        projection:=convert_from(saved.content,'UTF8')::jsonb;
        permission:=source->'permission';
        IF saved.content IS DISTINCT FROM gmi.news_binding_canonical(projection,0)
           OR projection->>'version' IS DISTINCT FROM 'retained-news-projection-v1'
           OR projection->>'snapshot_sha256' IS DISTINCT FROM saved.snapshot_sha256
           OR projection->>'source_sha256' IS DISTINCT FROM receipt->>'source_sha256'
           OR projection->'request' IS DISTINCT FROM source->'request'
           OR receipt->>'state' IS DISTINCT FROM 'settled'
           OR receipt#>'{observation,status_code}' IS DISTINCT FROM '200'::jsonb
           OR receipt#>'{observation,body_complete}' IS DISTINCT FROM 'true'::jsonb
           OR receipt#>'{observation,received_bytes}' IS DISTINCT FROM projection->'response_bytes'
           OR receipt->'spent_usd_nano' IS DISTINCT FROM '0'::jsonb
           OR (projection->>'retrieved_at')::timestamptz>stamp
           OR (projection->>'retrieved_at')::timestamptz>(receipt->>'updated_at')::timestamptz
           OR (permission->>'retention_until' IS NOT NULL AND (permission->>'retention_until')::timestamptz<=stamp)
           OR receipt#>'{outcome,permitted_items}' IS DISTINCT FROM to_jsonb(
                CASE WHEN permission->'model_text'='true'::jsonb THEN jsonb_array_length(projection->'items') ELSE 0 END)
        THEN RAISE EXCEPTION 'News model projection custody differs.'; END IF;
        IF permission->'model_text'='true'::jsonb THEN
            FOR item IN SELECT i FROM jsonb_array_elements(projection->'items') i LOOP
                IF NOT source->'feed_names' ? (item->>'feed_name')
                THEN RAISE EXCEPTION 'News model feed permission unavailable.'; END IF;
                value:=jsonb_build_object('version','retained-news-excerpt-v1',
                    'request',projection->'request','item',item,
                    'use',jsonb_build_object('version','news-excerpt-use-v1',
                        'owner_user_id',p_owner,'product_request_id',p_attempt,
                        'request_sha256',encode(sha256(gmi.news_binding_canonical(source->'request',0)),'hex'),
                        'item_sha256',encode(sha256(gmi.news_binding_canonical(item,0)),'hex'),
                        'gid',item->'gid','authorization_reference',permission->'authorization_reference',
                        'storage',true,'model_text',true,'display',permission->'display','export',permission->'export',
                        'synthetic',journal.binding#>'{plan,cost,synthetic}',
                        'custody',CASE WHEN permission->>'retention_until' IS NULL
                            THEN 'report_manual_deletion' ELSE 'external_deadline' END,
                        'retention_until',permission->'retention_until'),
                    'retrieved_at',projection->'retrieved_at','response_sha256',projection->'response_sha256',
                    'response_bytes',projection->'response_bytes','capture_extent','bounded_projection_only');
                records:=records||jsonb_build_array(value);
            END LOOP;
        END IF;
        source_ordinal:=source_ordinal+1;
    END LOOP;
    IF jsonb_array_length(records) NOT BETWEEN 1 AND 20
       OR (SELECT count(DISTINCT (r#>>'{request,subject_id}',r#>>'{item,gid}'))
            FROM jsonb_array_elements(records) r)<>jsonb_array_length(records)
    THEN RAISE EXCEPTION 'News model requires usable, unique substantive evidence.'; END IF;
    SELECT jsonb_agg(r ORDER BY encode(sha256(gmi.news_binding_canonical(r,0)),'hex'))
        INTO records FROM jsonb_array_elements(records) r;
    RETURN gmi.news_binding_canonical(records,0);
END;
$news_model_input$;
"""
