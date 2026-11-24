"""Derive the same source proof at fresh registration and historical replay."""

from collections.abc import Callable
from functools import partial

from game_market_intel.storage.postgresql.official_site_policy import (
    POLICY_PATH,
    saved_input,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.saved_original_handoff import resumable

# Static PL/pgSQL fragments transform exact installed function bodies.
# ruff: noqa: E501

MODE = "verified-official-sites-v3"

# A missing path denotes "/" for HTTP requests. No other component may change.
TARGET = """CASE
    WHEN left(raw_url,7)<>'http://' OR strpos(raw_url,'#')>0 THEN NULL
    WHEN substr(raw_url,8) ~ '^[^/?]+([?].*)?$'
    THEN 'https://'||split_part(substr(raw_url,8),'?',1)||'/'||
        substr(raw_url,8+length(split_part(substr(raw_url,8),'?',1)))
    ELSE 'https://'||substr(raw_url,8) END"""

CHECK_POLICY = """
    IF p_web->>'host_sources'='verified-official-sites-v3' THEN
        DECLARE proofs jsonb:=COALESCE(p_web->'origin_verifications','[]'::jsonb);
            item jsonb; raw_url text; target text; k text;
            fields text[]:=ARRAY['identity_stream','provider_source_id','declared_url','final_url',
                'checked_at','valid_until','certificate_not_after','page_permission_sha256','site_permission_sha256',
                'certificate_sha256','page_sha256','subject_evidence_sha256','authorization_reference','synthetic'];
        BEGIN
            IF jsonb_typeof(proofs) IS DISTINCT FROM 'array' OR jsonb_array_length(proofs)>32
                OR EXISTS(SELECT 1 FROM jsonb_array_elements(proofs) proof
                    GROUP BY proof->>'identity_stream',proof->>'provider_source_id',proof->>'final_url' HAVING count(*)>1)
            THEN RAISE EXCEPTION 'Invalid origin verification inventory.'; END IF;
            FOR item IN SELECT value FROM jsonb_array_elements(proofs) LOOP
                raw_url:=item->>'declared_url'; target:=$TARGET$;
                IF jsonb_typeof(item) IS DISTINCT FROM 'object' OR NOT item ?& fields OR item-fields<>'{}'::jsonb
                   OR EXISTS(SELECT 1 FROM unnest(fields) f WHERE f<>'synthetic'
                        AND jsonb_typeof(item->f) IS DISTINCT FROM 'string')
                   OR COALESCE(item->>'identity_stream','') NOT IN ('igdb','wikidata','steam_store')
                   OR item->>'provider_source_id' !~ (CASE WHEN item->>'identity_stream'='wikidata'
                        THEN '^Q[1-9][0-9]{0,15}$' ELSE '^[1-9][0-9]{0,15}$' END)
                   OR gmi.official_web_host_from_url(target) IS NULL OR item->>'final_url' IS DISTINCT FROM target
                   OR jsonb_typeof(item->'synthetic') IS DISTINCT FROM 'boolean'
                   OR item->'synthetic' IS DISTINCT FROM p_web#>'{page_permission,synthetic}'
                   OR item->>'page_permission_sha256' IS DISTINCT FROM
                        encode(sha256(gmi.news_binding_canonical(p_web->'page_permission',0)),'hex')
                   OR p_web#>>'{page_permission,authorization_reference}' IS DISTINCT FROM item->>'authorization_reference'
                   OR NOT (COALESCE(p_web->'page_permission','{}') @>
                        '{"collection": true,"storage": true,"model_text": true,"display": true,"export": true}'::jsonb)
                   OR char_length(item->>'authorization_reference') NOT BETWEEN 1 AND 160
                   OR EXISTS(SELECT 1 FROM unnest(ARRAY['certificate_sha256','page_sha256',
                        'subject_evidence_sha256','site_permission_sha256']) h WHERE item->>h !~ '^[0-9a-f]{64}$')
                THEN RAISE EXCEPTION 'Invalid verified site or page permission.'; END IF;
                FOREACH k IN ARRAY ARRAY['checked_at','valid_until','certificate_not_after'] LOOP
                    IF item->>k !~ '(Z|[+]00:00)$' OR NOT isfinite((item->>k)::timestamptz)
                    THEN RAISE EXCEPTION 'Invalid origin verification time.'; END IF;
                END LOOP;
                IF (item->>'checked_at')::timestamptz >= (item->>'valid_until')::timestamptz
                   OR (item->>'valid_until')::timestamptz > (item->>'certificate_not_after')::timestamptz
                THEN RAISE EXCEPTION 'Origin verification outlives its certificate.'; END IF;
            END LOOP;
        END;
        -- Quote and permission validation below is unchanged.
        p_web:=(p_web-'origin_verifications')||'{"host_sources":"selected-game-official-sites-v2"}'::jsonb;
    END IF;
""".replace("$TARGET$", TARGET)


def reservations(previous: str) -> str:
    anchor = "IF jsonb_typeof(p_web) IS DISTINCT FROM 'object'"
    return replace_once(previous, anchor, CHECK_POLICY + anchor)


def source_ready(previous: str) -> str:
    start = "IF p_stream IN ('igdb','steam_store')"
    previous = replace_once(previous, start, "DECLARE site_mode text; BEGIN " + start)
    previous = replace_once(
        previous,
        "AND EXISTS (\n            SELECT 1 FROM gmi.daily_product_operations o\n            JOIN gmi.daily_product_attempts a USING(owner_user_id,attempt_id)",
        "THEN site_mode:=(SELECT p.policy#>>'{official_web,host_sources}' FROM gmi.daily_product_operations o\n            JOIN gmi.daily_product_attempts a USING(owner_user_id,attempt_id)",
    )
    previous = replace_once(
        previous,
        "p.policy#>>'{official_web,host_sources}'='selected-game-official-sites-v2'",
        "p.policy#>>'{official_web,host_sources}' IN ('selected-game-official-sites-v2','verified-official-sites-v3')",
    )
    return replace_once(
        previous,
        "THEN RETURN jsonb_build_object('outcome','source_ready',\n            'wikidata_entity_response_bytes',1572864,'official_site_metadata',true); END IF;",
        "; IF site_mode IS NOT NULL THEN RETURN jsonb_build_object('outcome','source_ready',"
        "'wikidata_entity_response_bytes',1572864,'official_site_metadata',true)"
        "||CASE WHEN site_mode='verified-official-sites-v3' THEN '{\"official_site_http_candidates\": true}'::jsonb"
        " ELSE '{}'::jsonb END; END IF; END IF; END;",
    )


def scoped_call(previous: str, clock: str) -> str:
    mode = (
        f"CASE WHEN {POLICY_PATH}=to_jsonb('{MODE}'::text) THEN "
        "jsonb_build_object('web',execution.plan#>'{policy,official_web}',"
        "'started',gmi.news_binding_time(started),'until',gmi.news_binding_time(started+interval '240 seconds')) "
        f"ELSE {POLICY_PATH} END"
    )
    call = f"gmi.derive_selected_site_search(decode(input->>'original','hex'),{clock},"
    return replace_once(previous, call + POLICY_PATH + ")", call + mode + ")")


def publication_input(previous: str) -> str:
    # The two publication readers still contain the earlier source selector.
    return scoped_call(saved_input(previous), clock="started")


def derive(previous: str) -> str:
    previous = replace_once(
        previous,
        "BEGIN\n    IF p_mode IS NULL",
        "    upgraded boolean:=p_mode#>>'{web,host_sources}'='verified-official-sites-v3';"
        " as_of_time timestamptz; use_until timestamptz; proof jsonb; raw_url text; target text; extra jsonb;\n"
        "BEGIN\n    IF upgraded THEN\n"
        "        PERFORM gmi.official_web_policy_reservations(p_mode->'web');\n"
        "        as_of_time:=(p_mode->>'started')::timestamptz; use_until:=(p_mode->>'until')::timestamptz;\n"
        "        IF (isfinite(as_of_time) AND isfinite(use_until) AND as_of_time<=p_now AND p_now<=use_until"
        " AND use_until=as_of_time+interval '240 seconds') IS DISTINCT FROM true"
        " THEN RAISE EXCEPTION 'Invalid origin check window.'; END IF;\n    END IF;\n    IF p_mode IS NULL",
    )
    previous = replace_once(
        previous,
        "IF p_mode IS DISTINCT FROM to_jsonb",
        "IF NOT COALESCE(upgraded,false) AND p_mode IS DISTINCT FROM to_jsonb",
    )
    previous = replace_once(
        previous,
        "(source_use->>'retention_until')::timestamptz<=p_now",
        "(source_use->>'retention_until')::timestamptz<=COALESCE(use_until,p_now)",
    )
    start = "host:=gmi.official_web_host_from_url(row->>'url');"
    previous = replace_once(
        previous,
        start,
        start
        + """
            extra:='{}'::jsonb;
            IF upgraded AND host IS NULL AND left(row->>'url',7)='http://' THEN
                raw_url:=row->>'url'; target:=$TARGET$;
                IF gmi.official_web_host_from_url(target) IS NULL THEN CONTINUE; END IF;
                SELECT item INTO proof FROM jsonb_array_elements(p_mode#>'{web,origin_verifications}')
                    WITH ORDINALITY proofs(item,ord)
                WHERE item->>'final_url'=target AND (item->>'checked_at')::timestamptz<=as_of_time
                    AND (item->>'valid_until')::timestamptz>use_until
                    AND (p_mode#>>'{web,page_permission,expires_at}' IS NULL OR (p_mode#>>'{web,page_permission,expires_at}')::timestamptz>=use_until)
                    AND (p_mode#>>'{web,page_permission,retention_until}' IS NULL OR (p_mode#>>'{web,page_permission,retention_until}')::timestamptz>use_until)
                    AND EXISTS(SELECT 1 FROM jsonb_array_elements(scope->'bindings') b
                        WHERE b->>'stream'=item->>'identity_stream' AND b->>'provider_id'=item->>'provider_source_id'
                        AND NOT COALESCE(scope#>'{edition_base,inherited_streams}' ? (b->>'stream'),false))
                ORDER BY ord LIMIT 1;
                IF proof IS NULL THEN CONTINUE; END IF;
                host:=gmi.official_web_host_from_url(target);
                extra:=jsonb_build_object('final_url',target,'verification_sha256',encode(sha256(gmi.news_binding_canonical(proof,0)),'hex'));
            END IF;""".replace("$TARGET$", TARGET),
    )
    previous = replace_once(
        previous,
        "'locator',locator,'url',row->'url'));",
        "'locator',locator,'url',row->'url')||extra);",
    )
    return replace_once(
        previous,
        "'version','selected-game-official-sites-v2','identity_sha256'",
        "'version',CASE WHEN upgraded THEN 'verified-official-sites-v3' ELSE 'selected-game-official-sites-v2' END,'identity_sha256'",
    )


TRANSFORMS: dict[str, Callable[[str], str]] = {
    "product_job_resumable(gmi.product_jobs)": resumable,
    "official_web_policy_reservations(jsonb)": reservations,
    "joint_source_command_before_trial(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)": source_ready,
    "derive_selected_site_search(bytea,timestamp with time zone,jsonb)": derive,
    "require_official_web_registration_internal(uuid,bytea)": partial(
        scoped_call, clock="stamp"
    ),
    "read_event_model_input_internal(uuid,uuid,integer)": partial(
        scoped_call, clock="started"
    ),
    "read_event_accounting_input_internal(uuid,uuid,integer)": partial(
        scoped_call, clock="started"
    ),
    "read_completed_event_model_input_internal(uuid,uuid)": publication_input,
    "read_event_absence_input_internal(uuid,uuid)": publication_input,
}
