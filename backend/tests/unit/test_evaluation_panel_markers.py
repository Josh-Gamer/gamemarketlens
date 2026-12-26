"""Exercise the candidate DML and marker proof with synthetic rows only.

The separate PostgreSQL rehearsal is responsible for role and lock behavior.
"""

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.research_reports.quality_pair.experiment_panel_markers import (
    markers,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    R2_LIMIT,
)
from game_market_intel.storage.postgresql import evaluation_panel_history
from game_market_intel.storage.postgresql import evaluation_panel_markers as sql
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD

_TICKET_TABLES = (
    "drafts prefixes entries attestations leases risk_checks transfers "
    "projections source_proposals comparison_tasks"
).split()


def test_operator_only_and_previous_commit() -> None:
    script = sql.gateway()
    assert OPERATOR_GUARD in script
    proof = evaluation_panel_history.definitions()
    assert "gmi.evaluation_panel_isolated(who,g.old_study,g.old_task) IS TRUE" in proof
    assert f"REVOKE ALL ON FUNCTION gmi.{sql.MARKERS} FROM PUBLIC" in script
    for function, role in (
        (sql.MARKERS, "gmi_operator_runtime"),
        (sql._INTERNAL, "gmi_auth_function_owner"),
    ):
        assert f"GRANT EXECUTE ON FUNCTION gmi.{function} TO {role}" in script
    assert "FORCE ROW LEVEL SECURITY" in sql.STORAGE
    assert "gmi_operator_runtime" not in sql.STORAGE
    assert "gmi_app_runtime" not in script + sql.STORAGE
    before, after = script.split(sql._WRITE)
    for guard in (
        "pg_current_xact_id_if_assigned() IS NOT NULL",
        "pg_advisory_xact_lock(18413,14)",
        "p.withdrawn IS NULL AND r.stopped IS NULL FOR UPDATE OF p,r",
        "SELECT x.* INTO STRICT chosen",
        "x.study=p_study AND x.owner_id=p_owner AND x.ticket=p_task",
        "x.old_study=p_old_study AND x.old_task=p_old_task",
        "x.seal=p_seal AND x.release=p_release AND x.deadline=p_deadline",
        "x.history_pin=p_history AND x.projection_pin=p_projection",
        "prior.trial_id=x.trial_id AND prior.withdrawn<=x.opens",
        "original#>>'{order,selections,0,steam}'=x.first_steam",
        "original#>>'{order,selections,1,steam}'=x.second_steam",
        "encode(sha256(k.packet),'hex')=g.seal",
        f"g.protocol_hash='{PROTOCOL}'",
        f"r.review={R2_LIMIT}",
        "gmi.evaluation_policy_active() IS DISTINCT FROM true",
        "gmi.designated_test_account(p_owner) IS DISTINCT FROM true",
        "gmi.private_research_member(p_owner,chosen.trial_id) IS DISTINCT FROM true",
        "gmi.evaluation_panel_history(p_owner,p_study) IS DISTINCT FROM true",
        "stamp<chosen.opens OR stamp>=least(p_deadline,chosen.finish)",
        "m.issued_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()",
        "d.study=p_study AND d.lane<>-1",
        "WHERE t.study=p_study OR t.ticket=ANY(reserved_ids)",
        "WHERE w.study=p_study OR w.sample=ANY(reserved_ids)",
    ):
        assert guard in before
    assert sql._CLOSED in before and sql._CLOSED in after
    assert "m.issued_tx=pg_current_xact_id()" in after
    assert "clock_timestamp()>=least(p_deadline,chosen.finish)" in after
    assert script.count("INSERT INTO ") == 3
    assert "ON CONFLICT" not in script and "DELETE FROM" not in script


def _pin(db: sqlite3.Connection, label: str, seal: str) -> str:
    row = db.execute(f"SELECT {sql._pin(label)} FROM (SELECT ? AS seal) g", (seal,))
    return str(row.fetchone()[0])


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(":memory:")
    try:
        connection.create_function("convert_to", 2, lambda s, enc: s.encode(enc))
        connection.create_function("sha256", 1, lambda data: sha256(data).digest())
        connection.create_function("encode", 2, lambda data, _: data.hex())
        connection.executescript("""
            CREATE TABLE expected(study,owner_id,ticket,trial_id,approval,opens,
                deadline,finish,first_sample,second_sample,first_target,second_target,
                first_ticket,second_ticket,first_binding,second_binding);
            CREATE TABLE evaluation_panel_marker_receipts(study PRIMARY KEY,
                request_id UNIQUE,actor,first_ticket,second_ticket,installed);
            CREATE TABLE evaluation_tickets(ticket PRIMARY KEY,study,lane,binding,
                opens,deadline,stopped,UNIQUE(study,lane));
            CREATE TABLE evaluation_source_windows(sample PRIMARY KEY,study,owner_id,
                trial_id,approval,target,opens,deadline,activated_at,stopped_at);
            CREATE TABLE evaluation_positions(ticket,sample,slot,operation);
            CREATE TABLE evaluation_decisions(study,lane);
            CREATE TABLE evaluation_source_plan(sample);
            CREATE TABLE model_queue(operation_id);
            CREATE TABLE source_turns(operation_id);
        """)
        for table in _TICKET_TABLES:
            connection.execute(f"CREATE TABLE evaluation_{table}(ticket)")
        yield connection
    finally:
        connection.close()


def _install(db: sqlite3.Connection, seconds: int = 1200) -> None:
    reg = Mock(seal="1" * 64, trial=UUID(int=3), second_execution=())
    reg.continuation = Mock(
        ticket=UUID(int=4), origin=UUID(int=5), execution_positions=()
    )
    reg.budget.samples = (UUID(int=6), UUID(int=7))
    start = datetime(2025, 1, 1, tzinfo=UTC)
    reg.order = Mock(
        opens=start,
        closes=start + timedelta(seconds=1500),
        rules=Mock(study=UUID(int=1), review_protocol=PROTOCOL, max_seconds=seconds),
        owner=UUID(int=2),
        selections=tuple(Mock(sample=x) for x in reg.budget.samples),
    )
    first, second = markers(reg)
    assert (first.ticket, first.binding) == (
        reg.continuation.ticket,
        _pin(db, "first", reg.seal),
    )
    assert (second.ticket, second.binding) == (
        UUID(hex=_pin(db, "ticket", reg.seal)[:32]),
        _pin(db, "second", reg.seal),
    )
    assert first.stopped == second.stopped == start
    assert (
        first.deadline
        == second.deadline
        == min(reg.order.closes, start + timedelta(seconds=seconds))
    )
    db.execute(
        "INSERT INTO expected VALUES (1,2,8,3,'approved',0,1500,?,6,7,'a','b',?,?,?,?)",
        (
            int((first.deadline - start).total_seconds()),
            str(first.ticket),
            str(second.ticket),
            first.binding,
            second.binding,
        ),
    )
    rows = db.execute("SELECT * FROM expected")
    data = dict(zip((v[0] for v in rows.description), rows.fetchone(), strict=True))
    data.update(p_study=1, p_owner=2, p_request=9, stamp=1)
    inserts = sql._WRITE.replace("gmi.", "").replace("chosen.", ":")
    inserts = inserts.replace("session_user::text", "'operator'")
    for name in ("p_study", "p_owner", "p_request", "stamp"):
        inserts = inserts.replace(name, ":" + name)
    for statement in inserts.strip().removesuffix(";").split(";"):
        db.execute(statement, data)


def _valid(db: sqlite3.Connection) -> bool:
    return bool(db.execute("SELECT 1 " + sql._CLOSED.replace("gmi.", "")).fetchone())


@pytest.mark.parametrize("seconds", [1200, 1800])
def test_closed_pair_retains_only_lane_zero_slots(
    db: sqlite3.Connection, seconds: int
) -> None:
    _install(db, seconds)
    assert _valid(db)
    db.execute("INSERT INTO evaluation_decisions VALUES (1,0)")
    db.execute("INSERT INTO evaluation_tickets VALUES (8,1,0,'blind',2,900,NULL)")
    db.execute("INSERT INTO evaluation_positions VALUES (8,6,24,10),(8,7,41,11)")
    assert _valid(db)
    db.execute("INSERT INTO evaluation_positions VALUES (8,6,23,12)")
    assert not _valid(db)


@pytest.mark.parametrize(
    "change",
    [
        "DELETE FROM evaluation_panel_marker_receipts",
        "UPDATE evaluation_panel_marker_receipts SET installed=1200",
        "UPDATE evaluation_panel_marker_receipts SET first_ticket=second_ticket",
        "DELETE FROM evaluation_tickets WHERE lane=1",
        "UPDATE evaluation_tickets SET stopped=NULL WHERE lane=2",
        "UPDATE evaluation_tickets SET stopped=1 WHERE lane=1",
        "UPDATE evaluation_tickets SET deadline=1500",
        "UPDATE evaluation_tickets SET binding='wrong' WHERE lane=2",
        "UPDATE evaluation_source_windows SET activated_at=0 WHERE sample=7",
        "UPDATE evaluation_source_windows SET stopped_at=NULL WHERE sample=6",
        "UPDATE evaluation_source_windows SET owner_id=20",
        "UPDATE evaluation_source_windows SET trial_id=30",
        "UPDATE evaluation_source_windows SET target='b' WHERE sample=6",
        "UPDATE evaluation_source_windows SET approval='revoked'",
        "DELETE FROM evaluation_source_windows WHERE sample=7",
        "INSERT INTO evaluation_decisions VALUES (1,1)",
        "INSERT INTO evaluation_source_plan VALUES (6)",
        "INSERT INTO evaluation_positions SELECT first_ticket,7,24,11 FROM expected",
        "INSERT INTO model_queue SELECT first_ticket FROM expected",
        "INSERT INTO source_turns SELECT second_ticket FROM expected",
        *(
            f"INSERT INTO evaluation_{table} SELECT second_ticket FROM expected"
            for table in _TICKET_TABLES
        ),
    ],
)
def test_incomplete_or_executable_pointer_rejected(
    db: sqlite3.Connection, change: str
) -> None:
    _install(db)
    assert _valid(db)
    db.execute(change)
    assert not _valid(db)
