"""Inactive commercial turns on the existing shared supplier queue.

Waiting checks immutable custody and current source/execution authority without
taking the model-fee lock. Actual dispatch still rederives the entire saved
input through automatic_gamalytic_collection_command. No new capacity or grants.
"""

from game_market_intel.storage.postgresql import news_source_schedule as news
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL and exact predecessor anchors; never request-selected identifiers.
# ruff: noqa: E501
REQUIRE_SIGNATURE = "require_gamalytic_source_turn(uuid,uuid)"
DDL = """
ALTER TABLE gmi.source_turns DROP CONSTRAINT source_turns_provider_check;
ALTER TABLE gmi.source_turns ADD CONSTRAINT source_turns_provider_check
    CHECK(provider IN ('igdb','wikidata','steam','opencritic','itad','gamalytic'));
""" + replace_once(
    news.DDL,
    "    OR (purpose='report' AND provider='steam' AND step ~ '^news-[0-5]$')",
    "    OR (purpose='report' AND provider='steam' AND step ~ '^news-[0-5]$')\n"
    "    OR (purpose='report' AND provider='gamalytic' AND step='gamalytic-detail')",
)

REQUIRE = """
CREATE FUNCTION gmi.require_gamalytic_source_turn(p_owner uuid,p_operation uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_source$
DECLARE job gmi.product_jobs%ROWTYPE; stamp timestamptz:=clock_timestamp();
BEGIN
    -- The caller holds policy -> owner. Lock only this job, before queue control.
    -- Phase and call bytes were independently derived at reservation; a turn
    -- cannot publish or dispatch them and does not allocate another allowance.
    IF p_owner IS NULL OR p_operation IS NULL OR p_owner IS DISTINCT FROM
        NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Commercial source owner unavailable.'; END IF;
    SELECT j.* INTO job FROM gmi.gamalytic_collection_records r
        JOIN gmi.gamalytic_collection_phases f
            ON f.owner_user_id=r.owner_user_id AND f.attempt_id=r.attempt_id
        JOIN gmi.product_jobs j ON j.owner_user_id=r.owner_user_id AND j.request_id=r.attempt_id
        JOIN gmi.automatic_research_plans e ON e.owner_user_id=j.owner_user_id AND e.attempt_id=j.request_id
        JOIN gmi.uniform_research_policies p ON p.revision=e.policy_revision
        JOIN gmi.uniform_research_control u ON u.singleton=1 AND u.enabled AND u.revision=p.revision
        JOIN gmi.gamalytic_allowance_requests a ON a.operation_id=r.operation_id
        JOIN gmi.gamalytic_allowance_policies s ON s.sha256=a.allowance_sha256
        JOIN gmi.gamalytic_allowance_control c ON c.singleton=1 AND c.revision=s.revision
        WHERE r.owner_user_id=p_owner AND r.operation_id=p_operation
            AND r.binding_sha256=encode(sha256(r.binding_content),'hex')
            AND r.binding=convert_from(r.binding_content,'UTF8')::jsonb
            AND r.receipt->>'state'='reserved' AND a.state='reserved'
            AND a.owner_user_id=p_owner AND a.attempt_id=r.attempt_id
            AND a.binding_sha256=r.binding_sha256
            AND a.allowance_sha256=r.binding->>'supplier_allowance_sha256'
            AND s.policy->'enabled'='true'::jsonb
            AND f.sha256=encode(sha256(f.content),'hex')
            AND f.binding=convert_from(f.content,'UTF8')::jsonb
            AND EXISTS(SELECT 1 FROM jsonb_array_elements(gmi.gamalytic_phase_calls_internal(f.content)) call
                WHERE gmi.news_binding_canonical(call,0)=r.binding_content)
            AND f.binding->>'request_sha256'=j.request_sha256
            AND f.binding->>'execution_sha256'=e.sha256
            AND f.binding->>'policy_sha256'=p.sha256
            AND e.sha256=encode(sha256(e.content),'hex')
            AND e.plan=convert_from(e.content,'UTF8')::jsonb AND e.plan->'policy'=p.policy
            AND p.sha256=encode(sha256(p.content),'hex')
            AND p.policy=convert_from(p.content,'UTF8')::jsonb
            AND (p.policy->>'starts_at')::timestamptz<=stamp
            AND (p.policy->'expires_at'='null'::jsonb OR (p.policy->>'expires_at')::timestamptz>stamp)
            AND j.execution_checkpoint_sha256=encode(sha256(j.execution_checkpoint_content),'hex')
            AND convert_from(j.execution_checkpoint_content,'UTF8')::jsonb#>'{current}'
                =f.binding#>'{preview,phase}'
            AND j.session_deadline>=(f.binding#>>'{preview,phase,deadline_at}')::timestamptz
            AND (r.binding->>'created_at')::timestamptz<=stamp
            AND (r.binding->>'deadline_at')::timestamptz>stamp
            AND (r.binding#>>'{permission,expires_at}')::timestamptz>stamp
        FOR UPDATE OF j;
    IF job.request_id IS NULL OR gmi.require_product_job_lease(job,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Commercial source phase or allowance unavailable.'; END IF;
    RETURN true;
END;
$gamalytic_source$;
"""


def source(previous: str) -> str:
    return replace_once(
        previous,
        "    IF p_family='news' OR EXISTS(SELECT 1 FROM gmi.news_collection_runs",
        """    IF EXISTS(SELECT 1 FROM gmi.gamalytic_collection_records WHERE operation_id=p_operation)
        OR EXISTS(SELECT 1 FROM gmi.gamalytic_collection_phases WHERE operation_id=p_operation) THEN
        IF p_family<>'report' THEN RAISE EXCEPTION 'Commercial source family differs.'; END IF;
        RETURN gmi.require_gamalytic_source_turn(p_owner,p_operation);
    END IF;
    IF p_family='news' OR EXISTS(SELECT 1 FROM gmi.news_collection_runs""",
    )


def parent(previous: str) -> str:
    return replace_once(
        previous,
        "    IF p_purpose='report' AND EXISTS(SELECT 1 FROM gmi.news_collection_runs",
        """    IF p_purpose='report' AND EXISTS(SELECT 1 FROM gmi.gamalytic_collection_records
        WHERE operation_id=p_operation) THEN
        SELECT least((r.binding->>'deadline_at')::timestamptz,j.execution_deadline,
            (f.binding#>>'{preview,phase,deadline_at}')::timestamptz) INTO end_at
        FROM gmi.gamalytic_collection_records r
            JOIN gmi.gamalytic_collection_phases f
                ON f.owner_user_id=r.owner_user_id AND f.attempt_id=r.attempt_id
            JOIN gmi.product_jobs j ON j.owner_user_id=r.owner_user_id AND j.request_id=r.attempt_id
        WHERE r.owner_user_id=p_owner AND r.operation_id=p_operation
            AND r.receipt->>'state'='reserved'
            AND EXISTS(SELECT 1 FROM jsonb_array_elements(gmi.gamalytic_phase_calls_internal(f.content)) call
                WHERE gmi.news_binding_canonical(call,0)=r.binding_content)
            AND j.session_id=session_value AND j.credential_digest=credential
            AND j.session_policy=NULLIF(current_setting('app.password_policy_version',true),'')
            AND j.state='processing' AND j.closed_at IS NULL
            AND convert_from(j.execution_checkpoint_content,'UTF8')::jsonb#>'{current}'
                =f.binding#>'{preview,phase}';
    ELSIF p_purpose='report' AND EXISTS(SELECT 1 FROM gmi.news_collection_runs""",
    )


def command(previous: str) -> str:
    value = replace_once(
        previous,
        "p_provider NOT IN ('igdb','wikidata','steam','opencritic','itad')",
        "p_provider NOT IN ('igdb','wikidata','steam','opencritic','itad','gamalytic')",
    )
    value = replace_once(
        value,
        "    PERFORM singleton FROM gmi.source_schedule_control WHERE singleton=1 FOR UPDATE;",
        """    IF p_action IN ('enter','claim') AND (p_provider='gamalytic' OR p_step='gamalytic-detail'
        OR EXISTS(SELECT 1 FROM gmi.gamalytic_collection_records WHERE operation_id=p_operation)) THEN
        IF p_purpose<>'report' OR p_provider<>'gamalytic' OR p_step<>'gamalytic-detail'
           OR NOT EXISTS(SELECT 1 FROM gmi.gamalytic_collection_records
                WHERE owner_user_id=p_owner AND operation_id=p_operation)
        THEN RAISE EXCEPTION 'Commercial source step unavailable.'; END IF;
    END IF;
    PERFORM singleton FROM gmi.source_schedule_control WHERE singleton=1 FOR UPDATE;""",
    )
    value = replace_once(
        value,
        "            WHEN p_purpose='report' THEN CASE p_step",
        """            WHEN p_purpose='report' AND p_provider='gamalytic' AND p_step='gamalytic-detail' THEN 30
            WHEN p_purpose='report' THEN CASE p_step""",
    )
    return replace_once(
        value,
        "                    WHEN p_step IN ('steam_store','steam_reviews') THEN 'steam' ELSE p_step END)",
        """                    WHEN p_step='gamalytic-detail' THEN 'gamalytic'
                    WHEN p_step IN ('steam_store','steam_reviews') THEN 'steam' ELSE p_step END)""",
    )
