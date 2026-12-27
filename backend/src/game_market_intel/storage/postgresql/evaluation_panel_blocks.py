"""SC171. Bind a fresh block-format execution to the same R6 review method."""

from hashlib import sha256

from game_market_intel.research_reports.quality_pair import (
    experiment_panel_blocks,
    experiment_panel_choice,
)
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    BLOCKS_LIMIT,
    BLOCKS_TOTAL,
    INLINE_LIMIT,
    INLINE_TOTAL,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_citation,
    evaluation_panel_execution,
    evaluation_panel_inline,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = replace_once(
    evaluation_panel_inline.STORAGE, "IN (6,7,8,9)", "IN (6,7,8,9,10)"
)


def _receipt() -> str:
    # Same non-voting projection. The fourth isolation row identifies the
    # sole confirmed SC170 contact. Its liability stays in the joint proof.
    sql = evaluation_panel_inline.DEFINITION
    for old, new in (
        ("i.singleton=3", "i.singleton=4"),
        ("g.singleton=8", "g.singleton=9"),
        (str(INLINE_LIMIT), str(BLOCKS_LIMIT)),
        (str(INLINE_TOTAL), str(BLOCKS_TOTAL)),
    ):
        sql = replace_once(sql, old, new)
    if sql.count("evaluation_launch_unknown(") != 3:
        raise ValueError("Unexpected history function grants.")
    return sql.replace("evaluation_launch_unknown(", "evaluation_inline_unknown(")


DEFINITION = _receipt()


def link() -> str:
    sql = replace_once(
        evaluation_panel_inline.link(), "SELECT 9,u,s,t,", "SELECT 10,u,s,t,"
    )
    sql = replace_once(sql, "pin.singleton=5", "pin.singleton=6")
    return replace_once(
        sql, "old.singleton IN (1,2,3,4)", "old.singleton IN (1,2,3,4,5)"
    )


def references() -> str:
    proof, anchor, gateway = evaluation_panel_inline.references().partition(
        "CREATE OR REPLACE FUNCTION gmi.study_panel_markers("
    )
    if (
        not anchor
        or proof.count("g.singleton IN (6,7,8,9)") != 4
        or gateway.count("g.singleton=9") != 2
    ):
        raise ValueError("Unexpected inline markers.")
    return (
        proof.replace("g.singleton IN (6,7,8,9)", "g.singleton IN (6,7,8,9,10)")
        + anchor
        + gateway.replace("g.singleton=9", "g.singleton=10")
    )


def custody() -> str:
    sql = evaluation_panel_inline.custody()
    for old, new in (
        ("g.singleton=9", "g.singleton=10"),
        ("retired.singleton=8", "retired.singleton=9"),
        ("pin.singleton=5", "pin.singleton=6"),
        ("gmi.evaluation_launch_unknown(", "gmi.evaluation_inline_unknown("),
        (
            "former.singleton IN (1,2,3,4,5,6,7,8)",
            "former.singleton IN (1,2,3,4,5,6,7,8,9)",
        ),
        ("AND 8=(SELECT count(*)", "AND 9=(SELECT count(*)"),
    ):
        sql = replace_once(sql, old, new)
    return sql


def with_inline(sql: str) -> str:
    previous = """'prior_launch',gmi.evaluation_launch_unknown(
            p_owner,prior_study,prior_task)"""
    return replace_once(
        sql,
        previous,
        previous
        + """,
        'prior_inline',gmi.evaluation_inline_unknown(
            p_owner,prior_study,prior_task)""",
    )


def read() -> str:
    return with_inline(evaluation_panel_inline.read())


def prior(sql: str) -> str:
    return replace_once(
        sql,
        f"g.singleton=9 AND g.protocol_hash='{CHOICE}'",
        f"g.singleton=10 AND g.protocol_hash='{CHOICE}'",
    )


def reserve(sql: str) -> str:
    # Pin both the new instructions and the complete unsent template.
    # The shape function rebuilds the dynamic schema from this request.
    before = experiment_panel_choice.template()
    after = experiment_panel_blocks.template()
    old, new = before.pop("instructions"), after.pop("instructions")
    del before["input"], after["input"]
    orig = encoded(before).replace("'", "''")
    revised = encoded(after).replace("'", "''")
    sql = replace_once(
        sql,
        f"=gmi.evaluation_inline_shape((fs_wire->>'input')::jsonb,'{orig}'::jsonb)",
        f"=gmi.evaluation_blocks_shape((fs_wire->>'input')::jsonb,'{revised}'::jsonb)",
    )
    sql = replace_once(
        sql, sha256(old.encode()).hexdigest(), sha256(new.encode()).hexdigest()
    )
    cell = evaluation_panel_citation._CELL.replace("singleton=4", "singleton=9")
    cell = cell.replace(CITATION, CHOICE)
    return replace_once(sql, cell, cell.replace("singleton=9", "singleton=10"))


def holds(sql: str) -> str:
    # All three checks are rooted in the same fully validated panel_prior.
    # Match the entire SC170 exception list before adding the fourth identity.
    prefix = "h." if "h.operation IS DISTINCT FROM panel_prior" in sql else ""
    second = evaluation_panel_execution.holds(
        prefix + "operation IS DISTINCT FROM panel_prior)"
    )
    previous = evaluation_panel_inline.holds(second)
    fourth = replace_once(
        second.partition("\n")[2], "former.singleton=6", "former.singleton=9"
    )
    fourth = replace_once(fourth, "second_hold.singleton=2", "second_hold.singleton=4")
    return replace_once(sql, previous, previous.removesuffix(")") + "\n" + fourth)


def startup() -> str:
    sql = evaluation_panel_inline.startup()
    if sql.count("g.singleton=9") != 5:
        raise ValueError("Unexpected inline launch instructions.")
    return sql.replace("g.singleton=9", "g.singleton=10")


def guard(sql: str) -> str:
    return replace_once(
        sql,
        "g.singleton IN (8,9) AND g.ticket=p_task",
        "g.singleton IN (8,9,10) AND g.ticket=p_task",
    )


def accept(sql: str) -> str:
    return replace_once(
        sql, "g.singleton NOT IN (8,9) OR", "g.singleton NOT IN (8,9,10) OR"
    )
