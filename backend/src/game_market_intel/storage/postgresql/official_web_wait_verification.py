"""Reuse product password verification for open source-accounting waits.

An expired observation is not an expired session. The original product worker
may claim only its existing verification receipt, never a model/source lease.
No deadlines, account binding, wait ordinals, fees or privileges are renewed.
A complete successor migration and catalog must adopt these transformations.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed exact successor transformations; no installation by import.
# ruff: noqa: E501


def lookup(previous: str) -> str:
    """Leave stale observations for the bounded ordinary verification worker."""
    value = replace_once(
        previous,
        "ordinal_value integer; due timestamptz; stamp timestamptz; journals jsonb; ref jsonb;",
        "ordinal_value integer; due timestamptz; stamp timestamptz; journals jsonb; ref jsonb; auth text;",
    )
    return replace_once(
        value,
        """           AND w.deadline_at>stamp
           AND gmi.product_job_authorization_state(j,false) IS DISTINCT FROM 'authorized' THEN
            UPDATE gmi.product_jobs SET revision=revision+1,state='awaiting_auth'
                WHERE owner_user_id=w.owner_user_id AND request_id=w.request_id RETURNING * INTO j;
            INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
            VALUES(gen_random_uuid(),w.owner_user_id,w.request_id,j.revision,stamp,'awaiting_auth','awaiting_auth',j.phase,'authentication');
            CONTINUE;
        END IF;""",
        """           AND w.deadline_at>stamp THEN
            auth:=gmi.product_job_authorization_state(j,false);
            -- No lookup ordinal or execution is claimed while verification is
            -- stale. The existing product worker commits one refresh candidate.
            IF auth='verification_required' THEN CONTINUE; END IF;
            IF auth IS DISTINCT FROM 'authorized' THEN
                UPDATE gmi.product_jobs SET revision=revision+1,state='awaiting_auth'
                    WHERE owner_user_id=w.owner_user_id AND request_id=w.request_id RETURNING * INTO j;
                INSERT INTO gmi.product_job_events(event_id,owner_user_id,request_id,revision,occurred_at,action,state,phase,reason)
                VALUES(gen_random_uuid(),w.owner_user_id,w.request_id,j.revision,stamp,'awaiting_auth','awaiting_auth',j.phase,'authentication');
                CONTINUE;
            END IF;
        END IF;""",
    )


def claim(previous: str) -> str:
    """Select a wait for verification only; an open wait cannot execute."""
    value = replace_once(
        previous,
        "OR (state='recovering' AND gmi.product_job_resumable(product_jobs)))",
        """OR (state='recovering' AND gmi.product_job_resumable(product_jobs))
            OR (state='recovering' AND gmi.official_web_accounting_wait_active(product_jobs)
                AND gmi.product_job_authorization_state(product_jobs,false)='verification_required'))""",
    )
    value = replace_once(
        value,
        """        OR (state='recovering' AND gmi.product_job_resumable(product_jobs))
        ORDER BY accepted_at,owner_user_id,request_id LIMIT control.recovery_batch""",
        """        OR (state='recovering' AND gmi.product_job_resumable(product_jobs))
        OR (state='recovering' AND gmi.official_web_accounting_wait_active(product_jobs)
            AND gmi.product_job_authorization_state(product_jobs,false)='verification_required')
        ORDER BY accepted_at,owner_user_id,request_id LIMIT control.recovery_batch""",
    )
    return replace_once(
        value,
        """        IF job.execution_started_at IS NOT NULL THEN
            IF NOT gmi.product_job_resumable(job) THEN CONTINUE; END IF;
            auth:=gmi.product_job_authorization_state(job,false);""",
        """        IF job.execution_started_at IS NOT NULL THEN
            IF gmi.official_web_accounting_wait_active(job) THEN
                auth:=gmi.product_job_authorization_state(job,false);
                -- A refreshed observation cannot turn this accounting wait
                -- into an execution lease. Only the ready-wait path may do so.
                IF auth IS DISTINCT FROM 'verification_required' THEN CONTINUE; END IF;
            ELSE
                IF NOT gmi.product_job_resumable(job) THEN CONTINUE; END IF;
                auth:=gmi.product_job_authorization_state(job,false);
            END IF;""",
    )


TRANSFORMS = {
    "claim_official_web_accounting_lookup(uuid)": lookup,
    "claim_product_job(uuid)": claim,
}
