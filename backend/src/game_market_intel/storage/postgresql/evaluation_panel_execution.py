"""SC168. A separate execution grant for the unchanged R6 method."""

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    REPLACEMENT_LIMIT,
    REPLACEMENT_TOTAL,
    UNIT,
)
from game_market_intel.storage.postgresql import evaluation_panel_cell as cell
from game_market_intel.storage.postgresql import evaluation_panel_choice as sc167
from game_market_intel.storage.postgresql import evaluation_panel_citation as citation
from game_market_intel.storage.postgresql import evaluation_panel_closed as closed
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = replace_once(
    sc167.STORAGE,
    f"(singleton=6 AND protocol_hash='{CHOICE}'));",
    f"(singleton IN (6,7) AND protocol_hash='{CHOICE}'));",
)

# The isolation proof rechecks both original contacts, the old markers,
# journal and accounting. Only the non-voting receipt crosses this boundary.
_OBSERVED = f"""
SELECT jsonb_build_object(
    'seal',i.seal,'study',i.study,'ticket',i.ticket,'operation',i.operation,
    'pin',v.pin,'request',v.request,'decision',i.decision_pin,'binding',t.binding,
    'held',d.held_change,'checked',i.checked,'closed',i.withdrawn)
FROM gmi.evaluation_panel_r2 g
JOIN gmi.evaluation_panel_isolations i ON i.singleton=2 AND i.owner_id=g.owner_id
    AND i.study=g.study AND i.ticket=g.ticket AND i.seal=g.seal
JOIN gmi.evaluation_tickets t ON t.ticket=i.ticket AND t.study=i.study
    AND t.stopped=i.withdrawn
JOIN gmi.evaluation_positions v ON v.ticket=i.ticket AND v.operation=i.operation
    AND v.position=4 AND v.slot=27
JOIN gmi.evaluation_postings d ON d.operation=v.operation AND d.reason='reserve'
    AND d.held_change={UNIT} AND d.spent_change=0 AND d.account_day=i.account_day
WHERE g.singleton=6 AND g.protocol_hash='{CHOICE}' AND g.owner_id=who
    AND g.old_study=origin_study AND g.old_task=origin_task
    AND g.research_paid+{REPLACEMENT_LIMIT}::bigint<={REPLACEMENT_TOTAL}::bigint
    AND gmi.evaluation_panel_isolated(who,origin_study,origin_task) IS TRUE
    AND gmi.evaluation_citation_excluded(who,origin_study,origin_task) IS NOT NULL
"""
SIGNATURE = "evaluation_choice_unknown(uuid,uuid,uuid)"
DEFINITION = replace_once(closed.DEFINITION, closed.OBSERVED, _OBSERVED)
DEFINITION = replace_once(
    DEFINITION,
    "CREATE FUNCTION gmi.evaluation_panel_excluded(",
    "CREATE FUNCTION gmi.evaluation_choice_unknown(",
).replace(closed.SIGNATURE, SIGNATURE)


# Verify the same R3 origin once within each R4 proof. A correlated check
# inside the five-entry join could run for every intermediate row. The
# outer binding is retained, and no decision survives this statement.
_ORDERED = replace_once(
    cell.DEFINITION.partition("REVOKE ALL ON FUNCTION")[0],
    "CREATE FUNCTION gmi.evaluation_ordered_history(",
    "CREATE OR REPLACE FUNCTION gmi.evaluation_ordered_history(",
)
DEFINITION += replace_once(
    _ORDERED,
    "AND gmi.evaluation_combined_excluded(g.owner_id,g.old_study,g.old_task)",
    """AND g.owner_id=$1 AND g.old_study=$2 AND g.old_task=$3
        AND (SELECT gmi.evaluation_combined_excluded($1,$2,$3))""",
)


def link() -> str:
    sql = replace_once(sc167.link(), "SELECT 6,u,s,t,", "SELECT 7,u,s,t,")
    sql = replace_once(sql, "pin.singleton=2", "pin.singleton=3")
    return replace_once(sql, "old.singleton=1", "old.singleton IN (1,2)")


def references() -> str:
    proof, anchor, gateway = sc167.references().partition(
        "CREATE OR REPLACE FUNCTION gmi.study_panel_markers("
    )
    if (
        not anchor
        or proof.count("g.singleton=6") != 4
        or gateway.count("g.singleton=6") != 2
    ):
        raise ValueError("Unexpected R6 marker definitions.")
    # Same marker method. The marker binds the distinct new registration,
    # history and projection, and can only be minted against the new slot.
    proof = proof.replace("g.singleton=6", "g.singleton IN (6,7)")
    # Restrict the materialized proof before decoding the frozen packets.
    # The public registration gateway still does its own authority check.
    proof = replace_once(
        proof,
        "AND g.owner_id=p.owner_id AND g.seal=p.seal",
        "AND g.owner_id=$1 AND g.study=$2 AND g.owner_id=p.owner_id AND g.seal=p.seal",
    )
    gateway = gateway.replace("g.singleton=6", "g.singleton=7")
    gateway = replace_once(
        gateway, "AND i.study=p_old_study", "AND i.singleton=1 AND i.study=p_old_study"
    )
    return proof + anchor + gateway


def custody() -> str:
    sql = sc167.custody()
    # This receipt depends only on the common origin. Check it once per
    # proof, independently of the six per-registration uniqueness checks.
    receipt = "gmi.evaluation_panel_excluded(who,g.old_study,g.old_task) IS NOT NULL"
    for before, after in (
        (f"AND {receipt})", f") AND {receipt}"),
        ("g.singleton=6", "g.singleton=7"),
        ("retired.singleton=5", "retired.singleton=6"),
        ("pin.singleton=2", "pin.singleton=3"),
        ("gmi.evaluation_citation_excluded(", "gmi.evaluation_choice_unknown("),
        ("former.singleton IN (1,2,3,4,5)", "former.singleton IN (1,2,3,4,5,6)"),
        ("AND 5=(SELECT count(*)", "AND 6=(SELECT count(*)"),
    ):
        sql = replace_once(sql, before, after)
    return sql


def with_unknown(sql: str) -> str:
    anchor = """'prior_citation',gmi.evaluation_citation_excluded(
            p_owner,prior_study,prior_task)"""
    return replace_once(
        sql,
        anchor,
        anchor
        + """,
        'prior_choice',gmi.evaluation_choice_unknown(
            p_owner,prior_study,prior_task)""",
    )


def read() -> str:
    return with_unknown(sc167.read())


def prior(sql: str) -> str:
    sql = replace_once(
        sql, "WHERE i.owner_id=p_owner", "WHERE i.singleton=1 AND i.owner_id=p_owner"
    )
    return replace_once(
        sql,
        f"g.singleton=6 AND g.protocol_hash='{CHOICE}'",
        f"g.singleton=7 AND g.protocol_hash='{CHOICE}'",
    )


def holds(sql: str) -> str:
    # panel_prior is non-null only after the complete history proof. Match
    # exactly the second unresolved operation for that same R1 identity.
    prefix = "h." if "h.operation IS DISTINCT FROM panel_prior)" in sql else ""
    anchor = "operation IS DISTINCT FROM panel_prior)"
    return replace_once(
        sql,
        anchor,
        f"""operation IS DISTINCT FROM panel_prior
              AND {prefix}operation IS DISTINCT FROM (
                SELECT second_hold.operation
                FROM gmi.evaluation_panel_isolations first_hold
                JOIN gmi.evaluation_panel_r2 former ON former.singleton=6
                    AND former.owner_id=first_hold.owner_id
                    AND former.old_study=first_hold.study
                    AND former.old_task=first_hold.ticket
                JOIN gmi.evaluation_panel_isolations second_hold
                    ON second_hold.singleton=2 AND second_hold.owner_id=former.owner_id
                    AND second_hold.study=former.study
                    AND second_hold.ticket=former.ticket
                WHERE first_hold.singleton=1 AND first_hold.operation=panel_prior))""",
    )


def reserve(sql: str) -> str:
    cell = citation._CELL.replace("singleton=4", "singleton=6").replace(
        CITATION, CHOICE
    )
    return replace_once(sql, cell, cell.replace("singleton=6", "singleton=7"))
