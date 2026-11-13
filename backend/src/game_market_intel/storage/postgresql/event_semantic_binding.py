"""SC53 candidate: names from sealed custody, with unchanged model/fee authority."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed successor SQL; source names remain JSON data, never SQL identifiers.
# ruff: noqa: E501
PROMPT_SHA256 = (
    "242d1e030572ddeac0e7c715a04bc0eeefd0151083c4cf7dd2dea1dcd5bf56ee",
    "3f9aa49a77caaeefcf0476c3d8b292bdeae2cb2040a188f4f32e4ee3c0e279bb",
)

_SUBJECTS = """
    -- Name only the exact model-permitted inventory. The preceding readers
    -- already authenticated the original, candidate bundle and current custody.
    original_name:=convert_from(decode(input->>'original','hex'),'UTF8')::jsonb;
    bundle_names:=convert_from(decode(input->>'bundle','hex'),'UTF8')::jsonb;
    subject_names:='[]'::jsonb;
    FOR subject_key IN SELECT DISTINCT CASE r->>'version'
        WHEN 'retained-official-web-excerpt-v1' THEN r#>>'{request,search,scope,subject_id}'
        ELSE r#>>'{request,subject_id}' END
        FROM jsonb_array_elements(records) r WHERE r#>>'{use,model_text}'='true'
        ORDER BY 1 LOOP
        IF subject_key='subject-0' THEN
            subject_name:=original_name#>>'{descriptor,scope,research_object,title}';
            identity_hash:=input#>>'{attempt,original,content_sha256}';
            IF identity_hash IS DISTINCT FROM encode(sha256(decode(input->>'original','hex')),'hex')
            THEN RAISE EXCEPTION 'Event name original custody differs.'; END IF;
        ELSE
            SELECT count(*) INTO identity_count
                FROM jsonb_array_elements(COALESCE(bundle_names->'news_identities','[]'::jsonb)) i
                WHERE 'igdb-'||(i#>>'{content,igdb_id}')=subject_key;
            IF identity_count<>1
            THEN RAISE EXCEPTION 'Event name requires one retained identity.'; END IF;
            SELECT i INTO identity_name
                FROM jsonb_array_elements(bundle_names->'news_identities') i
                WHERE 'igdb-'||(i#>>'{content,igdb_id}')=subject_key;
            identity_hash:=encode(sha256(gmi.news_binding_canonical(identity_name,0)),'hex');
            subject_name:=identity_name#>>'{profile,content,profile,canonical_title}';
            IF identity_name#>>'{profile,use,model_text}' IS DISTINCT FROM 'true'
               OR (identity_name#>>'{profile,content,retrieved_at}')::timestamptz>stamp
               OR (identity_name#>>'{profile,use,retention_until}')::timestamptz<=stamp
               OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(journal.binding#>'{plan,sources}') s
                    WHERE s#>>'{request,subject_id}'=subject_key
                        AND s->>'identity_sha256'=identity_hash)
            THEN RAISE EXCEPTION 'Event name lacks its current permitted identity.'; END IF;
        END IF;
        IF subject_key IS NULL OR subject_name IS NULL OR length(btrim(subject_name))=0
           OR length(subject_name)>200 OR identity_hash IS NULL OR identity_hash!~'^[0-9a-f]{64}$'
        THEN RAISE EXCEPTION 'Event subject name unavailable.'; END IF;
        subject_names:=subject_names||jsonb_build_array(jsonb_build_object(
            'subject_id',subject_key,'name',subject_name,'identity_sha256',identity_hash));
    END LOOP;
    IF jsonb_array_length(subject_names) NOT BETWEEN 1 AND 6
    THEN RAISE EXCEPTION 'Event subject inventory unavailable.'; END IF;
"""


def input_names(previous: str) -> str:
    """Apply equally to running and completed readers; preserve all old guards."""
    value = replace_once(
        previous,
        "    steam jsonb; pages jsonb; records jsonb; scope jsonb; journal_value jsonb;",
        """    steam jsonb; pages jsonb; records jsonb; scope jsonb; journal_value jsonb;
    original_name jsonb; bundle_names jsonb; identity_name jsonb; subject_names jsonb;
    subject_key text; subject_name text; identity_hash text; identity_count integer;""",
    )
    return replace_once(
        value,
        """    RETURN gmi.news_binding_canonical(jsonb_build_object('scope',scope,'records',records,
        'cost',policy#>'{news,cost}','authorization_reference',policy->'authorization_reference'),0);""",
        _SUBJECTS
        + """    RETURN gmi.news_binding_canonical(jsonb_build_object('scope',scope,'records',records,
        'subjects',subject_names,
        'cost',policy#>'{news,cost}','authorization_reference',policy->'authorization_reference'),0);""",
    )


def reserve(previous: str) -> str:
    """Fresh modern dispatch requires v3, with exactly the same two fee stages."""
    value = replace_once(
        previous,
        "expected:=jsonb_build_object('version','news-model-binding-v2','scope',scope,",
        "expected:=jsonb_build_object('version','news-model-binding-v3','subjects',input->'subjects','scope',scope,",
    )
    return replace_once(
        value,
        """'research_prompt_sha256',CASE WHEN has_web THEN
                'c9ac1ccd7702f703fb72a5307a782f2a6f7361c7ae7ddfad547b0d48a556e525'
                ELSE '3ca72f9f5599d533ffcf731af2e6e49469eb0cbaba11a204343dd22449e43bb3' END,
            'review_prompt_sha256',CASE WHEN has_web THEN
                '2997f7f80b22ec6300c9694c7ccbe4048dca0c90d2b0eb65b4968792546e3892'
                ELSE '8ff2d1157373af45406b42ea2979ed372b50b6d8b6d35be25f7062fd4a7d0087' END,""",
        f"""'research_prompt_sha256','{PROMPT_SHA256[0]}',
            'review_prompt_sha256','{PROMPT_SHA256[1]}',""",
    )


def command(previous: str) -> str:
    value = replace_once(
        previous,
        "IF item.binding->>'version'='news-model-binding-v2' THEN",
        "IF item.binding->>'version' IN('news-model-binding-v2','news-model-binding-v3') THEN",
    )
    return replace_once(
        value,
        """            IF item.binding->'scope' IS DISTINCT FROM input->'scope'
               OR item.binding->'cost' IS DISTINCT FROM input->'cost'""",
        """            IF item.binding->'scope' IS DISTINCT FROM input->'scope'
               OR (item.binding->>'version'='news-model-binding-v3'
                   AND item.binding->'subjects' IS DISTINCT FROM input->'subjects')
               OR item.binding->'cost' IS DISTINCT FROM input->'cost'""",
    )
