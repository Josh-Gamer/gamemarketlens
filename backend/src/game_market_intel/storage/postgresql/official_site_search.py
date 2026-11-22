"""Derive search scope from the authenticated original and the frozen policy mode."""

# Reviewed SQL. Only metadata for the selected game may supply a search filter.
# ruff: noqa: E501

SIGNATURE = "derive_selected_site_search(bytea,timestamp with time zone,jsonb)"
DEFINITION = """
CREATE FUNCTION gmi.derive_selected_site_search(p_original bytea,p_now timestamptz,p_mode jsonb)
RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $selected_site_search$
DECLARE original jsonb; scope jsonb; records jsonb; rec jsonb; source jsonb; source_use jsonb;
    binding jsonb; outcome jsonb; projection jsonb; stream text; sid text; scope_hash text;
    vals jsonb; row jsonb; host text; locator text; prev_index int; position int;
    ordered jsonb:='[]'; entries jsonb; evidence jsonb:='{}'; refs jsonb:='[]'; hosts jsonb:='[]';
    identity_hash text; host_hash text; declared text[]:=ARRAY[]::text[];
BEGIN
    IF p_mode IS NULL THEN
        RETURN gmi.derive_official_web_search(p_original,p_now);
    END IF;
    IF p_mode IS DISTINCT FROM to_jsonb('selected-game-official-sites-v2'::text)
       OR p_original IS NULL OR octet_length(p_original) NOT BETWEEN 1 AND 1048576
       OR p_now IS NULL OR NOT isfinite(p_now)
    THEN RAISE EXCEPTION 'Saved official site input unavailable.'; END IF;
    original:=convert_from(p_original,'UTF8')::jsonb;
    scope:=original#>'{descriptor,scope}';
    records:=COALESCE(original->'official_site_records','[]'::jsonb);
    IF jsonb_typeof(records) IS DISTINCT FROM 'array' OR jsonb_array_length(records)>2
       OR jsonb_typeof(scope) IS DISTINCT FROM 'object'
    THEN RAISE EXCEPTION 'Invalid saved official site inventory.'; END IF;
    FOR rec IN SELECT value FROM jsonb_array_elements(records) LOOP
        IF COALESCE(rec->>'stream','') NOT IN ('steam_store','igdb') OR rec->>'stream'=ANY(declared)
           OR jsonb_typeof(rec) IS DISTINCT FROM 'object'
           OR NOT rec ?& ARRAY['stream','provider_source_id','source_id','values']
           OR rec-ARRAY['stream','provider_source_id','source_id','values']<>'{}'::jsonb
        THEN RAISE EXCEPTION 'Unexpected or duplicate official site record.'; END IF;
        declared:=array_append(declared,rec->>'stream');
    END LOOP;
    scope_hash:=encode(sha256(gmi.news_binding_canonical(scope,0)),'hex');
    FOREACH stream IN ARRAY ARRAY['steam_store','igdb','wikidata'] LOOP
        -- A scalar subquery rejects duplicate evidence rather than choosing one.
        source:=(SELECT value FROM jsonb_array_elements(original#>'{report,source_records}') WHERE value->>'stream'=stream);
        rec:=(SELECT value FROM jsonb_array_elements(records) WHERE value->>'stream'=stream);
        projection:=original->'wikidata_projection';
        IF rec IS NULL AND (stream<>'wikidata' OR source IS NULL) THEN CONTINUE; END IF;
        binding:=(SELECT value FROM jsonb_array_elements(scope->'bindings') WHERE value->>'stream'=stream);
        source_use:=(SELECT value FROM jsonb_array_elements(scope->'use_versions') WHERE value->>'stream'=stream);
        outcome:=(SELECT value FROM jsonb_array_elements(original->'outcomes') WHERE value->>'stream'=stream);
        sid:=source->>'source_id';
        IF source IS NULL OR binding IS NULL OR source_use IS NULL OR outcome IS NULL
           OR (scope->'requested_streams' ? stream) IS DISTINCT FROM true
           OR source->>'provider_source_id' IS DISTINCT FROM binding->>'provider_id'
           OR COALESCE(source->>'content_sha256','') !~ '^[0-9a-f]{64}$'
           OR sid IS DISTINCT FROM 'src-'||left(encode(sha256(gmi.news_binding_canonical(
                jsonb_build_array(scope_hash,stream,source->>'content_sha256'),0)),'hex'),12)
           OR outcome->'requested' IS DISTINCT FROM 'true'::jsonb OR outcome->>'disposition' IS DISTINCT FROM 'acquired'
        THEN RAISE EXCEPTION 'Site record differs from its admitted source.'; END IF;
        IF rec IS NOT NULL AND (
            rec->>'source_id' IS DISTINCT FROM sid
            OR rec->>'provider_source_id' IS DISTINCT FROM binding->>'provider_id'
            OR COALESCE(rec->>'provider_source_id','') !~ '^[1-9][0-9]{0,9}$'
            OR COALESCE(outcome->>'authorized_dispatch_count','') !~ '^[1-4]$'
            OR COALESCE(outcome->>'observed_response_count','') !~ '^[1-4]$'
            OR (stream='steam_store' AND original#>'{descriptor,steam_supplement}' IS NOT NULL)
            OR scope#>'{edition_base,inherited_streams}' ? stream)
        THEN RAISE EXCEPTION 'Website declaration lacks a selected, server-fetched source.'; END IF;
        IF stream='wikidata' THEN
            IF jsonb_typeof(projection) IS DISTINCT FROM 'object'
               OR source->>'provider_source_id' IS DISTINCT FROM projection->>'qid'
               OR source->>'canonical_url' IS DISTINCT FROM projection->>'canonical_url'
               OR source->>'content_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(projection,0)),'hex')
               OR jsonb_typeof(projection->'official_websites') IS DISTINCT FROM 'array'
               OR jsonb_array_length(projection->'official_websites')>128
            THEN RAISE EXCEPTION 'Invalid Wikidata site provenance.'; END IF;
            SELECT COALESCE(jsonb_agg(jsonb_build_object('locator','/official_websites/'||(n-1)::text,'url',value)
                ORDER BY n),'[]'::jsonb) INTO vals
                FROM jsonb_array_elements(projection->'official_websites') WITH ORDINALITY listed(value,n);
        ELSE
            vals:=rec->'values';
            IF jsonb_typeof(vals) IS DISTINCT FROM 'array' OR jsonb_array_length(vals) NOT BETWEEN 1 AND 32
               OR (stream='steam_store' AND jsonb_array_length(vals)<>1)
            THEN RAISE EXCEPTION 'Unexpected number of website declarations.'; END IF;
        END IF;
        IF jsonb_typeof(source->'retrieved_at') IS DISTINCT FROM 'string'
           OR NOT isfinite((source->>'retrieved_at')::timestamptz)
           OR COALESCE(jsonb_typeof(source_use->'retention_until'),'') NOT IN('null','string')
           OR (source_use->>'retention_until' IS NOT NULL AND NOT isfinite((source_use->>'retention_until')::timestamptz))
        THEN RAISE EXCEPTION 'Invalid official site provenance dates.'; END IF;
        IF (source->>'retrieved_at')::timestamptz>p_now OR source_use->'storage' IS DISTINCT FROM 'true'::jsonb
           OR (source_use->>'retention_until')::timestamptz<=p_now OR scope#>'{edition_base,inherited_streams}' ? stream
        THEN CONTINUE; END IF;
        entries:='[]'; prev_index:=-1;
        FOR row IN SELECT value FROM jsonb_array_elements(vals) LOOP
            locator:=row->>'locator';
            IF stream<>'wikidata' AND (jsonb_typeof(row) IS DISTINCT FROM 'object'
                OR NOT row ?& ARRAY['url','locator'] OR row-ARRAY['url','locator']<>'{}'::jsonb
                OR jsonb_typeof(row->'url') IS DISTINCT FROM 'string'
                OR jsonb_typeof(row->'locator') IS DISTINCT FROM 'string')
            THEN RAISE EXCEPTION 'Invalid declaration structure.'; END IF;
            IF stream='igdb' THEN
                IF locator !~ '^/websites/(0|[1-9]|[12][0-9]|3[01])/url$' THEN RAISE EXCEPTION 'Invalid IGDB site locator.'; END IF;
                position:=split_part(locator,'/',3)::integer;
                IF position<=prev_index THEN RAISE EXCEPTION 'IGDB site positions must be distinct and ordered.'; END IF;
                prev_index:=position;
            ELSIF stream='steam_store' AND locator IS DISTINCT FROM 'appDetailsUnderlinedLinks/Visit the website/@href'
            THEN RAISE EXCEPTION 'Invalid Steam site locator.'; END IF;
            host:=gmi.official_web_host_from_url(row->>'url');
            IF host IS NULL THEN
                IF stream='wikidata' THEN CONTINUE; END IF;
                RAISE EXCEPTION 'Invalid retained official website.';
            END IF;
            entries:=entries||jsonb_build_array(jsonb_build_object('host',host,'source_id',sid,'locator',locator,'url',row->'url'));
        END LOOP;
        IF entries<>'[]'::jsonb THEN
            ordered:=ordered||jsonb_build_array(entries);
            evidence:=evidence||jsonb_build_object(sid,jsonb_build_object('stream',stream,'source',source,'use',source_use));
        END IF;
    END LOOP;
    -- Interleave valid declarations in source order. Equal hosts retain each
    -- source reference even after all six available filter positions are used.
    FOR row IN
        SELECT e.value FROM jsonb_array_elements(ordered) WITH ORDINALITY s(rows,source_order)
        CROSS JOIN LATERAL jsonb_array_elements(s.rows) WITH ORDINALITY e(value,item_order)
        ORDER BY e.item_order,s.source_order
    LOOP
        host:=row->>'host';
        IF NOT hosts ? host THEN
            IF jsonb_array_length(hosts)=6 THEN CONTINUE; END IF;
            hosts:=hosts||jsonb_build_array(host);
        END IF;
        refs:=refs||jsonb_build_array(row-'host');
    END LOOP;
    IF hosts='[]'::jsonb THEN RETURN NULL; END IF;
    identity_hash:=encode(sha256(gmi.news_binding_canonical(jsonb_build_object(
        'selected',scope->'research_object','bindings',scope->'bindings'),0)),'hex');
    host_hash:=encode(sha256(gmi.news_binding_canonical(jsonb_build_object(
        'version','selected-game-official-sites-v2','identity_sha256',identity_hash,
        'evidence',evidence,'references',refs),0)),'hex');
    RETURN jsonb_build_object('version','official-web-search-v1','scope',jsonb_build_object(
        'subject_id','subject-0','game_title',scope#>>'{research_object,title}',
        'identity_sha256',identity_hash,'official_hosts',hosts,'host_binding_sha256',host_hash));
END;
$selected_site_search$;
"""
