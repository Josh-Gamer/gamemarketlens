"""Inactive C turns on the existing fair source queue; no new concurrency.

Only an already persisted news run can own a turn. Registration and dispatch
still require their separate automatic identity/permission/fee binding guard.
This module neither implements that guard nor grants a runtime function.
"""

from game_market_intel.storage.postgresql.competition_source_schedule import (
    STEP_CONSTRAINT,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL and exact predecessor anchors; no request-selected identifiers.
# ruff: noqa: E501
DDL = replace_once(
    STEP_CONSTRAINT,
    "    OR (purpose='report' AND provider='itad' AND step ~ '^competition-history-[0-5]$')",
    "    OR (purpose='report' AND provider='itad' AND step ~ '^competition-history-[0-5]$')\n"
    "    OR (purpose='report' AND provider='steam' AND step ~ '^news-[0-5]$')",
)


def source(previous: str) -> str:
    value = replace_once(
        previous,
        "       OR p_family NOT IN ('joint','report')",
        "       OR p_family NOT IN ('joint','report','news')",
    )
    return replace_once(
        value,
        "    -- Both ordinary joint runs and competition collections bind their operation",
        """    IF p_family='news' OR EXISTS(SELECT 1 FROM gmi.news_collection_runs
        WHERE run_id=p_operation) THEN
        -- This family has no legacy fallback and needs no synthetic daily
        -- operation kind. The immutable run binds the original product attempt.
        SELECT request_id INTO linked FROM gmi.product_jobs j
            JOIN gmi.news_collection_runs n ON n.owner_user_id=j.owner_user_id
                AND n.attempt_id=j.request_id
            WHERE n.owner_user_id=p_owner AND n.run_id=p_operation
                AND p_family IN ('news','report') AND n.state='collecting'
                AND n.request_sha256=j.request_sha256
                AND n.session_id=j.session_id AND n.credential_digest=j.credential_digest
                AND n.session_policy=j.session_policy
                AND n.source_deadline_at=n.created_at+make_interval(
                    secs=>98*jsonb_array_length(n.collection_receipts))
                AND n.created_at=(convert_from(j.execution_checkpoint_content,'UTF8')::jsonb
                    #>>'{current,started_at}')::timestamptz;
        SELECT * INTO job FROM gmi.product_jobs
            WHERE owner_user_id=p_owner AND request_id=linked FOR UPDATE;
        IF job.request_id IS NULL THEN RAISE EXCEPTION 'News source parent unavailable.'; END IF;
        RETURN gmi.require_product_job_source_phase(job,'news');
    END IF;
    -- Both ordinary joint runs and competition collections bind their operation""",
    )


def parent(previous: str) -> str:
    return replace_once(
        previous,
        "    IF p_purpose='report' THEN",
        """    IF p_purpose='report' AND EXISTS(SELECT 1 FROM gmi.news_collection_runs
        WHERE run_id=p_operation) THEN
        -- Never borrow a joint/B deadline for a C operation, including after
        -- closure. Cleanup remains separate and cannot authorize another call.
        SELECT least(n.source_deadline_at,j.execution_deadline,
            (convert_from(j.execution_checkpoint_content,'UTF8')::jsonb
                #>>'{current,deadline_at}')::timestamptz) INTO end_at
        FROM gmi.news_collection_runs n JOIN gmi.product_jobs j
            ON j.owner_user_id=n.owner_user_id AND j.request_id=n.attempt_id
        WHERE n.owner_user_id=p_owner AND n.run_id=p_operation AND n.state='collecting'
            AND n.session_id=session_value AND n.credential_digest=credential
            AND n.session_policy=NULLIF(current_setting('app.password_policy_version',true),'')
            AND j.state='processing' AND j.closed_at IS NULL
            AND convert_from(j.execution_checkpoint_content,'UTF8')::jsonb
                #>>'{current,phase}'='news';
    ELSIF p_purpose='report' THEN""",
    )


def command(previous: str) -> str:
    value = replace_once(
        previous,
        "    PERFORM singleton FROM gmi.source_schedule_control WHERE singleton=1 FOR UPDATE;",
        """    IF p_action IN ('enter','claim') AND (p_step LIKE 'news-%'
        OR EXISTS(SELECT 1 FROM gmi.news_collection_runs WHERE run_id=p_operation)) THEN
        IF p_purpose<>'report' OR p_provider<>'steam' OR p_step !~ '^news-[0-5]$'
           OR NOT EXISTS(SELECT 1 FROM gmi.news_collection_runs n
                WHERE n.owner_user_id=p_owner AND n.run_id=p_operation AND n.state='collecting'
                    AND (n.collection_receipts->split_part(p_step,'-',2)::integer)->>'state'='reserved'
                    AND ((n.binding#>'{plan,sources}')->split_part(p_step,'-',2)::integer) IS NOT NULL)
        THEN RAISE EXCEPTION 'News source step unavailable.'; END IF;
    END IF;
    PERFORM singleton FROM gmi.source_schedule_control WHERE singleton=1 FOR UPDATE;""",
    )
    value = replace_once(
        value,
        "            WHEN p_purpose='report' THEN CASE p_step",
        """            WHEN p_purpose='report' AND p_provider='steam' AND p_step ~ '^news-[0-5]$' THEN 8
            WHEN p_purpose='report' THEN CASE p_step""",
    )
    return replace_once(
        value,
        "                    WHEN p_step IN ('steam_store','steam_reviews') THEN 'steam' ELSE p_step END)",
        """                    WHEN p_step ~ '^news-[0-5]$' THEN 'steam'
                    WHEN p_step IN ('steam_store','steam_reviews') THEN 'steam' ELSE p_step END)""",
    )
