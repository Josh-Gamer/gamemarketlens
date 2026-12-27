"""SC171. Bind a pre-registration lookup to the sixth preview and its origin."""

from game_market_intel.storage.postgresql import evaluation_panel_phase as inline
from game_market_intel.storage.postgresql.evaluation_panel_phase import READ as READ
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def _phase() -> str:
    sql = inline.DEFINITION
    for old, new in (
        ("CREATE FUNCTION gmi.", "CREATE OR REPLACE FUNCTION gmi."),
        ("b.singleton=8", "b.singleton=9"),
        ("i.singleton=3", "i.singleton=4"),
        ("a.singleton=5", "a.singleton=6"),
        (
            "singleton IN (1,2,3,4) AND owner_id=p_owner)=4",
            "singleton IN (1,2,3,4,5) AND owner_id=p_owner)=5",
        ),
        ("WHERE singleton=9 OR study=", "WHERE singleton=10 OR study="),
        ("AND singleton=9\n", "AND singleton=10\n"),
    ):
        sql = replace_once(sql, old, new)
    return sql


DEFINITION = _phase()
