"""Inactive C coverage rule; fixed product duration and legacy coverage remain.

The accepted quote determines initial coverage; a validated persisted checkpoint
owns later coverage. This helper grants neither a lease nor dispatch/recovery.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed internal SQL only; no caller-selected phase duration.
# ruff: noqa: E501
SIGNATURE = "product_job_session_coverage_until(gmi.product_jobs,boolean)"
COVERAGE = """
CREATE FUNCTION gmi.product_job_session_coverage_until(j gmi.product_jobs,p_start boolean)
RETURNS timestamptz LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $job_phase_coverage$
DECLARE quote jsonb; frozen gmi.uniform_research_policies%ROWTYPE;
    inventory jsonb; value jsonb; stamp timestamptz; seconds integer;
    remaining integer; completed integer; translated boolean;
BEGIN
    stamp:=clock_timestamp();
    IF j.quote_content IS NULL OR j.quote_sha256 IS DISTINCT FROM encode(sha256(j.quote_content),'hex')
    THEN RAISE EXCEPTION 'Session coverage requires the accepted quote.'; END IF;
    quote:=convert_from(j.quote_content,'UTF8')::jsonb;
    IF NOT quote ? 'version' THEN
        -- Legacy report/translation/strategy tasks retain their whole-plan rule.
        RETURN CASE WHEN p_start THEN stamp+make_interval(secs=>j.execution_seconds)
            ELSE j.execution_deadline END;
    END IF;
    IF quote->>'version' IS DISTINCT FROM 'product-job-quote-v2' OR j.kind<>'report'
       OR quote->>'owner_user_id' IS DISTINCT FROM j.owner_user_id::text
       OR quote->>'request_id' IS DISTINCT FROM j.request_id::text
       OR quote->>'request_sha256' IS DISTINCT FROM j.request_sha256
    THEN RAISE EXCEPTION 'Session coverage quote binding differs.'; END IF;
    SELECT * INTO frozen FROM gmi.uniform_research_policies
        WHERE revision=(quote->>'policy_revision')::integer;
    IF frozen.revision IS NULL OR frozen.sha256 IS DISTINCT FROM encode(sha256(frozen.content),'hex')
       OR frozen.policy IS DISTINCT FROM convert_from(frozen.content,'UTF8')::jsonb
       OR quote->>'policy_sha256' IS DISTINCT FROM frozen.sha256
       OR frozen.policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v7'
    THEN RAISE EXCEPTION 'Session coverage frozen policy differs.'; END IF;
    translated:=EXISTS(SELECT 1 FROM jsonb_array_elements(quote->'stages') item
        WHERE item->>'stage'='language');
    inventory:=gmi.product_job_phase_inventory(frozen.policy,translated);
    SELECT sum((item->>'seconds')::integer) INTO seconds
        FROM jsonb_array_elements(inventory->'phases') item;
    seconds:=seconds+(inventory->>'protected_headroom_seconds')::integer;
    IF j.execution_seconds IS DISTINCT FROM seconds
       OR quote->'execution_seconds' IS DISTINCT FROM to_jsonb(seconds)
       OR quote->'phase_inventory' IS DISTINCT FROM inventory
    THEN RAISE EXCEPTION 'Session coverage inventory differs.'; END IF;
    IF j.execution_started_at IS NULL THEN
        RETURN stamp+make_interval(secs=>(inventory#>>'{phases,0,seconds}')::integer);
    END IF;
    IF j.execution_checkpoint_content IS NULL OR j.execution_checkpoint_sha256 IS DISTINCT FROM
        encode(sha256(j.execution_checkpoint_content),'hex')
    THEN RAISE EXCEPTION 'Session coverage checkpoint unavailable.'; END IF;
    value:=gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content);
    IF value->'current'<>'null'::jsonb THEN
        -- Reauthentication never restarts an entered phase or changes its clock.
        IF (value#>>'{current,deadline_at}')::timestamptz<=stamp
        THEN RAISE EXCEPTION 'Session coverage phase expired.'; END IF;
        RETURN (value#>>'{current,deadline_at}')::timestamptz;
    END IF;
    completed:=jsonb_array_length(value->'completed');
    IF completed>=jsonb_array_length(inventory->'phases')
    THEN RAISE EXCEPTION 'Session coverage has no unfinished phase.'; END IF;
    SELECT sum((item->>'seconds')::integer) INTO remaining
        FROM jsonb_array_elements(inventory->'phases') WITH ORDINALITY s(item,ordinal)
        WHERE ordinal>completed;
    remaining:=remaining+(inventory->>'protected_headroom_seconds')::integer;
    IF stamp+make_interval(secs=>remaining)>j.execution_deadline
    THEN RAISE EXCEPTION 'Remaining phases no longer fit the product deadline.'; END IF;
    RETURN stamp+make_interval(secs=>(inventory->'phases'->completed->>'seconds')::integer);
END;
$job_phase_coverage$;
"""


def bind(previous: str) -> str:
    value = replace_once(
        previous,
        "    stamp timestamptz; session_end timestamptz; budget jsonb; source_use jsonb;",
        "    stamp timestamptz; session_end timestamptz; required_until timestamptz; budget jsonb; source_use jsonb;",
    )
    value = replace_once(
        value,
        "    stamp:=clock_timestamp();\n    SELECT least(idle_expires_at,absolute_expires_at) INTO session_end",
        """    stamp:=clock_timestamp();
    required_until:=deadline;
    IF plan->>'version'='automatic-research-plan-v5' THEN
        SELECT gmi.product_job_session_coverage_until(j,true) INTO required_until
            FROM gmi.product_jobs j WHERE j.owner_user_id=p_owner AND j.request_id=attempt;
        IF required_until IS NULL
        THEN RAISE EXCEPTION 'Automatic phase coverage unavailable.'; END IF;
    END IF;
    SELECT least(idle_expires_at,absolute_expires_at) INTO session_end""",
    )
    value = replace_once(
        value,
        "OR deadline<=stamp OR session_end IS NULL OR session_end<deadline",
        "OR deadline<=stamp OR session_end IS NULL OR session_end<required_until",
    )
    return replace_once(
        value,
        "OR NULLIF(current_setting('app.password_deadline',true),'')::timestamptz<deadline",
        "OR NULLIF(current_setting('app.password_deadline',true),'')::timestamptz<required_until",
    )


def authorization(previous: str) -> str:
    return replace_once(
        previous,
        "OR (p_start AND deadline<clock_timestamp()+make_interval(secs=>j.execution_seconds))",
        "OR (p_start AND deadline<gmi.product_job_session_coverage_until(j,true))",
    )


def reauthorization(previous: str) -> str:
    return replace_once(
        previous,
        "OR (job.execution_started_at IS NOT NULL AND deadline<job.execution_deadline)",
        "OR (job.execution_started_at IS NOT NULL AND deadline<gmi.product_job_session_coverage_until(candidate,false))",
    )
