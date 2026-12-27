"""SC171. Preview the revised wire under a new, non-executing binding."""

from game_market_intel.storage.postgresql import evaluation_inline_preview as inline
from game_market_intel.storage.postgresql.evaluation_blocks_witness import bind
from game_market_intel.storage.postgresql.evaluation_panel_blocks import with_inline
from game_market_intel.storage.postgresql.evaluation_panel_preview import READ as READ
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = replace_once(inline.STORAGE, "IN (1,2,3,4,5)", "IN (1,2,3,4,5,6)")
INSERT = replace_once(inline.INSERT, "VALUES (5,:owner,", "VALUES (6,:owner,")


def _scope() -> str:
    sql = inline._SCOPE
    for old, new in (
        ("g.singleton=8", "g.singleton=9"),
        ("WHERE singleton=9", "WHERE singleton=10"),
        ("pin.singleton=5", "pin.singleton=6"),
        ("4=(SELECT count(*)", "5=(SELECT count(*)"),
        ("old.singleton IN (1,2,3,4)", "old.singleton IN (1,2,3,4,5)"),
        ("retired_hold.singleton=3", "retired_hold.singleton=4"),
    ):
        sql = replace_once(sql, old, new)
    return sql


_SCOPE = _scope()
ADMITTED = replace_once(inline.ADMITTED, inline._SCOPE, _SCOPE)


def gateway() -> str:
    sql = inline.gateway()
    pins = inline._SCOPE.replace(":", "p_")
    if sql.count(pins) != 3:
        raise ValueError("Unexpected preview fences.")
    sql = sql.replace(pins, _SCOPE.replace(":", "p_"))
    sql = replace_once(
        sql,
        "WHERE g.singleton=8 AND pin.singleton=5",
        "WHERE g.singleton=9 AND pin.singleton=6",
    )
    sql = replace_once(
        sql,
        "gmi.evaluation_launch_unknown(\n          g.owner_id,",
        "gmi.evaluation_inline_unknown(\n          g.owner_id,",
    )
    return bind(with_inline(sql))
