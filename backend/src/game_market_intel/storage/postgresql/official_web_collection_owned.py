"""Restricted transitions for registered web calls; inactive successor.

No registration, money/credit settlement or fresh page authority is granted.
Dispatch/publication require the current original worker and C phase. Response
metadata and known-unsent release retain immutable origin proof after expiry.
"""
# Fixed SQL transformations/identifiers, no caller-selected SQL.
# ruff: noqa: E501

from game_market_intel.storage.postgresql import (
    official_web_completion_schema as completion,
)
from game_market_intel.storage.postgresql import official_web_source_schedule as source
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

ORIGIN_SIGNATURE = "require_official_web_collection_origin_internal(uuid,uuid,text)"
CURRENT_SIGNATURE = "require_official_web_collection_current_internal(uuid,uuid)"
COMMAND_SIGNATURE = (
    "command_official_web_collection(uuid,integer,bytea,bytea,integer,text,bytea)"
)

ORIGIN = replace_once(
    completion.REQUIRE,
    "CREATE FUNCTION gmi.require_official_web_completion_internal(",
    "CREATE FUNCTION gmi.require_official_web_collection_origin_internal(",
)
ORIGIN = replace_once(
    ORIGIN,
    "AND a.binding_sha256=p_binding AND r.record->>'dispatched_at' IS NOT NULL;",
    "AND a.binding_sha256=p_binding;",
)
CURRENT = replace_once(
    source.REQUIRE,
    "CREATE FUNCTION gmi.require_official_web_source_turn(",
    "CREATE FUNCTION gmi.require_official_web_collection_current_internal(",
)
CURRENT = replace_once(
    CURRENT,
    "AND r.record->>'state'='reserved' AND r.revision=1",
    "AND r.record->>'state' IN('reserved','returned')",
)

COMMAND = """
CREATE FUNCTION gmi.command_official_web_collection(
    p_owner uuid,p_product_revision integer,p_before bytea,p_after bytea,
    p_journal_revision integer,p_action text,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_owned_collection$
DECLARE v jsonb; b jsonb; operation uuid; stamp timestamptz; turn gmi.source_turns%ROWTYPE;
BEGIN
    IF p_action IS NULL OR p_action NOT IN('dispatch','observe','project','fail','release')
       OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 262144
    THEN RAISE EXCEPTION 'Web collection action unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb; b:=v->'binding';
    operation:=(b->>'operation_id')::uuid;
    PERFORM gmi.require_official_web_collection_origin_internal(p_owner,operation,
        encode(sha256(gmi.news_binding_canonical(b,0)),'hex'));
    -- Acquire the same order as the private command before any owner/job row.
    -- Metadata and projection updates do not acquire the global money control.
    PERFORM gmi.password_policy_lock();
    IF p_action IN('dispatch','release') THEN
        PERFORM gmi.lock_official_web_money_internal(p_owner);
    END IF;
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web collection owner unavailable.'; END IF;
    IF p_action IN('dispatch','project') THEN
        PERFORM gmi.require_official_web_collection_current_internal(p_owner,operation);
        IF p_action='dispatch' THEN
            SELECT * INTO turn FROM gmi.source_turns
              WHERE owner_user_id=p_owner AND operation_id=operation AND provider='tavily'
                AND purpose='report' AND step=CASE b#>>'{request,version}'
                    WHEN 'official-web-search-v1' THEN 'official-web-search'
                    WHEN 'official-web-extract-v1' THEN 'official-web-extract' END
              FOR UPDATE;
            stamp:=clock_timestamp();
            IF turn.request_id IS NULL OR turn.state<>'running' OR turn.lease_until<=stamp
               OR turn.parent_deadline<=stamp
               OR turn.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
               OR turn.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
               OR turn.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
            THEN RAISE EXCEPTION 'Web dispatch requires its active source turn.'; END IF;
        END IF;
        -- Check again after all potentially blocking row acquisition.
        stamp:=clock_timestamp();
        IF (b->>'deadline_at')::timestamptz<=stamp
           OR (b#>>'{provider_permission,expires_at}')::timestamptz<=stamp
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(b->'page_permissions') page
                WHERE (page#>>'{permission,expires_at}')::timestamptz<=stamp)
        THEN RAISE EXCEPTION 'Web collection permission expired.'; END IF;
    END IF;
    -- The private owner atomically compares canonical prior/result, journal,
    -- product/day counters, allowance and shared USD. No commit or retry here.
    RETURN gmi.official_web_product_command_internal(p_owner,p_product_revision,
        p_before,p_after,p_journal_revision,p_action,p_content);
END;
$web_owned_collection$;
"""

FUNCTIONS = (
    (ORIGIN_SIGNATURE, ORIGIN),
    (CURRENT_SIGNATURE, CURRENT),
    (COMMAND_SIGNATURE, COMMAND),
)


def security_statements() -> tuple[str, ...]:
    return (
        *(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner"
            for signature, _ in FUNCTIONS
        ),
        *(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
            for signature, _ in FUNCTIONS
        ),
        f"GRANT EXECUTE ON FUNCTION gmi.{COMMAND_SIGNATURE} TO gmi_authenticated_runtime",
    )
