"""Exercise the R2 receipt queries with synthetic rows and integer clocks.

SQLite covers the relational predicates only. PostgreSQL must separately
verify role grants, row locking, transaction isolation and live session guards.
"""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from hashlib import sha256

import pytest

from game_market_intel.storage.postgresql import evaluation_panel_start as panel


def test_no_implicit_enrollment_or_public_queue_access() -> None:
    ddl = panel.STORAGE
    assert "PRIMARY KEY DEFAULT 1 CHECK(singleton=1)" in ddl
    assert "FOR INSERT TO gmi_schema_owner" in ddl
    assert ddl.count("FORCE ROW LEVEL SECURITY") == 2
    assert "credential_digest" not in ddl and "session_id" not in ddl
    assert "gmi_authenticated_runtime" not in ddl and "gmi_operator_runtime" not in ddl
    assert "GRANT SELECT ON gmi.evaluation_panel_r2 TO gmi_auth_function_owner" in ddl
    assert "ticket uuid PRIMARY KEY REFERENCES gmi.evaluation_panel_r2" in ddl
    assert "CHECK(accepted<auth_until AND auth_until<=idle_deadline)" in ddl

    sql = panel.gateway()
    assert sql.count("SECURITY DEFINER") == 3
    assert sql.count("SET search_path=pg_catalog,gmi,pg_temp") == 3
    assert sql.count("pg_current_xact_id_if_assigned() IS NOT NULL") == 3
    assert sql.count("INSERT INTO") == 1
    assert "UPDATE " not in sql and "DELETE " not in sql
    assert "evaluation_money" not in sql and "evaluation_contact" not in sql
    for sig in (*[r.signature for r in panel.ROUTES], panel.WAKE):
        assert f"REVOKE ALL ON FUNCTION gmi.{sig} FROM PUBLIC" in sql
        grant = f"GRANT EXECUTE ON FUNCTION gmi.{sig} TO gmi_authenticated_runtime"
        assert grant in sql
    accept, status = panel.ROUTES
    tail = "p_history text,p_deadline timestamptz"
    assert accept.fields.endswith(f"p_idle timestamptz,{tail}")
    assert status.fields.endswith(f"p_head text,{tail}")
    assert sql.index("evaluation_fence(") < sql.index("INSERT INTO")
    assert sql.count("gmi.password_business_guard(p_owner)") == 2
    assert "jsonb_build_object" not in panel._status()
    wake = panel._wake()
    before, after = wake.split("gmi.product_job_authorization_state(job,false)")
    assert panel._PENDING in before and panel._PENDING in after
    assert "auth NOT IN ('authorized','verification_required')" in after
    assert "clock_timestamp()>=pending.auth_until" in after
    assert "s.session_token_hash=q.credential_digest" in before
    assert "evaluation_claim" not in wake and "l.token_hash" not in wake
    projection = after.split("RETURN jsonb_build_object(")[1]
    assert "'registered_deadline',pending.registered_deadline" in projection
    assert "'ticket_deadline',pending.ticket_deadline" in projection
    assert "token_hash" not in projection and "session_pin" not in projection


def _digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


_PACKET = '{"deployment":"build","order":{"rules":{"review_protocol":"r2"}}}'
_VALUES: dict[str, str | int] = {
    "p_owner": "owner",
    "p_study": "study",
    "p_seal": _digest(_PACKET),
    "p_release": "build",
    "p_task": "task",
    "p_bound": "panel",
    "p_head": "mark",
    "p_history": "ledger",
    "p_deadline": 245,
    "p_agent": "worker",
    "p_epoch": 3,
    "p_idle": 210,
    "now": 60,
}


def _query(text: str) -> str:
    for name in _VALUES:
        text = text.replace(name, ":" + name)
    return (
        text.replace("SELECT FROM", "SELECT 1 FROM")
        .replace("gmi.", "")
        .replace("::uuid", "")
        .replace("::timestamptz", "")
        .replace("::jsonb", "")
        .replace(
            "#>>'{order,rules,review_protocol}'", "->>'$.order.rules.review_protocol'"
        )
        .replace("clock_timestamp()", ":now")
        .replace("least(", "min(")
        .replace(" INTO pending", "")
        .replace(" INTO STRICT result", "")
    )


_ACCEPT = _query(
    "INSERT INTO " + panel._accept().split("INSERT INTO ")[1].split(";")[0]
)
_STATUS = _query("SELECT CASE" + panel._status().split("SELECT CASE")[1].split(";")[0])
_PENDING = _query(panel._PENDING)


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(":memory:")) as conn:
        settings: dict[str, str | int] = {
            "app.password_session_id": "session",
            "app.password_credential_digest": "digest",
            "app.password_policy_version": "policy",
            "app.password_deadline": 300,
        }
        conn.create_function("current_setting", 1, settings.__getitem__)
        conn.create_function("sha256", 1, _digest)
        conn.create_function("cardinality", 1, lambda value: len(json.loads(value)))
        conn.create_function("uuid_send", 1, lambda value: value)
        for fn in ("convert_to", "convert_from", "encode", "decode"):
            conn.create_function(fn, 2, lambda value, fmt: value)
        conn.create_function("designated_test_account", 1, lambda who: who == "owner")
        conn.create_function("private_research_member", 2, lambda who, key: key == "t")
        conn.create_function("evaluation_policy_active", 0, lambda: True)
        conn.executescript("""
        CREATE TABLE evaluation_panel_r2(study,owner_id,ticket,seal,release,
            approval,protocol_hash,history_pin,deadline);
        CREATE TABLE evaluation_tickets(ticket,study,lane,binding,opens,
            deadline,stopped);
        INSERT INTO evaluation_tickets VALUES
            ('one','study',1,'first',1,19,10),('two','study',2,'second',12,24,20),
            ('task','study',0,'panel',34,240,NULL);
        CREATE TABLE evaluation_plans(study,owner_id,seal,scope,trial_id,
            day_receipt,deadline,withdrawn);
        CREATE TABLE evaluation_rosters(study,owner_id,trial_id,day_receipt,
            opens,deadline,approval,samples,budget,stopped);
        INSERT INTO evaluation_rosters VALUES
            ('study','owner','t',NULL,1,250,'consent','[1,2]',42,NULL);
        CREATE TABLE evaluation_mandates(study,owner_id,seal,scope,trial_id,
            deadline,budget);
        CREATE TABLE evaluation_packets(study,packet);
        CREATE TABLE evaluation_decisions(study,lane,decided);
        INSERT INTO evaluation_decisions VALUES('study',0,30);
        CREATE TABLE evaluation_leases(ticket,worker,fence,until_at);
        INSERT INTO evaluation_leases VALUES('task','worker',3,110);
        CREATE TABLE evaluation_entries(ticket,seq,kind,position,prior,
            evidence,head,recorded,worker,generation);
        INSERT INTO evaluation_entries VALUES
            ('task',1,'panel',0,'panel','panel','mark',55,'worker',3);
        CREATE TABLE model_queue(kind,operation_id,owner_user_id,state,deadline,
            finished_at,session_id,credential_digest,session_policy);
        INSERT INTO model_queue VALUES
            ('experiment','task','owner','ready',240,NULL,'session','digest','policy');
        CREATE TABLE application_sessions(session_id,user_id,session_token_hash,
            revoked_at,idle_expires_at,absolute_expires_at);
        INSERT INTO application_sessions VALUES
            ('session','owner','digest',NULL,230,300);
        CREATE TABLE product_queue_control(singleton,accepting,claiming);
        INSERT INTO product_queue_control VALUES(1,1,1);
        CREATE TABLE evaluation_panel_starts(ticket PRIMARY KEY,binding,checkpoint,
            protocol_hash,history_pin,worker,generation,session_pin,session_deadline,
            idle_deadline,accepted,auth_until CHECK(accepted<auth_until));
        CREATE TABLE evaluation_positions(ticket,operation,position);
        CREATE TABLE evaluation_results(operation,state,recorded);
        CREATE TABLE evaluation_holds(operation,dispatched);
        """)
        conn.execute("INSERT INTO evaluation_packets VALUES('study',?)", (_PACKET,))
        conn.execute(
            "INSERT INTO evaluation_plans VALUES"
            "('study','owner',:p_seal,'scope','t',NULL,250,NULL)",
            _VALUES,
        )
        conn.execute(
            "INSERT INTO evaluation_mandates VALUES"
            "('study','owner',:p_seal,'scope','t',250,42)",
            _VALUES,
        )
        conn.execute(
            "INSERT INTO evaluation_panel_r2 VALUES"
            "('study','owner','task',:p_seal,'build','consent','r2',"
            ":p_history,:p_deadline)",
            _VALUES,
        )
        yield conn


@pytest.mark.parametrize(
    "change",
    [
        "DELETE FROM evaluation_panel_r2",
        "UPDATE evaluation_panel_r2 SET protocol_hash='old'",
        "UPDATE evaluation_panel_r2 SET history_pin='other'",
        "UPDATE evaluation_panel_r2 SET deadline=239",
        "UPDATE evaluation_rosters SET approval='different'",
        "UPDATE evaluation_packets SET packet='{}'",
        "UPDATE evaluation_decisions SET lane=1",
        "UPDATE evaluation_leases SET worker='competitor'",
        "UPDATE evaluation_leases SET fence=2",
        "UPDATE evaluation_entries SET evidence='other'",
        "UPDATE evaluation_tickets SET stopped=NULL WHERE lane=1",
        "UPDATE evaluation_plans SET withdrawn=59",
        "UPDATE product_queue_control SET claiming=0",
        "UPDATE model_queue SET state='cancelled'",
        "UPDATE application_sessions SET revoked_at=56",
        "UPDATE application_sessions SET session_token_hash='replaced'",
        "UPDATE application_sessions SET idle_expires_at=48",
    ],
)
def test_bad_binding_or_termination_prevents_pickup(
    db: sqlite3.Connection, change: str
) -> None:
    db.execute("SAVEPOINT clean")
    db.execute(change)
    assert db.execute(_ACCEPT, _VALUES).rowcount == 0
    db.execute("ROLLBACK TO clean")
    assert db.execute(_ACCEPT, _VALUES).rowcount == 1
    db.execute(change)
    assert not db.execute(_PENDING, _VALUES).fetchall()


def test_one_start_without_reusing_the_lease_or_extending_idle(
    db: sqlite3.Connection,
) -> None:
    assert db.execute(_STATUS, _VALUES).fetchone() == ("absent",)
    assert not db.execute(_PENDING, _VALUES).fetchall()
    for field in ("p_history", "p_study", "p_owner", "p_release", "p_head", "p_bound"):
        mismatched = _VALUES | {field: "different"}
        assert db.execute(_ACCEPT, mismatched).rowcount == 0
        assert db.execute(_STATUS, mismatched).fetchone() is None
    assert db.execute(_ACCEPT, _VALUES | {"now": 110}).rowcount == 0
    assert db.execute(_ACCEPT, _VALUES | {"p_idle": 231}).rowcount == 0
    assert db.execute(_ACCEPT, _VALUES).rowcount == 1
    assert db.execute(_ACCEPT, _VALUES).rowcount == 0
    assert db.execute(_STATUS, _VALUES).fetchone() == ("accepted",)
    db.execute("UPDATE application_sessions SET idle_expires_at=270")
    db.execute("UPDATE evaluation_leases SET fence=4,worker='new',until_at=223")
    at = _VALUES | {"now": 209}
    assert db.execute(_PENDING, at).fetchone() == (
        "task",
        "mark",
        60,
        210,
        223,
        "session",
        "policy",
        "digest",
        300,
        210,
        "panel",
        "consent",
        "r2",
        "ledger",
        245,
        240,
    )
    assert not db.execute(_PENDING, _VALUES | {"now": 210}).fetchall()
    assert db.execute(_STATUS, _VALUES | {"now": 210}).fetchone() == ("inactive",)


@pytest.mark.parametrize("registered", [239, 240, 245])
def test_registered_deadline_and_ticket_cutoff(
    db: sqlite3.Connection, registered: int
) -> None:
    db.execute("UPDATE evaluation_panel_r2 SET deadline=?", (registered,))
    db.execute("UPDATE application_sessions SET idle_expires_at=270")
    params = _VALUES | {"p_deadline": registered, "p_idle": 260}
    if registered < 240:
        assert db.execute(_ACCEPT, params).rowcount == 0
        assert db.execute(_STATUS, params).fetchone() is None
        return
    for wrong in (registered - 1, registered + 1):
        assert db.execute(_ACCEPT, params | {"p_deadline": wrong}).rowcount == 0
    assert db.execute(_ACCEPT, params).rowcount == 1
    other = params | {"p_deadline": registered + 1}
    assert db.execute(_STATUS, other).fetchone() is None
    row = db.execute(_PENDING, params | {"now": 239}).fetchone()
    assert row[3] == 240 and row[9] == 260 and row[-2:] == (registered, 240)
    assert db.execute(_PENDING, params | {"now": 240}).fetchone() is None
    assert db.execute(_STATUS, params | {"now": 240}).fetchone() == ("inactive",)


def test_no_late_accept_or_dispatch_replay(db: sqlite3.Connection) -> None:
    db.execute("INSERT INTO evaluation_positions VALUES ('task',1,1)")
    assert db.execute(_ACCEPT, _VALUES).rowcount == 0
    assert db.execute(_STATUS, _VALUES).fetchone() == ("reconcile",)
    db.execute("DELETE FROM evaluation_positions")
    assert db.execute(_ACCEPT, _VALUES).rowcount == 1
    db.execute("INSERT INTO evaluation_positions VALUES ('task',1,1)")
    db.execute("INSERT INTO evaluation_holds VALUES (1,61)")
    assert db.execute(_STATUS, _VALUES | {"now": 71}).fetchone() == ("reconcile",)
    assert db.execute(_ACCEPT, _VALUES).rowcount == 0
    assert db.execute("SELECT * FROM evaluation_holds").fetchall() == [(1, 61)]


def test_stopped_ticket_requires_complete_and_private_seal(
    db: sqlite3.Connection,
) -> None:
    assert db.execute(_ACCEPT, _VALUES).rowcount == 1
    db.execute("UPDATE evaluation_tickets SET stopped=85 WHERE lane=0")
    db.execute("UPDATE model_queue SET state='finished',finished_at=85")
    db.execute(
        "INSERT INTO evaluation_entries VALUES"
        "('task',38,'review',36,'previous','proof','seal',84,'worker',3)"
    )
    for n in range(1, 37):
        db.execute("INSERT INTO evaluation_positions VALUES ('task',?,?)", (n, n))
        db.execute("INSERT INTO evaluation_results VALUES (?,'skipped',80)", (n,))
    at = _VALUES | {"now": 86}
    assert db.execute(_STATUS, at).fetchone() == ("sealed",)
    assert not db.execute(_PENDING, at).fetchall()
    db.execute("UPDATE evaluation_results SET state='invalid' WHERE operation=36")
    assert db.execute(_STATUS, at).fetchone() == ("reconcile",)
    db.execute("UPDATE evaluation_results SET state='answered' WHERE operation=36")
    db.execute("UPDATE application_sessions SET session_id='other'")
    db.execute("UPDATE model_queue SET session_id='other'")
    assert db.execute(_STATUS, at).fetchone() is None
    assert not db.execute(_PENDING, at).fetchall()
