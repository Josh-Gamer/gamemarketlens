"""Inactive C fresh-model boundary; settlement never reopens a phase.

The installer must include these transforms and the checkpoint/coverage owners.
No runtime catalog, migration, permission or C provider dispatch is added here.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL and predecessor anchors, never caller-selected identifiers.
# ruff: noqa: E501
SIGNATURE = "require_product_job_model_phase(uuid,uuid,text)"
REQUIRE = """
CREATE FUNCTION gmi.require_product_job_model_phase(p_owner uuid,p_request uuid,p_kind text)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $job_model_phase$
DECLARE job gmi.product_jobs%ROWTYPE; state jsonb; value jsonb; stamp timestamptz;
    phase_end timestamptz; remaining integer; completed integer;
BEGIN
    -- Shared/owner/job ordering and current worker, fence, cancellation, policy
    -- and authentication checks precede all receipt reads. No historical read
    -- alone is sufficient for fresh work.
    IF gmi.require_product_job_execution(p_owner,p_request,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product model phase execution unavailable.'; END IF;
    SELECT a.state INTO state FROM gmi.daily_product_attempts a
        WHERE owner_user_id=p_owner AND attempt_id=p_request;
    IF state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v4'
    THEN RETURN true; END IF;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request FOR UPDATE;
    IF job.request_id IS NULL OR job.execution_checkpoint_content IS NULL
       OR job.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(job.execution_checkpoint_content),'hex')
    THEN RAISE EXCEPTION 'Product model phase receipt unavailable.'; END IF;
    value:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    stamp:=clock_timestamp();
    IF p_kind IS NULL OR p_kind NOT IN('research','news','strategy','translation')
       OR value->'current'='null'::jsonb
       OR value#>>'{current,phase}' IS DISTINCT FROM p_kind
       OR (value#>>'{current,started_at}')::timestamptz>stamp
    THEN RAISE EXCEPTION 'Product model phase is not current.'; END IF;
    phase_end:=(value#>>'{current,deadline_at}')::timestamptz;
    completed:=jsonb_array_length(value->'completed');
    SELECT COALESCE(sum((item->>'seconds')::integer),0) INTO remaining
        FROM jsonb_array_elements(value#>'{inventory,phases}') WITH ORDINALITY s(item,ordinal)
        WHERE ordinal>completed+1;
    remaining:=remaining+(value#>>'{inventory,protected_headroom_seconds}')::integer;
    -- Fresh model authority and publication stay inside the entered phase.
    -- Application admission separately reserves270 + completion30 before queue
    -- and fee acquisition; completion must not demand another full operation.
    -- Future complete phases/headroom stay inside the original product deadline.
    IF state->>'closed_at' IS NOT NULL OR phase_end<=stamp
       OR phase_end+make_interval(secs=>remaining)>job.execution_deadline
    THEN RAISE EXCEPTION 'Product model phase budget exhausted.'; END IF;
    IF gmi.product_job_authorization_state(job,true) IS DISTINCT FROM 'authorized'
    THEN RAISE EXCEPTION 'Product model phase session coverage unavailable.'; END IF;
    RETURN true;
END;
$job_model_phase$;
"""


def bind(previous: str) -> str:
    return replace_once(
        previous,
        "    PERFORM gmi.require_product_job_execution(p_owner,p_attempt,true);\n",
        "    PERFORM gmi.require_product_job_model_phase(p_owner,p_attempt,p_kind);\n",
    )


def operation(previous: str) -> str:
    return replace_once(
        previous,
        "    RETURN gmi.require_product_job_execution(p_owner,linked.attempt_id,p_fresh);",
        """    IF p_fresh THEN
        RETURN gmi.require_product_job_model_phase(p_owner,linked.attempt_id,p_kind);
    END IF;
    -- Existing bound completion/fee recovery keeps its independent authority.
    RETURN gmi.require_product_job_execution(p_owner,linked.attempt_id,false);""",
    )


def competition(previous: str) -> str:
    """New C plans use the entered strategy clock, never B's collection start."""
    value = replace_once(
        previous,
        "    stamp:=clock_timestamp();",
        """    IF parent.state#>>'{execution_budget,version}'='automatic-product-v4' THEN
        PERFORM gmi.require_product_job_model_phase(p_owner,parent.attempt_id,'strategy');
    END IF;
    stamp:=clock_timestamp();""",
    )
    return replace_once(
        value,
        "    IF stamp>=(CASE WHEN parent.state#>>'{execution_budget,version}' IN ('automatic-product-v1','automatic-product-v3')",
        """    IF stamp>=(CASE WHEN parent.state#>>'{execution_budget,version}'='automatic-product-v4'
            THEN (SELECT gmi.product_job_session_coverage_until(j,false)
                FROM gmi.product_jobs j WHERE j.owner_user_id=p_owner AND j.request_id=parent.attempt_id)
            WHEN parent.state#>>'{execution_budget,version}' IN ('automatic-product-v1','automatic-product-v3')""",
    )
