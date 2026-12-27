"""SC170. A new, non-executing preview after the third confirmed exposure."""

from game_market_intel.storage.postgresql import evaluation_execution_preview as sc168
from game_market_intel.storage.postgresql import evaluation_recovery_preview as sc169
from game_market_intel.storage.postgresql.evaluation_panel_inline import with_launch
from game_market_intel.storage.postgresql.evaluation_panel_preview import READ as READ
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = replace_once(sc169.STORAGE, "IN (1,2,3,4)", "IN (1,2,3,4,5)")
INSERT = replace_once(sc169.INSERT, "VALUES (4,:owner,", "VALUES (5,:owner,")


def _scope() -> str:
    sql = sc168._SCOPE
    for old, new in (
        ("g.singleton=6", "g.singleton=8"),
        ("WHERE singleton=7", "WHERE singleton=9"),
        ("pin.singleton=3", "pin.singleton=5"),
        ("2=(SELECT count(*)", "4=(SELECT count(*)"),
        ("old.singleton IN (1,2)", "old.singleton IN (1,2,3,4)"),
        ("retired_hold.singleton=2", "retired_hold.singleton=3"),
    ):
        sql = replace_once(sql, old, new)
    return sql


_SCOPE = _scope()
ADMITTED = replace_once(sc168.ADMITTED, sc168._SCOPE, _SCOPE)


def gateway() -> str:
    sql = sc168.gateway()
    pins = sc168._SCOPE.replace(":", "p_")
    if sql.count(pins) != 3:
        raise ValueError("Unexpected preview fences.")
    sql = sql.replace(pins, _SCOPE.replace(":", "p_"))
    sql = replace_once(
        sql,
        "WHERE g.singleton=6 AND pin.singleton=3",
        "WHERE g.singleton=8 AND pin.singleton=5",
    )
    return with_launch(
        replace_once(
            sql,
            "gmi.evaluation_choice_unknown(\n          g.owner_id,",
            "gmi.evaluation_launch_unknown(\n          g.owner_id,",
        )
    )
