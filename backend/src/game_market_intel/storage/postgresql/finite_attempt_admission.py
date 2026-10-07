"""Finite replacement permission; old uncertain attempts and all money stay intact."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Exact SQL successors are reviewed and fingerprinted as part of SC18.
# ruff: noqa: E501
INDEXES = """
DROP INDEX gmi.ix_report_translation_attempts_live;
CREATE UNIQUE INDEX ix_report_translation_attempts_live ON
    gmi.report_translation_attempts(owner_user_id,report_id)
    WHERE progress IN ('reserved','dispatched','settled')
        OR (progress='uncertain' AND NOT slot_released);
DROP INDEX gmi.ix_strategy_attempts_live;
CREATE UNIQUE INDEX ix_strategy_attempts_live ON
    gmi.strategy_attempts(owner_user_id,report_id)
    WHERE state IN ('reserved','running')
        OR (state='uncertain' AND NOT slot_released);
"""


def isolated(kind: str, record: str, identifier: str) -> str:
    assert kind in {"translation", "strategy"}
    assert record in {"item", "previous"}
    assert identifier in {"attempt_id", "run_id"}
    state = "progress" if kind == "translation" else "state"
    return f"""({record}.{state}='uncertain' AND {record}.slot_released AND EXISTS(
        SELECT 1 FROM gmi.model_risk_isolations i
        WHERE i.kind='{kind}' AND i.operation_id={record}.{identifier}
            AND i.owner_user_id=p_owner
            AND i.isolated_at<=statement_timestamp()-interval '60 seconds'))"""


def translation(body: str, *, versioned: bool) -> str:
    allowed = isolated("translation", "previous", "attempt_id")
    if versioned:
        body = replace_once(
            body,
            "                     AND progress IN ('reserved','dispatched','settled','uncertain'))",
            """                     AND (progress IN ('reserved','dispatched','settled')
                         OR (progress='uncertain' AND NOT slot_released)))""",
        )
        body = replace_once(
            body,
            """                    OR (p_mode='retry' AND previous.progress NOT IN (
                        'failed_before_dispatch','failed_after_settlement')
                        AND NOT (previous.progress='completed' AND EXISTS(""",
            """                    OR (p_mode='retry' AND previous.progress NOT IN (
                        'failed_before_dispatch','failed_after_settlement')
                        AND NOT """
            + allowed
            + """
                        AND NOT (previous.progress='completed' AND EXISTS(""",
        )
    else:
        body = replace_once(
            body,
            "                    previous.progress NOT IN ('failed_before_dispatch','failed_after_settlement')))",
            """                    (previous.progress NOT IN ('failed_before_dispatch','failed_after_settlement')
                        AND NOT """
            + allowed
            + ")))",
        )
    return replace_once(
        body,
        "            'artifact_sha256',item.artifact_sha256));",
        """            'replacement_allowed',"""
        + isolated("translation", "item", "attempt_id")
        + """,
            'artifact_sha256',item.artifact_sha256));""",
    )


def strategy(body: str) -> str:
    body = replace_once(
        body,
        "           OR (previous.run_id IS NOT NULL AND previous.state NOT IN ('completed','failed'))",
        """           OR (previous.run_id IS NOT NULL AND previous.state NOT IN ('completed','failed')
               AND NOT """
        + isolated("strategy", "previous", "run_id")
        + ")",
    )
    # Only an authenticated inspection projects permission. Commands still recheck
    # owner/session, exact previous attempt, isolation and full financial admission.
    return replace_once(
        body,
        "            ELSE to_jsonb(item)-ARRAY['session_id','credential_digest','session_policy'] END;",
        """            ELSE (to_jsonb(item)-ARRAY['session_id','credential_digest','session_policy'])
                || jsonb_build_object('replacement_allowed',"""
        + isolated("strategy", "item", "run_id")
        + """) END;""",
    )
