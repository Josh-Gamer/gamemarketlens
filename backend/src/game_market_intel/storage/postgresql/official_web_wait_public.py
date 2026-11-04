"""Read-only owner projection for the persisted source-accounting wait.

No polling read renews a session, deadline, claim or source/fee entitlement.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import successor


def public_status(prior: str) -> str:
    return successor(
        prior,
        (
            (
                "'report_id',j.report_id);",
                """'report_id',j.report_id)
        || CASE WHEN j.state='recovering' AND j.cancellation_requested_at IS NULL
            AND EXISTS(SELECT 1 FROM gmi.official_web_accounting_waits w
                WHERE w.owner_user_id=j.owner_user_id AND w.request_id=j.request_id
                    AND w.closed_at IS NULL)
            THEN jsonb_build_object('waiting_for','source_accounting')
            ELSE '{}'::jsonb END;""",
            ),
        ),
    )
