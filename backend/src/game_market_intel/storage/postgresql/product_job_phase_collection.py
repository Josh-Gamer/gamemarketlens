"""Inactive C registration transforms; saved phase clocks, unchanged A/B rules.

Registration binds source work only. A successor must install these alongside
phase/source guards; this module grants neither model admission nor new calls.
"""

from game_market_intel.storage.postgresql import news_competition_rules as collection
from game_market_intel.storage.postgresql import news_policy_rules as policy
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.semantic_validation_collection_rules import (
    SEMANTIC_VERSIONS,
)

# Exact reviewed SC42 predecessor fragments, never caller-selected SQL.
# ruff: noqa: E501
DDL = """
ALTER TABLE gmi.competition_collection_runs DROP CONSTRAINT collection_plan_version;
ALTER TABLE gmi.competition_collection_runs ADD CONSTRAINT collection_plan_version
    CHECK(COALESCE(plan->>'version','') IN (
        'strategic-competition-plan-v2','strategic-competition-plan-v3',
        'strategic-competition-plan-v5','strategic-competition-plan-v6',
        'strategic-competition-plan-v7'));
"""


def target(previous: str) -> str:
    value = policy.include_news(previous, "policy")
    value = replace_once(
        value,
        SEMANTIC_VERSIONS,
        SEMANTIC_VERSIONS[:-1] + ",'strategic-competition-plan-v7')",
    )
    return replace_once(
        value,
        "       OR plan->'model_plan' IS DISTINCT FROM execution.plan->'model_plan'",
        """       OR (plan->>'version'='strategic-competition-plan-v7') IS DISTINCT FROM
            (policy->>'version'='uniform-research-policy-v7')
       OR plan->'model_plan' IS DISTINCT FROM execution.plan->'model_plan'""",
    )


def authority(previous: str) -> str:
    return policy.include_news(
        collection.include_news(previous, "p_plan", count=1), "p.policy"
    )


def command(previous: str) -> str:
    return collection.include_news(previous, "p_plan", count=1)


def saved_read(previous: str) -> str:
    """Include C's explicit manual custody; finite historical expiry is unchanged."""
    return collection.include_news(previous, "t.plan", count=1)


def candidates(previous: str) -> str:
    """Candidate freezing consumes source authority, not a model-stage permit."""
    return replace_once(
        previous,
        "gmi.daily_product_operation(p_owner,target.attempt_id,execution.request_sha256,'strategy',p_run,false) IS DISTINCT FROM true",
        """(CASE WHEN execution.plan->>'version'='automatic-research-plan-v5'
            THEN gmi.bind_product_job_collection(p_owner,target.attempt_id,execution.request_sha256,p_run,false)
            ELSE gmi.daily_product_operation(p_owner,target.attempt_id,execution.request_sha256,'strategy',p_run,false)
            END) IS DISTINCT FROM true""",
    )


def registration(previous: str) -> str:
    value = replace_once(
        previous,
        "    stamp timestamptz; required_end timestamptz; session_end timestamptz;",
        "    stamp timestamptz; required_end timestamptz; session_end timestamptz;\n"
        "    source_end timestamptz; collection_end timestamptz;",
    )
    value = replace_once(
        value,
        """    IF gmi.daily_product_operation(p_owner,p_attempt,p_request,'strategy',p_run,false) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Collection product unavailable.'; END IF;
    SELECT * INTO parent FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt FOR UPDATE;""",
        """    SELECT * INTO parent FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt FOR UPDATE;
    IF (p_plan->>'version'='strategic-competition-plan-v7') IS DISTINCT FROM
        (COALESCE(parent.state#>>'{execution_budget,version}','')='automatic-product-v4')
    THEN RAISE EXCEPTION 'Collection phase budget differs.'; END IF;
    IF (CASE WHEN parent.state#>>'{execution_budget,version}'='automatic-product-v4'
        THEN gmi.bind_product_job_collection(p_owner,p_attempt,p_request,p_run,false)
        ELSE gmi.daily_product_operation(p_owner,p_attempt,p_request,'strategy',p_run,false)
        END) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Collection product unavailable.'; END IF;""",
    )
    # Two distinct literals keep both inventory checks exact and independently reviewed.
    value = replace_once(
        value,
        "NOT IN ('automatic-product-v1','automatic-product-v3')",
        "NOT IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4')",
    )
    value = replace_once(
        value,
        "IF parent.state#>>'{execution_budget,version}' IN ('automatic-product-v1','automatic-product-v3') THEN",
        "IF parent.state#>>'{execution_budget,version}' IN ('automatic-product-v1','automatic-product-v3','automatic-product-v4') THEN",
    )
    value = replace_once(
        value,
        "    SELECT least(idle_expires_at,absolute_expires_at) INTO session_end FROM gmi.application_sessions",
        """    source_end:=stamp+make_interval(secs=>source_seconds);
    collection_end:=source_end+interval '30 seconds';
    IF parent.state#>>'{execution_budget,version}'='automatic-product-v4' THEN
        -- The source binder already checks the live lease, untouched stages and
        -- current collection phase. Preparation consumes its fixed remaining time.
        SELECT gmi.product_job_session_coverage_until(j,false) INTO collection_end
            FROM gmi.product_jobs j WHERE j.owner_user_id=p_owner AND j.request_id=p_attempt;
        source_end:=collection_end-interval '30 seconds';
        IF collection_end IS NULL OR source_end<=stamp
           OR collection_end>stamp+make_interval(secs=>source_seconds+30)
        THEN RAISE EXCEPTION 'Collection phase remaining time unavailable.'; END IF;
        required_end:=collection_end;
    END IF;
    SELECT least(idle_expires_at,absolute_expires_at) INTO session_end FROM gmi.application_sessions""",
    )
    return replace_once(
        value,
        """        session_value,credential,policy,stamp,stamp,stamp+make_interval(secs=>source_seconds),
        stamp+make_interval(secs=>source_seconds+30));""",
        "        session_value,credential,policy,stamp,stamp,source_end,collection_end);",
    )
