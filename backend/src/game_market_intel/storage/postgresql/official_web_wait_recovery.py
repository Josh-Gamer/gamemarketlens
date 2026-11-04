"""Keep acknowledged receipt waits out of execution and premature fee reaping.

No source/model retry, new deadline, fee release or success-count change. The
fixed wait expires independently; cancellation still permits ordinary recovery.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Exact SC48 successors; complete installer/catalog adoption is separate.
# ruff: noqa: E501
ACTIVE_SIGNATURE = "official_web_accounting_wait_active(gmi.product_jobs)"
ACTIVE = """
CREATE FUNCTION gmi.official_web_accounting_wait_active(j gmi.product_jobs)
RETURNS boolean LANGUAGE sql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_active$
    SELECT COALESCE(j.closed_at IS NULL AND j.cancellation_requested_at IS NULL
        AND j.execution_started_at IS NOT NULL AND j.execution_deadline>statement_timestamp()
        AND j.worker_id IS NULL AND j.state IN('recovering','awaiting_auth')
        AND EXISTS(SELECT 1 FROM gmi.official_web_accounting_waits w
            WHERE w.owner_user_id=j.owner_user_id AND w.request_id=j.request_id
                AND w.closed_at IS NULL AND w.deadline_at>statement_timestamp()
                AND w.scope->>'request_sha256'=j.request_sha256
                AND w.deadline_at<=j.execution_deadline),false);
$web_wait_active$;
"""
FUNCTIONS = ((ACTIVE_SIGNATURE, ACTIVE),)


def resumable(previous: str) -> str:
    """An open or failed wait never becomes a model execution claim."""
    if "gmi.official_web_accounting_waits" in previous:
        raise ValueError("Web wait recovery was already extended.")
    value = replace_once(
        previous,
        "\nBEGIN\n",
        """
BEGIN
    IF EXISTS(SELECT 1 FROM gmi.official_web_accounting_waits w
        WHERE w.owner_user_id=j.owner_user_id AND w.request_id=j.request_id
            AND (w.closed_at IS NULL OR w.close_reason IS DISTINCT FROM 'ready'))
    THEN RETURN false; END IF;
""",
    )
    # Only the sealed, already collected news phase may bypass the predecessor's
    # no-news-journal rule. All common owner/plan/fees/stage/operation guards stay.
    # Fresh execution repeats full input recapture before either model dispatch.
    return replace_once(
        value,
        """            AND NOT EXISTS(SELECT 1 FROM gmi.news_collection_runs
                WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)
            AND (plan->'translation_cost'='null'::jsonb OR EXISTS(""",
        """            AND (NOT EXISTS(SELECT 1 FROM gmi.news_collection_runs
                WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)
                OR EXISTS(SELECT 1 FROM gmi.official_web_accounting_waits w
                    JOIN gmi.news_collection_runs n ON n.owner_user_id=w.owner_user_id
                        AND n.attempt_id=w.request_id AND n.run_id::text=w.scope->>'news_run_id'
                    WHERE w.owner_user_id=j.owner_user_id AND w.request_id=j.request_id
                        AND plan->>'version'='automatic-research-plan-v7'
                        AND plan#>>'{policy,official_web,accounting_wait}'='official-web-accounting-wait-v1'
                        AND w.closed_at IS NOT NULL AND w.close_reason='ready'
                        AND w.closed_at<w.deadline_at AND w.closed_at<=stamp
                        AND j.fence>w.original_fence
                        AND w.scope->>'request_sha256'=j.request_sha256
                        AND w.scope->>'plan_sha256'=encode(sha256(gmi.news_binding_canonical(plan,0)),'hex')
                        AND w.scope->>'checkpoint_sha256'=gmi.official_web_wait_checkpoint_internal(j)
                        AND checkpoint_value#>>'{current,phase}'='news'
                        AND (checkpoint_value#>>'{current,deadline_at}')::timestamptz>=stamp+interval '630 seconds'
                        AND n.state='known' AND n.closed_at IS NOT NULL AND n.closed_at<=w.opened_at
                        AND n.request_sha256=j.request_sha256 AND n.execution_sha256=w.scope->>'plan_sha256'
                        AND n.binding_sha256=encode(sha256(n.binding_content),'hex')
                        AND n.binding=convert_from(n.binding_content,'UTF8')::jsonb
                        AND w.scope->>'news_collection_sha256'=encode(sha256(gmi.news_binding_canonical(
                            (to_jsonb(n)-ARRAY['binding_content','session_id','credential_digest','session_policy'])
                            ||jsonb_build_object('version','news-collection-run-v1',
                                'collection_receipts',(SELECT COALESCE(jsonb_agg(r||jsonb_build_object(
                                    'updated_at',gmi.news_binding_time((r->>'updated_at')::timestamptz)) ORDER BY ord),'[]'::jsonb)
                                    FROM jsonb_array_elements(n.collection_receipts) WITH ORDINALITY receipts(r,ord)),
                                'created_at',gmi.news_binding_time(n.created_at),'updated_at',gmi.news_binding_time(n.updated_at),
                                'source_deadline_at',gmi.news_binding_time(n.source_deadline_at),'closed_at',gmi.news_binding_time(n.closed_at)),0)),'hex')
                        AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(w.scope->'sources') s
                            WHERE gmi.require_official_web_wait_reference_internal(w.owner_user_id,w.request_id,
                                (s->>'operation_id')::uuid) IS DISTINCT FROM true)))
            AND (plan->'translation_cost'='null'::jsonb OR EXISTS(""",
    )


def settlement(previous: str) -> str:
    return replace_once(
        previous,
        "AND NOT gmi.product_job_resumable(j)))",
        "AND NOT gmi.product_job_resumable(j)\n"
        "                        AND NOT gmi.official_web_accounting_wait_active(j)))",
    )


def wakeup(previous: str) -> str:
    if "gmi.official_web_accounting_wait_active(" in previous:
        raise ValueError("Web wait wakeup was already extended.")
    value = replace_once(
        previous,
        "            AND NOT gmi.product_job_resumable(j)\n",
        "            AND NOT gmi.product_job_resumable(j)\n"
        "            AND NOT gmi.official_web_accounting_wait_active(j)\n",
    )
    return replace_once(
        value,
        ") product_deadlines",
        """    UNION ALL
    SELECT w.deadline_at FROM gmi.official_web_accounting_waits w
        JOIN gmi.product_jobs j USING(owner_user_id,request_id)
        WHERE w.closed_at IS NULL AND j.closed_at IS NULL AND j.worker_id IS NULL
            AND j.cancellation_requested_at IS NULL AND w.deadline_at>clock_timestamp()
) product_deadlines""",
    )
