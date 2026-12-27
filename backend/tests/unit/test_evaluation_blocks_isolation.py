"""SC171 SQL guards using synthetic book entries, never retained ballot bodies."""

import json
import sqlite3
from collections import Counter
from contextlib import closing
from hashlib import sha256
from itertools import product
from unittest.mock import Mock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    experiment_panel_blocks,
    experiment_panel_choice,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import (
    evaluation_blocks_isolation,
    evaluation_blocks_phase,
    evaluation_blocks_preview,
    evaluation_inline_isolation,
    evaluation_panel_blocks,
    evaluation_panel_choice,
    evaluation_panel_citation,
    evaluation_panel_combined,
    evaluation_panel_execution,
    evaluation_panel_gates,
    evaluation_panel_inline,
    evaluation_panel_ordered,
    evaluation_panel_recovery,
    evaluation_panel_replacement,
    panel_blocks_upgrade,
)


def test_invalid_or_partial_proof_fails_before_writes() -> None:
    c = Mock(spec=Connection)
    seal, decision = "a1" * 32, "b2" * 32
    c.in_transaction.return_value = True
    isolate = evaluation_blocks_isolation.isolate
    for pin in ("", "0" * 64, seal.upper(), seal[:-1], seal + "\n", seal[:-1] + "'"):
        with pytest.raises(ValueError):
            isolate(c, pin, decision)
        with pytest.raises(ValueError):
            isolate(c, seal, pin)
    with pytest.raises(ValueError):
        isolate(c, seal, seal)
    with pytest.raises(ValueError):
        panel_blocks_upgrade.install(c, seal=seal, decision=decision)
    c.in_transaction.return_value = False
    with pytest.raises(ValueError):
        isolate(c, seal, decision)
    c.execute.assert_not_called()
    c.exec_driver_sql.assert_not_called()
    c.in_transaction.return_value = True
    c.exec_driver_sql.side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        isolate(c, seal, decision)
    assert c.execute.call_args.args[1] == {"seal": seal, "decision": decision}
    c.exec_driver_sql.assert_called_once_with(
        evaluation_blocks_isolation._ISOLATE, execution_options={"no_parameters": True}
    )
    c.commit.assert_not_called()
    c.rollback.assert_not_called()


def test_new_slot_keeps_older_proofs_and_narrow_role_scope() -> None:
    script = evaluation_blocks_isolation._ISOLATE
    proof = evaluation_blocks_isolation.STORAGE
    assert evaluation_inline_isolation._HISTORY in proof
    assert evaluation_blocks_isolation._BOUND in proof
    assert evaluation_blocks_isolation._FOURTH in script
    assert "last_hold.decision_pin=preview.decision" in proof
    assert "last_hold.seal=preview.old_seal" in proof
    assert "SECURITY INVOKER" in proof and "SECURITY DEFINER" not in proof
    assert "GRANT " not in proof
    assert "q.slot=47" in evaluation_blocks_isolation.STUDY_GUARD
    assert "WITH CHECK (singleton=4" in script and "open_count<>4" in script
    assert "REVOKE INSERT ON gmi.evaluation_panel_isolations" in script
    assert "DROP POLICY evaluation_blocks_write" in script
    assert "SET held_units" not in script and "SET spent_units" not in script
    assert "gmi.evaluation_launch_unknown(" in script
    for reader in (evaluation_panel_blocks.read(), evaluation_blocks_preview.gateway()):
        assert "'prior_inline',gmi.evaluation_inline_unknown(" in reader
        assert "'prior_launch',gmi.evaluation_launch_unknown(" in reader
    assert "b.singleton=9" in evaluation_blocks_phase.DEFINITION
    assert "pin.singleton=6" in evaluation_blocks_preview.ADMITTED
    assert "g.singleton=10" in evaluation_panel_blocks.startup()
    assert "g.singleton=10" in evaluation_panel_blocks.custody()
    assert "g.singleton=10" in evaluation_panel_blocks.references()
    assert "SELECT 10,u,s,t," in evaluation_panel_blocks.link()


def test_reserve_rejects_old_or_unexpected_wires() -> None:
    old = "INSERT INTO gmi.evaluation_positions VALUES(op,task,pos,subject,step,"
    for rewrite in (
        evaluation_panel_gates.reserve,
        evaluation_panel_combined.reserve,
        evaluation_panel_ordered.reserve,
        evaluation_panel_citation.reserve,
        evaluation_panel_replacement.reserve,
        evaluation_panel_choice.reserve,
        evaluation_panel_execution.reserve,
        evaluation_panel_recovery.reserve,
        evaluation_panel_inline.reserve,
    ):
        old = rewrite(old)
    new = evaluation_panel_blocks.reserve(old)
    prior = sha256(experiment_panel_choice.template()["instructions"].encode())
    current = sha256(experiment_panel_blocks.template()["instructions"].encode())
    assert prior.hexdigest() in old and prior.hexdigest() not in new
    assert current.hexdigest() in new
    assert "evaluation_blocks_shape(" in new and "evaluation_inline_shape(" not in new
    assert "gml-cell-v5:" in new and "g.singleton=10 AND g.ticket=task" in new
    for wrong in (new, old + old, old.replace(prior.hexdigest(), "0" * 64)):
        with pytest.raises(ValueError):
            evaluation_panel_blocks.reserve(wrong)


@pytest.mark.parametrize("alias", ["", "h."])
def test_only_four_bound_operations_are_exempt(alias: str) -> None:
    # Use the checked predecessor substitutions for both enrollment and money.
    sql = f"""SELECT operation FROM pending h WHERE (
        {alias}operation IS DISTINCT FROM panel_prior) ORDER BY operation"""
    prior = evaluation_panel_inline.holds(evaluation_panel_execution.holds(sql))
    current = evaluation_panel_blocks.holds(prior).replace("gmi.", "")
    current = current.replace("panel_prior", ":prior")
    with pytest.raises(ValueError):
        evaluation_panel_blocks.holds(prior.replace("former.singleton=8", "true"))
    with closing(sqlite3.connect(":memory:")) as c:
        c.executescript("""
            CREATE TABLE pending(operation);
            INSERT INTO pending VALUES(1),(6),(8),(9),(10),(11);
            CREATE TABLE evaluation_panel_isolations(
                singleton,operation,owner_id,study,ticket);
            INSERT INTO evaluation_panel_isolations VALUES
                (1,1,7,11,12),(2,6,7,61,62),(3,8,7,81,82),(4,9,7,91,92);
            CREATE TABLE evaluation_panel_r2(
                singleton,owner_id,old_study,old_task,study,ticket);
            INSERT INTO evaluation_panel_r2 VALUES
                (6,7,11,12,61,62),(8,7,11,12,81,82),(9,7,11,12,91,92);
        """)
        assert c.execute(current, {"prior": 1}).fetchall() == [(10,), (11,)]
        assert len(c.execute(current, {"prior": None}).fetchall()) == 6
        c.execute("UPDATE evaluation_panel_r2 SET owner_id=8 WHERE singleton=9")
        assert c.execute(current, {"prior": 1}).fetchall() == [(9,), (10,), (11,)]


def _pending() -> str:
    # Substitute only the dialect and the four independently proven roots.
    # SQLite cannot see outer references in a LATERAL join.
    script = evaluation_blocks_isolation.STORAGE
    tail = script.split("pending AS MATERIALIZED (")[1].split("$isolated$")[0]
    roots = (
        "CROSS JOIN origin o CROSS JOIN choice previous_hold "
        "CROSS JOIN third_hold third CROSS JOIN fourth_hold u"
    )
    return (
        ("WITH pending AS MATERIALIZED (" + tail)
        .replace("gmi.", "")
        .replace("SELECT FROM", "SELECT 1 FROM")
        .replace("::bigint", "")
        .replace("least(", "min(")
        .replace("bool_and(", "min(")
        .replace("JOIN LATERAL (", "JOIN (")
        .replace("WHERE x.operation NOT IN", roots + " WHERE x.operation NOT IN")
        .replace("OFFSET 0", "FROM fourth_hold u")
    )


def _allowed(
    days: tuple[int, ...],
    *,
    change: str = "",
    short: int | None = None,
    adjustment: tuple[int, int, int] | None = None,
) -> bool:
    held = Counter(days)
    if short is not None:
        held[short] -= 1

    def balances(owner: str, day: int) -> str:
        assert owner == "owner"
        account = [UNIT * len(days), 35, 22, len(days) - 4]
        site = [UNIT * len(days), 95, 42, len(days) - 4]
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
            CREATE TABLE third_hold(operation);
            INSERT INTO third_hold VALUES(8);
            CREATE TABLE fourth_hold(operation,account_day,ledger_pin,research_paid,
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
        c.execute("INSERT INTO fourth_hold VALUES(9,?,'ledger',500,90,100)", (days[3],))
        c.executemany(
            "INSERT INTO evaluation_holds VALUES(?,?,150)",
            zip((1, 6, 8, 9, 10, 11), days, strict=False),
        )
        c.execute(
            """INSERT INTO evaluation_panel_r2 VALUES
               (100,109,10,'owner','study','task',?,'ledger',500,300,'new')""",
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
        for op, day in zip((10, 11), days[4:], strict=False):
            c.execute(
                "INSERT INTO evaluation_positions VALUES(100,?,4,27,'request')", (op,)
            )
            c.execute(
                "INSERT INTO evaluation_postings VALUES(?,'reserve',?,0,?,?)",
                (op, UNIT, day, balances("owner", day)),
            )
        if change:
            c.execute(change)
        args = {"1": "owner", "2": "study", "3": "task"}
        return bool(c.execute(_pending(), args).fetchone()[0])


def test_original_days_and_one_new_draw_must_all_reconcile() -> None:
    assert 4 * UNIT == 1_020_304_000
    for old in ((1, 1, 1, 1), (1, 2, 2, 2), (1, 2, 3, 3), (1, 2, 3, 4)):
        for days in (old, *(old + (day,) for day in range(1, 6))):
            assert _allowed(days)
            for day in set(days):
                assert not _allowed(days, short=day)
            for book, field, delta in product((0, 1), (0, 3), (-1, 1)):
                assert not _allowed(days, adjustment=(book, field, delta))
    assert not _allowed((1, 2, 2, 2, 3, 3))


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE evaluation_panel_r2 SET singleton=9",
        "UPDATE evaluation_panel_r2 SET old_task='wrong'",
        "UPDATE evaluation_panel_r2 SET ledger_pin='different'",
        "UPDATE evaluation_tickets SET stopped=160",
        "UPDATE evaluation_tickets SET opens=90",
        "DELETE FROM evaluation_positions",
        "UPDATE evaluation_positions SET position=3",
        "DELETE FROM evaluation_panel_intents",
        "UPDATE evaluation_panel_intents SET session_pin='other'",
        "UPDATE evaluation_panel_starts SET generation=3",
        "UPDATE evaluation_panel_starts SET binding='changed'",
        "UPDATE evaluation_panel_starts SET auth_until=150,idle_deadline=150",
        "UPDATE evaluation_postings SET reason='release'",
        "UPDATE evaluation_postings SET held_change=held_change-1",
        "UPDATE evaluation_postings SET account_day=2",
        "INSERT INTO evaluation_results VALUES(10)",
    ],
)
def test_malformed_or_retired_live_reservation_is_blocked(change: str) -> None:
    assert not _allowed((1, 2, 2, 2, 3), change=change)


def test_account_and_site_change_once_or_roll_back_together() -> None:
    commands = [
        "UPDATE " + chunk.split(";")[0].replace("v_owner", ":owner")
        for chunk in evaluation_blocks_isolation._ISOLATE.split("UPDATE gmi.")[1:]
    ]
    assert len(commands) == 2
    with closing(sqlite3.connect(":memory:")) as c:
        c.executescript("""
            CREATE TABLE research_cost_control(singleton,enabled,active_count,
                                               held_units,spent_units);
            CREATE TABLE research_cost_owners(owner_user_id,active_count,
                                              held_units,spent_units);
        """)
        c.execute("INSERT INTO research_cost_control VALUES(1,0,1,?,91)", (4 * UNIT,))
        c.execute(
            "INSERT INTO research_cost_owners VALUES('owner',1,?,45)", (4 * UNIT,)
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
                    (active, 4 * UNIT, spent)
                ]

        with pytest.raises(ValueError):
            apply("other")
        verify(1)
        apply("owner")
        verify(0)
        with pytest.raises(ValueError):
            apply("owner")
        verify(0)
