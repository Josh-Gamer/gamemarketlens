"""SC172. A new execution identity for the unchanged SC171 ballots."""

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    BLOCKS_LIMIT,
    BLOCKS_TOTAL,
    RENEWED_LIMIT,
    RENEWED_TOTAL,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_blocks as blocks,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_citation,
    evaluation_panel_execution,
    evaluation_panel_inline,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = replace_once(blocks.STORAGE, "IN (6,7,8,9,10)", "IN (6,7,8,9,10,11)")


def _receipt() -> str:
    sql = blocks.DEFINITION
    for old, new in (
        ("i.singleton=4", "i.singleton=5"),
        ("g.singleton=9", "g.singleton=10"),
        (str(BLOCKS_LIMIT), str(RENEWED_LIMIT)),
        (str(BLOCKS_TOTAL), str(RENEWED_TOTAL)),
    ):
        sql = replace_once(sql, old, new)
    if sql.count("evaluation_inline_unknown(") != 3:
        raise ValueError("Unexpected history grants.")
    return sql.replace("evaluation_inline_unknown(", "evaluation_blocks_unknown(")


DEFINITION = _receipt()


def link() -> str:
    sql = replace_once(blocks.link(), "SELECT 10,u,s,t,", "SELECT 11,u,s,t,")
    sql = replace_once(sql, "pin.singleton=6", "pin.singleton=7")
    return replace_once(
        sql, "old.singleton IN (1,2,3,4,5)", "old.singleton IN (1,2,3,4,5,6)"
    )


def references() -> str:
    proof, anchor, gateway = blocks.references().partition(
        "CREATE OR REPLACE FUNCTION gmi.study_panel_markers("
    )
    if (
        not anchor
        or proof.count("g.singleton IN (6,7,8,9,10)") != 4
        or gateway.count("g.singleton=10") != 2
    ):
        raise ValueError("Unexpected block markers.")
    return (
        proof.replace("g.singleton IN (6,7,8,9,10)", "g.singleton IN (6,7,8,9,10,11)")
        + anchor
        + gateway.replace("g.singleton=10", "g.singleton=11")
    )


def custody() -> str:
    sql = blocks.custody()
    for old, new in (
        ("g.singleton=10", "g.singleton=11"),
        ("retired.singleton=9", "retired.singleton=10"),
        ("pin.singleton=6", "pin.singleton=7"),
        ("gmi.evaluation_inline_unknown(", "gmi.evaluation_blocks_unknown("),
        (
            "former.singleton IN (1,2,3,4,5,6,7,8,9)",
            "former.singleton IN (1,2,3,4,5,6,7,8,9,10)",
        ),
        ("AND 9=(SELECT count(*)", "AND 10=(SELECT count(*)"),
    ):
        sql = replace_once(sql, old, new)
    return sql


def with_blocks(sql: str) -> str:
    previous = """'prior_inline',gmi.evaluation_inline_unknown(
            p_owner,prior_study,prior_task)"""
    return replace_once(
        sql,
        previous,
        previous
        + """,
        'prior_blocks',gmi.evaluation_blocks_unknown(
            p_owner,prior_study,prior_task)""",
    )


def read() -> str:
    return with_blocks(blocks.read())


def prior(sql: str) -> str:
    return replace_once(
        sql,
        f"g.singleton=10 AND g.protocol_hash='{CHOICE}'",
        f"g.singleton=11 AND g.protocol_hash='{CHOICE}'",
    )


def reserve(sql: str) -> str:
    # Exactly the same instructions, schema builder and per-cell rules.
    cell = evaluation_panel_citation._CELL.replace("singleton=4", "singleton=10")
    cell = cell.replace(CITATION, CHOICE)
    return replace_once(sql, cell, cell.replace("singleton=10", "singleton=11"))


def holds(sql: str) -> str:
    prefix = "h." if "h.operation IS DISTINCT FROM panel_prior" in sql else ""
    second = evaluation_panel_execution.holds(
        prefix + "operation IS DISTINCT FROM panel_prior)"
    )
    previous = blocks.holds(evaluation_panel_inline.holds(second))
    fifth = replace_once(
        second.partition("\n")[2], "former.singleton=6", "former.singleton=10"
    )
    fifth = replace_once(fifth, "second_hold.singleton=2", "second_hold.singleton=5")
    return replace_once(sql, previous, previous.removesuffix(")") + "\n" + fifth)


def startup() -> str:
    sql = blocks.startup()
    if sql.count("g.singleton=10") != 5:
        raise ValueError("Unexpected block launch instructions.")
    return sql.replace("g.singleton=10", "g.singleton=11")


def guard(sql: str) -> str:
    return replace_once(
        sql,
        "g.singleton IN (8,9,10) AND g.ticket=p_task",
        "g.singleton IN (8,9,10,11) AND g.ticket=p_task",
    )


def accept(sql: str) -> str:
    return replace_once(
        sql, "g.singleton NOT IN (8,9,10) OR", "g.singleton NOT IN (8,9,10,11) OR"
    )
