"""SC169. A single non-executable preview following a verified empty closure."""

from game_market_intel.storage.postgresql import (
    evaluation_execution_preview as sc168,
)
from game_market_intel.storage.postgresql.evaluation_panel_preview import READ as READ
from game_market_intel.storage.postgresql.evaluation_panel_recovery import CLOSED
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = replace_once(sc168.STORAGE, "IN (1,2,3)", "IN (1,2,3,4)")
INSERT = replace_once(sc168.INSERT, "VALUES (3,:owner,", "VALUES (4,:owner,")


def _scope() -> str:
    sql = sc168._SCOPE
    for before, after in (
        ("g.singleton=6", "g.singleton=7"),
        ("WHERE singleton=7", "WHERE singleton=8"),
        ("pin.singleton=3", "pin.singleton=4"),
        ("2=(SELECT count(*)", "3=(SELECT count(*)"),
        ("old.singleton IN (1,2)", "old.singleton IN (1,2,3)"),
        (
            """AND retired_hold.study=g.study AND retired_hold.ticket=g.ticket
            AND retired_hold.seal=pin.old_seal
            AND retired_hold.decision_pin=pin.decision""",
            """AND EXISTS (SELECT FROM gmi.evaluation_panel_preview previous
                JOIN gmi.evaluation_panel_r2 charged
                  ON charged.singleton=6 AND charged.seal=previous.old_seal
                 AND charged.owner_id=pin.owner_id
                 AND charged.old_study=g.old_study AND charged.old_task=g.old_task
                WHERE previous.singleton=3 AND previous.owner_id=g.owner_id
                  AND previous.release=g.release
                  AND previous.decision=retired_hold.decision_pin
                  AND charged.study=retired_hold.study
                  AND charged.ticket=retired_hold.ticket
                  AND charged.seal=retired_hold.seal)""",
        ),
    ):
        sql = replace_once(sql, before, after)
    return sql


_SCOPE = _scope()
ADMITTED = replace_once(sc168.ADMITTED, sc168._SCOPE, _SCOPE)


def gateway() -> str:
    sql = sc168.gateway()
    pins = sc168._SCOPE.replace(":", "p_")
    if sql.count(pins) != 3:
        raise ValueError("Unexpected execution preview fences.")
    sql = sql.replace(pins, _SCOPE.replace(":", "p_"))
    sql = replace_once(
        sql,
        "WHERE g.singleton=6 AND pin.singleton=3",
        "WHERE g.singleton=7 AND pin.singleton=4",
    )
    # This proof already includes the immutable research ledger.
    start = "gmi.evaluation_choice_unknown(\n          g.owner_id,"
    _, match, rest = sql.partition(start)
    proof, end, _ = rest.partition(" pins)")
    if not match or not end or "g.ledger_pin=" not in proof:
        raise ValueError("Unexpected historical ledger check.")
    closed = replace_once(CLOSED, ":seal", "pin.old_seal")
    closed = replace_once(closed, ":decision", "pin.decision")
    return replace_once(sql, start + proof + end, closed)
