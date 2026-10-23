"""Inactive SQL graph check for C-aware B publication, never execution authority.

Exact canonical hashes are revalidated by the existing Python payload/read
boundaries. SQL binds every identity to the same retained profile and version;
it must not hash jsonb::text as if it were the original canonical bytes.
"""

# Reviewed bounded JSON graph, invoked by the guarded publication owner.
# ruff: noqa: E501
SIGNATURE = "validate_competition_news_identities(jsonb,jsonb)"
VALIDATE = """
CREATE FUNCTION gmi.validate_competition_news_identities(p_plan jsonb,p_document jsonb)
RETURNS void LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $competition_news_identity$
DECLARE profiles jsonb; identities jsonb; identity_row jsonb; content jsonb;
    profile jsonb; edge jsonb; provider jsonb; position bigint; number text;
BEGIN
    IF jsonb_typeof(p_plan) IS DISTINCT FROM 'object'
       OR jsonb_typeof(p_document) IS DISTINCT FROM 'object'
       OR octet_length(p_document::text)>2097152
    THEN RAISE EXCEPTION 'Collection news identity input unavailable.'; END IF;
    IF COALESCE(p_plan->>'version','') NOT IN (
        'strategic-competition-plan-v2','strategic-competition-plan-v3',
        'strategic-competition-plan-v5','strategic-competition-plan-v6','strategic-competition-plan-v7')
    THEN RAISE EXCEPTION 'Collection news identity plan unavailable.'; END IF;
    IF p_plan->>'version'<>'strategic-competition-plan-v7' THEN
        IF p_document->>'schema_version' IS DISTINCT FROM 'strategy_evidence_v2'
           OR p_document ? 'news_identities'
        THEN RAISE EXCEPTION 'Legacy collection cannot acquire news identities.'; END IF;
        RETURN;
    END IF;
    identities:=p_document->'news_identities';
    IF p_document->>'schema_version' IS DISTINCT FROM 'strategy_evidence_v3'
       OR jsonb_typeof(identities) IS DISTINCT FROM 'array'
       OR jsonb_typeof(p_document->'profiles') IS DISTINCT FROM 'array'
       OR COALESCE(jsonb_typeof(p_document->'discovery'),'') NOT IN ('object','null')
    THEN RAISE EXCEPTION 'Collection news identity envelope unavailable.'; END IF;
    profiles:=(CASE WHEN p_document->'discovery'='null'::jsonb THEN '[]'::jsonb
        ELSE jsonb_build_array(p_document->'discovery') END)||(p_document->'profiles');
    IF jsonb_array_length(identities)>6
       OR jsonb_array_length(identities)<>jsonb_array_length(profiles)
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(identities)
            GROUP BY value#>>'{content,igdb_id}' HAVING count(*)>1)
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(profiles)
            GROUP BY value#>>'{content,profile,source_game_id}' HAVING count(*)>1)
    THEN RAISE EXCEPTION 'Collection news identity inventory differs.'; END IF;
    FOR identity_row IN SELECT value FROM jsonb_array_elements(identities) LOOP
        IF jsonb_typeof(identity_row) IS DISTINCT FROM 'object'
        THEN RAISE EXCEPTION 'Collection news identity row unavailable.'; END IF;
        IF (SELECT count(*) FROM jsonb_object_keys(identity_row))<>4
           OR identity_row-ARRAY['version','profile','content','content_sha256']<>'{}'::jsonb
           OR identity_row->>'version' IS DISTINCT FROM 'retained-news-identity-v1'
           OR COALESCE(identity_row->>'content_sha256','') !~ '^[0-9a-f]{64}$'
           OR jsonb_typeof(identity_row->'content') IS DISTINCT FROM 'object'
        THEN RAISE EXCEPTION 'Collection news identity fields differ.'; END IF;
        content:=identity_row->'content'; number:=content->>'igdb_id';
        SELECT value INTO profile FROM jsonb_array_elements(profiles)
            WHERE value#>>'{content,profile,source_game_id}'=number;
        IF profile IS NULL OR identity_row->'profile' IS DISTINCT FROM profile
           OR content->>'profile_sha256' IS DISTINCT FROM profile->>'content_sha256'
           OR jsonb_typeof(content->'igdb_id') IS DISTINCT FROM 'number'
           OR COALESCE(number,'') !~ '^[1-9][0-9]{0,9}$'
           OR number::bigint>2147483647
           OR (SELECT count(*) FROM jsonb_object_keys(content))<>5
           OR content-ARRAY['version','profile_sha256','igdb_id','field_state','external_games']<>'{}'::jsonb
           OR content->>'version' IS DISTINCT FROM 'igdb-news-cross-identities-v1'
           OR COALESCE(content->>'field_state','') NOT IN ('returned','not_returned')
           OR jsonb_typeof(content->'external_games') IS DISTINCT FROM 'array'
        THEN RAISE EXCEPTION 'Collection news identity profile differs.'; END IF;
        IF jsonb_array_length(content->'external_games')>64
           OR (content->>'field_state'='not_returned' AND content->'external_games'<>'[]'::jsonb)
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(content->'external_games')
                GROUP BY value->>'id' HAVING count(*)>1)
        THEN RAISE EXCEPTION 'Collection news identity edge inventory differs.'; END IF;
        FOR edge,position IN SELECT value,ordinality-1
            FROM jsonb_array_elements(content->'external_games') WITH ORDINALITY LOOP
            IF jsonb_typeof(edge) IS DISTINCT FROM 'object'
            THEN RAISE EXCEPTION 'Collection news identity edge unavailable.'; END IF;
            IF (SELECT count(*) FROM jsonb_object_keys(edge))<>5
               OR edge-ARRAY['id','game','uid','external_game_source','locator']<>'{}'::jsonb
               OR jsonb_typeof(edge->'id') IS DISTINCT FROM 'number'
               OR COALESCE(edge->>'id','') !~ '^[1-9][0-9]{0,9}$'
               OR (edge->>'id')::bigint>2147483647
               OR edge->'game' IS DISTINCT FROM content->'igdb_id'
               OR edge->>'locator' IS DISTINCT FROM '/external_games/'||position::text
               OR jsonb_typeof(edge->'uid') IS DISTINCT FROM 'string'
               OR char_length(edge->>'uid') NOT BETWEEN 1 AND 128
               OR edge->>'uid'<>btrim(edge->>'uid') OR edge->>'uid' ~ '[[:cntrl:]]'
               OR jsonb_typeof(edge->'external_game_source') IS DISTINCT FROM 'object'
            THEN RAISE EXCEPTION 'Collection news identity edge differs.'; END IF;
            provider:=edge->'external_game_source';
            IF (SELECT count(*) FROM jsonb_object_keys(provider))<>2
               OR provider-ARRAY['id','name']<>'{}'::jsonb
               OR (provider->'id'<>'null'::jsonb AND (
                    jsonb_typeof(provider->'id') IS DISTINCT FROM 'number'
                    OR COALESCE(provider->>'id','') !~ '^[1-9][0-9]{0,9}$'
                    OR (provider->>'id')::bigint>2147483647))
               OR jsonb_typeof(provider->'name') IS DISTINCT FROM 'string'
               OR char_length(provider->>'name') NOT BETWEEN 1 AND 120
               OR provider->>'name'<>btrim(provider->>'name') OR provider->>'name' ~ '[[:cntrl:]]'
               OR (provider->>'name'='Steam' AND (
                    edge->>'uid' !~ '^[1-9][0-9]{0,9}$' OR (edge->>'uid')::numeric>4294967295))
            THEN RAISE EXCEPTION 'Collection news identity provider differs.'; END IF;
        END LOOP;
    END LOOP;
END;
$competition_news_identity$;
"""
