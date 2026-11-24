"""Run approved origin observations on the existing fair source scheduler."""

from game_market_intel.storage.postgresql import (
    official_web_wait_source as predecessor,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# ruff: noqa: E501
DDL = replace_once(
    predecessor.DDL,
    "'gamalytic','tavily'));",
    "'gamalytic','tavily','official_site'));",
)
DDL = replace_once(
    DDL,
    "    OR (purpose='report' AND provider='tavily' AND step IN('official-web-search','official-web-extract','official-web-logs'))",
    "    OR (purpose='report' AND provider='tavily' AND step IN('official-web-search','official-web-extract','official-web-logs'))\n"
    "    OR (purpose='report' AND provider='official_site' AND step IN('official-origin-robots','official-origin-page'))",
)

# The scheduler obtains policy/owner before it takes the shared queue lock.
# Dispatch must also observe its own durable claim and an active research fence.
EXISTS = "EXISTS(SELECT 1 FROM gmi.request_site_checks k WHERE k.binding->>'operation_id'=p_operation::text)"


def source(previous: str) -> str:
    anchor = "    IF EXISTS(SELECT 1 FROM gmi.official_web_collection_records WHERE operation_id=p_operation)"
    return replace_once(
        previous,
        anchor,
        f"""
    IF {EXISTS} THEN
        IF p_family<>'report' OR NOT EXISTS (
            SELECT 1 FROM gmi.request_site_checks k JOIN gmi.product_jobs j
              ON j.owner_user_id=k.owner_user_id AND j.request_id=k.attempt_id
            JOIN gmi.automatic_research_plans e ON e.owner_user_id=k.owner_user_id AND e.attempt_id=k.attempt_id
            JOIN gmi.uniform_research_control c ON c.singleton=1 AND c.enabled AND c.revision=e.policy_revision
            JOIN gmi.uniform_research_policies u ON u.revision=c.revision AND u.policy=e.plan->'policy'
            WHERE k.owner_user_id=p_owner AND k.binding->>'operation_id'=p_operation::text
              AND k.state IN ('robots_claimed','page_claimed') AND k.worker_id=j.worker_id AND k.fence=j.fence
              AND k.binding->>'plan_sha256'=e.sha256 AND e.request_sha256=j.request_sha256
              AND gmi.require_product_job_source_phase(j,'research') IS TRUE)
        THEN RAISE EXCEPTION 'Site source turn is inactive.'; END IF;
        RETURN true;
    END IF;
"""
        + anchor,
    )


def parent(previous: str) -> str:
    anchor = "    ELSIF p_purpose='report' AND EXISTS(SELECT 1 FROM gmi.official_web_collection_records"
    return replace_once(
        previous,
        anchor,
        f"""
    ELSIF p_purpose='report' AND {EXISTS} THEN
        SELECT least(j.execution_deadline,(convert_from(j.execution_checkpoint_content,'UTF8')::jsonb#>>'{{current,deadline_at}}')::timestamptz)
        INTO end_at FROM gmi.request_site_checks k JOIN gmi.product_jobs j
          ON j.owner_user_id=k.owner_user_id AND j.request_id=k.attempt_id
        WHERE k.owner_user_id=p_owner AND k.binding->>'operation_id'=p_operation::text
          AND k.state IN ('robots_claimed','page_claimed') AND k.worker_id=j.worker_id AND k.fence=j.fence
          AND j.session_id=session_value AND j.credential_digest=credential
          AND j.session_policy=NULLIF(current_setting('app.password_policy_version',true),'')
          AND j.state='processing' AND j.closed_at IS NULL;
    ELSIF p_purpose='report' AND EXISTS(SELECT 1 FROM gmi.official_web_collection_records""",
    )


def command(previous: str) -> str:
    value = replace_once(
        previous,
        "p_provider NOT IN ('igdb','wikidata','steam','opencritic','itad','gamalytic','tavily')",
        "p_provider NOT IN ('igdb','wikidata','steam','opencritic','itad','gamalytic','tavily','official_site')",
    )
    anchor = "    PERFORM singleton FROM gmi.source_schedule_control WHERE singleton=1 FOR UPDATE;"
    value = replace_once(
        value,
        anchor,
        f"""
    IF p_action IN ('enter','claim') AND (p_provider='official_site' OR p_step LIKE 'official-origin-%' OR {EXISTS}) THEN
        IF p_purpose<>'report' OR p_provider<>'official_site' OR NOT EXISTS(
            SELECT 1 FROM gmi.request_site_checks k WHERE k.owner_user_id=p_owner AND k.binding->>'operation_id'=p_operation::text
             AND ((p_step='official-origin-page' AND k.state='page_claimed') OR (p_step='official-origin-robots' AND k.state='robots_claimed')))
        THEN RAISE EXCEPTION 'Site source step differs from its claim.'; END IF;
    END IF;
"""
        + anchor,
    )
    value = replace_once(
        value,
        "            WHEN p_purpose='report' THEN CASE p_step",
        "            WHEN p_purpose='report' AND p_provider='official_site' AND p_step IN('official-origin-robots','official-origin-page') THEN 8\n"
        "            WHEN p_purpose='report' THEN CASE p_step",
    )
    anchor = "                    WHEN p_step IN ('official-web-search','official-web-extract','official-web-logs') THEN 'tavily'"
    return replace_once(
        value,
        anchor,
        "                    WHEN p_step IN ('official-origin-robots','official-origin-page') THEN 'official_site'\n"
        + anchor,
    )
