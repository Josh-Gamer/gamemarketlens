"""SC172. A seventh one-window preview with independent history and witness."""

from game_market_intel.storage.postgresql import (
    evaluation_blocks_phase,
    evaluation_blocks_preview,
)
from game_market_intel.storage.postgresql.evaluation_panel_preview import READ as READ
from game_market_intel.storage.postgresql.evaluation_panel_renewal import with_blocks
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = replace_once(
    evaluation_blocks_preview.STORAGE, "IN (1,2,3,4,5,6)", "IN (1,2,3,4,5,6,7)"
)
INSERT = replace_once(
    evaluation_blocks_preview.INSERT, "VALUES (6,:owner,", "VALUES (7,:owner,"
)


def _scope() -> str:
    sql = evaluation_blocks_preview._SCOPE
    for old, new in (
        ("g.singleton=9", "g.singleton=10"),
        ("WHERE singleton=10", "WHERE singleton=11"),
        ("pin.singleton=6", "pin.singleton=7"),
        ("5=(SELECT count(*)", "6=(SELECT count(*)"),
        ("old.singleton IN (1,2,3,4,5)", "old.singleton IN (1,2,3,4,5,6)"),
        ("retired_hold.singleton=4", "retired_hold.singleton=5"),
    ):
        sql = replace_once(sql, old, new)
    return sql


_SCOPE = _scope()
ADMITTED = replace_once(
    evaluation_blocks_preview.ADMITTED, evaluation_blocks_preview._SCOPE, _SCOPE
)


def gateway() -> str:
    sql = evaluation_blocks_preview.gateway()
    pins = evaluation_blocks_preview._SCOPE.replace(":", "p_")
    if sql.count(pins) != 3:
        raise ValueError("Unexpected preview fences.")
    sql = sql.replace(pins, _SCOPE.replace(":", "p_"))
    for old, new in (
        (
            "WHERE g.singleton=9 AND pin.singleton=6",
            "WHERE g.singleton=10 AND pin.singleton=7",
        ),
        ("WHERE pin.singleton=6 AND", "WHERE pin.singleton=7 AND"),
        ("independent-panel-v6d", "independent-panel-v6e"),
        (
            "gmi.evaluation_inline_unknown(\n          g.owner_id,",
            "gmi.evaluation_blocks_unknown(\n          g.owner_id,",
        ),
    ):
        sql = replace_once(sql, old, new)
    return with_blocks(sql)


def phase() -> str:
    sql = evaluation_blocks_phase.DEFINITION
    for old, new in (
        ("b.singleton=9", "b.singleton=10"),
        ("i.singleton=4", "i.singleton=5"),
        ("a.singleton=6", "a.singleton=7"),
        (
            "singleton IN (1,2,3,4,5) AND owner_id=p_owner)=5",
            "singleton IN (1,2,3,4,5,6) AND owner_id=p_owner)=6",
        ),
        ("WHERE singleton=10 OR study=", "WHERE singleton=11 OR study="),
        ("AND singleton=10\n", "AND singleton=11\n"),
    ):
        sql = replace_once(sql, old, new)
    return sql
