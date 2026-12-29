"""No real DSNs, DNS, clocks, application accounts or provider requests."""

from __future__ import annotations

import asyncio
import os
import pickle
import socket
import ssl
import threading
from contextlib import nullcontext
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import psycopg
import pytest
from sqlalchemy.exc import DBAPIError

from tools import database_resolution as resolution
from tools import database_session as ops
from tools import history_binding
from tools.database_diagnostics import (
    Denied,
    Outcome,
    Role,
    Stage,
    Trace,
    WriteFence,
    WriteState,
    diagnose,
)
from tools.database_plan import Authority, Purpose, Scope, digest
from tools.database_readback import CONTRACT, REVISION
from tools.database_session import (
    Permit,
    Reason,
    Session,
    Target,
)

TARGET = Target(
    "demo-project",
    "br-only",
    "ep-only.test.neon.tech",
    "synthetic",
    "ddl",
    "controls",
    "audit",
)
M, OP, A = Role
MARKER = "simulated%21only"
IP = "192.0.2.5"


def url(role: Role) -> str:
    return (
        f"postgresql://{TARGET.login(role)}:{MARKER}{role}@{TARGET.host}"
        f":5432/{TARGET.database}?sslmode=require&channel_binding=require"
    )


def authority() -> Authority:
    now = datetime.now(UTC)
    return Authority(
        Scope(
            "GameMarketLens/Goal-2",
            "isolated",
            digest(vars(TARGET)),
            Purpose.READ,
            REVISION,
            CONTRACT,
            tuple(Role),
            digest("mapping"),
            digest("safety"),
            digest("fee"),
            now - timedelta(minutes=1),
            now + timedelta(hours=1),
        )
    )


def permit(role: Role, seconds: int = 120) -> Permit:
    return Permit(TARGET, role, datetime.now(UTC) + timedelta(seconds=seconds))


class Database:
    def __init__(self, role: Role) -> None:
        self.info = SimpleNamespace(
            host=TARGET.host,
            hostaddr=IP,
            port=5432,
            dbname=TARGET.database,
            user=TARGET.login(role),
            transaction_status=psycopg.pq.TransactionStatus.IDLE,
        )
        self.pgconn = SimpleNamespace(ssl_in_use=True)
        self.statements: list[str] = []
        self.closed = False
        self.accept = True

    async def execute(self, sql: str, params: tuple[object, ...] = ()) -> Database:
        self.statements.append(sql)
        return self

    async def fetchall(self) -> list[tuple[bool]]:
        return [(self.accept,)]

    async def close(self) -> None:
        self.closed = True


@pytest.fixture
def connections(monkeypatch: pytest.MonkeyPatch) -> list[Database]:
    calls: list[Database] = []

    async def address(
        host: str, environment: str, channel: resolution.ResolutionChannel
    ) -> str:
        assert isinstance(channel, resolution.ResolutionChannel)
        assert host == TARGET.host and environment in {"isolated", "neon-production"}
        return IP

    async def connect(**kw: object) -> Database:
        role = next(r for r in Role if TARGET.login(r) == kw["user"])
        assert kw["password"] == "simulated!only" + role
        assert kw["host"] == TARGET.host and kw["hostaddr"] == IP
        assert kw["sslmode"] == "verify-full" and kw["channel_binding"] == "require"
        assert kw["passfile"] == os.devnull and kw["dbname"] == TARGET.database
        assert "default_transaction_read_only=on" in str(kw["options"])
        assert kw["connect_timeout"] in (15, 20, 25, 30)
        calls.append(Database(role))
        return calls[-1]

    monkeypatch.setattr(ops, "_address", address)
    monkeypatch.setattr(psycopg.AsyncConnection, "connect", connect)
    monkeypatch.setattr(psycopg.pq, "version", lambda: 180004)
    return calls


@pytest.mark.parametrize("variant", ["complete", "missing", "wrong_type", "rollback"])
def test_paired_receipt_result_after_rollback_only(
    connections: list[Database],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    variant: str,
) -> None:
    from tools.database_archive import BATCH, CHECKS

    journal = tmp_path / "receipts.jsonl"
    scope = replace(
        authority().scope,
        goal="GameMarketLens/Goal-3",
        roles=(A,),
        purpose=Purpose.ARCHIVE,
        batch_sha256=BATCH,
    )
    auth = Authority(scope, journal)
    session = Session(TARGET, auth)
    with pytest.raises(Denied):
        session.supply(OP, url(OP))
    session.supply(A, url(A))
    seen = 0

    async def rows(self: Database) -> list[tuple[object, ...]]:
        nonlocal seen
        if "WITH original AS" not in self.statements[-1]:
            return [(True,)]
        seen += 1
        if variant == "wrong_type":
            return [(MARKER,) * len(CHECKS)]
        return [(variant != "missing" or seen == 1,) + (True,) * (len(CHECKS) - 1)]

    original = Database.execute

    async def execute(
        self: Database, sql: str, params: tuple[object, ...] = ()
    ) -> Database:
        if sql == "ROLLBACK" and variant == "rollback":
            raise ConnectionError(MARKER)
        return await original(self, sql, params)

    monkeypatch.setattr(Database, "execute", execute)
    monkeypatch.setattr(Database, "fetchall", rows)
    result = asyncio.run(session.run(permit(A)))
    session.close()
    assert len(connections) == 1 and connections[0].closed
    data = journal.read_text()
    assert MARKER not in data + result and "report-" not in data + result
    assert len(auth.events) == 2 and auth.events[0].inventory is None
    event = auth.events[-1]
    assert event.action == "archive"
    if variant in ("complete", "missing"):
        assert seen == 2 and connections[0].statements[-1] == "ROLLBACK"
        assert event.inventory and event.inventory[1][0] is (variant == "complete")
        assert event.outcome is (
            Outcome.OK if variant == "complete" else Outcome.INCOMPLETE
        )
        assert '"inventory"' in data
    else:
        assert event.inventory is None and '"inventory"' not in data
        assert event.outcome not in (Outcome.OK, Outcome.INCOMPLETE)


@pytest.mark.parametrize("rollback", [True, False])
def test_origin_publishes_only_flags_after_rollback(
    connections: list[Database],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    rollback: bool,
) -> None:
    from tools import database_origin
    from tools.database_archive import BATCH

    journal = tmp_path / "origin.jsonl"
    scope = replace(
        authority().scope,
        goal="GameMarketLens/Goal-3",
        roles=(A,),
        purpose=Purpose.ORIGIN,
        batch_sha256=BATCH,
    )
    auth = Authority(scope, journal)
    session = Session(TARGET, auth)
    session.supply(A, url(A))
    width = len(database_origin.ORIGIN_CHECKS)
    calls: list[Role] = []

    async def recover(db: Database, role: Role) -> tuple[tuple[bool, ...], ...]:
        assert role is A and db is connections[0] and not db.closed
        assert "ROLLBACK" not in db.statements
        calls.append(role)
        return ((True,) * width,) * 2

    previous = Database.execute

    async def execute(
        self: Database, sql: str, params: tuple[object, ...] = ()
    ) -> Database:
        if sql == "ROLLBACK" and not rollback:
            raise ConnectionError(MARKER)
        return await previous(self, sql, params)

    monkeypatch.setattr(database_origin, "inspect_origin", recover)
    monkeypatch.setattr(Database, "execute", execute)
    result = asyncio.run(session.run(permit(A)))
    session.close()
    assert calls == [A] and len(connections) == 1 and connections[0].closed
    data = journal.read_text()
    assert MARKER not in data + result and "report-" not in data + result
    assert len(auth.events) == 2 and auth.events[0].inventory is None
    event = auth.events[1]
    assert event.action == "origin"
    if rollback:
        assert connections[0].statements[-1] == "ROLLBACK"
        assert event.inventory == ((True,) * width,) * 2
        assert event.outcome is Outcome.OK
    else:
        assert event.inventory is None and '"inventory"' not in data
        assert event.outcome not in (Outcome.OK, Outcome.INCOMPLETE)
        assert "ROLLBACK" not in connections[0].statements


def test_window_outlives_tasks(
    connections: list[Database],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    session = Session(TARGET, authority())
    for role in Role:
        session.supply(role, url(role))
    # Advance only the operation clock. The session has no wall-clock expiry.
    elapsed = 1.0
    monkeypatch.setattr(ops, "monotonic", lambda: elapsed)
    old = permit(M, 721)
    elapsed += 722
    assert "operation_window" in asyncio.run(session.run(old))
    assert not connections
    for role in (*Role, *Role):
        token = permit(role)
        result = asyncio.run(session.run(token))
        assert "verified" in result and "read=" in result and "rollback=" in result
        assert all(
            s not in result for s in (MARKER, "simulated", TARGET.host, TARGET.database)
        )
        with pytest.raises(Denied):
            asyncio.run(session.run(token))
    assert len(connections) == len(set(connections)) == 6
    for db in connections:
        assert db.closed and db.statements[0].endswith("READ ONLY")
        assert db.statements[-1] == "ROLLBACK"
        assert all(sql.lstrip().startswith("SELECT") for sql in db.statements[1:-1])
    assert all(session.loaded(role) for role in Role)
    session.forget(OP)
    assert session.loaded(A) and not session.loaded(OP)
    session.close()
    with pytest.raises(Denied):
        asyncio.run(session.run(permit(A)))
    assert not Session(TARGET, authority()).loaded(M)
    assert capsys.readouterr() == ("", "")
    assert tuple(tmp_path.iterdir()) == ()


@pytest.mark.parametrize("goal", ["GameMarketLens/Goal-2", "GameMarketLens/Goal-3"])
def test_supersede_expired_read_plan_without_reentering_roles(
    connections: list[Database], tmp_path: Path, goal: str
) -> None:
    import hashlib
    import json

    def plan(**updates: object) -> str:
        scope = authority().scope
        record = {
            "goal": goal,
            "environment": "neon-production",
            "purpose": scope.purpose,
            "target": vars(TARGET),
            "roles": scope.roles,
            "revision": scope.revision,
            "contract": scope.contract,
            "mapping_receipt": scope.mapping_receipt,
            "safety_receipt": scope.safety_receipt,
            "fee_receipt": scope.fee_receipt,
            "from_utc": scope.valid_from.isoformat(),
            "until_utc": scope.valid_until.isoformat(),
            "mutations": 0,
            "provider_calls": 0,
            **updates,
        }
        raw = json.dumps(record).encode("utf-8")
        pin = hashlib.sha256(raw).hexdigest()
        (tmp_path / f"{pin}.json").write_bytes(raw)
        return pin

    now = datetime.now(UTC)
    expired = replace(
        authority().scope,
        goal=goal,
        environment="neon-production",
        valid_from=now - timedelta(hours=2),
        valid_until=now - timedelta(minutes=2),
    )
    old = Authority(expired, tmp_path / "old.audit.jsonl")
    session = Session(TARGET, old)
    for role in Role:
        session.supply(role, url(role))
    with pytest.raises(Denied):
        asyncio.run(session.run(permit(M)))
    for pin in (
        "../untrusted",
        plan(target=vars(replace(TARGET, branch="br-unrelated"))),
        plan(roles=[A]),
        plan(
            goal="GameMarketLens/Goal-2"
            if goal.endswith("3")
            else "GameMarketLens/Goal-3"
        ),
        plan(mutations=1),
        plan(purpose=Purpose.MIGRATE),
        plan(from_utc=expired.valid_from.isoformat()),
    ):
        with pytest.raises(Denied):
            session.adopt(pin)
    assert not connections
    stale = permit(M)
    pin = plan()
    active = session.adopt(pin)
    assert not connections and not active.events
    with pytest.raises(Denied):
        asyncio.run(session.run(stale))
    with pytest.raises(Denied):
        session.adopt(pin)
    with pytest.raises(Denied):
        old.successor(TARGET, plan())
    for role in Role:
        assert session.loaded(role)
        assert "verified" in asyncio.run(session.run(permit(role)))
    assert len(active.events) == 6 and len(connections) == 3
    assert all(db.closed for db in connections)
    assert all(b"simulated" not in p.read_bytes() for p in tmp_path.iterdir())
    session.close()
    with pytest.raises(Denied):
        session.adopt(plan())


def test_reviewed_owner_handoff(
    tmp_path: Path,
    connections: list[Database],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import hashlib
    import json
    from unittest.mock import AsyncMock

    from tools import database_origin, database_readback
    from tools.database_archive import BATCH, CHECKS
    from tools.database_plan import launch

    now = datetime.now(UTC)
    base = {
        "environment": "neon-production",
        "goal": "GameMarketLens/Goal-3",
        "roles": [A],
        "purpose": Purpose.ARCHIVE,
        "batch_sha256": BATCH,
        "revision": REVISION,
        "contract": CONTRACT,
        "target": vars(TARGET),
        "mapping_receipt": digest("mapping"),
        "fee_receipt": digest("fees"),
        "safety_receipt": digest("metadata review"),
        "from_utc": (now - timedelta(minutes=5)).isoformat(),
        "until_utc": (now + timedelta(hours=1)).isoformat(),
        "provider_calls": 0,
        "mutations": 0,
    }

    def write(**updates: object) -> str:
        raw = json.dumps({**base, **updates}).encode()
        pin = hashlib.sha256(raw).hexdigest()
        (tmp_path / f"{pin}.json").write_bytes(raw)
        return pin

    initial = write()
    _, old = launch(tmp_path / f"{initial}.json", initial)
    session = Session(TARGET, old)
    session.supply(A, url(A))
    archive = AsyncMock(return_value=((True,) * len(CHECKS),) * 2)
    origin = AsyncMock(return_value=((True,) * len(database_origin.ORIGIN_CHECKS),) * 2)
    monkeypatch.setattr(database_readback, "inspect_archive", archive)
    monkeypatch.setattr(database_origin, "inspect_origin", origin)
    ticket = permit(A)
    assert "verified" in asyncio.run(session.run(ticket))
    archive.assert_awaited_once_with(connections[0], A)
    origin.assert_not_awaited()
    review = {
        "purpose": Purpose.ORIGIN,
        "safety_receipt": digest("separate review of origin access"),
        "from_scope_sha256": old.scope.key,
        "from_utc": (now - timedelta(minutes=2)).isoformat(),
    }
    pin = write(**review)
    with pytest.raises(Denied):
        launch(tmp_path / f"{pin}.json", pin)
    for overrides in (
        {"from_scope_sha256": digest("wrong predecessor")},
        {"safety_receipt": base["safety_receipt"]},
        {"safety_receipt": base["fee_receipt"]},
        {"goal": "GameMarketLens/Goal-2"},
        {"roles": [A, OP]},
        {"environment": "isolated"},
        {"purpose": Purpose.READ},
        {"purpose": Purpose.MIGRATE},
        {"target": vars(replace(TARGET, owner="different"))},
        {"target": vars(replace(TARGET, host="ep-other.test.neon.tech"))},
        {"target": vars(replace(TARGET, project="other"))},
        {"target": vars(replace(TARGET, database="other"))},
        {"target": vars(replace(TARGET, branch="br-other"))},
        {"batch_sha256": digest("other batch")},
        {"from_utc": base["from_utc"]},
        {"until_utc": now.isoformat()},
        {"mutations": 1},
        {"provider_calls": 1},
    ):
        with pytest.raises(Denied):
            session.adopt(write(**{**review, **overrides}))
    with pytest.raises(Denied):
        session.adopt(
            write(**{k: v for k, v in review.items() if k != "from_scope_sha256"})
        )
    busy = old.issue(TARGET, A, Purpose.ARCHIVE, old.scope.valid_until, "archive")
    with pytest.raises(Denied):
        session.adopt(pin)
    old.finish(busy, Outcome.DENIED)
    assert not old.revoked and len(list(tmp_path.glob("*.audit.jsonl"))) == 1
    stale = permit(A)
    active = session.adopt(pin)
    assert old.revoked and not active.events and session.loaded(A)
    assert len(connections) == 1
    for token in (ticket, stale, permit(OP)):
        with pytest.raises(Denied):
            asyncio.run(session.run(token))
    with pytest.raises(Denied):
        old.issue(TARGET, A, Purpose.ARCHIVE, old.scope.valid_until, "archive")
    with pytest.raises(Denied):
        active.finish(busy, Outcome.DENIED)
    with pytest.raises(Denied):
        active.issue(TARGET, A, Purpose.ORIGIN, active.scope.valid_until, "archive")
    with pytest.raises(Denied):
        session.supply(OP, url(OP))
    assert "verified" in asyncio.run(session.run(permit(A)))
    assert len(set(connections)) == 2
    assert all(
        db.closed
        and db.statements[0].endswith("READ ONLY")
        and db.statements[-1] == "ROLLBACK"
        for db in connections
    )
    origin.assert_awaited_once_with(connections[-1], A)
    assert archive.await_count == 1
    for key, auth, action in ((initial, old, "archive"), (pin, active, "origin")):
        log = (tmp_path / f"{key}.audit.jsonl").read_text(encoding="ascii")
        events = list(map(json.loads, log.splitlines()))
        assert {row["operation"] for row in events} == {action}
        assert {row["scope"] for row in events} == {auth.scope.key}
        assert TARGET.host not in log and "simulated" not in log
    with pytest.raises(Denied):
        session.adopt(
            write(from_utc=now.isoformat(), from_scope_sha256=active.scope.key)
        )
    active.revoke()
    with pytest.raises(Denied):
        session.adopt(write(from_utc=now.isoformat(), purpose=Purpose.ORIGIN))
    with pytest.raises(Denied):
        asyncio.run(session.run(permit(A)))
    assert len(connections) == 2


@pytest.mark.parametrize("limit", [730, 900])
def test_long_operation(
    limit: int, connections: list[Database], monkeypatch: pytest.MonkeyPatch
) -> None:
    elapsed = 0.0
    session = Session(TARGET, authority())
    session.supply(A, url(A))
    with pytest.raises(Denied):
        pickle.dumps(session)

    async def delayed_read(*args: object) -> None:
        nonlocal elapsed
        elapsed += 750

    monkeypatch.setattr(ops, "monotonic", lambda: elapsed)
    with monkeypatch.context() as p:
        p.setattr(ops, "readback", delayed_read)
        result = asyncio.run(session.run(permit(A, limit)))
    assert ("operation_window" if limit == 730 else "verified") in result
    assert connections[0].closed
    assert "verified" in asyncio.run(session.run(permit(A)))
    assert len(connections) == 2 and connections[1].closed


@pytest.mark.parametrize(
    "modify",
    [
        ("ep-only", "ep-other"),
        ("ep-only", "ep-only-pooler"),
        ("5432", "5433"),
        ("synthetic", "other"),
        ("ddl:", "audit:"),
        ("require", "disable"),
        ("onlyMigration", "%00"),
        ("onlyMigration", "%ZZ"),
        ("onlyMigration", "@evil"),
        ("?", "?options=bad&"),
        ("?", "?hostaddr=localhost&"),
        ("?", "?sslmode=require&"),
        ("?", "#"),
        ("postgresql", "https"),
    ],
)
def test_invalid_input(modify: tuple[str, str]) -> None:
    session = Session(TARGET, authority())
    with pytest.raises(Denied):
        session.supply(M, url(M).replace(*modify))
    assert not session.loaded(M)


def test_pid_scope_and_nonce(
    connections: list[Database], monkeypatch: pytest.MonkeyPatch
) -> None:
    session = Session(TARGET, authority())
    session.supply(M, url(M))
    with pytest.raises(Denied):
        session.supply(OP, url(OP).replace("onlyOperator", "onlyMigration"))
    with pytest.raises(Denied):
        session.supply(M, url(M))
    for scope in (
        replace(TARGET, project="other"),
        replace(TARGET, branch="br-other"),
        replace(TARGET, database="other"),
    ):
        with pytest.raises(Denied):
            asyncio.run(session.run(replace(permit(M), target=scope)))
    with pytest.raises(Denied):
        Session(TARGET, Authority(replace(authority().scope, contract="other")))
    with pytest.raises(Denied):
        replace(permit(M), wait=30)
    with pytest.raises(Denied):
        replace(permit(M), wait=8, reason=Reason.TLS)
    with pytest.raises(Denied):
        asyncio.run(session.run(permit(OP)))
    with monkeypatch.context() as p:
        p.setenv("PGSERVICE", "untrusted")
        with pytest.raises(Denied):
            asyncio.run(session.run(permit(M)))
    with monkeypatch.context() as p:
        p.setattr(os, "getpid", lambda: -1)
        with pytest.raises(Denied):
            asyncio.run(session.run(permit(M)))
    assert not connections


@pytest.mark.parametrize(
    ("error", "stage", "expected", "code"),
    [
        (TimeoutError(), Stage.CONNECT, Outcome.TIMEOUT, "-"),
        (TimeoutError(), Stage.READ, Outcome.WINDOW, "-"),
        (ConnectionRefusedError(), Stage.CONNECT, Outcome.NETWORK, "-"),
        (ssl.SSLError(), Stage.CONNECT, Outcome.TLS, "-"),
        (
            psycopg.OperationalError("TLS handshake timed out"),
            Stage.CONNECT,
            Outcome.TLS_TIMEOUT,
            "-",
        ),
        (
            psycopg.OperationalError("SSL handshake timeout certificate verify failed"),
            Stage.CONNECT,
            Outcome.TLS,
            "-",
        ),
        (
            psycopg.OperationalError("SSL handshake timeout"),
            Stage.READ,
            Outcome.UNKNOWN,
            "-",
        ),
        (
            psycopg.OperationalError("compute is starting up"),
            Stage.CONNECT,
            Outcome.WAKE,
            "-",
        ),
        (
            psycopg.OperationalError("server closed the connection unexpectedly"),
            Stage.CONNECT,
            Outcome.DISCONNECT,
            "-",
        ),
        (psycopg.OperationalError("slow"), Stage.CONNECT, Outcome.UNKNOWN, "-"),
        (
            psycopg.OperationalError("server closed the connection with more detail"),
            Stage.CONNECT,
            Outcome.DISCONNECT_DETAIL,
            "-",
        ),
        (
            psycopg.OperationalError("connection timed out"),
            Stage.CONNECT,
            Outcome.TIMEOUT,
            "-",
        ),
        (
            psycopg.OperationalError("compute is starting up\npermission denied"),
            Stage.CONNECT,
            Outcome.PERMISSION,
            "-",
        ),
        (
            psycopg.OperationalError(
                "timeout waiting for compute to start\n"
                "root certificate file does not exist"
            ),
            Stage.CONNECT,
            Outcome.TLS,
            "-",
        ),
        (
            psycopg.OperationalError(
                "channel binding verification failed\ncompute is starting up"
            ),
            Stage.CONNECT,
            Outcome.TLS,
            "-",
        ),
        (
            psycopg.OperationalError(
                "SSL error: handshake failure\nconnection timed out"
            ),
            Stage.CONNECT,
            Outcome.TLS,
            "-",
        ),
        (
            psycopg.OperationalError("compute is starting up\nmalformed"),
            Stage.CONNECT,
            Outcome.UNKNOWN,
            "-",
        ),
        (
            psycopg.OperationalError("unexpected eof\nconnection reset"),
            Stage.CONNECT,
            Outcome.UNKNOWN,
            "-",
        ),
        (
            psycopg.OperationalError("connection timed out\nconnection reset"),
            Stage.CONNECT,
            Outcome.UNKNOWN,
            "-",
        ),
        (
            psycopg.OperationalError("authentication failed\nconnection reset"),
            Stage.CONNECT,
            Outcome.AUTH,
            "-",
        ),
        (psycopg.errors.InvalidPassword(), Stage.CONNECT, Outcome.AUTH, "28P01"),
        (
            psycopg.errors.InsufficientPrivilege(),
            Stage.READ,
            Outcome.PERMISSION,
            "42501",
        ),
        (psycopg.errors.QueryCanceled(), Stage.READ, Outcome.SQL, "57014"),
    ],
)
def test_diagnostics(
    error: Exception, stage: Stage, expected: Outcome, code: str
) -> None:
    assert diagnose(error, stage) == (expected, code)


@pytest.mark.parametrize(
    ("driver", "code"),
    [
        (psycopg.errors.TransactionTimeout, "25P04"),
        (psycopg.errors.QueryCanceled, "57014"),
        (psycopg.errors.LockNotAvailable, "55P03"),
    ],
)
def test_driver_state_survives_wrapping_without_replay(
    driver: type[psycopg.Error], code: str
) -> None:
    fence = WriteFence(M)
    trace = Trace(M, 15)

    async def send() -> None:
        raise DBAPIError(MARKER, (MARKER,), driver(MARKER))

    async def commit() -> None:
        pytest.fail("must not commit after a write failure")

    result = asyncio.run(fence.once(M, trace, send, commit))
    assert f"sql SQLSTATE={code}" in result and MARKER not in result
    assert fence.state is WriteState.IN_DOUBT
    with pytest.raises(Denied):
        asyncio.run(fence.once(M, trace, send, commit))


def test_time_and_readback_boundaries(monkeypatch: pytest.MonkeyPatch) -> None:
    from tools import database_diagnostics as measurements
    from tools.database_reconciliation import Persistence, compare

    now = [1.0]
    monkeypatch.setattr(measurements, "monotonic", lambda: now[0])
    trace = Trace(M, 15)
    trace.enter(Stage.IDENTITY)
    trace.begin_transaction(70)
    for stage in (Stage.BEFORE, Stage.UPGRADE, Stage.AFTER):
        now[0] += 20
        trace.enter(stage)
        trace.require(outer=100, reserve=9)
    with pytest.raises(Denied):
        trace.begin_transaction(70)
    with pytest.raises(Denied):
        trace.require(outer=4, reserve=5)
    with pytest.raises(TimeoutError):
        trace.require(outer=30, reserve=10)
    report = trace.finish(Outcome.WINDOW, MARKER)
    assert "stage=after_catalog" in report and "tx_left=10000ms" in report
    assert "outer_left=30000ms" in report and MARKER not in report
    a, b = digest("before"), digest("after")
    assert compare(a, a, b) == Persistence.UNCHANGED
    assert compare(b, a, b) == Persistence.APPLIED
    assert compare(a, a, a) == Persistence.UNKNOWN
    assert compare(digest("other"), a, b) == Persistence.UNKNOWN
    assert compare("", a, b) == Persistence.UNKNOWN


def test_resolver_receipt_and_driver_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Exercise the same permit, resolver and pre-connect checks with inert
    # candidates. Nothing is loaded from the vault or sent to a real host.
    scope = replace(
        authority().scope,
        goal="GameMarketLens/Goal-3",
        environment="neon-production",
    )
    session = Session(TARGET, Authority(scope, tmp_path / "read"))
    session.supply(M, url(M))
    monkeypatch.setattr(psycopg.pq, "version", lambda: 180004)
    calls: list[int] = []
    selected: list[str] = []
    first, second = "44.0.0.1", "2600::1"
    candidates = [first, second]
    ticks = iter(range(0, 1000, 10))

    def lookup(host: str, port: int, *, type: int) -> list[tuple[object, ...]]:
        assert host == TARGET.host and port == 5432 and type == socket.SOCK_STREAM
        calls.append(port)
        if not candidates:
            raise socket.gaierror(MARKER)
        return [(0, type, 0, "", (v, port)) for v in candidates]

    async def fail(p: Permit, addr: str, value: bytearray) -> None:
        assert p.wait == 30 and value
        selected.append(addr)
        raise psycopg.OperationalError("server closed the connection " + MARKER)

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    monkeypatch.setattr(ops, "_open", fail)
    monkeypatch.setattr(resolution, "monotonic_ns", lambda: next(ticks))

    def read() -> str:
        ticket = replace(permit(M), wait=30, reason=Reason.CONNECT)
        result = asyncio.run(session.run(ticket))
        assert all(x not in result for x in (first, second, TARGET.host, MARKER))
        if channel.latest is not None:
            assert result.endswith(f"dns_detail={channel.latest!r}")
        return result

    channel = session.resolution
    failure = read()
    assert " connection_lost_with_context SQLSTATE=- " in failure
    assert "stage=connect " in failure
    event = channel.latest
    assert event == resolution.Resolution(
        None, 10, 10, 10, 10, 2, (4, 6), None, None, None, True
    )
    early = asyncio.run(session.run(permit(M, 1)))
    assert "dns_detail" not in early and channel.latest is None
    candidates.reverse()
    assert " connection_lost_with_context SQLSTATE=- " in read()
    nxt = channel.latest
    assert nxt and nxt.gap_ns == 10 and nxt.changed_first and nxt.reordered
    assert nxt.changed_set is False
    candidates.pop()
    assert " connection_lost_with_context SQLSTATE=- " in read()
    changed = channel.latest
    assert changed and changed.changed_set and changed.changed_first is False
    assert changed.reordered is None
    assert selected == [first, second, second]
    assert all(x not in repr(event) for x in (first, second, TARGET.host, MARKER))
    candidates.append("127.0.0.1")
    assert "denied" in read()
    assert channel.latest and not channel.latest.validated
    candidates.clear()
    assert "network" in read()
    error = channel.latest
    assert error and error.resolver_ns == 10 and error.validation_ns is None

    def broken(*args: object) -> None:
        raise RuntimeError(MARKER)

    monkeypatch.setattr(channel, "_record", broken)
    failure = read()
    assert "network" in failure and MARKER not in failure and channel.latest is None
    assert len(calls) == 6 and len(selected) == 3
    candidates.append(first)
    assert " connection_lost_with_context SQLSTATE=- " in read()
    assert len(calls) == 7 and len(selected) == 4 and channel.latest is None


def test_serial_controller_and_history_resolution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Match the controller's two-argument entry, including across event loops.
    calls = 0
    opened = 0
    first, second = "44.0.0.1", "2600::1"

    def lookup(*args: object, **kwargs: object) -> list[tuple[object, ...]]:
        nonlocal calls
        calls += 1
        addresses = [first, second] if calls == 1 else [second, first]
        return [(0, 0, 0, "", (value, 5432)) for value in addresses]

    async def fail(ticket: Permit, addr: str, value: bytearray) -> None:
        nonlocal opened
        opened += 1
        assert ticket.role == A and addr == second and value
        raise psycopg.OperationalError(MARKER)

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    monkeypatch.setattr(psycopg.pq, "version", lambda: 180004)
    monkeypatch.setattr(history_binding, "_use", lambda *_: nullcontext(bytearray(1)))
    monkeypatch.setattr(history_binding, "_open", fail)

    async def history() -> None:
        with pytest.raises(psycopg.OperationalError, match=MARKER):
            await history_binding._binding(permit(A), 1, 1, None, "", lambda: None)

    outer = resolution.ResolutionChannel.current()
    assert resolution.ResolutionChannel.current() is outer
    channel = resolution.ResolutionChannel()
    with channel.observe():
        assert asyncio.run(ops._address(TARGET.host, "neon-production")) == first
        asyncio.run(history())
        asyncio.run(history())
        assert asyncio.run(ops._address("other.test", "neon-production")) == second
    assert resolution.ResolutionChannel.current() is outer
    assert calls == 4 and opened == 2
    start, changed, stable, other = channel.events
    assert start and start.gap_ns is None and start.validated
    assert changed and changed.gap_ns is not None and changed.reordered
    assert stable and stable.gap_ns is not None and stable.changed_first is False
    assert other and other.gap_ns is None and other.changed_first is None
    assert not any(
        s in repr(channel.events) for s in (MARKER, first, second, TARGET.host)
    )
    # A parent context can retain the two-argument path over fresh loops.
    start_count = len(outer.events)
    asyncio.run(ops._address(TARGET.host, "neon-production"))
    asyncio.run(ops._address(TARGET.host, "neon-production"))
    assert len(outer.events) == start_count + 2
    assert outer.latest and outer.latest.gap_ns is not None
    child = resolution.ResolutionChannel(series=outer)
    assert not child.events and child.latest is None
    asyncio.run(ops._address(TARGET.host, "neon-production", child))
    assert child.latest is outer.latest and child.events == (outer.latest,)
    assert outer.latest.gap_ns is not None and len(outer.events) == start_count + 3


def test_no_open_after_synchronous_diagnostic_spends_budget(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    session = Session(TARGET, authority())
    session.supply(M, url(M))
    monkeypatch.setattr(psycopg.pq, "version", lambda: 180004)

    async def check() -> None:
        loop = asyncio.get_running_loop()
        real = loop.time
        offset = 0

        async def address(*args: object) -> str:
            nonlocal offset
            offset += 15
            return IP

        async def unexpected(*args: object) -> None:
            pytest.fail("expired before connect")

        with monkeypatch.context() as m:
            m.setattr(loop, "time", lambda: real() + offset)
            m.setattr(ops, "_address", address)
            m.setattr(ops, "_open", unexpected)
            m.setattr(history_binding, "_address", address)
            m.setattr(history_binding, "_use", lambda *_: nullcontext(bytearray(1)))
            m.setattr(history_binding, "_open", unexpected)
            assert "timeout" in await session.run(permit(M))
            with pytest.raises(TimeoutError):
                await history_binding._binding(permit(A), 1, 1, None, "", lambda: None)

    asyncio.run(check())


def test_resolver_deadline_and_late_thread(monkeypatch: pytest.MonkeyPatch) -> None:
    active = threading.Event()
    release = threading.Event()
    calls = []

    def lookup(*args: object, **kwargs: object) -> list[tuple[object, ...]]:
        calls.append(1)
        if len(calls) == 1:
            active.set()
            assert release.wait(timeout=5)
        return [(0, 0, 0, "", ("44.0.0.1", 5432))]

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    channel = resolution.ResolutionChannel()

    async def expire() -> resolution.Resolution:
        try:
            async with asyncio.timeout(0.1):
                await ops._address(TARGET.host, "neon-production", channel)
        except TimeoutError:
            assert active.is_set()
        else:
            pytest.fail("earlier deadline was ignored")
        try:
            event = channel.latest
            assert event and not event.validated and event.resolver_ns is None
            assert event.candidates is None and event.changed_first is None
            assert await ops._address(TARGET.host, "neon-production", channel)
            return event
        finally:
            release.set()

    result = asyncio.run(expire())
    following = channel.latest
    assert following and following.validated and following.gap_ns is None
    assert channel.events == (result, following) and result.interrupted
    assert len(calls) == 2


def test_no_retry_manual_diagnosis(
    connections: list[Database], monkeypatch: pytest.MonkeyPatch
) -> None:
    session = Session(TARGET, authority())
    session.supply(M, url(M))
    session.supply(A, url(A))
    calls = 0

    async def fail(*args: object) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise psycopg.OperationalError("server closed the connection " + url(M))
        raise psycopg.errors.InvalidPassword(url(M))

    with monkeypatch.context() as p:
        p.setattr(ops, "_open", fail)
        result = asyncio.run(session.run(permit(M)))
        assert "connection_lost" in result and "sql_started=False" in result
        assert calls == 1 and session.loaded(M) and MARKER not in result
    adjusted = replace(permit(M), wait=20, reason=Reason.CONNECT)
    assert "measured_connect Migration wait=20s verified" in asyncio.run(
        session.run(adjusted)
    )
    assert len(connections) == 1
    monkeypatch.setattr(ops, "_open", fail)
    result = asyncio.run(session.run(permit(M)))
    assert "authentication" in result and "28P01" in result and MARKER not in result
    assert not session.loaded(M) and session.loaded(A) and calls == 2


def test_cancellation_and_expiry(
    connections: list[Database], monkeypatch: pytest.MonkeyPatch
) -> None:
    session = Session(TARGET, authority())
    session.supply(A, url(A))

    async def interrupt() -> None:
        ready = asyncio.Event()

        async def wait(*args: object) -> None:
            ready.set()
            await asyncio.Event().wait()

        monkeypatch.setattr(ops, "readback", wait)
        task = asyncio.create_task(session.run(permit(A)))
        await asyncio.wait_for(ready.wait(), 2)
        with pytest.raises(Denied):
            await session.run(permit(A))
        session.cancel()
        assert "cancelled" in await task

    asyncio.run(interrupt())
    assert connections[0].closed and session.loaded(A)
    assert "operation_window" in asyncio.run(session.run(permit(A, 5)))
    assert len(connections) == 1


@pytest.mark.parametrize("change", ["identity", "sql", "tls", "login", "disconnect"])
def test_fail_closed(
    change: str, connections: list[Database], monkeypatch: pytest.MonkeyPatch
) -> None:
    session = Session(TARGET, authority())
    session.supply(A, url(A))
    db = Database(A)

    async def changed(*args: object) -> Database:
        if change == "tls":
            db.pgconn.ssl_in_use = False
        elif change == "login":
            db.info.user = TARGET.operator
        elif change == "identity":
            db.accept = False
        return db

    async def failure(*args: object) -> None:
        if change == "sql":
            raise psycopg.errors.InsufficientPrivilege(url(A))
        raise ConnectionResetError(url(A))

    if change in ("sql", "disconnect"):
        monkeypatch.setattr(db, "execute", failure)
    monkeypatch.setattr(ops, "_open", changed)
    result = asyncio.run(session.run(permit(A)))
    assert "verified" not in result and db.closed and MARKER not in result
    if change in ("tls", "login"):
        assert not db.statements
    else:
        assert "sql_started=True" in result


@pytest.mark.parametrize("role", [OP, M])
@pytest.mark.parametrize("fault", ["send", "lost_ack", "cancel", "none"])
def test_no_replay_even_after_commit_ack(role: Role, fault: str) -> None:
    with pytest.raises(Denied):
        WriteFence(A)
    fence = WriteFence(role)
    trace = Trace(role, 15)
    sent = committed = 0

    async def send() -> None:
        nonlocal sent
        sent += 1
        if fault == "send":
            raise ConnectionResetError(url(role))

    async def commit() -> None:
        nonlocal committed
        committed += 1
        if fault == "lost_ack":
            raise ConnectionResetError(url(role))
        if fault == "cancel":
            raise asyncio.CancelledError

    with pytest.raises(Denied):
        asyncio.run(fence.once(A, trace, send, commit))
    result = asyncio.run(fence.once(role, trace, send, commit))
    assert MARKER not in result and "sql_started=True" in result
    if fault == "none":
        assert fence.state is WriteState.ACKNOWLEDGED
    else:
        assert fence.state is WriteState.IN_DOUBT
        assert "independent_read_required" in result
    with pytest.raises(Denied):
        asyncio.run(fence.once(role, trace, send, commit))
    assert sent == 1 and committed == int(fault != "send")
