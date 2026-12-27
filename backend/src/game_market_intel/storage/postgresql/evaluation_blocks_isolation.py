"""SC171. Retire only SC170's execution count, retaining all four exposures."""

import re

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import evaluation_choice_isolation as choice
from game_market_intel.storage.postgresql import evaluation_inline_isolation as inline
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STUDY_GUARD = replace_once(
    inline.STUDY_GUARD, "WHERE x.operation IS NULL)<>3", "WHERE x.operation IS NULL)<>4"
)

# The same inherited R4 seals, queue, launch, lease, position-four contact
# and one reserve posting. Neither the first three operations nor another
# withdrawn study can satisfy this slot. The preview pins SC169's receipt.
_FOURTH = replace_once(inline._THIRD, "g.singleton=8", "g.singleton=9")
_FOURTH = replace_once(_FOURTH, "preview.singleton=4", "preview.singleton=5")
_BOUND = replace_once(
    _FOURTH,
    "FROM gmi.evaluation_plans p",
    """FROM (SELECT * FROM gmi.evaluation_plans
          WHERE owner_id=$1 AND study=(
              SELECT study FROM gmi.evaluation_panel_isolations
              WHERE singleton=4 AND owner_id=$1)) p""",
)
_HISTORY = f"""
    ), fourth_hold AS MATERIALIZED (
        SELECT i.*,g.ledger_pin,g.research_paid
{_BOUND}
{choice._RECEIPT}
        JOIN origin root ON root.owner_id=g.owner_id AND root.trial_id=p.trial_id
          AND root.study=g.old_study AND root.ticket=g.old_task
        JOIN third_hold last_hold ON last_hold.owner_id=g.owner_id
          AND last_hold.ledger_pin=g.ledger_pin
          AND last_hold.research_paid=g.research_paid
          AND last_hold.seal=preview.old_seal
          AND last_hold.decision_pin=preview.decision
          AND last_hold.isolated_at<=preview.born
        WHERE i.singleton=4 AND i.decision_pin NOT IN (
            root.decision_pin,last_hold.decision_pin,(SELECT decision_pin FROM choice))
"""


def _storage() -> str:
    # Keep all previous proofs intact. Only a fifth, live hold from the
    # new grant can coexist. GROUP BY account_day counts every unresolved
    # operation, including equal dates and the live draw on any original day.
    sql = inline.STORAGE
    for old, new in (
        ("CHECK(singleton IN (1,2,3))", "CHECK(singleton IN (1,2,3,4))"),
        (
            "    ), pending AS MATERIALIZED (",
            _HISTORY + "    ), pending AS MATERIALIZED (",
        ),
        (
            "CROSS JOIN third_hold u",
            "CROSS JOIN third_hold third CROSS JOIN fourth_hold u",
        ),
        ("g.singleton=9 AND g.owner_id=$1", "g.singleton=10 AND g.owner_id=$1"),
        (
            "x.operation NOT IN (o.operation,previous_hold.operation,u.operation)",
            """x.operation NOT IN (o.operation,previous_hold.operation,
                third.operation,u.operation)""",
        ),
        (
            f"(b->0->>0)::bigint={UNIT}*(3+live.n)",
            f"(b->0->>0)::bigint={UNIT}*(4+live.n)",
        ),
        (
            f"(b->1->>0)::bigint={UNIT}*(3+live.n)",
            f"(b->1->>0)::bigint={UNIT}*(4+live.n)",
        ),
    ):
        sql = replace_once(sql, old, new)
    return sql


STORAGE = _storage()


def _migration() -> str:
    # The original lock order, quiescence tests, before/after comparison
    # and temporary INSERT policy still apply. Before SC171's one new
    # isolation the active count must be exactly one on both books.
    sql = inline._ISOLATE
    for old, new in (
        ("WITH CHECK (singleton=3", "WITH CHECK (singleton=4"),
        (
            "    evidence record;",
            """    third gmi.evaluation_panel_isolations%ROWTYPE;
    evidence record;""",
        ),
        (
            "    v_owner:=original_row.owner_id;",
            """    SELECT * INTO STRICT third FROM gmi.evaluation_panel_isolations
        WHERE singleton=3 AND owner_id=original_row.owner_id
          AND xmin<>pg_current_xact_id()::xid;
    v_owner:=original_row.owner_id;""",
        ),
        (
            "(original_row.decision_pin,earlier.decision_pin)",
            "(original_row.decision_pin,earlier.decision_pin,third.decision_pin)",
        ),
        (
            "FROM gmi.evaluation_panel_isolations WHERE singleton=3)",
            "FROM gmi.evaluation_panel_isolations WHERE singleton=4)",
        ),
        ("WHERE singleton=9)", "WHERE singleton=10)"),
        (inline._THIRD, _FOURTH),
        ("IF open_count<>3", "IF open_count<>4"),
        (
            "day IN (original_row.account_day,earlier.account_day,",
            """day IN (original_row.account_day,earlier.account_day,
                                               third.account_day,""",
        ),
        (
            "+(earlier.account_day=evidence.account_day)::int)",
            """+(earlier.account_day=evidence.account_day)::int
               +(third.account_day=evidence.account_day)::int)""",
        ),
        (f"{2 * UNIT},before_post->0->1", f"{3 * UNIT},before_post->0->1"),
        (f"{2 * UNIT},before_post->1->1", f"{3 * UNIT},before_post->1->1"),
        (
            f"NOT enabled AND active_count=1 AND held_units={3 * UNIT};",
            f"NOT enabled AND active_count=1 AND held_units={4 * UNIT};",
        ),
        (
            f"owner_user_id=v_owner AND active_count=1 AND held_units={3 * UNIT};",
            f"owner_user_id=v_owner AND active_count=1 AND held_units={4 * UNIT};",
        ),
        ("VALUES (3,v_owner,evidence.study", "VALUES (4,v_owner,evidence.study"),
        ("gmi.evaluation_choice_unknown(", "gmi.evaluation_launch_unknown("),
        (
            "IS DISTINCT FROM earlier.decision_pin",
            "IS DISTINCT FROM third.decision_pin",
        ),
    ):
        sql = replace_once(sql, old, new)
    return sql.replace("gmi.inline_", "gmi.blocks_").replace(
        "evaluation_inline_write", "evaluation_blocks_write"
    )


_ISOLATE = _migration()


def isolate(c: Connection, seal: str, decision_pin: str) -> None:
    """The caller must admit the catalog, lock controls and own the transaction."""
    if (
        any(
            type(pin) is not str
            or not re.fullmatch("[a-f0-9]{64}", pin)
            or pin == "0" * 64
            for pin in (seal, decision_pin)
        )
        or seal == decision_pin
        or not c.in_transaction()
    ):
        raise ValueError("Expected distinct execution pins and a transaction.")
    c.execute(
        text(
            "SELECT set_config('gmi.blocks_seal',:seal,true),"
            "set_config('gmi.blocks_decision',:decision,true)"
        ),
        {"seal": seal, "decision": decision_pin},
    )
    c.exec_driver_sql(_ISOLATE, execution_options={"no_parameters": True})
