"""Inactive C plan and daily-reservation owners; old session coverage retained.

The complete successor must adopt the phase transitions before current authority
can become phase-scoped. These transforms never weaken the whole-plan guard.
"""

from game_market_intel.storage.postgresql.news_policy_rules import include_news
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Exact reviewed SQL predecessors, never caller-built identifiers.
# ruff: noqa: E501
DDL = """
ALTER TABLE gmi.daily_product_attempts DROP CONSTRAINT daily_product_attempts_state_check2;
ALTER TABLE gmi.daily_product_attempts ADD CONSTRAINT daily_product_attempts_state_check2
    CHECK(jsonb_typeof(state->'stages')='array' AND jsonb_array_length(state->'stages') BETWEEN 1 AND
        (CASE WHEN state#>>'{execution_budget,version}'='automatic-product-v4' THEN 7 ELSE 5 END));
"""


def bind(previous: str) -> str:
    value = include_news(previous, "policy", count=3)
    value = replace_once(
        value,
        "(CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v6'",
        "(CASE WHEN plan#>>'{policy,version}'='uniform-research-policy-v7' THEN 'automatic-research-plan-v5' WHEN plan#>>'{policy,version}'='uniform-research-policy-v6'",
    )
    value = replace_once(
        value,
        "jsonb_build_object('version',CASE WHEN policy->>'version' IN",
        "jsonb_build_object('version',CASE WHEN policy->>'version'='uniform-research-policy-v7' THEN 'automatic-product-v4' WHEN policy->>'version' IN",
    )
    value = replace_once(
        value,
        "    created:=(plan->>'created_at')::timestamptz;",
        """    IF policy->>'version'='uniform-research-policy-v7' THEN
        budget:=budget || jsonb_build_object('news_subjects',policy#>'{news,maximum_subjects}');
        -- A new C plan is issued only by the claimed product start, never by
        -- the legacy direct path. This is still an undispatched reservation.
        IF NOT EXISTS(SELECT 1 FROM gmi.product_jobs j
            WHERE j.owner_user_id=p_owner AND j.request_id=attempt
                AND j.kind='report' AND j.state='processing' AND j.closed_at IS NULL
                AND j.execution_started_at IS NULL AND j.reservation_pending
                AND j.cancellation_requested_at IS NULL AND j.lease_expires_at>clock_timestamp()
                AND j.request_sha256=plan->>'request_sha256'
                AND j.worker_id=NULLIF(current_setting('app.product_job_worker',true),'')::uuid
                AND j.fence=NULLIF(current_setting('app.product_job_fence',true),'')::bigint
                AND j.session_id=session_value AND j.credential_digest=credential
                AND j.session_policy=NULLIF(current_setting('app.password_policy_version',true),'')
                AND (convert_from(j.quote_content,'UTF8')::jsonb)->>'version'='product-job-quote-v2')
        THEN RAISE EXCEPTION 'News plan requires its claimed product start.'; END IF;
    END IF;
    created:=(plan->>'created_at')::timestamptz;""",
    )
    return replace_once(
        value,
        "SELECT policy->'profile_permission' UNION ALL SELECT policy->'history_permission' LOOP",
        "SELECT policy->'profile_permission' UNION ALL SELECT policy->'history_permission' UNION ALL SELECT policy#>'{news,permission}' LOOP",
    )


def state(previous: str) -> str:
    value = replace_once(
        previous,
        "jsonb_build_object('version',CASE WHEN (item.plan->'policy')->>'version' IN",
        "jsonb_build_object('version',CASE WHEN item.plan#>>'{policy,version}'='uniform-research-policy-v7' THEN 'automatic-product-v4' WHEN (item.plan->'policy')->>'version' IN",
    )
    value = replace_once(
        value,
        "    IF budget IS DISTINCT FROM expected",
        """    IF item.plan#>>'{policy,version}'='uniform-research-policy-v7' THEN
        expected:=expected || jsonb_build_object('news_subjects',item.plan#>'{policy,news,maximum_subjects}');
    END IF;
    IF budget IS DISTINCT FROM expected""",
    )
    value = replace_once(
        value,
        "    IF item.plan->'translation_cost'<>'null'::jsonb THEN",
        """    IF item.plan#>>'{policy,version}'='uniform-research-policy-v7' THEN
        expected:='["extraction","synthesis","news_research","news_review","strategic_synthesis","strategic_review"]'::jsonb;
    END IF;
    IF item.plan->'translation_cost'<>'null'::jsonb THEN""",
    )
    value = replace_once(
        value,
        "            WHEN 'language' THEN item.plan->'translation_cost' ELSE item.plan#>'{model_plan,cost}' END;",
        """            WHEN 'language' THEN item.plan->'translation_cost'
            WHEN 'news_research' THEN item.plan#>'{policy,news,cost}'
            WHEN 'news_review' THEN item.plan#>'{policy,news,cost}' ELSE item.plan#>'{model_plan,cost}' END;""",
    )
    return replace_once(
        value,
        "            WHEN 'strategic_review' THEN 'synthesis' WHEN 'language' THEN 'translation' ELSE stage->>'stage' END;",
        """            WHEN 'strategic_review' THEN 'synthesis' WHEN 'language' THEN 'translation'
            WHEN 'news_research' THEN 'extraction' WHEN 'news_review' THEN 'synthesis' ELSE stage->>'stage' END;""",
    )


def budget_branch(previous: str) -> str:
    return replace_once(
        previous,
        "budget->>'version' IN ('automatic-product-v1','automatic-product-v3')",
        "budget->>'version' IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4')",
    )
