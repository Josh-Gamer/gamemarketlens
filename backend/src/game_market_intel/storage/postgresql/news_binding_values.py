"""Bounded C binding values; these pure helpers confer no runtime authority.

Only integer-valued JSON is accepted. Native parity tests, not jsonb's default
spacing/key order, establish compatibility with the application's fingerprints.
"""
# Fixed reviewed SQL; installed only by the inactive successor verification.
# ruff: noqa: E501

CANONICAL_SIGNATURE = "news_binding_canonical(jsonb,integer)"
CANONICAL = """
CREATE FUNCTION gmi.news_binding_canonical(p_value jsonb,p_depth integer)
RETURNS bytea LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_canonical$
DECLARE kind text; result text;
BEGIN
    IF p_value IS NULL OR p_depth IS NULL OR p_depth NOT BETWEEN 0 AND 24
       OR octet_length(p_value::text)>2097152
    THEN RAISE EXCEPTION 'News canonical value unavailable.'; END IF;
    kind:=jsonb_typeof(p_value);
    IF kind='object' THEN
        SELECT '{'||COALESCE(string_agg(to_jsonb(key)::text||':'||
            convert_from(gmi.news_binding_canonical(value,p_depth+1),'UTF8'),
            ',' ORDER BY key COLLATE "C"),'')||'}' INTO result FROM jsonb_each(p_value);
    ELSIF kind='array' THEN
        SELECT '['||COALESCE(string_agg(
            convert_from(gmi.news_binding_canonical(value,p_depth+1),'UTF8'),
            ',' ORDER BY ordinality),'')||']' INTO result
            FROM jsonb_array_elements(p_value) WITH ORDINALITY;
    ELSIF kind IN('string','boolean','null') THEN result:=p_value::text;
    ELSIF kind='number' AND p_value::text ~ '^(0|-?[1-9][0-9]*)$' THEN result:=p_value::text;
    ELSE RAISE EXCEPTION 'News canonical value requires exact integer JSON.'; END IF;
    RETURN convert_to(result,'UTF8');
END;
$news_canonical$;
"""
TIME_SIGNATURE = "news_binding_time(timestamp with time zone)"
TIME = """
CREATE FUNCTION gmi.news_binding_time(p_value timestamptz)
RETURNS text LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_time$
BEGIN
    IF p_value IS NULL OR NOT isfinite(p_value)
    THEN RAISE EXCEPTION 'News binding time unavailable.'; END IF;
    RETURN to_char(p_value AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS')||
        CASE WHEN date_trunc('second',p_value)=p_value THEN ''
        ELSE '.'||to_char(p_value AT TIME ZONE 'UTC','US') END||'Z';
END;
$news_time$;
"""
IDENTITY_SIGNATURE = "news_binding_identity(jsonb,jsonb,timestamp with time zone)"
IDENTITY = """
CREATE FUNCTION gmi.news_binding_identity(p_identity jsonb,p_discovery jsonb,p_now timestamptz)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_identity$
DECLARE profile jsonb:=p_identity->'profile'; fields jsonb;
    target jsonb:=p_discovery#>'{content,profile}'; ids bigint[];
    reason text; app_id bigint; qualified boolean;
BEGIN
    fields:=profile#>'{content,profile}';
    IF (profile#>>'{use,retention_until}')::timestamptz<=p_now
       OR p_identity->>'content_sha256' IS DISTINCT FROM
            encode(sha256(gmi.news_binding_canonical(p_identity->'content',0)),'hex')
    THEN RAISE EXCEPTION 'News retained identity unavailable.'; END IF;
    SELECT array_agg(DISTINCT (value->>'uid')::bigint) INTO ids
        FROM jsonb_array_elements(p_identity#>'{content,external_games}')
        WHERE value#>>'{external_game_source,name}'='Steam';
    IF fields->>'game_type' IS DISTINCT FROM 'Main Game'
       OR fields->>'parent_game' IS NOT NULL OR fields->>'version_parent' IS NOT NULL
       OR fields->>'version_title' IS NOT NULL THEN reason:='non_base_game_identity';
    ELSIF cardinality(ids) IS NULL THEN reason:='missing_steam_identity';
    ELSIF cardinality(ids)<>1 THEN reason:='ambiguous_steam_identity';
    ELSE reason:='verified_direct_identity'; app_id:=ids[1]; END IF;
    qualified:=p_discovery<>'null'::jsonb
        AND profile#>>'{use,model_text}'='true' AND profile#>>'{use,display}'='true'
        AND profile#>>'{use,export}'='true' AND p_discovery#>>'{use,model_text}'='true'
        AND p_discovery#>>'{use,display}'='true' AND p_discovery#>>'{use,export}'='true'
        AND EXISTS(SELECT 1 FROM jsonb_array_elements(fields->'platforms') v
            WHERE target->'platforms' @> jsonb_build_array(v.value))
        AND (EXISTS(SELECT 1 FROM jsonb_array_elements(fields->'genres') v
                WHERE target->'genres' @> jsonb_build_array(v.value))
            OR EXISTS(SELECT 1 FROM jsonb_array_elements(fields->'game_modes') v
                WHERE target->'game_modes' @> jsonb_build_array(v.value)));
    RETURN jsonb_build_object('igdb_id',p_identity#>'{content,igdb_id}',
        'app_id',app_id,'reason',reason,'qualified',COALESCE(qualified,false),
        'hash',encode(sha256(gmi.news_binding_canonical(p_identity,0)),'hex'));
END;
$news_identity$;
"""
