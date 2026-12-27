"""SC169. Verify one withdrawn, claimed but unaccepted execution.

The same R6 rules and the two existing holds remain in force. Never create
another isolation or use an empty vote count as proof of non-execution.
"""

from hashlib import sha256

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
)
from game_market_intel.storage.postgresql import (
    evaluation_choice_isolation,
    evaluation_panel_citation,
    evaluation_panel_execution,
    evaluation_panel_replacement,
)
from game_market_intel.storage.postgresql.evaluation_panel_history import LEDGER
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = replace_once(evaluation_panel_execution.STORAGE, "IN (6,7)", "IN (6,7,8)")
# The two historical holds never count as active work. Only the new
# enrollment can have a current reservation alongside those liabilities.
ISOLATED = replace_once(
    evaluation_choice_isolation.STORAGE[
        evaluation_choice_isolation.STORAGE.index("CREATE OR REPLACE FUNCTION") :
    ],
    "g.singleton=7",
    "g.singleton=8",
)


def closure_pin(seal: str, binding: str, previous: str) -> str:
    """Independent non-content receipt for the stopped execution."""
    value = f"gml-panel-unstarted-v1:{seal}:{binding}:{previous}"
    return sha256(value.encode("ascii")).hexdigest()


def _empty() -> str:
    # Reuse the full SC166 withdrawal, queue, marker, admit-only and empty
    # journal checks. SC166 itself must still have had no lease at all.
    sql = evaluation_panel_replacement._EMPTY
    for old, new in (
        (
            f"retired.singleton=4 AND retired.protocol_hash='{CITATION}'",
            f"retired.singleton=7 AND retired.protocol_hash='{CHOICE}'",
        ),
        (
            "NOT EXISTS (SELECT FROM gmi.evaluation_leases WHERE ticket=t.ticket)",
            """EXISTS (SELECT FROM gmi.evaluation_leases lease
          WHERE lease.ticket=t.ticket AND lease.fence=1
            AND lease.until_at>t.opens AND lease.until_at<plan.withdrawn
            AND lease.xmin IS DISTINCT FROM pg_current_xact_id_if_assigned()::xid)
      AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets peer
          JOIN gmi.evaluation_positions pos USING(ticket)
          WHERE peer.study=retired.study)
      AND 1=(SELECT count(*) FROM gmi.evaluation_risk_checks
             WHERE ticket=t.ticket AND reason='admit')
      AND roster.approval=retired.approval AND roster.trial_id=plan.trial_id
      AND retired.xmin IS DISTINCT FROM pg_current_xact_id_if_assigned()::xid
      AND stop.xmin IS DISTINCT FROM pg_current_xact_id_if_assigned()::xid""",
        ),
        ("AND 3=(SELECT count(*)", "AND 6=(SELECT count(*)"),
        ("older.singleton IN (1,2,3)", "older.singleton IN (1,2,3,4,5,6)"),
    ):
        sql = replace_once(sql, old, new)
    return replace_once(
        sql,
        "    WHERE retired.singleton=7",
        """    JOIN gmi.evaluation_panel_preview original
        ON original.singleton=3 AND original.owner_id=retired.owner_id
        AND original.ledger_pin=retired.ledger_pin AND original.release=retired.release
        AND original.born<=roster.opens
    JOIN gmi.evaluation_panel_r2 former
        ON former.singleton=6 AND former.seal=original.old_seal
        AND former.owner_id=retired.owner_id AND former.old_task=retired.old_task
        AND former.old_study=retired.old_study
    WHERE retired.singleton=7""",
    )


_EMPTY = _empty()
_RECEIPT = """encode(sha256(convert_to(
          'gml-panel-unstarted-v1:'||retired.seal||':'||t.binding||':'||
          original.decision,'UTF8')),'hex')"""
_PROOF = f"""
      AND gmi.evaluation_choice_unknown(
          retired.owner_id,retired.old_study,retired.old_task)->>'decision'
            =original.decision
      AND retired.ledger_pin=(SELECT ({LEDGER})
          FROM (SELECT retired.owner_id AS who,retired.old_study AS prior_study,
                       retired.old_task AS prior_task,
                       retired.research_paid AS expected_paid) pins)"""
CLOSED = f"""EXISTS (SELECT 1
{_EMPTY}
      AND retired.seal=:seal AND {_RECEIPT}=:decision
{_PROOF})"""


def link() -> str:
    sql = replace_once(
        evaluation_panel_execution.link(), "SELECT 7,u,s,t,", "SELECT 8,u,s,t,"
    )
    sql = replace_once(sql, "pin.singleton=3", "pin.singleton=4")
    return replace_once(sql, "old.singleton IN (1,2)", "old.singleton IN (1,2,3)")


def references() -> str:
    proof, anchor, gateway = evaluation_panel_execution.references().partition(
        "CREATE OR REPLACE FUNCTION gmi.study_panel_markers("
    )
    if (
        not anchor
        or proof.count("g.singleton IN (6,7)") != 4
        or gateway.count("g.singleton=7") != 2
    ):
        raise ValueError("Unexpected execution marker checks.")
    return (
        proof.replace("g.singleton IN (6,7)", "g.singleton IN (6,7,8)")
        + anchor
        + gateway.replace("g.singleton=7", "g.singleton=8")
    )


def custody() -> str:
    # The outer history already checks the research ledger. Compare the
    # closure receipt and the still unresolved origin on every use.
    sql = evaluation_panel_execution.custody()
    prefix, start, suffix = sql.partition(
        "      AND EXISTS (\n        SELECT FROM gmi.evaluation_panel_preview pin"
    )
    _, end, tail = suffix.partition("      )")
    if not start or not end:
        raise ValueError("Missing predecessor preview proof.")
    sql = (
        prefix
        + f"""      AND EXISTS (SELECT 1
{_EMPTY}
          AND retired.owner_id=g.owner_id AND plan.trial_id=m.trial_id
          AND retired.old_study=g.old_study AND retired.old_task=g.old_task
          AND retired.ledger_pin=g.ledger_pin AND retired.research_paid=g.research_paid
          AND original.decision=gmi.evaluation_choice_unknown(
              who,g.old_study,g.old_task)->>'decision'
          AND EXISTS (SELECT FROM gmi.evaluation_panel_preview pin
              WHERE pin.singleton=4 AND pin.owner_id=g.owner_id
                AND pin.old_seal=retired.seal AND pin.release=g.release
                AND pin.ledger_pin=g.ledger_pin AND pin.decision={_RECEIPT}
                AND pin.born>=plan.withdrawn))"""
        + tail
    )
    for old, new in (
        ("g.singleton=7", "g.singleton=8"),
        ("former.singleton IN (1,2,3,4,5,6)", "former.singleton IN (1,2,3,4,5,6,7)"),
        (
            "AND 6=(SELECT count(*) FROM gmi.evaluation_panel_r2 former",
            "AND 7=(SELECT count(*) FROM gmi.evaluation_panel_r2 former",
        ),
    ):
        sql = replace_once(sql, old, new)
    return sql


def prior(sql: str) -> str:
    return replace_once(
        sql,
        f"g.singleton=7 AND g.protocol_hash='{CHOICE}'",
        f"g.singleton=8 AND g.protocol_hash='{CHOICE}'",
    )


def reserve(sql: str) -> str:
    cell = evaluation_panel_citation._CELL.replace("singleton=4", "singleton=7")
    cell = cell.replace(CITATION, CHOICE)
    return replace_once(sql, cell, cell.replace("singleton=7", "singleton=8"))
