"""Independent saved-root official-host derivation for fresh web registration.

Inactive private values. The admission owner supplies authenticated original
bytes and the phase clock; this module grants no account, source or page access.
"""

# Fixed SQL; candidate URLs are data, never SQL identifiers or executable text.
# ruff: noqa: E501

HOST_SIGNATURE = "official_web_host_from_url(text)"
SEARCH_SIGNATURE = "derive_official_web_search(bytea,timestamp with time zone)"

HOST = r"""
CREATE FUNCTION gmi.official_web_host_from_url(p_url text)
RETURNS text LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_public_host$
DECLARE parts text[]; host text; pair text; key_text text; query text;
    raw_key text; key_bytes bytea; pos integer; ch text; decoded text;
BEGIN
    IF p_url IS NULL OR char_length(p_url) NOT BETWEEN 1 AND 2048
       OR EXISTS(SELECT 1 FROM generate_series(1,char_length(p_url)) n
            WHERE ascii(substr(p_url,n,1))<=32 OR ascii(substr(p_url,n,1)) BETWEEN 127 AND 159)
       OR p_url ~ '[\\<>"]'
       OR p_url ~* '%(0[0-9a-f]|1[0-9a-f]|20|7f|5c|3c|3e|22)|%c2%(8[0-9a-f]|9[0-9a-f])'
    THEN RETURN NULL; END IF;
    parts:=regexp_match(p_url,'^https://([^/?#]+)(.*)$','i');
    IF parts IS NULL THEN RETURN NULL; END IF;
    host:=parts[1];
    IF char_length(host)>253
       OR host !~ '^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]([a-z0-9-]{0,61}[a-z0-9])?$'
       OR host ~ '\.(local|localhost|internal|invalid|onion)$'
       OR host='localhost.localdomain'
       OR (position('#' IN parts[2])>0 AND right(parts[2],1)<>'#')
       OR (char_length(parts[2])-char_length(replace(parts[2],'#','')))>1
    THEN RETURN NULL; END IF;
    query:=split_part(parts[2],'#',1);
    IF position('?' IN query)>0 THEN
        query:=substr(query,position('?' IN query)+1);
        FOREACH pair IN ARRAY string_to_array(query,'&') LOOP
            -- parse_qsl ignores bare keys and empty values. Decode exactly once.
            IF position('=' IN pair)=0 OR position('=' IN pair)=char_length(pair)
            THEN CONTINUE; END IF;
            raw_key:=replace(split_part(pair,'=',1),'+',' ');
            key_bytes:=''::bytea; pos:=1;
            WHILE pos<=char_length(raw_key) LOOP
                ch:=substr(raw_key,pos,1);
                IF ch='%' AND substr(raw_key,pos+1,2) ~ '^[0-9a-fA-F]{2}$' THEN
                    key_bytes:=key_bytes||decode(substr(raw_key,pos+1,2),'hex');
                    pos:=pos+3;
                ELSE
                    key_bytes:=key_bytes||convert_to(ch,'UTF8');
                    pos:=pos+1;
                END IF;
            END LOOP;
            BEGIN
                decoded:=convert_from(key_bytes,'UTF8');
            EXCEPTION WHEN character_not_in_repertoire OR untranslatable_character THEN
                -- A replacement character cannot equal an ASCII private key.
                decoded:='';
            END;
            key_text:=translate(decoded,'ABCDEFGHIJKLMNOPQRSTUVWXYZſK','abcdefghijklmnopqrstuvwxyzsk');
            IF key_text IN('token','access_token','key','api_key','secret','code')
            THEN RETURN NULL; END IF;
        END LOOP;
    END IF;
    RETURN host;
END;
$web_public_host$;
"""

SEARCH = """
CREATE FUNCTION gmi.derive_official_web_search(p_original bytea,p_now timestamptz)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_saved_search$
DECLARE original jsonb; scope jsonb; projection jsonb; source jsonb; binding jsonb;
    source_use jsonb; hosts jsonb:='[]'; refs jsonb:='[]'; row jsonb; host text;
    identity_hash text; host_hash text; position integer:=0; amount integer;
BEGIN
    IF p_original IS NULL OR octet_length(p_original) NOT BETWEEN 1 AND 1048576
       OR p_now IS NULL OR NOT isfinite(p_now)
    THEN RAISE EXCEPTION 'Web saved original unavailable.'; END IF;
    original:=convert_from(p_original,'UTF8')::jsonb;
    scope:=original#>'{descriptor,scope}'; projection:=original->'wikidata_projection';
    SELECT count(*),jsonb_agg(value)->0 INTO amount,source
        FROM jsonb_array_elements(original#>'{report,source_records}')
        WHERE value->>'stream'='wikidata';
    IF amount=0 OR projection IS NULL OR projection='null'::jsonb THEN RETURN NULL; END IF;
    IF amount<>1 THEN RAISE EXCEPTION 'Web source custody is ambiguous.'; END IF;
    SELECT count(*),jsonb_agg(value)->0 INTO amount,binding
        FROM jsonb_array_elements(scope->'bindings') WHERE value->>'stream'='wikidata';
    IF amount<>1 THEN RAISE EXCEPTION 'Web identity binding unavailable.'; END IF;
    IF source->>'provider_source_id' IS DISTINCT FROM binding->>'provider_id'
       OR source->>'provider_source_id' IS DISTINCT FROM projection->>'qid'
       OR source->>'canonical_url' IS DISTINCT FROM projection->>'canonical_url'
       OR source->>'content_sha256' IS DISTINCT FROM
            encode(sha256(gmi.news_binding_canonical(projection,0)),'hex')
       OR source->>'retrieved_at' IS NULL
       OR NOT isfinite((source->>'retrieved_at')::timestamptz)
       OR (source->>'retrieved_at')::timestamptz>p_now
       OR (scope->'requested_streams' ? 'wikidata') IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Web metadata differs from its saved source.'; END IF;
    SELECT count(*),jsonb_agg(value)->0 INTO amount,source_use
        FROM jsonb_array_elements(scope->'use_versions') WHERE value->>'stream'='wikidata';
    IF amount<>1 OR source_use->'storage' IS DISTINCT FROM 'true'::jsonb
       OR COALESCE(jsonb_typeof(source_use->'retention_until'),'') NOT IN('null','string')
       OR (source_use->>'retention_until' IS NOT NULL AND (
            NOT isfinite((source_use->>'retention_until')::timestamptz)
            OR (source_use->>'retention_until')::timestamptz<=p_now))
    THEN RAISE EXCEPTION 'Web metadata retention unavailable.'; END IF;
    IF scope#>'{edition_base,inherited_streams}' ? 'wikidata' THEN RETURN NULL; END IF;
    IF jsonb_typeof(projection->'official_websites') IS DISTINCT FROM 'array'
       OR jsonb_array_length(projection->'official_websites')>128
    THEN RAISE EXCEPTION 'Web host selection exceeds its saved bound.'; END IF;
    FOR row IN SELECT value FROM jsonb_array_elements(projection->'official_websites') LOOP
        host:=CASE WHEN jsonb_typeof(row)='string' THEN gmi.official_web_host_from_url(row#>>'{}') END;
        IF host IS NOT NULL AND NOT hosts ? host AND jsonb_array_length(hosts)<6 THEN
            hosts:=hosts||jsonb_build_array(host);
            refs:=refs||jsonb_build_array(jsonb_build_object(
                'locator','/official_websites/'||position::text,'url',row));
        END IF;
        position:=position+1;
    END LOOP;
    IF hosts='[]'::jsonb THEN RETURN NULL; END IF;
    identity_hash:=encode(sha256(gmi.news_binding_canonical(jsonb_build_object(
        'selected',scope->'research_object','bindings',scope->'bindings'),0)),'hex');
    host_hash:=encode(sha256(gmi.news_binding_canonical(jsonb_build_object(
        'version','wikidata-official-host-selection-v1','identity_sha256',identity_hash,
        'source',source,'use',source_use,'references',refs),0)),'hex');
    RETURN jsonb_build_object('version','official-web-search-v1','scope',jsonb_build_object(
        'subject_id','subject-0','game_title',scope#>'{research_object,title}',
        'identity_sha256',identity_hash,'official_hosts',hosts,'host_binding_sha256',host_hash));
END;
$web_saved_search$;
"""

FUNCTIONS = ((HOST_SIGNATURE, HOST), (SEARCH_SIGNATURE, SEARCH))
