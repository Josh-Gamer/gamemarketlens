"""Inactive commercial phase access; exact extensions of the SC43 guards.

Quote/policy versions remain paired. Commercial calls never gain model authority;
the v5 product budget must pass the same current phase, lease and session checks.
No installer, runtime grant, deadline extension or production change occurs here.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Closed predecessor anchors, never caller-controlled SQL.
# ruff: noqa: E501


def coverage(previous: str) -> str:
    value = replace_once(
        previous,
        "    IF quote->>'version' IS DISTINCT FROM 'product-job-quote-v2' OR j.kind<>'report'",
        "    IF COALESCE(quote->>'version','') NOT IN('product-job-quote-v2','product-job-quote-v3') OR j.kind<>'report'",
    )
    value = replace_once(
        value,
        "    remaining integer; completed integer; translated boolean;",
        "    remaining integer; completed integer; translated boolean; sealed_at timestamptz;",
    )
    value = replace_once(
        value,
        """    IF value->'current'<>'null'::jsonb THEN
        -- Reauthentication never restarts an entered phase or changes its clock.
        IF (value#>>'{current,deadline_at}')::timestamptz<=stamp
        THEN RAISE EXCEPTION 'Session coverage phase expired.'; END IF;
        RETURN (value#>>'{current,deadline_at}')::timestamptz;
    END IF;
    completed:=jsonb_array_length(value->'completed');""",
        """    completed:=jsonb_array_length(value->'completed');
    IF value->'current'<>'null'::jsonb THEN
        IF (value#>>'{current,deadline_at}')::timestamptz>stamp THEN
            RETURN (value#>>'{current,deadline_at}')::timestamptz;
        END IF;
        IF quote->>'version'<>'product-job-quote-v3'
           OR value#>>'{current,phase}' NOT IN('commercial_target','commercial_comparisons')
        THEN RAISE EXCEPTION 'Session coverage phase expired.'; END IF;
        SELECT published_at INTO sealed_at FROM gmi.gamalytic_collection_phases
            WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id
                AND phase=value#>>'{current,phase}';
        IF sealed_at IS NULL THEN
            IF EXISTS(SELECT 1 FROM gmi.gamalytic_collection_phases
                    WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id
                        AND phase=value#>>'{current,phase}')
               OR gmi.product_job_commercial_calls_ready(j,value) IS DISTINCT FROM true
            THEN RAISE EXCEPTION 'Expired phase has unresolved journals.'; END IF;
            -- Coverage only: untouched inventory still needs an atomic seal
            -- under the next claim. This grants no source dispatch or handoff.
        ELSE
            IF sealed_at>stamp THEN RAISE EXCEPTION 'Commercial seal is in the future.'; END IF;
            PERFORM gmi.product_job_commercial_reference(j,value->'current',sealed_at);
        END IF;
        -- Cover the independent next phase without changing the original clock.
        completed:=completed+1;
    END IF;""",
    )
    return replace_once(
        value,
        "       OR frozen.policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v7'",
        """       OR frozen.policy->>'version' IS DISTINCT FROM
            (CASE WHEN quote->>'version'='product-job-quote-v3'
                THEN 'uniform-research-policy-v8' ELSE 'uniform-research-policy-v7' END)""",
    )


def model(previous: str) -> str:
    return replace_once(
        previous,
        "    IF state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v4'",
        """    IF state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v4'
       AND state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v5'""",
    )


def collection_binding(previous: str) -> str:
    return replace_once(
        previous,
        "       OR attempt.state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v4'",
        """       OR COALESCE(attempt.state#>>'{execution_budget,version}','')
            NOT IN('automatic-product-v4','automatic-product-v5')""",
    )


def source_operation(previous: str) -> str:
    return replace_once(
        previous,
        "            AND a.state#>>'{execution_budget,version}'='automatic-product-v4') THEN",
        """            AND a.state#>>'{execution_budget,version}'
                IN('automatic-product-v4','automatic-product-v5')) THEN""",
    )
