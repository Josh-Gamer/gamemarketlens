"""Official-web turns on the existing shared source queue, inactive successor.

Queue admission verifies an already registered call and its original job/phase.
It cannot create a call, grant page rights, reserve money/credits or dispatch HTTP.
Fresh dispatch still requires the owned collection admission and supplier guard.
"""
# Fixed predecessor anchors and SQL; no caller-selected identifiers.
# ruff: noqa: E501

from game_market_intel.storage.postgresql import gamalytic_source_schedule as commercial
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

REQUIRE_SIGNATURE = "require_official_web_source_turn(uuid,uuid)"
DDL = replace_once(
    commercial.DDL,
    "CHECK(provider IN ('igdb','wikidata','steam','opencritic','itad','gamalytic'));",
    "CHECK(provider IN ('igdb','wikidata','steam','opencritic','itad','gamalytic','tavily'));",
)
DDL = replace_once(
    DDL,
    "    OR (purpose='report' AND provider='gamalytic' AND step='gamalytic-detail')",
    "    OR (purpose='report' AND provider='gamalytic' AND step='gamalytic-detail')\n"
    "    OR (purpose='report' AND provider='tavily' AND step IN('official-web-search','official-web-extract'))",
)

REQUIRE = """
CREATE FUNCTION gmi.require_official_web_source_turn(p_owner uuid,p_operation uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_source_turn$
DECLARE job gmi.product_jobs%ROWTYPE; stamp timestamptz:=clock_timestamp();
BEGIN
    -- The source hook holds policy -> owner. Never acquire money/allowance locks
    -- while waiting, or acquire an owner/job after the shared queue control.
    IF p_owner IS NULL OR p_operation IS NULL OR p_owner IS DISTINCT FROM
        NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Web source owner unavailable.'; END IF;
    SELECT j.* INTO job FROM gmi.official_web_collection_records r
      JOIN gmi.official_web_completion_authority a
        ON a.owner_user_id=r.owner_user_id AND a.operation_id=r.operation_id
          AND a.binding_sha256=r.binding_sha256
      JOIN gmi.product_jobs j ON j.owner_user_id=r.owner_user_id AND j.request_id=r.attempt_id
      JOIN gmi.automatic_research_plans e ON e.owner_user_id=j.owner_user_id AND e.attempt_id=j.request_id
      JOIN gmi.uniform_research_policies p ON p.sha256=r.record#>>'{binding,policy_sha256}'
      JOIN gmi.uniform_research_control c ON c.singleton=1 AND c.enabled AND c.revision=p.revision
      CROSS JOIN LATERAL (SELECT r.record->'binding' AS b) v
      WHERE r.owner_user_id=p_owner AND r.operation_id=p_operation
        AND r.record->>'state'='reserved' AND r.revision=1
        AND r.record=convert_from(r.content,'UTF8')::jsonb
        AND r.binding_sha256=encode(sha256(gmi.news_binding_canonical(v.b,0)),'hex')
        AND v.b->>'request_sha256'=j.request_sha256
        AND v.b->>'parent_execution_sha256'=e.sha256
        AND e.sha256=encode(sha256(e.content),'hex')
        AND e.plan=convert_from(e.content,'UTF8')::jsonb
        AND e.plan->>'version'='automatic-research-plan-v7'
        AND e.plan->'policy'=p.policy AND p.policy=convert_from(p.content,'UTF8')::jsonb
        AND p.sha256=encode(sha256(p.content),'hex')
        AND p.policy->>'version'='uniform-research-policy-v9'
        AND (p.policy->>'starts_at')::timestamptz<=stamp
        AND (p.policy->'expires_at'='null'::jsonb OR (p.policy->>'expires_at')::timestamptz>stamp)
        AND v.b->'supplier_quote'=p.policy->'official_web'->CASE
            WHEN v.b#>>'{request,version}'='official-web-search-v1' THEN 'search_quote'
            WHEN v.b#>>'{request,version}'='official-web-extract-v1' THEN 'extract_quote' END
        AND ((v.b->'provider_permission')-'expires_at')=((p.policy#>'{official_web,provider_permission}')-'expires_at')
        AND ((p.policy#>'{official_web,provider_permission,expires_at}')='null'::jsonb
            OR (p.policy#>>'{official_web,provider_permission,expires_at}')::timestamptz>=(v.b->>'deadline_at')::timestamptz)
        AND (v.b->>'created_at')::timestamptz<=stamp AND (v.b->>'deadline_at')::timestamptz>stamp
        AND (v.b#>>'{provider_permission,expires_at}')::timestamptz>stamp
        AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(v.b->'page_permissions') page
            WHERE (page#>>'{permission,expires_at}')::timestamptz<=stamp)
        AND a.session_id=j.session_id AND a.credential_digest=j.credential_digest
        AND a.session_policy=j.session_policy AND a.session_deadline=j.session_deadline
        AND a.worker_id=j.worker_id AND a.fence=j.fence
        AND (v.b->>'deadline_at')::timestamptz<=j.execution_deadline
        AND (v.b->>'deadline_at')::timestamptz<=j.session_deadline
        AND (v.b->>'deadline_at')::timestamptz<=
            (convert_from(j.execution_checkpoint_content,'UTF8')::jsonb#>>'{current,deadline_at}')::timestamptz
      FOR UPDATE OF j;
    IF job.request_id IS NULL
       OR gmi.require_product_job_source_phase(job,'news') IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Web source phase or original authority unavailable.'; END IF;
    RETURN true;
END;
$web_source_turn$;
"""


def source(previous: str) -> str:
    if "gmi.require_official_web_source_turn(" in previous:
        raise ValueError("Web source successor is already installed.")
    return replace_once(
        previous,
        "    IF EXISTS(SELECT 1 FROM gmi.gamalytic_collection_records WHERE operation_id=p_operation)",
        """    IF EXISTS(SELECT 1 FROM gmi.official_web_collection_records WHERE operation_id=p_operation) THEN
        IF p_family<>'report' THEN RAISE EXCEPTION 'Web source family differs.'; END IF;
        RETURN gmi.require_official_web_source_turn(p_owner,p_operation);
    END IF;
    IF EXISTS(SELECT 1 FROM gmi.gamalytic_collection_records WHERE operation_id=p_operation)""",
    )


def parent(previous: str) -> str:
    return replace_once(
        previous,
        "    IF p_purpose='report' AND EXISTS(SELECT 1 FROM gmi.gamalytic_collection_records",
        """    IF p_purpose='report' AND EXISTS(SELECT 1 FROM gmi.official_web_collection_records
        WHERE operation_id=p_operation) THEN
        SELECT least((r.record#>>'{binding,deadline_at}')::timestamptz,j.execution_deadline,
            (convert_from(j.execution_checkpoint_content,'UTF8')::jsonb#>>'{current,deadline_at}')::timestamptz)
        INTO end_at FROM gmi.official_web_collection_records r JOIN gmi.product_jobs j
          ON j.owner_user_id=r.owner_user_id AND j.request_id=r.attempt_id
        WHERE r.owner_user_id=p_owner AND r.operation_id=p_operation AND r.record->>'state'='reserved'
          AND j.session_id=session_value AND j.credential_digest=credential
          AND j.session_policy=NULLIF(current_setting('app.password_policy_version',true),'')
          AND j.state='processing' AND j.closed_at IS NULL
          AND convert_from(j.execution_checkpoint_content,'UTF8')::jsonb#>>'{current,phase}'='news';
    ELSIF p_purpose='report' AND EXISTS(SELECT 1 FROM gmi.gamalytic_collection_records""",
    )


def command(previous: str) -> str:
    value = replace_once(
        previous,
        "p_provider NOT IN ('igdb','wikidata','steam','opencritic','itad','gamalytic')",
        "p_provider NOT IN ('igdb','wikidata','steam','opencritic','itad','gamalytic','tavily')",
    )
    value = replace_once(
        value,
        "    PERFORM singleton FROM gmi.source_schedule_control WHERE singleton=1 FOR UPDATE;",
        """    IF p_action IN ('enter','claim') AND (p_provider='tavily' OR p_step LIKE 'official-web-%'
        OR EXISTS(SELECT 1 FROM gmi.official_web_collection_records WHERE operation_id=p_operation)) THEN
        IF p_purpose<>'report' OR p_provider<>'tavily'
           OR NOT EXISTS(SELECT 1 FROM gmi.official_web_collection_records r
                WHERE r.owner_user_id=p_owner AND r.operation_id=p_operation AND r.record->>'state'='reserved'
                  AND p_step=CASE r.record#>>'{binding,request,version}'
                    WHEN 'official-web-search-v1' THEN 'official-web-search'
                    WHEN 'official-web-extract-v1' THEN 'official-web-extract' END)
        THEN RAISE EXCEPTION 'Web source step unavailable.'; END IF;
    END IF;
    PERFORM singleton FROM gmi.source_schedule_control WHERE singleton=1 FOR UPDATE;""",
    )
    value = replace_once(
        value,
        "            WHEN p_purpose='report' THEN CASE p_step",
        """            WHEN p_purpose='report' AND p_provider='tavily'
                AND p_step IN('official-web-search','official-web-extract') THEN 30
            WHEN p_purpose='report' THEN CASE p_step""",
    )
    return replace_once(
        value,
        "                    WHEN p_step IN ('steam_store','steam_reviews') THEN 'steam' ELSE p_step END)",
        """                    WHEN p_step IN ('official-web-search','official-web-extract') THEN 'tavily'
                    WHEN p_step IN ('steam_store','steam_reviews') THEN 'steam' ELSE p_step END)""",
    )
