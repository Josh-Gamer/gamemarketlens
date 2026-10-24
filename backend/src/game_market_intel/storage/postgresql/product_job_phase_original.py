"""Inactive original-only custody before C; no early model permission.

The same immutable strategy operation may own preparation, but its model queue
and fee dispatch continue to require the later strategy phase. Old plans retain
their existing path. Install only with the successor phase owners.
"""

from game_market_intel.storage.postgresql import news_policy_rules as policy
from game_market_intel.storage.postgresql import product_job_phase_source as source
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL and exact predecessor anchors; no runtime grant.
# ruff: noqa: E501
SIGNATURE = "bind_product_job_original(uuid,uuid,text,uuid,boolean)"
BIND = replace_once(
    source.BIND,
    "CREATE FUNCTION gmi.bind_product_job_collection(",
    "CREATE FUNCTION gmi.bind_product_job_original(",
)
BIND = replace_once(
    BIND,
    "gmi.require_product_job_source_phase(job,'competition_collection')",
    "gmi.require_product_job_source_phase(job,'news')",
)


def registration(previous: str) -> str:
    value = policy.include_news(previous, "policy")
    value = replace_once(
        value,
        "    binding jsonb; policy jsonb; document jsonb; scope jsonb; target_id text; digest text;",
        "    binding jsonb; policy jsonb; document jsonb; scope jsonb; target_id text; digest text;\n"
        "    preparing_news boolean:=false; job gmi.product_jobs%ROWTYPE;",
    )
    value = replace_once(
        value,
        "    binding:=convert_from(p_content,'UTF8')::jsonb;",
        """    IF execution.plan->>'version'='automatic-research-plan-v5' THEN
        SELECT * INTO job FROM gmi.product_jobs
            WHERE owner_user_id=p_owner AND request_id=p_attempt;
        preparing_news:=convert_from(job.execution_checkpoint_content,'UTF8')::jsonb
            #>>'{current,phase}'='news';
        IF preparing_news THEN
            -- Bind identity only, under the same current lease and untouched
            -- stage checks as B preparation. No fee/model reservation is made.
            PERFORM gmi.bind_product_job_original(p_owner,p_attempt,execution.request_sha256,p_run,
                NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations
                    WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND kind='strategy'));
        ELSIF gmi.daily_product_operation(p_owner,p_attempt,execution.request_sha256,'strategy',p_run,false)
            IS DISTINCT FROM true THEN
            RAISE EXCEPTION 'Original replay requires its current preparation or model phase.';
        END IF;
    END IF;
    binding:=convert_from(p_content,'UTF8')::jsonb;""",
    )
    return replace_once(
        value,
        "    IF gmi.daily_product_operation(p_owner,p_attempt,execution.request_sha256,'strategy',p_run,false) IS DISTINCT FROM true",
        """    IF (CASE WHEN preparing_news
        THEN gmi.bind_product_job_original(p_owner,p_attempt,execution.request_sha256,p_run,false)
        ELSE gmi.daily_product_operation(p_owner,p_attempt,execution.request_sha256,'strategy',p_run,false)
        END) IS DISTINCT FROM true""",
    )


def authority(previous: str) -> str:
    return policy.include_news(previous, "p.policy")
