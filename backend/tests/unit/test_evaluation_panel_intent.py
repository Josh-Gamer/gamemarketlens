"""Execute the launch predicates on synthetic rows, never a live account.

Use integer timestamps and the existing panel SQL fixture. PostgreSQL isolation
separately checks function owners, locks, generation handoff and full history.
"""

import sqlite3
from hashlib import sha256

import pytest
import test_evaluation_panel_start as original

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.storage.postgresql import evaluation_gateway, evaluation_supply
from game_market_intel.storage.postgresql import evaluation_panel_intent as intent
from game_market_intel.storage.postgresql import evaluation_panel_start as start

base_db = original.db

_CURSOR = "a" * 64
_ARGS = original._VALUES | {
    "p_cursor": _CURSOR,
    "p_generation": 0,
    "p_epoch": 1,
}


def _adapt(sql: str) -> str:
    return (
        original._query(sql)
        .replace("p_cursor", ":p_cursor")
        .replace("p_generation", ":p_generation")
        .replace("::date", "")
        .replace(" INTO STRICT previous,cutoff", "")
    )


def _select(sql: str, anchor: str) -> str:
    return _adapt(anchor + sql.split(anchor)[1].split(";")[0])


_LAUNCH = _select(intent._launch(), "INSERT INTO ")
_TAKE = _select(intent._take(), "SELECT coalesce(e.head")
_STATUS = _select(intent._status(), "SELECT CASE")
_WAKE = _adapt(intent._READY)
_ACCEPT = _select(intent.accept(start._accept()), "INSERT INTO ")


@pytest.fixture
def panel(base_db: sqlite3.Connection) -> sqlite3.Connection:
    c = base_db
    c.create_function("isfinite", 1, lambda x: x is not None)
    c.create_function("pg_current_xact_id_if_assigned", 0, lambda: 2)
    c.create_function("evaluation_panel_prior", 3, lambda *a: "prior")
    c.create_function("evaluation_headroom", 6, lambda *a: True)
    c.create_function("evaluation_balances", 2, lambda *a: "[1,2,3]")
    c.executescript("""
        DELETE FROM evaluation_leases;
        DELETE FROM evaluation_entries;
        ALTER TABLE evaluation_panel_r2 ADD COLUMN singleton DEFAULT 8;
        ALTER TABLE evaluation_rosters ADD COLUMN review DEFAULT 42;
        CREATE TABLE evaluation_panel_intents(
            ticket PRIMARY KEY,binding,request_hash,session_pin,session_deadline,
            idle_deadline,requested,auth_until CHECK(auth_until>requested),
            issued_tx DEFAULT 1);
        CREATE TABLE evaluation_risk_checks(
            ticket,operation,reason,exposure,checked,balances);
        INSERT INTO evaluation_risk_checks VALUES('task',NULL,'admit',42,35,'[1,2,3]');
    """)
    c.execute("UPDATE evaluation_panel_r2 SET protocol_hash=?", (CHOICE,))
    packet = c.execute("SELECT packet FROM evaluation_packets").fetchone()[0]
    packet = packet.replace('"r2"', f'"{CHOICE}"')
    c.execute("UPDATE evaluation_packets SET packet=?", (packet,))
    seal = sha256(packet.encode()).hexdigest()
    for table in ("evaluation_plans", "evaluation_mandates", "evaluation_panel_r2"):
        c.execute(f"UPDATE {table} SET seal=?", (seal,))
    return c


def _args(c: sqlite3.Connection, **params: str | int) -> dict[str, str | int]:
    seal = c.execute("SELECT seal FROM evaluation_plans").fetchone()[0]
    return _ARGS | {"p_seal": seal} | params


def _lease(c: sqlite3.Connection, *, checkpoint: bool) -> None:
    c.execute("INSERT INTO evaluation_leases VALUES('task','worker',1,120)")
    if checkpoint:
        c.execute(
            "INSERT INTO evaluation_entries VALUES"
            "('task',1,'panel',0,'panel','panel','mark',70,'worker',1)"
        )


@pytest.mark.parametrize("checkpoint", [False, True])
def test_recover_only_after_expiry_once(
    panel: sqlite3.Connection, checkpoint: bool
) -> None:
    c = panel
    args = _args(c)
    assert c.execute(_STATUS, args).fetchone() == ("absent",)
    assert not c.execute(_WAKE, args).fetchall()
    assert not c.execute(_TAKE, args).fetchall()
    assert c.execute(_LAUNCH, args).rowcount == 1
    assert c.execute(_LAUNCH, args).rowcount == 0
    assert c.execute(_STATUS, args).fetchone() == ("recovering",)
    assert c.execute(_WAKE, args).fetchone()[1:6] == (_CURSOR, 60, 210, 60, 0)
    assert c.execute(_TAKE, args).fetchone() == ("panel", 210)
    _lease(c, checkpoint=checkpoint)
    previous = _args(c, now=119, p_generation=1)
    assert not c.execute(_TAKE, previous).fetchall()
    due = previous | {"now": 120}
    assert c.execute(_WAKE, due).fetchone()[1:6] == (_CURSOR, 60, 210, 120, 1)
    assert not c.execute(_TAKE, due | {"p_generation": 0}).fetchall()
    assert not c.execute(_TAKE, due | {"p_cursor": "b" * 64}).fetchall()
    assert c.execute(_TAKE, due).fetchone() == ("mark" if checkpoint else "panel", 210)
    c.execute("UPDATE evaluation_leases SET worker='next', fence=2, until_at=180")
    assert c.execute(_STATUS, due).fetchone() == ("recovering",)
    assert not c.execute(_WAKE, due).fetchall()
    late = due | {"now": 180, "p_generation": 2}
    assert not c.execute(_TAKE, late).fetchall()
    assert c.execute(_STATUS, late).fetchone() == ("reconcile",)
    assert c.execute(_STATUS, late | {"now": 210}).fetchone() == ("inactive",)


def test_initial_checkpoint_alone_never_proves_start(panel: sqlite3.Connection) -> None:
    c = panel
    _lease(c, checkpoint=True)
    args = _args(c, now=80)
    assert not c.execute(_WAKE, args).fetchall()
    assert c.execute(_LAUNCH, args).rowcount == 0
    assert c.execute(_ACCEPT, args).rowcount == 0
    assert c.execute(_STATUS, args).fetchone() == ("reconcile",)


def test_frozen_intent_cannot_extend_or_repeat(panel: sqlite3.Connection) -> None:
    c = panel
    assert c.execute(_LAUNCH, _args(c)).rowcount == 1
    _lease(c, checkpoint=True)
    c.execute("UPDATE evaluation_leases SET worker='next', fence=2, until_at=180")
    args = _args(c, now=122)
    assert c.execute(_ACCEPT, args).rowcount == 0
    active = args | {"p_agent": "next", "p_epoch": 2}
    assert c.execute(_ACCEPT, active | {"p_idle": 211}).rowcount == 0
    assert c.execute(_ACCEPT, active).rowcount == 1
    assert c.execute(_STATUS, active).fetchone() == ("accepted",)
    assert not c.execute(_TAKE, active).fetchall()
    assert not c.execute(_WAKE, active).fetchall()
    assert c.execute(_ACCEPT, active).rowcount == 0


def test_later_worker_does_not_reopen_or_invalidate_the_start(
    panel: sqlite3.Connection,
) -> None:
    c = panel
    assert c.execute(_LAUNCH, _args(c)).rowcount == 1
    _lease(c, checkpoint=True)
    assert c.execute(_ACCEPT, _args(c, now=80)).rowcount == 1
    for generation in (2, 3):
        c.execute(
            "UPDATE evaluation_leases SET worker=?, fence=?, until_at=?",
            (f"worker-{generation}", generation, 100 + 20 * generation),
        )
        tick = _args(c, now=81 + 20 * generation)
        # The original receipt and current execution have separate readers.
        assert c.execute(_STATUS, tick).fetchone() == ("accepted",)
        assert c.execute(original._STATUS, tick).fetchone() == ("accepted",)
        assert not c.execute(_TAKE, tick).fetchall()
        assert not c.execute(_WAKE, tick).fetchall()
        assert c.execute(_LAUNCH, tick).rowcount == 0
    assert c.execute("SELECT generation FROM evaluation_panel_starts").fetchall() == [
        (1,)
    ]
    c.execute("UPDATE evaluation_plans SET withdrawn=150")
    assert c.execute(original._STATUS, _args(c, now=151)).fetchone() == ("inactive",)
    c.execute("UPDATE application_sessions SET revoked_at=152")
    for query in (_STATUS, original._STATUS):
        assert c.execute(query, _args(c, now=153)).fetchone() is None


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE evaluation_panel_r2 SET singleton=7",
        "UPDATE evaluation_panel_intents SET issued_tx=2",
        "UPDATE evaluation_panel_intents SET session_pin='stale'",
        "UPDATE evaluation_entries SET kind='inventory'",
        "UPDATE evaluation_entries SET recorded=59",
        "UPDATE evaluation_entries SET generation=2",
        "UPDATE evaluation_entries SET worker='foreign'",
        "UPDATE evaluation_entries SET evidence='different'",
        "UPDATE evaluation_plans SET withdrawn=96",
        "UPDATE application_sessions SET revoked_at=96",
        "UPDATE application_sessions SET idle_expires_at=190",
        "UPDATE model_queue SET credential_digest='different'",
        "UPDATE product_queue_control SET claiming=0",
        "INSERT INTO evaluation_positions VALUES('task',1,1)",
        "INSERT INTO evaluation_risk_checks VALUES('task',1,'reserve',4,92,'[]')",
        "DELETE FROM evaluation_risk_checks",
        "UPDATE evaluation_risk_checks SET balances='[0,2,3]'",
        "UPDATE evaluation_risk_checks SET balances='[1,0,3]'",
        "UPDATE evaluation_risk_checks SET balances='[1,2,0]'",
    ],
)
def test_ineligible_task_has_no_recovery(
    panel: sqlite3.Connection, change: str
) -> None:
    c = panel
    assert c.execute(_LAUNCH, _args(c)).rowcount == 1
    _lease(c, checkpoint=True)
    c.execute(change)
    args = _args(c, p_generation=1, now=121)
    assert not c.execute(_WAKE, args).fetchall()
    assert not c.execute(_TAKE, args).fetchall()


def test_login_required_and_private_wake_only() -> None:
    ddl = intent.STORAGE
    assert "FORCE ROW LEVEL SECURITY" in ddl
    assert "credential_digest" not in ddl and "session_id" not in ddl
    assert "gmi_authenticated_runtime" not in ddl and "gmi_operator_runtime" not in ddl
    sql = intent.gateway()
    for sig in (*[r.signature for r in intent.ROUTES], intent.WAKE):
        assert f"REVOKE ALL ON FUNCTION gmi.{sig} FROM PUBLIC" in sql
        grant = f"GRANT EXECUTE ON FUNCTION gmi.{sig} TO gmi_authenticated_runtime"
        assert grant in sql
    for route in (intent._launch(), intent._take(), intent._status()):
        assert "gmi.password_business_guard(p_owner)" in route
    wake = intent._wake()
    before, after = wake.split("gmi.product_job_authorization_state(job,false)")
    assert intent._READY in before and intent._READY in after
    assert "evaluation_claim" not in wake
    assert "evaluation_money" not in sql
    assert "jsonb_build_object" not in intent._status()


def test_nonlaunch_claim_and_renewal_require_prior_acceptance() -> None:
    for sql, guard, signature in (
        (evaluation_gateway.definitions(), intent.claim, intent.CLAIM),
        (evaluation_supply.gateway(), intent.renew, intent.RENEW),
    ):
        assert f"gmi.{signature}" in sql
        assert intent._GUARD in guard(sql)
        with pytest.raises(ValueError):
            guard(sql + sql)
