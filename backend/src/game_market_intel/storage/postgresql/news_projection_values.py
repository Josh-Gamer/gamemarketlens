"""Sanitize the complete C projection inside its publication transaction.

No original provider body or unpermitted feed title/text survives this function.
The full transient projection is validated by the application before SQL; SQL
independently bounds its inventory, custody, item hashes and stored field set.
"""
# Fixed reviewed SQL, inactive until the complete successor is adopted.
# ruff: noqa: E501

SIGNATURE = "retain_news_projection(jsonb,jsonb,timestamp with time zone)"
RETAIN = """
CREATE FUNCTION gmi.retain_news_projection(p_source jsonb,p_snapshot jsonb,p_now timestamptz)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_retain$
DECLARE kept jsonb:='[]'; withheld jsonb:='[]'; row jsonb; ordinals integer[]:='{}';
    gids text[]:='{}'; ordinal integer; total integer; received integer; extent integer;
    published timestamptz; retrieved timestamptz; item_hash text;
BEGIN
    IF p_source IS NULL OR p_snapshot IS NULL OR p_now IS NULL OR NOT isfinite(p_now)
       OR jsonb_typeof(p_snapshot) IS DISTINCT FROM 'object'
       OR (SELECT count(*) FROM jsonb_object_keys(p_snapshot))<>9
       OR p_snapshot-ARRAY['version','request','retrieved_at','response_sha256','response_bytes','returned_items','items','omissions','coverage']<>'{}'::jsonb
       OR octet_length(p_snapshot::text)>524288
       OR p_snapshot->>'version' IS DISTINCT FROM 'steam-news-snapshot-v1'
       OR p_snapshot->>'coverage' IS DISTINCT FROM 'bounded_publication_candidates'
       OR p_snapshot->'request' IS DISTINCT FROM p_source->'request'
       OR COALESCE(p_snapshot->>'response_sha256','') !~ '^[0-9a-f]{64}$'
       OR jsonb_typeof(p_snapshot->'response_bytes') IS DISTINCT FROM 'number'
       OR jsonb_typeof(p_snapshot->'returned_items') IS DISTINCT FROM 'number'
       OR COALESCE(p_snapshot->>'response_bytes','') !~ '^[0-9]{1,6}$'
       OR COALESCE(p_snapshot->>'returned_items','') !~ '^[0-9]{1,2}$'
       OR jsonb_typeof(p_snapshot->'items') IS DISTINCT FROM 'array'
       OR jsonb_typeof(p_snapshot->'omissions') IS DISTINCT FROM 'array'
       OR p_source#>'{permission,storage}' IS DISTINCT FROM 'true'::jsonb
       OR (p_source#>>'{permission,retention_until}')::timestamptz<=p_now
    THEN RAISE EXCEPTION 'News projection shape or custody unavailable.'; END IF;
    total:=(p_snapshot->>'returned_items')::integer;
    retrieved:=(p_snapshot->>'retrieved_at')::timestamptz;
    IF total NOT BETWEEN 0 AND 20 OR total>(p_source#>>'{request,count}')::integer
       OR (p_snapshot->>'response_bytes')::integer NOT BETWEEN 1 AND 262144
       OR retrieved IS NULL OR NOT isfinite(retrieved) OR retrieved>p_now
       OR retrieved<(p_source#>>'{request,window_end}')::timestamptz
       OR jsonb_array_length(p_snapshot->'items')+jsonb_array_length(p_snapshot->'omissions')<>total
    THEN RAISE EXCEPTION 'News projection inventory or observation differs.'; END IF;
    FOR row IN SELECT value FROM jsonb_array_elements(p_snapshot->'items') LOOP
        IF jsonb_typeof(row) IS DISTINCT FROM 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(row))<>16
           OR row-ARRAY['ordinal','gid','title','url','author','feed_name','feed_label','reported_url_kind','publisher_verified','published_at','excerpt','excerpt_sha256','received_content_sha256','received_characters','locally_truncated','reading_extent']<>'{}'::jsonb
           OR COALESCE(row->>'ordinal','') !~ '^[0-9]{1,2}$'
           OR jsonb_typeof(row->'ordinal') IS DISTINCT FROM 'number'
           OR jsonb_typeof(row->'received_characters') IS DISTINCT FROM 'number'
           OR COALESCE(row->>'gid','') !~ '^[0-9]{1,20}$'
           OR COALESCE(row->>'received_characters','') !~ '^[0-9]{1,4}$'
           OR COALESCE(row->>'received_content_sha256','') !~ '^[0-9a-f]{64}$'
           OR row->>'reading_extent' IS DISTINCT FROM 'api_excerpt'
           OR row->'publisher_verified' IS DISTINCT FROM 'false'::jsonb
           OR COALESCE(row->>'reported_url_kind','') NOT IN ('internal','external')
           OR EXISTS(SELECT 1 FROM unnest(ARRAY['title','url','author','feed_name','feed_label','excerpt']) k
                WHERE jsonb_typeof(row->k) IS DISTINCT FROM 'string')
           OR char_length(row->>'title') NOT BETWEEN 1 AND 500
           OR char_length(row->>'url') NOT BETWEEN 1 AND 2000
           OR char_length(row->>'author')>300
           OR char_length(row->>'feed_name') NOT BETWEEN 1 AND 160
           OR char_length(row->>'feed_label') NOT BETWEEN 1 AND 300
           OR row->>'url' !~ '^https?://'
        THEN RAISE EXCEPTION 'News projected item unavailable.'; END IF;
        ordinal:=(row->>'ordinal')::integer;
        published:=(row->>'published_at')::timestamptz;
        received:=(row->>'received_characters')::integer;
        extent:=char_length(row->>'excerpt');
        IF ordinal<0 OR ordinal>=total OR ordinal=ANY(ordinals) OR (row->>'gid')=ANY(gids)
           OR published IS NULL OR NOT isfinite(published)
           OR published<(p_source#>>'{request,window_start}')::timestamptz
           OR published>(p_source#>>'{request,window_end}')::timestamptz
           OR received NOT BETWEEN 1 AND 2048 OR extent<>least(received,1200)
           OR row->'locally_truncated' IS DISTINCT FROM to_jsonb(received>extent)
           OR row->>'excerpt_sha256' IS DISTINCT FROM encode(sha256(convert_to(row->>'excerpt','UTF8')),'hex')
           OR (received=extent AND row->>'received_content_sha256' IS DISTINCT FROM row->>'excerpt_sha256')
        THEN RAISE EXCEPTION 'News projected item provenance differs.'; END IF;
        ordinals:=array_append(ordinals,ordinal); gids:=array_append(gids,row->>'gid');
        IF (p_source->'feed_names') ? (row->>'feed_name') THEN
            kept:=kept||jsonb_build_array(row);
        ELSE
            item_hash:=encode(sha256(gmi.news_binding_canonical(row,0)),'hex');
            withheld:=withheld||jsonb_build_array(jsonb_build_object(
                'ordinal',ordinal,'item_sha256',item_hash,'reason','feed_not_permitted'));
        END IF;
    END LOOP;
    FOR row IN SELECT value FROM jsonb_array_elements(p_snapshot->'omissions') LOOP
        IF jsonb_typeof(row) IS DISTINCT FROM 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(row))<>2
           OR row-ARRAY['ordinal','reason']<>'{}'::jsonb
           OR jsonb_typeof(row->'ordinal') IS DISTINCT FROM 'number'
           OR COALESCE(row->>'ordinal','') !~ '^[0-9]{1,2}$'
           OR COALESCE(row->>'reason','') NOT IN ('foreign_app','outside_publication_window','empty_content')
        THEN RAISE EXCEPTION 'News projection omission unavailable.'; END IF;
        ordinal:=(row->>'ordinal')::integer;
        IF ordinal<0 OR ordinal>=total OR ordinal=ANY(ordinals)
        THEN RAISE EXCEPTION 'News projection ordinal differs.'; END IF;
        ordinals:=array_append(ordinals,ordinal);
    END LOOP;
    RETURN jsonb_build_object(
        'version','retained-news-projection-v1',
        'source_sha256',encode(sha256(gmi.news_binding_canonical(p_source,0)),'hex'),
        'snapshot_sha256',encode(sha256(gmi.news_binding_canonical(p_snapshot,0)),'hex'),
        'request',p_snapshot->'request','retrieved_at',p_snapshot->'retrieved_at',
        'response_sha256',p_snapshot->'response_sha256','response_bytes',p_snapshot->'response_bytes',
        'returned_items',total,'items',kept,'omissions',p_snapshot->'omissions','withheld',withheld);
END;
$news_retain$;
"""
