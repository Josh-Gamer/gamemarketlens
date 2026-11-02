"""Inactive official-web continuation over the exact commercial predecessor.

Readiness never authorizes dispatch. Unknown outcomes and retained-but-unposted
money remain in recovery; terminal ordinary gaps can reuse independent evidence.
No installer, runtime grant, new clock, reservation or production activation.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed successor SQL. Authentication, lease and checkpoint checks stay upstream.
# ruff: noqa: E501
READY_SIGNATURE = "product_job_official_web_calls_ready(jsonb)"
READY = """
CREATE FUNCTION gmi.product_job_official_web_calls_ready(a jsonb)
RETURNS boolean LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_calls_ready$
DECLARE owner uuid; attempt uuid; r gmi.official_web_collection_records%ROWTYPE;
    m gmi.official_web_money_receipts%ROWTYPE;
BEGIN
    owner:=(a->>'owner_user_id')::uuid; attempt:=(a->>'attempt_id')::uuid;
    IF owner IS NULL OR attempt IS NULL
       OR owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR a->>'kind' IS DISTINCT FROM 'report'
       OR a#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v6'
       OR a->>'closed_at' IS NOT NULL
       OR NOT EXISTS(SELECT 1 FROM gmi.daily_product_attempts d
            WHERE d.owner_user_id=owner AND d.attempt_id=attempt AND d.state=a)
    THEN RETURN false; END IF;
    -- Exact source receipts, journal bytes, request, plan, quote and original
    -- deadlines must agree. A caller cannot omit a registered source operation.
    PERFORM gmi.validate_official_web_product_sources(a);
    FOR r IN SELECT * FROM gmi.official_web_collection_records
        WHERE owner_user_id=owner AND attempt_id=attempt LOOP
        IF r.record#>>'{binding,request,version}' IS NULL
           OR r.record#>>'{binding,request,version}'
                NOT IN('official-web-search-v1','official-web-extract-v1')
           OR r.record->>'state' NOT IN('finished','released')
        THEN
            -- Reserved work must first be released under current recovery
            -- authority. Dispatched/returned work is never treated as unsent,
            -- even when the original quote reserved zero incremental dollars.
            RETURN false;
        END IF;
        IF r.record->>'state'='finished' THEN
            IF r.record->>'failure' IN('web_permission','web_request_rejected')
            THEN RETURN false; END IF;
            SELECT * INTO m FROM gmi.official_web_money_receipts
                WHERE operation_id=r.operation_id;
            IF r.record->'money'='null'::jsonb THEN
                -- A verified full-reserve assessment resolves execution risk,
                -- never actual USD. A retained actual receipt must post first.
                IF NOT r.record ? 'budget_assessment' OR m.operation_id IS NOT NULL
                THEN RETURN false; END IF;
            ELSIF m.operation_id IS NULL OR m.owner_user_id IS DISTINCT FROM owner
               OR m.binding_sha256 IS DISTINCT FROM r.binding_sha256
               OR m.receipt_sha256 IS DISTINCT FROM encode(sha256(m.content),'hex')
               OR m.evidence IS DISTINCT FROM convert_from(m.content,'UTF8')::jsonb
               OR m.evidence IS DISTINCT FROM r.record->'money'
            THEN RETURN false; END IF;
            -- Unknown supplier credits retain their separate hold. Reusing
            -- terminal content does not settle credits or allow another call.
        ELSIF EXISTS(SELECT 1 FROM gmi.official_web_money_receipts
            WHERE operation_id=r.operation_id) THEN
            RETURN false;
        END IF;
    END LOOP;
    RETURN true;
END;
$web_calls_ready$;
"""


def commercial_ready(previous: str) -> str:
    """The caller validates exact plan/policy/checkpoint version pairs first."""
    return replace_once(
        previous,
        "       OR cp->>'version' IS DISTINCT FROM 'product-job-checkpoint-v2'",
        """       OR COALESCE(cp->>'version','')
            NOT IN('product-job-checkpoint-v2','product-job-checkpoint-v3')""",
    )


def eligible(previous: str) -> str:
    """Preserve all existing admission, saved-stage and model recovery guards."""
    changes = (
        (
            "        IF plan->>'version' IN('automatic-research-plan-v5','automatic-research-plan-v6') THEN",
            "        IF plan->>'version' IN('automatic-research-plan-v5','automatic-research-plan-v6','automatic-research-plan-v7') THEN",
        ),
        (
            "                IF plan->>'version'='automatic-research-plan-v6' THEN",
            "                IF plan->>'version' IN('automatic-research-plan-v6','automatic-research-plan-v7') THEN",
        ),
        (
            "                    commercial_ready:=gmi.product_job_commercial_calls_ready(j,checkpoint_value);",
            """                    commercial_ready:=gmi.product_job_commercial_calls_ready(j,checkpoint_value)
                        AND (plan->>'version'<>'automatic-research-plan-v7'
                            OR gmi.product_job_official_web_calls_ready(a));""",
        ),
        (
            "    IF plan->>'version' IN('automatic-research-plan-v5','automatic-research-plan-v6') THEN",
            "    IF plan->>'version' IN('automatic-research-plan-v5','automatic-research-plan-v6','automatic-research-plan-v7') THEN",
        ),
        (
            "        IF plan->>'version'='automatic-research-plan-v6' AND core_completed=0 THEN",
            "        IF plan->>'version' IN('automatic-research-plan-v6','automatic-research-plan-v7') AND core_completed=0 THEN",
        ),
    )
    for old, new in changes:
        previous = replace_once(previous, old, new)
    return previous


def resume(previous: str) -> str:
    return replace_once(
        previous,
        "IF a#>>'{execution_budget,version}' IN('automatic-product-v4','automatic-product-v5')",
        "IF a#>>'{execution_budget,version}' IN('automatic-product-v4','automatic-product-v5','automatic-product-v6')",
    )
