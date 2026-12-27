"""SC170. Separate launch, identical R6 scoring, one more quarantined contact."""

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    INLINE_LIMIT,
    INLINE_TOTAL,
    REPLACEMENT_LIMIT,
    REPLACEMENT_TOTAL,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_citation,
    evaluation_panel_closed,
    evaluation_panel_execution,
    evaluation_panel_intent,
    evaluation_panel_recovery,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = replace_once(evaluation_panel_recovery.STORAGE, "IN (6,7,8)", "IN (6,7,8,9)")


def _receipt() -> str:
    # Joint isolation proves the three distinct operations, books and dates.
    # Bind each to its own withdrawn enrollment. Never select a ballot body.
    observed = evaluation_panel_execution._OBSERVED
    for old, new in (
        ("i.singleton=2", "i.singleton=3"),
        ("g.singleton=6", "g.singleton=8"),
        (str(REPLACEMENT_LIMIT), str(INLINE_LIMIT)),
        (str(REPLACEMENT_TOTAL), str(INLINE_TOTAL)),
    ):
        observed = replace_once(observed, old, new)
    definition = replace_once(
        evaluation_panel_closed.DEFINITION, evaluation_panel_closed.OBSERVED, observed
    )
    if definition.count("evaluation_panel_excluded(") != 3:
        raise ValueError("Unexpected history function grants.")
    return definition.replace(
        "evaluation_panel_excluded(", "evaluation_launch_unknown("
    )


DEFINITION = _receipt()


def link() -> str:
    sql = replace_once(
        evaluation_panel_recovery.link(), "SELECT 8,u,s,t,", "SELECT 9,u,s,t,"
    )
    sql = replace_once(sql, "pin.singleton=4", "pin.singleton=5")
    return replace_once(sql, "old.singleton IN (1,2,3)", "old.singleton IN (1,2,3,4)")


def references() -> str:
    proof, anchor, gateway = evaluation_panel_recovery.references().partition(
        "CREATE OR REPLACE FUNCTION gmi.study_panel_markers("
    )
    if (
        not anchor
        or proof.count("g.singleton IN (6,7,8)") != 4
        or gateway.count("g.singleton=8") != 2
    ):
        raise ValueError("Unexpected recovery markers.")
    return (
        proof.replace("g.singleton IN (6,7,8)", "g.singleton IN (6,7,8,9)")
        + anchor
        + gateway.replace("g.singleton=8", "g.singleton=9")
    )


def custody() -> str:
    # Unlike slot 7, slot 8 launched a confirmed and unresolved transfer.
    sql = evaluation_panel_execution.custody()
    for old, new in (
        ("g.singleton=7", "g.singleton=9"),
        ("retired.singleton=6", "retired.singleton=8"),
        ("pin.singleton=3", "pin.singleton=5"),
        ("gmi.evaluation_choice_unknown(", "gmi.evaluation_launch_unknown("),
        ("former.singleton IN (1,2,3,4,5,6)", "former.singleton IN (1,2,3,4,5,6,7,8)"),
        ("AND 6=(SELECT count(*)", "AND 8=(SELECT count(*)"),
    ):
        sql = replace_once(sql, old, new)
    return sql


def with_launch(sql: str) -> str:
    previous = """'prior_choice',gmi.evaluation_choice_unknown(
            p_owner,prior_study,prior_task)"""
    return replace_once(
        sql,
        previous,
        previous
        + """,
        'prior_launch',gmi.evaluation_launch_unknown(
            p_owner,prior_study,prior_task)""",
    )


def read() -> str:
    return with_launch(evaluation_panel_execution.read())


def prior(sql: str) -> str:
    return replace_once(
        sql,
        f"g.singleton=8 AND g.protocol_hash='{CHOICE}'",
        f"g.singleton=9 AND g.protocol_hash='{CHOICE}'",
    )


def reserve(sql: str) -> str:
    cell = evaluation_panel_citation._CELL.replace("singleton=4", "singleton=8")
    cell = cell.replace(CITATION, CHOICE)
    sql = replace_once(sql, cell, cell.replace("singleton=8", "singleton=9"))
    return replace_once(
        sql, "=gmi.evaluation_choice_shape(", "=gmi.evaluation_inline_shape("
    )


def holds(sql: str) -> str:
    # The prior operation is non-null only after the full proof. Repeat its
    # ownership join for the third exception and leave all other holds blocking.
    original = "second_hold.operation"
    prefix = "h." if "h.operation IS DISTINCT FROM panel_prior" in sql else ""
    clause = f"AND {prefix}operation IS DISTINCT FROM (\n                SELECT "
    start = clause + original
    end = "WHERE first_hold.singleton=1 AND first_hold.operation=panel_prior)"
    _, match, rest = sql.partition(start)
    middle, close, _ = rest.partition(end)
    if not match or not close or len(middle) > 900:
        raise ValueError("Unexpected protected operations.")
    earlier = match + middle + end
    later = replace_once(earlier, "former.singleton=6", "former.singleton=8")
    later = replace_once(later, "second_hold.singleton=2", "second_hold.singleton=3")
    return replace_once(sql, earlier, earlier + "\n              " + later)


def startup() -> str:
    # Existing instructions remain auditable. Only the new grant may start.
    sql = evaluation_panel_intent.gateway()
    if sql.count("g.singleton=8") != 5 or sql.count("CREATE FUNCTION gmi.") != 4:
        raise ValueError("Unexpected launch instructions.")
    return sql.replace("g.singleton=8", "g.singleton=9").replace(
        "CREATE FUNCTION gmi.", "CREATE OR REPLACE FUNCTION gmi."
    )


def guard(sql: str) -> str:
    return replace_once(
        sql,
        "g.singleton=8 AND g.ticket=p_task",
        "g.singleton IN (8,9) AND g.ticket=p_task",
    )


def accept(sql: str) -> str:
    return replace_once(sql, "g.singleton<>8 OR", "g.singleton NOT IN (8,9) OR")
