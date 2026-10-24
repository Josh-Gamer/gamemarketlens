"""Pure independent C source inventory from already authenticated stored custody.

The authority owner supplies the snapshot and fixed phase clock. No queue entry,
permission, retained fact or client-supplied identity is created by this function.
"""
# Fixed reviewed SQL; no import-time installation or caller-selected identifiers.
# ruff: noqa: E501

SIGNATURE = "derive_automatic_news_binding(jsonb,timestamp with time zone,timestamp with time zone)"
DERIVE = """
CREATE FUNCTION gmi.derive_automatic_news_binding(p_input jsonb,p_started timestamptz,p_now timestamptz)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_derive$
DECLARE execution jsonb; target jsonb; candidate jsonb; original jsonb; bundle jsonb;
    policy jsonb; news jsonb; saved jsonb; steam jsonb; scope jsonb;
    selected jsonb:='[]'; omitted jsonb:='[]'; identities jsonb:='[]'; hashes jsonb:='[]';
    source_rows jsonb:='[]'; identity_row jsonb; disposition jsonb; profile jsonb;
    permission jsonb; item jsonb; result jsonb; plan jsonb:='null'; number text; reason text;
    execution_hash text; candidate_hash text; inherited boolean; total integer; position integer:=0;
    product_deadline timestamptz;
BEGIN
    IF p_input IS NULL OR p_started IS NULL OR p_now IS NULL OR p_started>p_now
       OR NOT isfinite(p_started) OR NOT isfinite(p_now)
    THEN RAISE EXCEPTION 'News derivation context unavailable.'; END IF;
    execution:=convert_from(decode(p_input->>'execution','hex'),'UTF8')::jsonb;
    execution_hash:=encode(sha256(decode(p_input->>'execution','hex')),'hex');
    target:=convert_from(decode(p_input->>'target','hex'),'UTF8')::jsonb;
    original:=convert_from(decode(p_input->>'original','hex'),'UTF8')::jsonb;
    saved:=p_input#>'{attempt,original}'; policy:=execution->'policy'; news:=policy->'news';
    product_deadline:=(execution->>'created_at')::timestamptz+
        make_interval(secs=>gmi.automatic_product_seconds(p_input#>'{attempt,execution_budget}'));
    IF news IS NULL OR news='null'::jsonb OR p_started<(saved->>'bound_at')::timestamptz
       OR product_deadline IS NULL OR p_now>=product_deadline
       OR p_input#>>'{attempt,execution_budget,plan_sha256}' IS DISTINCT FROM execution_hash
       OR saved->>'content_sha256' IS DISTINCT FROM encode(sha256(decode(p_input->>'original','hex')),'hex')
       OR target->>'execution_sha256' IS DISTINCT FROM execution_hash
    THEN RAISE EXCEPTION 'News derivation custody differs.'; END IF;
    IF target->'plan'='null'::jsonb THEN
        IF p_input->'candidate'<>'null'::jsonb OR p_input->'bundle'<>'null'::jsonb
           OR p_input->'collection'<>'null'::jsonb OR p_input->'prior_receipts'<>'null'::jsonb
           OR p_input->'discovery'<>'null'::jsonb
        THEN RAISE EXCEPTION 'Original-only news contains collection custody.'; END IF;
        candidate:=target||jsonb_build_object('phase','candidates',
            'parent_sha256',encode(sha256(decode(p_input->>'target','hex')),'hex'));
        candidate_hash:=encode(sha256(gmi.news_binding_canonical(candidate,0)),'hex');
    ELSE
        candidate:=convert_from(decode(p_input->>'candidate','hex'),'UTF8')::jsonb;
        candidate_hash:=encode(sha256(decode(p_input->>'candidate','hex')),'hex');
        bundle:=convert_from(decode(p_input->>'bundle','hex'),'UTF8')::jsonb;
        IF candidate IS NULL OR bundle IS NULL OR p_input->'collection' IS NULL
           OR candidate->>'execution_sha256' IS DISTINCT FROM execution_hash
           OR candidate->>'parent_sha256' IS DISTINCT FROM encode(sha256(decode(p_input->>'target','hex')),'hex')
           OR (bundle->>'collected_at')::timestamptz>p_started
           OR (p_input#>>'{collection,closed_at}')::timestamptz>p_started
           OR p_input#>>'{collection,state}' IS DISTINCT FROM 'collected'
           OR p_input#>>'{collection,binding_sha256}' IS DISTINCT FROM candidate_hash
           OR p_input#>>'{collection,bundle_sha256}' IS DISTINCT FROM encode(sha256(decode(p_input->>'bundle','hex')),'hex')
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_input#>'{collection,collection_receipts}') r
                WHERE r->>'state' NOT IN('settled','released','transport_timeout','transport_failure'))
        THEN RAISE EXCEPTION 'News collection custody differs.'; END IF;
        PERFORM gmi.validate_competition_news_identities(candidate->'plan',bundle);
        FOR identity_row IN SELECT value FROM jsonb_array_elements(bundle->'news_identities') LOOP
            number:=identity_row#>>'{content,igdb_id}';
            IF EXISTS(SELECT 1 FROM jsonb_array_elements(target#>'{plan,profiles}')
                WHERE value->>'igdb_id'=number) THEN CONTINUE; END IF;
            IF NOT EXISTS(SELECT 1 FROM jsonb_array_elements(candidate#>'{plan,profiles}')
                    WHERE value=identity_row#>'{profile,use}')
               OR (identity_row#>>'{profile,content,retrieved_at}')::timestamptz>p_started
               OR (identity_row#>>'{profile,content,retrieved_at}')::timestamptz<(execution->>'created_at')::timestamptz
               OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_input#>'{collection,collection_receipts}') r
                    WHERE r#>>'{call,call_id}' LIKE 'igdb-'||number||'-%'
                        AND (r->>'state'<>'settled' OR r#>>'{observation,status_code}' IS DISTINCT FROM '200'
                            OR r#>>'{observation,body_complete}' IS DISTINCT FROM 'true'))
            THEN RAISE EXCEPTION 'News competitor custody differs.'; END IF;
            disposition:=gmi.news_binding_identity(identity_row,bundle->'discovery',p_now);
            identities:=identities||jsonb_build_array(disposition);
            hashes:=hashes||jsonb_build_array(disposition->'hash');
        END LOOP;
    END IF;
    scope:=original#>'{descriptor,scope}';
    SELECT value INTO steam FROM jsonb_array_elements(scope->'bindings') WHERE value->>'stream'='steam_store';
    inherited:=COALESCE(scope#>'{edition_base,inherited_streams}' ? 'steam_store',false);
    IF steam IS NULL OR inherited THEN
        omitted:=jsonb_build_array(jsonb_build_object('subject_id','subject-0',
            'identity',(scope#>>'{research_object,canonical_source}')||':'||(scope#>>'{research_object,canonical_source_id}'),
            'reason',CASE WHEN inherited THEN 'inherited_base_identity' ELSE 'missing_steam_identity' END));
    ELSE
        selected:=jsonb_build_array(jsonb_build_object('subject_id','subject-0',
            'app_id',(steam->>'provider_id')::bigint,'hash',
            encode(sha256(gmi.news_binding_canonical(jsonb_build_object(
                'original_sha256',saved->'content_sha256',
                'selected_object_sha256',execution->'selected_object_sha256','steam_binding',steam),0)),'hex')));
    END IF;
    FOR profile IN SELECT value FROM jsonb_array_elements(COALESCE(candidate#>'{plan,profiles}','[]'::jsonb)) LOOP
        number:=profile->>'igdb_id';
        IF EXISTS(SELECT 1 FROM jsonb_array_elements(target#>'{plan,profiles}')
            WHERE value->>'igdb_id'=number) THEN CONTINUE; END IF;
        SELECT value INTO disposition FROM jsonb_array_elements(identities) WHERE value->>'igdb_id'=number;
        IF disposition IS NULL THEN reason:='competitive_profile_has_no_steam_binding';
        ELSIF disposition->>'app_id' IS NULL THEN reason:=disposition->>'reason';
        ELSIF disposition->>'qualified'<>'true' THEN reason:='unqualified_comparison';
        ELSIF (SELECT count(*) FROM jsonb_array_elements(identities)
                WHERE value->'app_id'=disposition->'app_id' AND value->>'qualified'='true')>1
            OR EXISTS(SELECT 1 FROM jsonb_array_elements(selected) WHERE value->'app_id'=disposition->'app_id')
            THEN reason:='duplicate_steam_identity';
        ELSIF jsonb_array_length(selected)>=(news->>'maximum_subjects')::integer THEN reason:='news_subject_limit';
        ELSE
            selected:=selected||jsonb_build_array(jsonb_build_object('subject_id','igdb-'||number,
                'app_id',disposition->'app_id','hash',disposition->'hash'));
            CONTINUE;
        END IF;
        omitted:=omitted||jsonb_build_array(jsonb_build_object('subject_id','igdb-'||number,
            'identity','IGDB:'||number,'reason',reason));
    END LOOP;
    total:=jsonb_array_length(selected);
    IF total>0 THEN
        permission:=news->'permission';
        IF policy->>'version'='uniform-research-policy-v7' AND policy->>'expires_at' IS NULL THEN
            permission:=permission||jsonb_build_object('expires_at',
                gmi.news_binding_time(least((permission->>'expires_at')::timestamptz,
                    product_deadline)));
        END IF;
        IF permission->>'collection' IS DISTINCT FROM 'true' OR permission->>'storage' IS DISTINCT FROM 'true'
           OR permission->>'model_text' IS DISTINCT FROM 'true' OR permission->>'model_metrics' IS DISTINCT FROM 'false'
           OR (permission->>'expires_at')::timestamptz<p_started+make_interval(secs=>98*total+630)
           OR (permission->>'retention_until')::timestamptz<=p_started+make_interval(secs=>98*total+630)
        THEN RAISE EXCEPTION 'News source permission unavailable.'; END IF;
        FOR item IN SELECT value FROM jsonb_array_elements(selected) LOOP
            source_rows:=source_rows||jsonb_build_array(jsonb_build_object(
                'request',jsonb_build_object('version','steam-news-request-v1','subject_id',item->'subject_id',
                    'steam_app_id',item->'app_id','window_start',gmi.news_binding_time(
                        p_started-make_interval(days=>(news->>'lookback_days')::integer)),
                    'window_end',gmi.news_binding_time(p_started),
                    'count',(news->>'maximum_items')::integer/total+
                        CASE WHEN position<(news->>'maximum_items')::integer%total THEN 1 ELSE 0 END),
                'identity_sha256',item->'hash','permission',permission,
                'feed_names',news->'feed_names','source_charge',news->'source_charge'));
            position:=position+1;
        END LOOP;
        plan:=jsonb_build_object('version','news-execution-plan-v1','owner_user_id',execution->'owner_user_id',
            'attempt_id',execution->'attempt_id','request_sha256',execution->'request_sha256',
            'parent_execution_sha256',execution_hash,'policy_sha256',
                encode(sha256(gmi.news_binding_canonical(policy,0)),'hex'),
            'authorization_reference',policy->'authorization_reference','created_at',gmi.news_binding_time(p_started),
            'product_deadline_at',gmi.news_binding_time(product_deadline),'cost',news->'cost','sources',source_rows);
    END IF;
    result:=jsonb_build_object('version',CASE WHEN bundle IS NULL THEN 'automatic-news-binding-v1' ELSE 'automatic-news-binding-v2' END,
        'execution_sha256',execution_hash,'original',saved,'collection_binding_sha256',candidate_hash,
        'target_receipts_sha256',encode(sha256(gmi.news_binding_canonical(
            CASE WHEN bundle IS NULL THEN '[]'::jsonb ELSE p_input->'prior_receipts' END,0)),'hex'),
        'created_at',gmi.news_binding_time(p_started),'plan',plan,'omissions',omitted);
    IF bundle IS NOT NULL THEN
        result:=result||jsonb_build_object('candidate_receipts_sha256',
            encode(sha256(gmi.news_binding_canonical(p_input#>'{collection,collection_receipts}',0)),'hex'),
            'candidate_identities_sha256',encode(sha256(gmi.news_binding_canonical(hashes,0)),'hex'));
    END IF;
    RETURN result;
END;
$news_derive$;
"""
