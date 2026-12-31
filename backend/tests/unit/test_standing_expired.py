"""SC188 SQL assembly and isolated predicates. Role checks require PostgreSQL."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing

import pytest

from game_market_intel.storage.postgresql import (
    standing_continuation,
    standing_eleventh,
    standing_expired,
    standing_final,
    standing_followon,
    standing_intake,
    standing_reentry,
    standing_resume,
    standing_return,
    standing_successions,
    standing_successor,
    standing_tenth,
    standing_twelfth,
)


def test_update_only_the_sc187_task_checks() -> None:
    enable, submit = standing_followon.enable(), standing_intake.service()
    for step in (
        standing_final,
        standing_continuation,
        standing_successor,
        standing_resume,
        standing_reentry,
        standing_return,
        standing_tenth,
        standing_eleventh,
        standing_twelfth,
        standing_successions,
    ):
        enable, submit = step.enable(enable), step.submit(submit)

    intake = standing_expired.enable(enable)
    task = standing_expired.submit(submit)
    history, fresh = standing_expired._HISTORY, standing_expired._FRESH
    assert intake.count(history) == task.count(history) == task.count(fresh) == 1
    assert "v.cycle<17 AND v.cycle NOT IN (6,7,9)" in intake
    assert "count(*)=3 AND bool_and(t.intent=g.first_intent)" in intake
    assert "g.cycle=prior.n+1" in intake and "v.cycle=prior.n" in intake
    assert "prior.reserved+(a.deadline-a.starts)" in intake
    assert "make_interval(mins=>g.max_minutes)" in intake
    assert "WHEN next_slot=1 THEN g.first_intent ELSE g.third_intent END" in task
    assert f"AND (next_slot<>1 OR {history}) AND p_intent=CASE" in task
    # No change to downstream exclusions, historical counts or either live fence.
    before = intake.replace("v.cycle<17 AND ", "")
    assert before.replace(history + " AND ", "") == enable
    old_task = task.replace(f"(next_slot<>1 OR {history}) AND ", "")
    assert old_task.replace(fresh + " AND ", "") == submit
    for update, original, changed in (
        (standing_expired.enable, enable, intake),
        (standing_expired.submit, submit, task),
    ):
        for invalid in (changed, original + original, ""):
            with pytest.raises(ValueError, match="predecessor is ambiguous"):
                update(invalid)


@pytest.fixture
def ledger() -> Iterator[sqlite3.Connection]:
    # Real predicate, synthetic facts. The two successor grants have distinct
    # time windows. Interval 17 has one expired name, 18 has stopped empty.
    with closing(sqlite3.connect(":memory:")) as db:
        db.create_function("pg_current_xact_id", 0, lambda: 99)
        db.executescript("""
            ATTACH DATABASE ':memory:' AS gmi;
            CREATE TABLE gmi.provider_intervals(execution_permit, decision, cycle);
            INSERT INTO gmi.provider_intervals VALUES (16,1,16),(17,1,17),(18,1,18);
            CREATE TABLE gmi.provider_scopes(
                execution_permit, owner_id, starts, deadline);
            INSERT INTO gmi.provider_scopes VALUES (17,2,30,50),(18,2,55,70);
            CREATE TABLE gmi.provider_intakes(execution_permit, recorded);
            INSERT INTO gmi.provider_intakes VALUES (17,31),(18,56);
            CREATE TABLE gmi.provider_scope_stops(execution_permit, recorded);
            INSERT INTO gmi.provider_scope_stops VALUES (16,20),(17,45),(18,67);
            CREATE TABLE gmi.provider_successions(
                decision, cycle, predecessor, owner_id, first_intent,
                recorded, not_before, until_at, inserted_xid);
            INSERT INTO gmi.provider_successions VALUES
                (1,17,16,2,'same',25,30,50,1),(1,18,17,2,'same',50,55,70,2);
            CREATE TABLE gmi.provider_tasks(
                execution_permit, ordinal, lane, parent, supersedes,
                intent, submitted, deadline, inserted_xid);
            INSERT INTO gmi.provider_tasks VALUES (17,1,'name',3,NULL,'same',33,42,3);
        """)
        yield db


def _accepted(db: sqlite3.Connection, cycle: int) -> bool:
    result = db.execute(
        f"""SELECT {standing_expired._HISTORY}
            FROM (SELECT ? AS cycle, 1 AS decision, 2 AS owner_id,
                         'same' AS first_intent) g,
                 (SELECT 75 AS starts) a""",
        (cycle,),
    ).fetchone()
    return bool(result == (1,))


def test_empty_or_expired_for_future_intervals(ledger: sqlite3.Connection) -> None:
    assert _accepted(ledger, 18)
    ledger.execute("UPDATE gmi.provider_tasks SET deadline=45")
    assert _accepted(ledger, 18)  # Expiry exactly at stop.
    assert _accepted(ledger, 19)
    assert not _accepted(ledger, 20)  # Missing interval, no implied grant.
    ledger.execute(
        "INSERT INTO gmi.provider_tasks VALUES (18,1,'name',4,NULL,'same',57,64,4)"
    )
    assert _accepted(ledger, 19)
    ledger.execute("DELETE FROM gmi.provider_tasks WHERE execution_permit=17")
    assert not _accepted(ledger, 19)


@pytest.mark.parametrize(
    "change",
    (
        "DELETE FROM gmi.provider_tasks",
        "DELETE FROM gmi.provider_scope_stops WHERE execution_permit=18",
        "DELETE FROM gmi.provider_successions WHERE cycle=18",
        "DELETE FROM gmi.provider_intakes WHERE execution_permit=17",
        "UPDATE gmi.provider_successions SET predecessor=16 WHERE cycle=18",
        "UPDATE gmi.provider_successions SET first_intent='other' WHERE cycle=17",
        "UPDATE gmi.provider_successions SET owner_id=3 WHERE cycle=18",
        "UPDATE gmi.provider_successions SET recorded=44 WHERE cycle=18",
        "UPDATE gmi.provider_successions SET until_at=49 WHERE cycle=17",
        "UPDATE gmi.provider_successions SET not_before=31 WHERE cycle=17",
        "UPDATE gmi.provider_successions SET inserted_xid=99 WHERE cycle=18",
        "UPDATE gmi.provider_tasks SET ordinal=2",
        "UPDATE gmi.provider_tasks SET lane='profile'",
        "UPDATE gmi.provider_tasks SET supersedes=2",
        "UPDATE gmi.provider_tasks SET submitted=30",
        "UPDATE gmi.provider_tasks SET submitted=46",
        "UPDATE gmi.provider_tasks SET deadline=46",
        "UPDATE gmi.provider_tasks SET inserted_xid=99",
        "UPDATE gmi.provider_tasks SET intent='other'",
        "INSERT INTO gmi.provider_tasks VALUES (17,2,'profile',4,NULL,'other',35,42,4)",
        "INSERT INTO gmi.provider_tasks VALUES (18,1,'name',4,NULL,'other',57,64,4)",
        "INSERT INTO gmi.provider_tasks VALUES (21,1,'name',4,3,'same',57,64,4)",
    ),
)
def test_incomplete_or_mismatched_history(
    ledger: sqlite3.Connection, change: str
) -> None:
    assert _accepted(ledger, 19)
    ledger.execute(change)
    assert not _accepted(ledger, 19)


def test_no_replacement_or_reused_parent(ledger: sqlite3.Connection) -> None:
    query = f"""SELECT {standing_expired._FRESH}
                FROM (SELECT ? AS p_scope, ? AS p_parent, ? AS prior_parent) args"""
    for args, expected in (
        ((18, 4, None), 1),
        ((18, 3, None), 0),
        ((18, 4, 3), 0),
        ((17, 4, 3), 1),  # The new predicate does not modify legacy scopes.
    ):
        assert ledger.execute(query, args).fetchone() == (expected,)
