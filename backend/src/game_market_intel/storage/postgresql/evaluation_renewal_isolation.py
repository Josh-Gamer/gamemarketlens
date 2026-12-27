"""SC172. Retire the fifth executor before converting the five liabilities.

The two proofs belong to different transactions. Neither proof changes an
original posting, settles a contact or gives an old ticket another execution.
"""

import re

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import evaluation_blocks_isolation as blocks
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STUDY_GUARD = replace_once(
    blocks.STUDY_GUARD, "WHERE x.operation IS NULL)<>4", "WHERE x.operation IS NULL)<>5"
)

_FIFTH = replace_once(blocks._FOURTH, "g.singleton=9", "g.singleton=10")
_FIFTH = replace_once(_FIFTH, "preview.singleton=5", "preview.singleton=6")
_BOUND = replace_once(
    _FIFTH,
    "FROM gmi.evaluation_plans p",
    """FROM (SELECT * FROM gmi.evaluation_plans
          WHERE owner_id=$1 AND study=(
              SELECT study FROM gmi.evaluation_panel_isolations
              WHERE singleton=5 AND owner_id=$1)) p""",
)


def _history() -> str:
    # Retain the complete withdrawal and inherited-cell proof. Preview six
    # must refer to the immediately preceding isolation, never its own.
    sql = replace_once(blocks._HISTORY, blocks._BOUND, _BOUND)
    for old, new in (
        ("fourth_hold AS MATERIALIZED", "fifth_hold AS MATERIALIZED"),
        ("JOIN third_hold last_hold", "JOIN fourth_hold last_hold"),
        ("WHERE i.singleton=4", "WHERE i.singleton=5"),
        (
            "(SELECT decision_pin FROM choice))",
            """(SELECT decision_pin FROM choice),
            (SELECT decision_pin FROM third_hold))""",
        ),
    ):
        sql = replace_once(sql, old, new)
    return sql


_HISTORY = _history()


def _storage() -> str:
    sql = blocks.STORAGE
    for old, new in (
        ("CHECK(singleton IN (1,2,3,4))", "CHECK(singleton IN (1,2,3,4,5))"),
        (
            "    ), pending AS MATERIALIZED (",
            _HISTORY + "    ), pending AS MATERIALIZED (",
        ),
        (
            "CROSS JOIN fourth_hold u",
            "CROSS JOIN fourth_hold fourth CROSS JOIN fifth_hold u",
        ),
        ("g.singleton=10 AND g.owner_id=$1", "g.singleton=11 AND g.owner_id=$1"),
        (
            "third.operation,u.operation)",
            "third.operation,fourth.operation,u.operation)",
        ),
        (
            f"(b->0->>0)::bigint={UNIT}*(4+live.n)",
            f"(b->0->>0)::bigint={UNIT}*(5+live.n)",
        ),
        (
            f"(b->1->>0)::bigint={UNIT}*(4+live.n)",
            f"(b->1->>0)::bigint={UNIT}*(5+live.n)",
        ),
    ):
        sql = replace_once(sql, old, new)
    return sql


STORAGE = _storage()


def _migration() -> str:
    sql = blocks._ISOLATE
    for old, new in (
        ("WITH CHECK (singleton=4", "WITH CHECK (singleton=5"),
        (
            "    evidence record;",
            """    fourth gmi.evaluation_panel_isolations%ROWTYPE;
    evidence record;""",
        ),
        (
            "    v_owner:=original_row.owner_id;",
            """    SELECT * INTO STRICT fourth FROM gmi.evaluation_panel_isolations
        WHERE singleton=4 AND owner_id=original_row.owner_id
          AND xmin<>pg_current_xact_id()::xid;
    v_owner:=original_row.owner_id;""",
        ),
        (
            "earlier.decision_pin,third.decision_pin)",
            "earlier.decision_pin,third.decision_pin,fourth.decision_pin)",
        ),
        (
            "FROM gmi.evaluation_panel_isolations WHERE singleton=4)",
            "FROM gmi.evaluation_panel_isolations WHERE singleton=5)",
        ),
        ("WHERE singleton=10)", "WHERE singleton=11)"),
        (blocks._FOURTH, _FIFTH),
        ("IF open_count<>4", "IF open_count<>5"),
        ("third.account_day,", "third.account_day,fourth.account_day,"),
        (
            "+(third.account_day=evidence.account_day)::int)",
            """+(third.account_day=evidence.account_day)::int
               +(fourth.account_day=evidence.account_day)::int)""",
        ),
        (f"{3 * UNIT},before_post->0->1", f"{4 * UNIT},before_post->0->1"),
        (f"{3 * UNIT},before_post->1->1", f"{4 * UNIT},before_post->1->1"),
        (
            f"NOT enabled AND active_count=1 AND held_units={4 * UNIT};",
            f"NOT enabled AND active_count=1 AND held_units={5 * UNIT};",
        ),
        (
            f"owner_user_id=v_owner AND active_count=1 AND held_units={4 * UNIT};",
            f"owner_user_id=v_owner AND active_count=1 AND held_units={5 * UNIT};",
        ),
        ("VALUES (4,v_owner,evidence.study", "VALUES (5,v_owner,evidence.study"),
        ("gmi.evaluation_launch_unknown(", "gmi.evaluation_inline_unknown("),
        ("IS DISTINCT FROM third.decision_pin", "IS DISTINCT FROM fourth.decision_pin"),
    ):
        sql = replace_once(sql, old, new)
    return sql.replace("gmi.blocks_", "gmi.renewal_").replace(
        "evaluation_blocks_write", "evaluation_renewal_write"
    )


_ISOLATE = _migration()


def isolate(c: Connection, seal: str, decision_pin: str) -> None:
    """The caller owns catalog admission, locks and the transaction."""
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
            "SELECT set_config('gmi.renewal_seal',:seal,true),"
            "set_config('gmi.renewal_decision',:decision,true)"
        ),
        {"seal": seal, "decision": decision_pin},
    )
    c.exec_driver_sql(_ISOLATE, execution_options={"no_parameters": True})


# Each assessment must continue the cumulative books and the preceding entry
# on its own UTC day. A different date is never the source for a daily delta.
_ASSESSED = """
    ), transfers AS MATERIALIZED (
        SELECT a.*,i.decision_pin AS isolation_pin,
            lag(a.after_balances) OVER steps AS prior,
            lag(a.assessed_at) OVER steps AS previous_at,
            lag(a.after_balances->2) OVER days AS prior_day,
            lead(a.singleton) OVER days AS next_day_step,
            count(*) OVER (PARTITION BY a.account_day) AS original_count
        FROM gmi.evaluation_panel_assessments a
        JOIN gmi.evaluation_panel_isolations i
          USING (operation,singleton,owner_id,account_day)
        WHERE a.owner_id=$1
        WINDOW steps AS (ORDER BY a.singleton),
               days AS (PARTITION BY a.account_day ORDER BY a.singleton)
"""


def _after(book: int) -> str:
    # Current and previous rows carry the original integer nano-USD books.
    row = f"a.before_balances->{book}"
    active = ",0" if book < 2 else ""
    return f"""jsonb_build_array(({row}->>0)::bigint-{UNIT},
                ({row}->>1)::bigint,({row}->>2)::bigint+{UNIT}{active})"""


_TRANSFER_PROOF = f"""
          AND (SELECT count(*) FROM gmi.evaluation_panel_assessments)=5
          AND (SELECT count(*)=5 AND count(DISTINCT a.decision_pin)=1
            AND bool_and((
              a.decision_pin ~ '^[a-f0-9]{{64}}$'
              AND a.decision_pin<>repeat('0',64)
              AND a.decision_pin<>a.isolation_pin AND a.units={UNIT}
              AND a.assessed_at>=coalesce(a.previous_at,u.isolated_at)
              AND a.assessed_at<=clock_timestamp()
              AND jsonb_array_length(a.before_balances)=3
              AND (a.before_balances->2->>1)::bigint>=0
              AND (a.before_balances->2->>2)::bigint>=0
              AND a.before_balances->0=coalesce(a.prior,u.after_balances)->0
              AND a.before_balances->1=coalesce(a.prior,u.after_balances)->1
              AND a.before_balances->2=coalesce(a.prior_day,(
                  SELECT d.after_balances->2
                  FROM gmi.evaluation_panel_isolations d
                  WHERE d.owner_id=$1 AND d.account_day=a.account_day
                  ORDER BY d.singleton DESC LIMIT 1))
              AND (a.prior_day IS NOT NULL OR
                  (a.before_balances->2->>0)::bigint={UNIT}*a.original_count)
              AND a.after_balances=jsonb_build_array(
                  {_after(0)}, {_after(1)}, {_after(2)})
              AND (a.singleton<>5 OR (
                  b->0->2=a.after_balances->0->2 AND b->1->2=a.after_balances->1->2
                  AND (b->0->>1)::bigint>=(a.after_balances->0->>1)::bigint
                  AND (b->1->>1)::bigint>=(a.after_balances->1->>1)::bigint))
              AND (a.next_day_step IS NOT NULL OR
                  gmi.evaluation_balances($1,a.account_day)->2->2
                      =a.after_balances->2->2)
            ) IS TRUE)
            FROM transfers a)
"""


def _post_assessment() -> str:
    # Only replace the function. The first transaction must have installed
    # STORAGE and retired the fifth worker with five actual holds intact.
    start = "CREATE OR REPLACE FUNCTION gmi.evaluation_panel_isolated("
    _, anchor, body = STORAGE.partition(start)
    if not anchor:
        raise ValueError("Missing cumulative panel proof.")
    sql = anchor + body
    for old, new in (
        (
            "    ), pending AS MATERIALIZED (",
            _ASSESSED + "    ), pending AS MATERIALIZED (",
        ),
        (f"(b->0->>0)::bigint={UNIT}*(5+live.n)", f"(b->0->>0)::bigint={UNIT}*live.n"),
        (f"(b->1->>0)::bigint={UNIT}*(5+live.n)", f"(b->1->>0)::bigint={UNIT}*live.n"),
        (
            "AND NOT EXISTS (\n              SELECT FROM pending GROUP BY account_day",
            _TRANSFER_PROOF
            + """          AND NOT EXISTS (
              SELECT FROM pending x
              LEFT JOIN transfers a USING (operation,account_day)
              GROUP BY account_day""",
        ),
        (
            f"IS DISTINCT FROM {UNIT}*count(*)))",
            f"IS DISTINCT FROM {UNIT}*(count(*)-count(a.operation))))",
        ),
    ):
        sql = replace_once(sql, old, new)
    return sql


POST_ASSESSMENT_SQL = _post_assessment()
