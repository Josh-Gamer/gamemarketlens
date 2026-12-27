"""SC172 synthetic execution and assessment checks, without retained ballots."""

import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from unittest.mock import Mock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import (
    evaluation_blocks_isolation as blocks,
)
from game_market_intel.storage.postgresql import (
    evaluation_renewal_isolation as renewal,
)


def test_renewal_writes_only_with_distinct_pins_under_caller_transaction() -> None:
    c = Mock(spec=Connection)
    seal, decision = "a1" * 32, "b2" * 32
    c.in_transaction.return_value = True
    for invalid in ("", "0" * 64, decision.upper(), seal[:-1], seal + "\n"):
        with pytest.raises(ValueError):
            renewal.isolate(c, invalid, decision)
        with pytest.raises(ValueError):
            renewal.isolate(c, seal, invalid)
    with pytest.raises(ValueError):
        renewal.isolate(c, seal, seal)
    c.in_transaction.return_value = False
    with pytest.raises(ValueError):
        renewal.isolate(c, seal, decision)
    c.execute.assert_not_called()
    c.exec_driver_sql.assert_not_called()
    c.in_transaction.return_value = True
    c.exec_driver_sql.side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        renewal.isolate(c, seal, decision)
    assert c.execute.call_args.args[1] == {"seal": seal, "decision": decision}
    c.exec_driver_sql.assert_called_once_with(
        renewal._ISOLATE, execution_options={"no_parameters": True}
    )
    c.commit.assert_not_called()
    c.rollback.assert_not_called()


def test_authority_and_history_stay_narrow_in_both_phases() -> None:
    assert "q.slot=47" in renewal.STUDY_GUARD
    script = renewal._ISOLATE
    assert "WITH CHECK (singleton=5" in script
    assert "REVOKE INSERT ON gmi.evaluation_panel_isolations" in script
    assert "DROP POLICY evaluation_renewal_write" in script
    assert "SET held_units" not in script and "SET spent_units" not in script
    assert renewal._FIFTH in script
    assert "g.singleton=10" in renewal._FIFTH
    assert "preview.singleton=6" in renewal._FIFTH
    assert "gmi.evaluation_inline_unknown(" in script
    assert "evaluation_panel_assessments" not in renewal.STORAGE
    assert "ALTER TABLE" not in renewal.POST_ASSESSMENT_SQL
    for proof in (renewal.STORAGE, renewal.POST_ASSESSMENT_SQL):
        assert blocks._HISTORY in proof and renewal._HISTORY in proof
        assert "SECURITY INVOKER" in proof and "SECURITY DEFINER" not in proof
        assert "GRANT " not in proof


def test_count_only_on_exact_five_held_and_both_active_or_rollback() -> None:
    commands = [
        "UPDATE " + chunk.split(";")[0].replace("v_owner", ":owner")
        for chunk in renewal._ISOLATE.split("UPDATE gmi.")[1:]
    ]
    with closing(sqlite3.connect(":memory:")) as c:
        c.executescript("""
            CREATE TABLE research_cost_control(singleton,enabled,active_count,
                                               held_units,spent_units,assessed_units);
            CREATE TABLE research_cost_owners(owner_user_id,active_count,
                                              held_units,spent_units,assessed_units);
        """)
        c.execute("INSERT INTO research_cost_control VALUES(1,0,1,?,91,6)", (5 * UNIT,))
        c.execute("INSERT INTO research_cost_owners VALUES(1,1,?,45,3)", (5 * UNIT,))
        c.commit()

        def apply() -> None:
            with c:
                for stmt in commands:
                    if c.execute(stmt, {"owner": 1}).rowcount != 1:
                        raise ValueError("Counter mismatch")

        def verify(active: int) -> None:
            query = (
                "SELECT active_count,held_units,spent_units,assessed_units "
                "FROM research_cost_"
            )
            expected = [(active, 5 * UNIT, 91, 6)]
            assert c.execute(query + "control").fetchall() == expected
            assert c.execute(query + "owners").fetchall() == [(active, 5 * UNIT, 45, 3)]

        for change in (
            "UPDATE research_cost_control SET enabled=1",
            "UPDATE research_cost_control SET active_count=2",
            "UPDATE research_cost_owners SET active_count=0",
            "UPDATE research_cost_owners SET held_units=held_units-1",
        ):
            c.execute(change)
            with pytest.raises(ValueError):
                apply()
            verify(1)
        apply()
        verify(0)
        with pytest.raises(ValueError):
            apply()
        verify(0)


def _proof(assessed: bool) -> str:
    # Execute the generated predicates. Supply the five proven roots as tables
    # and move their aliases inside the join for SQLite's lack of LATERAL.
    sql = renewal.POST_ASSESSMENT_SQL if assessed else renewal.STORAGE
    start = "transfers" if assessed else "pending"
    tail = sql.split(f"), {start} AS MATERIALIZED (")[1].split("$isolated$")[0]
    roots = (
        "CROSS JOIN origin o CROSS JOIN choice previous_hold CROSS JOIN "
        "third_hold third CROSS JOIN fourth_hold fourth CROSS JOIN fifth_hold u"
    )
    return (
        (f"WITH {start} AS MATERIALIZED (" + tail)
        .replace("gmi.", "")
        .replace("SELECT FROM", "SELECT 1 FROM")
        .replace("::bigint", "")
        .replace("least(", "min(")
        .replace("bool_and(", "min(")
        .replace("JOIN LATERAL (", "JOIN (")
        .replace("WHERE x.operation NOT IN", roots + " WHERE x.operation NOT IN")
        .replace("OFFSET 0", "FROM fifth_hold u")
        .replace("jsonb_build_array(", "json_array(")
        .replace("jsonb_array_length(", "json_array_length(")
        .replace("a.decision_pin ~ ", "a.decision_pin REGEXP ")
    )


def _allowed(
    *,
    assessed: bool = True,
    days: tuple[int, ...] = (1, 1, 2, 2, 2),
    live: tuple[int, ...] = (),
    fault: str = "",
    shift: tuple[int, int, int] | None = None,
) -> bool:
    def snapshot(
        day: int,
        count: int,
        *,
        current: bool = False,
        history: tuple[int, ...] = days,
    ) -> str:
        posted = Counter(history[:count])
        pending = Counter(history) - posted
        active = len(live) if current else 0
        held = (len(history) - count + active) * UNIT
        daily = pending[day] + (live.count(day) if current else 0)
        books = [
            [held, 31, 3 + UNIT * count, active],
            [held, 47, 6 + UNIT * count, active],
            [UNIT * daily, 7, 1 + posted[day] * UNIT],
        ]
        if current and shift:
            book, field, delta = shift
            books[book][field] += delta
        return json.dumps(books, separators=(",", ":"))

    def balances(owner: int, day: int) -> str:
        assert owner == 1
        return snapshot(day, 5 if assessed else 0, current=True)

    with closing(sqlite3.connect(":memory:")) as c:
        c.create_function("evaluation_balances", 2, balances)
        c.create_function("clock_timestamp", 0, lambda: 900)
        c.create_function("repeat", 2, lambda text, n: text * n)
        c.create_function("regexp", 2, lambda p, s: bool(re.fullmatch(p, s)))
        c.executescript("""
            CREATE TABLE origin(operation);
            INSERT INTO origin VALUES(1);
            CREATE TABLE choice(operation);
            INSERT INTO choice VALUES(2);
            CREATE TABLE third_hold(operation);
            INSERT INTO third_hold VALUES(3);
            CREATE TABLE fourth_hold(operation);
            INSERT INTO fourth_hold VALUES(4);
            CREATE TABLE fifth_hold(operation,account_day,ledger_pin,research_paid,
                                    ticket,isolated_at,after_balances);
            CREATE TABLE evaluation_panel_assessments(operation,singleton,owner_id,
                account_day,units,assessed_at,decision_pin,
                before_balances,after_balances);
            CREATE TABLE evaluation_panel_isolations(operation UNIQUE NOT NULL,
                singleton INTEGER PRIMARY KEY,owner_id NOT NULL,account_day NOT NULL,
                decision_pin NOT NULL,after_balances TEXT NOT NULL);
            CREATE TABLE evaluation_holds(operation,account_day,issued);
            CREATE TABLE evaluation_results(operation);
            CREATE TABLE evaluation_positions(ticket,operation,position,slot,request);
            CREATE TABLE evaluation_tickets(ticket,study,lane,stopped,
                opens,deadline,binding);
            CREATE TABLE evaluation_panel_r2(ticket,study,singleton,owner_id,
                old_study,old_task,protocol_hash,ledger_pin,research_paid,
                deadline,history_pin);
            CREATE TABLE evaluation_panel_starts(ticket,binding,history_pin,
                protocol_hash,accepted,auth_until,idle_deadline,generation,
                session_pin,session_deadline);
            CREATE TABLE evaluation_panel_intents(ticket,binding,session_pin,
                session_deadline,requested,auth_until,idle_deadline);
            CREATE TABLE evaluation_postings(operation,reason,held_change,
                spent_change,account_day,balances);
        """)
        c.execute(
            "INSERT INTO fifth_hold VALUES(5,?,'ledger',500,90,100,?)",
            (days[4], snapshot(days[4], 0)),
        )
        for i, day in enumerate(days, 1):
            # Each isolation retains the holds accumulated up to that point.
            # A day's last isolation anchors its first assessment.
            c.execute(
                "INSERT INTO evaluation_panel_isolations VALUES(?,?,1,?,?,?)",
                (i, i, day, str(i) * 64, snapshot(day, 0, history=days[:i])),
            )
            if assessed:
                c.execute(
                    "INSERT INTO evaluation_panel_assessments "
                    "VALUES(?,?,1,?,?,?,?,?,?)",
                    (
                        i,
                        i,
                        day,
                        UNIT,
                        100 + i,
                        "a" * 64,
                        snapshot(day, i - 1),
                        snapshot(day, i),
                    ),
                )
        c.executemany(
            "INSERT INTO evaluation_holds VALUES(?,?,150)", enumerate(days + live, 1)
        )
        c.execute(
            """INSERT INTO evaluation_panel_r2 VALUES
               (100,109,11,1,'study','task',?,'ledger',500,300,'new')""",
            (CHOICE,),
        )
        c.execute("INSERT INTO evaluation_tickets VALUES(100,109,0,NULL,110,300,'ok')")
        c.execute(
            """INSERT INTO evaluation_panel_intents VALUES
               (100,'ok','session',400,115,275,275)"""
        )
        c.execute(
            """INSERT INTO evaluation_panel_starts VALUES
               (100,'ok','new',?,120,250,250,1,'session',400)""",
            (CHOICE,),
        )
        for i, day in enumerate(live, 6):
            c.execute(
                "INSERT INTO evaluation_positions VALUES(100,?,4,27,'request')", (i,)
            )
            c.execute(
                "INSERT INTO evaluation_postings VALUES(?,'reserve',?,0,?,?)",
                (i, UNIT, day, balances(1, day)),
            )
        if fault:
            c.execute(fault)
        args = {"1": 1, "2": "study", "3": "task"}
        return bool(c.execute(_proof(assessed), args).fetchone()[0])


@pytest.mark.parametrize("assessed", [False, True])
def test_daily_attribution_and_only_one_current_reservation(assessed: bool) -> None:
    for days in ((1, 1, 2, 2, 2), (1, 1, 1, 1, 1), (1, 2, 3, 4, 5)):
        for live in ((), (1,), (2,), (6,)):
            assert _allowed(assessed=assessed, days=days, live=live)
        assert not _allowed(assessed=assessed, days=days, live=(2, 2))
    for fault in (
        "UPDATE evaluation_panel_r2 SET singleton=10",
        "UPDATE evaluation_tickets SET stopped=150",
        "UPDATE evaluation_postings SET reason='release'",
        "DELETE FROM evaluation_panel_intents",
        "UPDATE evaluation_panel_starts SET binding='wrong'",
        "DELETE FROM evaluation_positions",
    ):
        assert not _allowed(assessed=assessed, live=(3,), fault=fault)
    for book in (0, 1, 2):
        for delta in (-1, 1):
            assert not _allowed(assessed=assessed, live=(2,), shift=(book, 0, delta))
            if assessed:
                assert not _allowed(live=(2,), shift=(book, 2, delta))


def test_first_assessment_uses_its_own_last_isolated_day_balance() -> None:
    days = (1, 1, 2, 2, 2)
    assert _allowed(days=days)
    for last in (2, 5):
        for field in range(3):
            change = (
                "UPDATE evaluation_panel_isolations "
                f"SET after_balances=json_set(after_balances,'$[2][{field}]',99) "
                f"WHERE singleton={last}"
            )
            assert not _allowed(days=days, fault=change)


@pytest.mark.parametrize(
    "change",
    [
        "operation=7",
        "singleton=6",
        "account_day=1",
        "owner_id=2",
        "units=units-1",
        "decision_pin='f'",
        "decision_pin=printf('%064d',0)",
        "decision_pin=replace(hex(zeroblob(32)), '0', 'b')",
        "assessed_at=99",
        "assessed_at=901",
        "before_balances=after_balances",
        "after_balances=json_set(after_balances,'$[0][3]',1)",
        "after_balances=json_set(after_balances,'$[1][1]',99)",
        "after_balances=json_set(after_balances,'$[2][2]',0)",
    ],
)
def test_assessment_receipts_must_match_operations_and_books(change: str) -> None:
    assert _allowed()
    table = "evaluation_panel_assessments"
    assert not _allowed(fault=f"UPDATE {table} SET {change} WHERE singleton=4")
    assert not _allowed(fault=f"DELETE FROM {table} WHERE singleton=5")
