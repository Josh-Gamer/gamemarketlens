"""SC168 synthetic balance and migration tests.

Use the production reservation predicate with pre-verified R1 and R6 roots.
The full history, transaction locks, roles and rollback need task PostgreSQL.
"""

import json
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
from game_market_intel.storage.postgresql import evaluation_choice_isolation as choice
from game_market_intel.storage.postgresql import independent_panel_idle


def test_requires_transaction_and_distinct_valid_pins_before_sql() -> None:
    db = Mock(spec=Connection)
    db.in_transaction.return_value = True
    seal, decision = "a1" * 32, "b2" * 32
    for bad in ("", "0" * 64, seal.upper(), seal[:-1], seal + "\n", seal[:-1] + "'"):
        with pytest.raises(ValueError):
            choice.isolate(db, bad, decision)
        with pytest.raises(ValueError):
            choice.isolate(db, seal, bad)
    with pytest.raises(ValueError):
        choice.isolate(db, seal, seal)
    db.in_transaction.return_value = False
    with pytest.raises(ValueError):
        choice.isolate(db, seal, decision)
    db.execute.assert_not_called()
    db.exec_driver_sql.assert_not_called()


def test_failed_migration_is_never_retried_or_committed_here() -> None:
    db = Mock(spec=Connection)
    db.in_transaction.return_value = True
    db.exec_driver_sql.side_effect = TimeoutError
    seal, decision = "a1" * 32, "b2" * 32
    with pytest.raises(TimeoutError):
        choice.isolate(db, seal, decision)
    db.execute.assert_called_once()
    assert db.execute.call_args.args[1] == {"seal": seal, "decision": decision}
    db.exec_driver_sql.assert_called_once()
    sql = db.exec_driver_sql.call_args.args[0]
    assert seal not in sql and decision not in sql
    db.commit.assert_not_called()
    db.rollback.assert_not_called()


def test_keeps_source_guard_and_private_invoker() -> None:
    old = independent_panel_idle.STUDY_GUARD.split(
        "OR EXISTS(SELECT FROM gmi.evaluation_rosters"
    )[0]
    assert "q.slot=47" in old and choice.STUDY_GUARD.startswith(old)
    assert "SECURITY INVOKER" in choice.STORAGE
    assert "GRANT " not in choice.STORAGE
    assert "SECURITY DEFINER" not in choice.STORAGE


def _query() -> str:
    # SQLite lacks LATERAL. Move each single-row root into the inner
    # query and map bool_and over non-null booleans to min.
    tail = choice.STORAGE.split("pending AS ")[1].split("$isolated$")[0]
    sql = "WITH pending AS " + tail
    return (
        sql.replace("gmi.", "")
        .replace("SELECT FROM", "SELECT 1 FROM")
        .replace("::bigint", "")
        .replace("least(", "min(")
        .replace("bool_and(", "min(")
        .replace("JOIN LATERAL (", "JOIN (")
        .replace(
            "WHERE x.operation NOT IN",
            "CROSS JOIN origin o CROSS JOIN choice u WHERE x.operation NOT IN",
        )
        .replace("OFFSET 0", "FROM choice u")
    )


def _verified(
    days: tuple[int, ...],
    *,
    change: str = "",
    shift_day: int | None = None,
    active: int | None = None,
) -> bool:
    held = Counter(days)
    if shift_day is not None:
        held[shift_day] -= 1
    live = len(days) - 2 if active is None else active

    def balances(owner: str, day: int) -> str:
        assert owner == "owner"
        book = [UNIT * len(days), 500, 20, live]
        return json.dumps([book, book, [UNIT * held[day], 50, 20]])

    with closing(sqlite3.connect(":memory:")) as db:
        db.create_function("evaluation_balances", 2, balances)
        db.executescript("""
            CREATE TABLE origin(operation);
            INSERT INTO origin VALUES(1);
            CREATE TABLE choice(operation,account_day,ledger_pin,research_paid,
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
                protocol_hash,accepted,auth_until);
            CREATE TABLE evaluation_postings(operation,reason,held_change,
                spent_change,account_day,balances);
        """)
        db.execute("INSERT INTO choice VALUES(6,?,'ledger',500,60,100)", (days[1],))
        db.executemany(
            "INSERT INTO evaluation_holds VALUES(?,?,150)",
            zip((1, 6, 7, 8), days, strict=False),
        )
        db.execute(
            """INSERT INTO evaluation_panel_r2 VALUES
            (70,77,7,'owner','study','task',?,'ledger',500,300,'new')""",
            (CHOICE,),
        )
        db.execute(
            "INSERT INTO evaluation_tickets VALUES(70,77,0,NULL,110,300,'binding')"
        )
        db.execute(
            "INSERT INTO evaluation_panel_starts VALUES(70,'binding','new',?,120,250)",
            (CHOICE,),
        )
        for op, day in zip((7, 8), days[2:], strict=False):
            db.execute(
                "INSERT INTO evaluation_positions VALUES(70,?,4,27,'request')", (op,)
            )
            db.execute(
                "INSERT INTO evaluation_postings VALUES(?,'reserve',?,0,?,?)",
                (op, UNIT, day, balances("owner", day)),
            )
        if change:
            db.execute(change)
        bindings = {"1": "owner", "2": "study", "3": "task"}
        row = db.execute(_query(), bindings).fetchone()
        return bool(row[0])


@pytest.mark.parametrize(
    "days",
    [(1, 1), (1, 2), (1, 1, 1), (1, 1, 2), (1, 2, 1), (1, 2, 2), (1, 2, 3)],
)
def test_each_utc_day_is_counted_exactly_once(days: tuple[int, ...]) -> None:
    assert _verified(days)
    assert not _verified(days, active=len(days) - 1)
    for day in set(days):
        assert not _verified(days, shift_day=day)


def test_rejects_two_concurrent_reservations_even_with_cover() -> None:
    assert not _verified((1, 2, 3, 3))


@pytest.mark.parametrize(
    "change",
    [
        "DELETE FROM evaluation_panel_r2",
        "UPDATE evaluation_panel_r2 SET singleton=6",
        "UPDATE evaluation_panel_r2 SET owner_id='other'",
        "UPDATE evaluation_panel_r2 SET old_study='another'",
        "UPDATE evaluation_panel_r2 SET old_task='late'",
        "UPDATE evaluation_panel_r2 SET ledger_pin='wrong'",
        "UPDATE evaluation_panel_starts SET auth_until=150",
        "UPDATE evaluation_panel_starts SET binding='foreign'",
        "UPDATE evaluation_tickets SET stopped=180",
        "UPDATE evaluation_tickets SET lane=1",
        "UPDATE evaluation_positions SET position=3",
        "UPDATE evaluation_positions SET request=NULL",
        "DELETE FROM evaluation_postings",
        "UPDATE evaluation_postings SET reason='release'",
        "UPDATE evaluation_postings SET held_change=held_change-1",
        "UPDATE evaluation_postings SET account_day=1",
        "INSERT INTO evaluation_results VALUES(7)",
    ],
)
def test_unverified_third_hold_cannot_be_ignored(change: str) -> None:
    assert not _verified((1, 2, 3), change=change)
