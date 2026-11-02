"""SC46 language policy and saved-identity guards; no new calls or grants.

These exact successors leave historical migrations unchanged. Python retains
full row semantics; SQL independently binds the envelope, query, profile use,
identity, observation time and canonical content before saved publication.
"""

from game_market_intel.sources.igdb_language_profile import (
    LANGUAGE_FIELDS,
    PLAY_STRUCTURE_FIELDS,
)
from game_market_intel.storage.postgresql.play_collection_rules import (
    GUARD as PLAY_GUARD,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Code-owned SQL, never caller-selected identifiers.
# ruff: noqa: E501


def policy(previous: str) -> str:
    value = replace_once(
        previous,
        "(CASE WHEN p_policy->>'version'='uniform-research-policy-v8' THEN 17 WHEN p_policy->>'version'='uniform-research-policy-v7' THEN 16 ELSE 15 END)",
        "(CASE WHEN p_policy->>'version'='uniform-research-policy-v8' THEN 17 WHEN p_policy->>'version'='uniform-research-policy-v7' THEN 16 ELSE 15 END + CASE WHEN p_policy ? 'language_profile' THEN 1 ELSE 0 END)",
    )
    value = replace_once(
        value,
        "'baseline_lookback_days','news','gamalytic']<>'{}'::jsonb",
        "'baseline_lookback_days','news','gamalytic','language_profile']<>'{}'::jsonb",
    )
    return replace_once(
        value,
        "    starts:=(p_policy->>'starts_at')::timestamptz;",
        """    IF p_policy ? 'language_profile' AND (
        p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v8'
        OR jsonb_typeof(p_policy->'language_profile') IS DISTINCT FROM 'string'
        OR COALESCE(p_policy->>'language_profile','') NOT IN (
            'igdb-language-profile-request-v1','igdb-language-profile-request-v2')
        OR jsonb_typeof(p_policy->'profile_permission') IS DISTINCT FROM 'object')
    THEN RAISE EXCEPTION 'Uniform language profile selection unavailable.'; END IF;
    starts:=(p_policy->>'starts_at')::timestamptz;""",
    )


_LANGUAGE_GRAPH = (
    """
    IF p_plan->>'version' NOT IN ('strategic-competition-plan-v8','strategic-competition-plan-v9') THEN
        IF p_document ? 'language_profiles'
        THEN RAISE EXCEPTION 'Legacy collection cannot acquire language coverage.'; END IF;
        RETURN;
    END IF;
    languages:=p_document->'language_profiles';
    IF jsonb_typeof(languages) IS DISTINCT FROM 'array'
    THEN RAISE EXCEPTION 'Collection language inventory unavailable.'; END IF;
    IF jsonb_array_length(languages)<>jsonb_array_length(identities)
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(languages)
            GROUP BY value#>>'{request,igdb_id}' HAVING count(*)>1)
    THEN RAISE EXCEPTION 'Collection language inventory differs.'; END IF;
    FOR language_row IN SELECT value FROM jsonb_array_elements(languages) LOOP
        IF jsonb_typeof(language_row) IS DISTINCT FROM 'object'
        THEN RAISE EXCEPTION 'Collection language row unavailable.'; END IF;
        IF (SELECT count(*) FROM jsonb_object_keys(language_row))<>(CASE WHEN p_plan->>'version'='strategic-competition-plan-v9' THEN 6 ELSE 5 END)
           OR language_row-(ARRAY['request','identity_sha256','coverage','use','content_sha256'] ||
                CASE WHEN p_plan->>'version'='strategic-competition-plan-v9' THEN ARRAY['multiplayer'] ELSE ARRAY[]::text[] END)<>'{}'::jsonb
           OR jsonb_typeof(language_row->'request') IS DISTINCT FROM 'object'
           OR jsonb_typeof(language_row->'use') IS DISTINCT FROM 'object'
           OR jsonb_typeof(language_row->'coverage') IS DISTINCT FROM 'object'
        THEN RAISE EXCEPTION 'Collection language fields differ.'; END IF;
        SELECT value INTO identity_row FROM jsonb_array_elements(identities)
            WHERE value#>'{content,igdb_id}'=language_row#>'{request,igdb_id}';
        IF identity_row IS NULL
           OR (SELECT count(*) FROM jsonb_object_keys(language_row->'request'))<>2
           OR (language_row->'request')-ARRAY['version','igdb_id']<>'{}'::jsonb
           OR language_row#>>'{request,version}' IS DISTINCT FROM (CASE WHEN p_plan->>'version'='strategic-competition-plan-v9'
                THEN 'igdb-language-profile-request-v2' ELSE 'igdb-language-profile-request-v1' END)
           OR language_row->>'identity_sha256' IS DISTINCT FROM
                encode(sha256(gmi.news_binding_canonical(identity_row,0)),'hex')
           OR (SELECT count(*) FROM jsonb_object_keys(language_row->'use'))<>3
           OR (language_row->'use')-ARRAY['version','request_sha256','profile_use']<>'{}'::jsonb
           OR language_row#>>'{use,version}' IS DISTINCT FROM 'igdb-language-profile-use-v1'
           OR language_row#>'{use,profile_use}' IS DISTINCT FROM identity_row#>'{profile,use}'
        THEN RAISE EXCEPTION 'Collection language identity or purpose differs.'; END IF;
        query_text:='where id = '||(language_row#>>'{request,igdb_id}')||CASE WHEN
            p_plan->>'version'='strategic-competition-plan-v9' THEN E';\nfields __PLAY_FIELDS__;\nlimit 1;'
            ELSE E';\nfields __LANGUAGE_FIELDS__;\nlimit 1;' END;
        request_hash:=encode(sha256(gmi.news_binding_canonical(jsonb_build_object(
            'version',language_row#>>'{request,version}','query',query_text),0)),'hex');
        coverage:=language_row->'coverage';
        -- Reuse the exact canonical envelope for its hash and coverage byte count.
        -- Replacing coverage with null gives the envelope overhead without
        -- serializing the large coverage a second time. The full envelope still
        -- receives the original depth, size, integer and escaping validation.
        coverage_content:=gmi.news_binding_canonical(jsonb_build_object(
            'request_sha256',request_hash,
            'identity_sha256',language_row->>'identity_sha256',
            'coverage',coverage),0);
        coverage_bytes:=octet_length(coverage_content)
            -octet_length(gmi.news_binding_canonical(jsonb_build_object(
                'request_sha256',request_hash,
                'identity_sha256',language_row->>'identity_sha256',
                'coverage',NULL),0))+4;
__PLAY_GUARD__
        IF language_row#>>'{use,request_sha256}' IS DISTINCT FROM request_hash
           OR coverage->'igdb_id' IS DISTINCT FROM identity_row#>'{content,igdb_id}'
           OR coverage->>'retrieved_at' IS DISTINCT FROM identity_row#>>'{profile,content,retrieved_at}'
           OR language_row->>'content_sha256' IS DISTINCT FROM
                encode(sha256(coverage_content),'hex')
        THEN RAISE EXCEPTION 'Collection language query, time or content differs.'; END IF;
        IF (SELECT count(*) FROM jsonb_object_keys(coverage))<>12
           OR coverage-ARRAY['version','igdb_id','retrieved_at','scope','platform_scope',
                'completeness','absence','state','rows','omissions','reason','returned_count']<>'{}'::jsonb
           OR coverage->>'version' IS DISTINCT FROM 'igdb-language-supports-v1'
           OR coverage->>'scope' IS DISTINCT FROM 'exact_igdb_game_record'
           OR coverage->>'platform_scope' IS DISTINCT FROM 'not_supplied'
           OR coverage->>'completeness' IS DISTINCT FROM 'bounded_supplier_list'
           OR coverage->>'absence' IS DISTINCT FROM 'unknown_not_unsupported'
           OR COALESCE(coverage->>'state','') NOT IN ('available','partial','unavailable')
           OR jsonb_typeof(coverage->'rows') IS DISTINCT FROM 'array'
           OR jsonb_typeof(coverage->'omissions') IS DISTINCT FROM 'array'
           OR coverage_bytes>131072
        THEN RAISE EXCEPTION 'Collection language coverage envelope differs.'; END IF;
        IF jsonb_array_length(coverage->'rows')+jsonb_array_length(coverage->'omissions')>192
           OR (coverage->'returned_count'<>'null'::jsonb AND (
                jsonb_typeof(coverage->'returned_count') IS DISTINCT FROM 'number'
                OR COALESCE(coverage->>'returned_count','') !~ '^(0|[1-9][0-9]{0,2})$'
                OR (coverage->>'returned_count')::integer>192))
           OR (coverage->>'state'<>'unavailable' AND (
                jsonb_array_length(coverage->'rows')=0 OR coverage->'reason'<>'null'::jsonb
                OR coverage->'returned_count' IS DISTINCT FROM to_jsonb(
                    jsonb_array_length(coverage->'rows')+jsonb_array_length(coverage->'omissions'))
                OR (coverage->>'state'='partial') IS DISTINCT FROM
                    (jsonb_array_length(coverage->'omissions')>0)))
           OR (coverage->>'state'='unavailable' AND (
                coverage->'rows'<>'[]'::jsonb OR COALESCE(coverage->>'reason','') NOT IN(
                    'not_returned','null','empty','invalid_shape','too_many_relations',
                    'projection_too_large','no_valid_rows')))
        THEN RAISE EXCEPTION 'Collection language coverage outcome differs.'; END IF;
    END LOOP;
""".replace("__LANGUAGE_FIELDS__", LANGUAGE_FIELDS.replace("'", "''"))
    .replace("__PLAY_FIELDS__", PLAY_STRUCTURE_FIELDS.replace("'", "''"))
    .replace("__PLAY_GUARD__", PLAY_GUARD)
)


def identities(previous: str) -> str:
    value = replace_once(
        previous,
        "profile jsonb; edge jsonb; provider jsonb; position bigint; number text;",
        "profile jsonb; edge jsonb; provider jsonb; position bigint; number text;\n"
        "    languages jsonb; language_row jsonb; coverage jsonb; query_text text; request_hash text;\n"
        "    coverage_content bytea; coverage_bytes integer; play jsonb; play_row jsonb;",
    )
    value = replace_once(
        value,
        "'strategic-competition-plan-v6','strategic-competition-plan-v7')",
        "'strategic-competition-plan-v6','strategic-competition-plan-v7','strategic-competition-plan-v8','strategic-competition-plan-v9')",
    )
    value = replace_once(
        value,
        "IF p_plan->>'version'<>'strategic-competition-plan-v7' THEN",
        "IF p_plan->>'version' NOT IN ('strategic-competition-plan-v7','strategic-competition-plan-v8','strategic-competition-plan-v9') THEN",
    )
    value = replace_once(
        value,
        "OR p_document ? 'news_identities'",
        "OR p_document ? 'news_identities' OR p_document ? 'language_profiles'",
    )
    value = replace_once(
        value,
        "IF p_document->>'schema_version' IS DISTINCT FROM 'strategy_evidence_v3'",
        "IF p_document->>'schema_version' IS DISTINCT FROM (CASE WHEN p_plan->>'version'='strategic-competition-plan-v9' THEN 'strategy_evidence_v7' WHEN p_plan->>'version'='strategic-competition-plan-v8' THEN 'strategy_evidence_v6' ELSE 'strategy_evidence_v3' END)",
    )
    return replace_once(
        value,
        "        END LOOP;\n    END LOOP;\nEND;\n",
        "        END LOOP;\n    END LOOP;\n" + _LANGUAGE_GRAPH + "END;\n",
    )
