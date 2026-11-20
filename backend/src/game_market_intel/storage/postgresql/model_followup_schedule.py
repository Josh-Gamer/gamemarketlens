"""One durable deadline per action, serialized with both existing recovery paths."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# ruff: noqa: E501

NEXT = """
CREATE FUNCTION gmi.next_model_followup() RETURNS timestamptz
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $due$
    SELECT min(delivery.due) FROM gmi.model_followup_control ctl
    CROSS JOIN LATERAL (
        SELECT clock_timestamp() AS due FROM gmi.model_recovery_jobs r
        JOIN gmi.daily_product_operations o USING(kind,operation_id,owner_user_id)
        JOIN gmi.product_jobs j ON (j.owner_user_id,j.request_id)=(o.owner_user_id,o.attempt_id)
        WHERE r.isolated_at>=ctl.enabled_from AND (r.attempts=4 OR r.state='provisioned')
          AND r.state IN ('waiting','provisioned') AND j.closed_at IS NOT NULL
          AND NOT EXISTS(SELECT 1 FROM gmi.model_followups f
              WHERE (f.kind,f.operation_id,f.stage)=(r.kind,r.operation_id,r.stage))
          AND NOT EXISTS(SELECT 1 FROM gmi.model_cost_recoveries c
              WHERE (c.kind,c.operation_id,c.stage)=(r.kind,r.operation_id,r.stage))
        UNION ALL
        SELECT q.expires_at FROM gmi.model_followup_reads q WHERE q.finished_at IS NULL
        UNION ALL
        SELECT CASE WHEN f.state='manual' THEN f.due_at
            ELSE greatest(coalesce(f.escalated_at+interval '168 hours',f.opened_at),
                coalesce((SELECT max(lease_expires) FROM gmi.model_recovery_jobs WHERE state='leased'),f.opened_at),
                coalesce((SELECT max(expires_at) FROM gmi.administration_recovery_checks WHERE result IS NULL),f.opened_at),
                coalesce((SELECT max(expires_at) FROM gmi.model_followup_reads WHERE finished_at IS NULL),f.opened_at)) END
        FROM gmi.model_followups f WHERE f.state IN ('inspect','confirm','manual','overdue')
            AND NOT EXISTS(SELECT 1 FROM gmi.model_followup_reads q WHERE q.case_id=f.case_id
                AND q.action=CASE WHEN f.state='overdue' THEN 'final_read' ELSE f.state END)
    ) delivery
    WHERE ctl.enabled AND EXISTS(SELECT 1 FROM gmi.model_recovery_control WHERE enabled)
$due$;
"""


def automatic_claim(previous: str) -> str:
    return replace_once(
        previous,
        "    PERFORM gmi.reap_model_queue();",
        """    IF EXISTS(SELECT 1 FROM gmi.model_followup_reads WHERE finished_at IS NULL AND expires_at>clock_timestamp())
    THEN RETURN NULL; END IF;
    PERFORM gmi.reap_model_queue();""",
    )


def manual_claim(previous: str) -> str:
    return replace_once(
        previous,
        "    IF EXISTS(SELECT 1 FROM gmi.model_recovery_jobs j",
        """    IF EXISTS(SELECT 1 FROM gmi.model_followup_reads WHERE finished_at IS NULL AND expires_at>stamp)
       OR EXISTS(SELECT 1 FROM gmi.model_recovery_jobs j""",
    )


def next_recovery(previous: str) -> str:
    return replace_once(
        previous,
        ") product_deadlines",
        "    UNION ALL SELECT gmi.next_model_followup()\n) product_deadlines",
    )
