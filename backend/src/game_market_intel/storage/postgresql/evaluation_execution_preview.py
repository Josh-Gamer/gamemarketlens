"""SC168. Third pre-window slot, separate from both retired previews."""

from game_market_intel.storage.postgresql import evaluation_choice_preview as sc167
from game_market_intel.storage.postgresql.evaluation_panel_execution import with_unknown
from game_market_intel.storage.postgresql.evaluation_panel_preview import READ as READ
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = replace_once(sc167.STORAGE, "IN (1,2)", "IN (1,2,3)")
INSERT = replace_once(sc167.INSERT, "VALUES (2,:owner,", "VALUES (3,:owner,")


def _scope() -> str:
    sql = sc167._SCOPE
    for before, after in (
        ("g.singleton=5", "g.singleton=6"),
        ("WHERE singleton=6", "WHERE singleton=7"),
        ("pin.singleton=2", "pin.singleton=3"),
        (
            "EXISTS (SELECT FROM gmi.evaluation_panel_preview old",
            "2=(SELECT count(*) FROM gmi.evaluation_panel_preview old",
        ),
        ("old.singleton=1", "old.singleton IN (1,2)"),
        (
            "AND pin.study=:study",
            """AND EXISTS (SELECT FROM gmi.evaluation_panel_isolations retired_hold
          WHERE retired_hold.singleton=2 AND retired_hold.owner_id=pin.owner_id
            AND retired_hold.study=g.study AND retired_hold.ticket=g.ticket
            AND retired_hold.seal=pin.old_seal
            AND retired_hold.decision_pin=pin.decision
            AND retired_hold.isolated_at<=pin.born)
      AND pin.study=:study""",
        ),
    ):
        sql = replace_once(sql, before, after)
    return sql


_SCOPE = _scope()
ADMITTED = replace_once(sc167.ADMITTED, sc167._SCOPE, _SCOPE)


def gateway() -> str:
    sql = sc167.gateway()
    pins = sc167._SCOPE.replace(":", "p_")
    if sql.count(pins) != 3:
        raise ValueError("Unexpected R6 preview fences.")
    sql = sql.replace(pins, _SCOPE.replace(":", "p_"))
    sql = replace_once(
        sql,
        "WHERE g.singleton=5 AND pin.singleton=2",
        "WHERE g.singleton=6 AND pin.singleton=3",
    )
    sql = replace_once(
        sql,
        """gmi.evaluation_citation_excluded(
          g.owner_id,g.old_study,g.old_task)->>'decision'=pin.decision""",
        """gmi.evaluation_choice_unknown(
          g.owner_id,g.old_study,g.old_task)->>'decision'=pin.decision""",
    )
    return with_unknown(sql)
