"""Exercise SC170 input, control, and live-liability checks without old ballots."""

import json
import sqlite3
from collections import Counter
from contextlib import closing
from itertools import product
from unittest.mock import Mock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import evaluation_choice_isolation as choice
from game_market_intel.storage.postgresql import evaluation_inline_isolation as inline
from game_market_intel.storage.postgresql import evaluation_panel_recovery as stopped


def test_pins_and_transaction_are_checked_before_writing() -> None:
    c = Mock(spec=Connection)
    seal, decision = "a1" * 32, "b2" * 32
    c.in_transaction.return_value = True
    for bad in ("", seal.upper(), "0" * 64, seal[:-1], seal + "\n", seal[:-1] + "'"):
        with pytest.raises(ValueError):
            inline.isolate(c, bad, decision)
        with pytest.raises(ValueError):
            inline.isolate(c, seal, bad)
    with pytest.raises(ValueError):
        inline.isolate(c, seal, seal)
    c.in_transaction.return_value = False
    with pytest.raises(ValueError):
        inline.isolate(c, seal, decision)
    c.execute.assert_not_called()
    c.exec_driver_sql.assert_not_called()
    c.in_transaction.return_value = True
    c.exec_driver_sql.side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        inline.isolate(c, seal, decision)
    c.execute.assert_called_once()
    assert c.execute.call_args.args[1] == {"seal": seal, "decision": decision}
    c.exec_driver_sql.assert_called_once_with(
        inline._ISOLATE, execution_options={"no_parameters": True}
    )
    assert decision not in inline._ISOLATE and seal not in inline._ISOLATE
    c.commit.assert_not_called()
    c.rollback.assert_not_called()


def test_new_proof_keeps_prior_chains_and_narrow_migration_privileges() -> None:
    prefix = choice.STUDY_GUARD.split("WHERE x.operation IS NULL)<>2")[0]
    assert "q.slot=47" in prefix and inline.STUDY_GUARD.startswith(prefix)
    assert "WHERE x.operation IS NULL)<>3" in inline.STUDY_GUARD
    proof = inline.STORAGE
    assert choice._BOUND_CHOICE in proof and stopped._EMPTY in proof
    assert stopped._RECEIPT in proof and "g.singleton=8" in inline._THIRD
    assert "preview.singleton=4" in inline._THIRD
    assert "SECURITY INVOKER" in proof and "SECURITY DEFINER" not in proof
    assert "GRANT " not in proof and "evaluation_choice_unknown(" not in proof
    script = inline._ISOLATE
    assert "WITH CHECK (singleton=3" in script and "open_count<>3" in script
    assert "REVOKE INSERT ON gmi.evaluation_panel_isolations" in script
    assert "DROP POLICY evaluation_inline_write" in script
    assert "gmi.evaluation_choice_unknown(" in script
    assert "SET held_units" not in script and "SET spent_units" not in script


def _pending() -> str:
    # Execute the actual post-isolation predicate. SQLite lacks LATERAL, so
    # repeat the three single-row roots in the otherwise correlated subquery.
    tail = inline.STORAGE.split("pending AS MATERIALIZED (")[1].split("$isolated$")[0]
    joins = (
        "CROSS JOIN origin o CROSS JOIN choice previous_hold CROSS JOIN third_hold u"
    )
    return (
        ("WITH pending AS MATERIALIZED (" + tail)
        .replace("gmi.", "")
        .replace("SELECT FROM", "SELECT 1 FROM")
        .replace("::bigint", "")
        .replace("least(", "min(")
        .replace("bool_and(", "min(")
        .replace("JOIN LATERAL (", "JOIN (")
        .replace("WHERE x.operation NOT IN", joins + " WHERE x.operation NOT IN")
        .replace("OFFSET 0", "FROM third_hold u")
    )


def _allowed(
    days: tuple[int, ...],
    *,
    change: str = "",
    day_short: int | None = None,
    adjustment: tuple[int, int, int] | None = None,
) -> bool:
    held = Counter(days)
    if day_short is not None:
        held[day_short] -= 1

    def balances(owner: str, day: int) -> str:
        assert owner == "owner"
        account = [UNIT * len(days), 35, 22, len(days) - 3]
        site = [UNIT * len(days), 95, 42, len(days) - 3]
        values = [account, site, [UNIT * held[day], 7, 1]]
        if adjustment:
            book, field, delta = adjustment
            values[book][field] += delta
        return json.dumps(values)

    with closing(sqlite3.connect(":memory:")) as c:
        c.create_function("evaluation_balances", 2, balances)
        c.executescript("""
            CREATE TABLE origin(operation);
            INSERT INTO origin VALUES(1);
            CREATE TABLE choice(operation);
            INSERT INTO choice VALUES(6);
            CREATE TABLE third_hold(operation,account_day,ledger_pin,research_paid,
                                    ticket,isolated_at);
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
        c.execute("INSERT INTO third_hold VALUES(8,?,'ledger',500,80,100)", (days[2],))
        c.executemany(
            "INSERT INTO evaluation_holds VALUES(?,?,150)",
            zip((1, 6, 8, 9, 10), days, strict=False),
        )
        c.execute(
            """INSERT INTO evaluation_panel_r2 VALUES
               (90,99,9,'owner','study','task',?,'ledger',500,300,'new')""",
            (CHOICE,),
        )
        c.execute("INSERT INTO evaluation_tickets VALUES(90,99,0,NULL,110,300,'bound')")
        c.execute(
            """INSERT INTO evaluation_panel_intents VALUES
               (90,'bound','session',400,115,275,275)"""
        )
        c.execute(
            """INSERT INTO evaluation_panel_starts VALUES
               (90,'bound','new',?,120,250,250,1,'session',400)""",
            (CHOICE,),
        )
        for op, day in zip((9, 10), days[3:], strict=False):
            c.execute(
                "INSERT INTO evaluation_positions VALUES(90,?,4,27,'request')", (op,)
            )
            c.execute(
                "INSERT INTO evaluation_postings VALUES(?,'reserve',?,0,?,?)",
                (op, UNIT, day, balances("owner", day)),
            )
        if change:
            c.execute(change)
        args = {"1": "owner", "2": "study", "3": "task"}
        return bool(c.execute(_pending(), args).fetchone()[0])


def test_three_preserved_holds_and_one_current_draw_by_utc_day() -> None:
    for old in ((1, 1, 1), (1, 1, 2), (1, 2, 2), (1, 2, 3)):
        for days in (old, *(old + (day,) for day in range(1, 5))):
            assert _allowed(days)
            for day in set(days):
                assert not _allowed(days, day_short=day)
            for book, field, delta in product((0, 1), (0, 3), (-1, 1)):
                assert not _allowed(days, adjustment=(book, field, delta))
    assert not _allowed((1, 2, 3, 4, 4))


def test_site_and_owner_transition_preserves_money_and_rolls_back_together() -> None:
    # Exercise both compare-and-set predicates against live rows. An owner
    # mismatch after a successful site update must roll back the first update.
    commands = [
        "UPDATE " + chunk.split(";")[0].replace("v_owner", ":owner")
        for chunk in inline._ISOLATE.split("UPDATE gmi.")[1:]
    ]
    assert len(commands) == 2
    with closing(sqlite3.connect(":memory:")) as c:
        c.executescript("""
            CREATE TABLE research_cost_control(singleton,enabled,active_count,
                                               held_units,spent_units);
            CREATE TABLE research_cost_owners(owner_user_id,active_count,
                                              held_units,spent_units);
        """)
        c.execute("INSERT INTO research_cost_control VALUES(1,0,1,?,91)", (3 * UNIT,))
        c.execute(
            "INSERT INTO research_cost_owners VALUES('owner',1,?,45)", (3 * UNIT,)
        )
        c.commit()

        def apply(owner: str) -> None:
            with c:
                for stmt in commands:
                    if c.execute(stmt, {"owner": owner}).rowcount != 1:
                        raise ValueError("Counter mismatch")

        def verify(active: int) -> None:
            for table, spent in (("control", 91), ("owners", 45)):
                query = "SELECT active_count,held_units,spent_units FROM research_cost_"
                assert c.execute(query + table).fetchall() == [
                    (active, 3 * UNIT, spent)
                ]

        with pytest.raises(ValueError):
            apply("other")
        verify(1)
        apply("owner")
        verify(0)
        with pytest.raises(ValueError):
            apply("owner")
        verify(0)


@pytest.mark.parametrize(
    "change",
    [
        "DELETE FROM evaluation_panel_r2",
        "UPDATE evaluation_panel_r2 SET singleton=8",
        "UPDATE evaluation_panel_r2 SET protocol_hash='wrong'",
        "UPDATE evaluation_panel_r2 SET old_task='other'",
        "UPDATE evaluation_panel_r2 SET ledger_pin='displaced'",
        "UPDATE evaluation_panel_r2 SET owner_id='foreign'",
        "UPDATE evaluation_tickets SET stopped=160",
        "UPDATE evaluation_tickets SET opens=90",
        "UPDATE evaluation_positions SET position=2",
        "UPDATE evaluation_positions SET request=NULL",
        "DELETE FROM evaluation_panel_intents",
        "UPDATE evaluation_panel_intents SET requested=130",
        "UPDATE evaluation_panel_intents SET session_pin='another'",
        "UPDATE evaluation_panel_starts SET generation=3",
        "UPDATE evaluation_panel_starts SET binding='changed'",
        "UPDATE evaluation_panel_starts SET auth_until=150,idle_deadline=150",
        "UPDATE evaluation_panel_starts SET generation=2,session_deadline=360",
        "DELETE FROM evaluation_postings",
        "UPDATE evaluation_postings SET reason='release'",
        "UPDATE evaluation_postings SET held_change=held_change-1",
        "UPDATE evaluation_postings SET account_day=2",
        "UPDATE evaluation_postings SET balances='[]'",
        "INSERT INTO evaluation_results VALUES(9)",
    ],
)
def test_only_the_new_execution_can_hold_one_active_request(change: str) -> None:
    assert not _allowed((1, 2, 3, 4), change=change)
