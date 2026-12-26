"""SC166. One fresh R5 enrollment after a withdrawn, unstarted panel.

Keep the ballot protocol, three inherited references and all historical rows.
Only enrollment identity changes. An empty journal alone cannot prove closure.
"""

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CITATION,
    ORDERED,
)
from game_market_intel.storage.postgresql import evaluation_panel_citation as citation
from game_market_intel.storage.postgresql import evaluation_panel_ordered as ordered
from game_market_intel.storage.postgresql.evaluation_panel_history import LEDGER
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = replace_once(
    ordered.STORAGE,
    f"(singleton=3 AND protocol_hash='{ORDERED}'));",
    f"""(singleton=3 AND protocol_hash='{ORDERED}') OR
        (singleton IN (4,5) AND protocol_hash='{CITATION}'));""",
)

# Entering lane zero persisted an admission check, without a reservation.
# Holds, contacts, results and postings all require a position. Neither the
# two closed references nor the withdrawn panel may have any such position.
_EMPTY = f"""
    FROM gmi.evaluation_panel_r2 retired
    JOIN gmi.evaluation_plans plan ON plan.study=retired.study
        AND plan.owner_id=retired.owner_id AND plan.seal=retired.seal
        AND plan.withdrawn<=clock_timestamp()
    JOIN gmi.evaluation_rosters roster ON roster.study=retired.study
        AND roster.stopped=plan.withdrawn AND roster.deadline=retired.deadline
        AND roster.deadline<=roster.opens+interval '3 hours'
    JOIN gmi.evaluation_decisions stop ON stop.study=retired.study
        AND stop.lane=-2 AND stop.decided=plan.withdrawn
    JOIN gmi.evaluation_panel_marker_receipts mr ON mr.study=retired.study
    JOIN gmi.evaluation_decisions permit ON permit.study=retired.study
        AND permit.lane=0 AND permit.decided>=mr.installed
    JOIN gmi.evaluation_tickets t ON t.study=retired.study AND t.ticket=retired.ticket
        AND t.lane=0 AND t.stopped=plan.withdrawn AND t.opens>=permit.decided
        AND t.opens<=t.stopped AND t.deadline<=retired.deadline
    JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.kind='experiment'
        AND q.owner_user_id=retired.owner_id AND q.deadline=t.deadline
        AND q.state='cancelled' AND q.finished_at=plan.withdrawn
    JOIN gmi.evaluation_risk_checks admit ON admit.ticket=t.ticket
        AND admit.reason='admit' AND admit.operation IS NULL
        AND admit.exposure=roster.review AND admit.checked BETWEEN t.opens AND t.stopped
        AND admit.checked<t.deadline
    WHERE retired.singleton=4 AND retired.protocol_hash='{CITATION}'
      AND gmi.evaluation_panel_markers(retired.owner_id,retired.study) IS TRUE
      AND NOT EXISTS (SELECT FROM gmi.evaluation_panel_starts WHERE ticket=t.ticket)
      AND NOT EXISTS (SELECT FROM gmi.evaluation_leases WHERE ticket=t.ticket)
      AND NOT EXISTS (SELECT FROM gmi.evaluation_entries WHERE ticket=t.ticket)
      AND NOT EXISTS (SELECT FROM gmi.evaluation_positions WHERE ticket=t.ticket)
      AND NOT EXISTS (SELECT FROM gmi.evaluation_risk_checks
                      WHERE ticket=t.ticket AND reason<>'admit')
      AND 3=(SELECT count(*) FROM gmi.evaluation_panel_r2 older
          JOIN gmi.evaluation_plans ended ON ended.study=older.study
          WHERE older.singleton IN (1,2,3) AND older.owner_id=retired.owner_id
            AND older.old_study=retired.old_study AND older.old_task=retired.old_task
            AND older.ledger_pin=retired.ledger_pin
            AND older.research_paid=retired.research_paid
            AND ended.trial_id=plan.trial_id AND ended.withdrawn<=roster.opens
            AND older.history_pin<>retired.history_pin
            AND older.projection_pin<>retired.projection_pin)
"""

# Positive predicate for independent admission under the function owner.
# Recompute the UTC research ledger even after the original deadline. Never
# treat the withdrawn plan as a live authority to read or execute anything.
CLOSED = f"""EXISTS (SELECT 1
{_EMPTY}
      AND retired.seal=:seal
      AND retired.xmin IS DISTINCT FROM pg_current_xact_id_if_assigned()::xid
      AND stop.xmin IS DISTINCT FROM pg_current_xact_id_if_assigned()::xid
      AND gmi.evaluation_ordered_history(
          retired.owner_id,retired.old_study,retired.old_task)->>'decision'=:decision
      AND retired.ledger_pin=(SELECT ({LEDGER})
          FROM (SELECT retired.owner_id AS who,retired.old_study AS prior_study,
                       retired.old_task AS prior_task,
                       retired.research_paid AS expected_paid) pins))"""


def link() -> str:
    # The preview is permanent evidence, never an executable identity.
    # No matching row means no insert and the enclosing STRICT read fails.
    return replace_once(
        citation.link(),
        f"VALUES (4,u,s,t,os,ot,h,r,a,'{CITATION}',hp,pp,cutoff,lp,paid);",
        f"""SELECT 5,u,s,t,os,ot,h,r,a,'{CITATION}',hp,pp,cutoff,lp,paid
    WHERE EXISTS (SELECT FROM gmi.evaluation_panel_preview pin
        WHERE pin.owner_id=u AND pin.ledger_pin=lp AND pin.release=r
          AND pin.study NOT IN (s,t) AND pin.ticket NOT IN (s,t)
          AND pin.seal<>h AND pin.history_pin<>hp AND pin.projection_pin<>pp);""",
    )


def references() -> str:
    # The structural verifier must still recognize the two old pointers.
    # The operator gateway can only install the new ones.
    proof, anchor, gateway = citation.references().partition(
        "CREATE OR REPLACE FUNCTION gmi.study_panel_markers("
    )
    if not anchor or gateway.count("g.singleton=4") != 2:
        raise ValueError("Unexpected R5 enrollment checks.")
    return (
        replace_once(proof, "g.singleton=4", "g.singleton IN (4,5)")
        + anchor
        + gateway.replace("g.singleton=4", "g.singleton=5")
    )


def custody() -> str:
    # Recheck the empty attempt on every active use. The existing function
    # still independently verifies R1, R2, R3, R4 and the full research ledger.
    return replace_once(
        citation.custody(),
        f"g.singleton=4 AND g.protocol_hash='{CITATION}'",
        f"""g.singleton=5 AND g.protocol_hash='{CITATION}'
      AND EXISTS (SELECT 1
{_EMPTY}
          AND retired.owner_id=g.owner_id AND plan.trial_id=m.trial_id
          AND retired.old_study=g.old_study AND retired.old_task=g.old_task
          AND retired.ledger_pin=g.ledger_pin AND retired.research_paid=g.research_paid
          AND retired.study<>g.study AND retired.ticket<>g.ticket
          AND retired.seal<>g.seal AND retired.approval<>g.approval
          AND retired.history_pin<>g.history_pin
          AND retired.projection_pin<>g.projection_pin
          AND plan.withdrawn<=(SELECT opens FROM gmi.evaluation_rosters
                               WHERE study=g.study))""",
    )


def prior(sql: str) -> str:
    return replace_once(
        sql,
        f"g.singleton=4 AND g.protocol_hash='{CITATION}'",
        f"g.singleton=5 AND g.protocol_hash='{CITATION}'",
    )


def reserve(sql: str) -> str:
    # Match the entire installed cell gate, including the old R4 seal proof.
    cell = citation._CELL
    if cell.count("singleton=4") != 2:
        raise ValueError("Unexpected R5 reference checks.")
    return replace_once(sql, cell, cell.replace("singleton=4", "singleton=5"))
