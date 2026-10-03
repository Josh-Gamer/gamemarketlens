"""Honor exact approved discovery recovery in joint source admission."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

JOINT_SIGNATURE = (
    "gmi.joint_source_command(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)"
)
OLD_QUARANTINE = """\
            OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs d
                WHERE d.trial_id=trial.trial_id AND (NOT d.closed OR d.failed))"""
RECOVERED_QUARANTINE = """\
            OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs d
                WHERE d.trial_id=trial.trial_id AND
                    (NOT d.closed OR (d.failed AND NOT EXISTS(
                        SELECT 1 FROM gmi.discovery_recovery_receipts x
                        WHERE x.operation_id=d.operation_id))))"""


def joint_with_recovery(body: str) -> str:
    # Transform the actual admitted predecessor; retain every later source bound,
    # private-member condition, privilege, cleanup branch and accounting rule.
    return replace_once(body, OLD_QUARANTINE, RECOVERED_QUARANTINE)
