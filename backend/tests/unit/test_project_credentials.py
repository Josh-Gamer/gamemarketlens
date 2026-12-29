"""Never use the user's Windows vault or a network endpoint in the unit suite."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import psycopg
import pytest

from game_market_intel.research_reports.model_execution import bound_observation
from game_market_intel.research_reports.quality_pair.coverage_manifest import SAMPLES
from tools import database_session as ops
from tools import project_credentials as vault
from tools import response_history as hist
from tools.database_archive import BATCH
from tools.database_diagnostics import Denied, Role
from tools.database_migration import Observation
from tools.database_plan import UPGRADE_ROLES, Authority, Purpose, Scope, digest
from tools.database_session import Permit, Session
from tools.project_credentials import Api, Missing, Unavailable
from tools.response_history import HistoryAudit, HistoryPlan

if TYPE_CHECKING:
    from test_database_plan import PLAN, Fixture, scope
    from test_database_session import TARGET, Database, authority, permit, url
    from test_database_upgrade_session import LOCAL
    from test_experiment_archive import archived
else:
    from tests.unit.test_database_plan import PLAN, Fixture, scope
    from tests.unit.test_database_session import (
        TARGET,
        Database,
        authority,
        permit,
        url,
    )
    from tests.unit.test_database_upgrade_session import LOCAL
    from tests.unit.test_experiment_archive import archived


class Local:
    def __init__(self) -> None:
        self.data: dict[str, bytes] = {}
        self.reads: list[str] = []

    def read(self, name: str) -> bytearray:
        self.reads.append(name)
        if name not in self.data:
            raise Missing
        return bytearray(self.data[name])

    def write(self, name: str, value: bytearray) -> None:
        self.data[name] = bytes(value)

    def remove(self, name: str) -> None:
        self.data.pop(name, None)


@pytest.fixture
def local(monkeypatch: pytest.MonkeyPatch) -> Local:
    store = Local()
    monkeypatch.setattr(vault, "_Windows", lambda: store)
    for role in Role:
        vault.save(TARGET, role, url(role))
    vault.save(TARGET, Api.HISTORY, "sk-proj-" + "x" * 48, readonly_project=True)
    store.reads.clear()
    return store


def test_independent_management(local: Local, monkeypatch: pytest.MonkeyPatch) -> None:
    assert len(local.data) == 4 and all(
        b"postgres" not in v for v in local.data.values()
    )
    with pytest.raises(Denied):
        vault.save(TARGET, Role.OWNER, url(Role.OPERATOR), replace=True)
    with pytest.raises(Denied):
        vault.save(TARGET, Role.OWNER, url(Role.OWNER))
    with pytest.raises(Denied):
        vault.save(TARGET, Api.HISTORY, "sk-proj-" + "x" * 48, replace=True)
    with pytest.raises(Denied):
        vault.save(
            TARGET,
            Api.HISTORY,
            "sk-admin-" + "x" * 48,
            replace=True,
            readonly_project=True,
        )
    wrong = replace(TARGET, branch="br-other")
    with pytest.raises(Missing), vault._use(wrong, Role.OWNER):
        pass
    original = dict(local.data)
    vault.save(
        TARGET, Role.OWNER, url(Role.OWNER).replace("simulated", "other"), replace=True
    )
    assert len(original.items() & local.data.items()) == 3
    with vault._use(TARGET, Role.OWNER) as value:
        assert value.startswith(b"other")
    assert not any(value)
    local.data[vault._name(TARGET, Role.OWNER)] = original[
        vault._name(TARGET, Role.MIGRATION)
    ]
    with pytest.raises(vault.Invalid), vault._use(TARGET, Role.OWNER):
        pass
    vault.clear(TARGET, Role.OWNER)
    assert len(local.data) == 3
    for key in vault.SLOTS:
        vault.clear(TARGET, key)
    assert not local.data

    def broken() -> None:
        raise Unavailable

    monkeypatch.setattr(vault, "_Windows", broken)
    with pytest.raises(Unavailable):
        vault.save(TARGET, Role.OWNER, url(Role.OWNER))
    assert "不可用" in vault.status(TARGET, Role.OWNER) and not local.data


def approved(purpose: Purpose) -> Scope:
    return replace(
        authority().scope,
        goal="GameMarketLens/Goal-3",
        environment="neon-production",
        purpose=purpose,
        roles=tuple(Role) if purpose == Purpose.READ else (Role.OWNER,),
        batch_sha256=None if purpose == Purpose.READ else BATCH,
    )


def test_fresh_read_and_expired_authority(
    local: Local, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[bytearray] = []

    def init(purpose: Purpose, file: str) -> Session:
        return Session(
            TARGET, Authority(approved(purpose), tmp_path / file), use_vault=True
        )

    async def address(*args: object) -> str:
        return "192.0.2.5"

    async def connect(p: Permit, addr: str, value: bytearray) -> Database:
        assert value.decode() == "simulated!only" + p.role
        opened.append(value)
        if len(opened) == 1:
            raise TimeoutError()
        return Database(p.role)

    async def read(
        db: Database, role: Role, trace: object, purpose: Purpose
    ) -> tuple[tuple[bool, ...], ...] | None:
        if purpose == Purpose.READ:
            return None
        assert role is Role.OWNER
        return ((True,) * (9 if purpose == Purpose.ARCHIVE else 12),) * 2

    monkeypatch.setattr(ops, "_address", address)
    monkeypatch.setattr(ops, "_open", connect)
    monkeypatch.setattr(ops, "readback", read)
    monkeypatch.setattr(psycopg.pq, "version", lambda: 180004)
    session = init(Purpose.READ, "independent")
    token = permit(Role.OWNER)
    assert "timeout" in asyncio.run(session.run(token))
    with pytest.raises(Denied):
        asyncio.run(session.run(token))
    for role in Role:
        assert "verified" in asyncio.run(session.run(permit(role)))
    session.close()
    for purpose in (Purpose.ARCHIVE, Purpose.ORIGIN):
        session = init(purpose, purpose.value)
        with pytest.raises(Denied):
            asyncio.run(session.run(permit(Role.OPERATOR)))
        assert "verified" in asyncio.run(session.run(permit(Role.OWNER)))
        session.close()
        with pytest.raises(Denied):
            asyncio.run(session.run(permit(Role.OWNER)))
    assert len(opened) == 6 and all(not any(v) for v in opened)
    assert len(local.data) == 4 and all("OpenAI" not in name for name in local.reads)
    assert all("simulated" not in file.read_text() for file in tmp_path.iterdir())


def test_rehearsal_uses_only_designated_roles(
    local: Local, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tools.verification.offline_isolation import installed_offline_cli_guards

    for role in Role:
        vault.save(
            LOCAL,
            role,
            f"postgresql://{LOCAL.login(role)}:simulation-{role}@{LOCAL.host}/{LOCAL.database}",
        )
    local.reads.clear()
    auth = Authority(
        replace(scope(), target_hash=digest(vars(LOCAL))), tmp_path / "rehearsal"
    )
    session = Session(LOCAL, auth, upgrade=PLAN, use_vault=True)

    def lose(**kwargs: object) -> None:
        assert kwargs["password"] == "simulation-Owner"
        assert "default_transaction_read_only=on" in str(kwargs["options"])
        raise psycopg.OperationalError("server closed the connection simulation-Owner")

    monkeypatch.setattr(psycopg, "connect", lose)
    with installed_offline_cli_guards(), pytest.raises(Denied):
        asyncio.run(session.migrate())
    assert local.reads == [vault._name(LOCAL, Role.OWNER)]
    assert "simulation" not in repr(session.connect_traces)
    session.close()


def test_scope_cannot_be_extended(local: Local, tmp_path: Path) -> None:
    s = approved(Purpose.ORIGIN)
    plan = HistoryPlan(
        s,
        "supplement",
        2,
        5,
        digest("edition"),
        digest("binding"),
        digest("approval"),
        1,
        3,
    )
    for other in (
        replace(plan, subject=3),
        replace(plan, ordinal=4),
        replace(plan, aggregate_limit=4),
        replace(plan, purpose="history"),
        replace(plan, owner=replace(s, roles=(Role.MIGRATION,))),
        replace(plan, owner=replace(s, batch_sha256=digest("other"))),
        replace(
            plan, owner=replace(s, valid_until=datetime.now(UTC) - timedelta(seconds=1))
        ),
    ):
        with pytest.raises(Denied):
            HistoryAudit(TARGET, other, other.key, tmp_path)
    with pytest.raises(Denied):
        HistoryAudit(replace(TARGET, branch="br-other"), plan, plan.key, tmp_path)
    with pytest.raises(Denied):
        HistoryAudit(TARGET, plan, digest("wrong"), tmp_path)
    op = HistoryAudit(TARGET, plan, plan.key, tmp_path)
    op.revoke()
    with pytest.raises(Denied):
        asyncio.run(op.run())
    assert not local.reads


@pytest.mark.parametrize(
    "fault",
    ["none", "history", "timeout", "revoked", "wrong", "auth", "redirect", "modified"],
)
def test_history_single_use(
    local: Local, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    a, _, packets, bodies = archived()
    body = dict(bodies[4], instructions=packets[4].wire["instructions"])
    source = a.rows[4]
    remote = bound_observation(source.remote.binding, body)
    assert remote is not None
    row = source.model_copy(update={"remote": remote})
    items = dict(
        object="list",
        has_more=False,
        data=[
            dict(
                type="message",
                role="user",
                content=[dict(type="input_text", text=packets[4].wire["input"])],
            )
        ],
    )
    plan = HistoryPlan(
        approved(Purpose.ORIGIN),
        "history" if fault == "history" else "supplement",
        2,
        5,
        SAMPLES[1].translations[0],
        digest(row.model_dump(mode="json")),
        digest("supplier"),
        1,
        3,
    )
    op = HistoryAudit(TARGET, plan, plan.key, tmp_path)

    async def fake(*args: object) -> Any:
        assert args[-1] is op.resolution
        return a.rows[5] if fault == "wrong" else row

    monkeypatch.setattr(hist, "_binding", fake)
    calls: list[str] = []

    async def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET" and str(request.url).startswith(
            hist._HOST + remote.response_id
        )
        assert request.headers["authorization"] == "Bearer sk-proj-" + "x" * 48
        calls.append(request.method)
        if fault == "timeout":
            raise httpx.ReadTimeout("sensitive data")
        if fault == "revoked":
            op.revoke()
        if fault == "auth":
            return httpx.Response(401)
        if fault == "redirect":
            return httpx.Response(307, headers={"Location": "https://example.invalid"})
        if fault == "modified":
            return httpx.Response(200, json=dict(body, modified=True))
        return httpx.Response(200, json=body if len(calls) == 1 else items)

    monkeypatch.setattr(
        httpx, "AsyncHTTPTransport", lambda **kwargs: httpx.MockTransport(respond)
    )
    if fault in ("none", "history"):
        assert len(asyncio.run(op.run())) == 64 and len(calls) == 2
    else:
        with pytest.raises(Denied):
            asyncio.run(op.run())
        assert len(calls) == (0 if fault == "wrong" else 1)
    with pytest.raises(Denied):
        asyncio.run(op.run())
    with pytest.raises(FileExistsError):
        asyncio.run(HistoryAudit(TARGET, plan, plan.key, tmp_path).run())
    assert len(local.data) == 4 and local.reads == [
        vault._name(TARGET, Api.HISTORY)
    ] * len(calls)
    content = next(tmp_path.iterdir()).read_text()
    assert all(
        k not in content
        for k in ("sk-proj-", "resp_", "sensitive data", "api.openai.com", TARGET.host)
    )
    sent = [json.loads(line)["stage"] for line in content.splitlines()]
    assert sent.count("reply") + sent.count("input") == len(calls)


@pytest.mark.parametrize("fault", ["", "upgrade"])
def test_each_migration_ticket_reads_just_one_slot(
    local: Local, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    from tools.verification.offline_isolation import installed_offline_cli_guards

    for role in Role:
        vault.save(
            LOCAL,
            role,
            f"postgresql://{LOCAL.login(role)}:simulation-{role}@{LOCAL.host}/{LOCAL.database}",
        )
    local.reads.clear()
    auth = Authority(
        replace(scope(), target_hash=digest(vars(LOCAL))), tmp_path / "migration"
    )
    session = Session(LOCAL, auth, upgrade=PLAN, use_vault=True)
    used: list[Role] = []

    def driver(**kw: object) -> None:
        role = next(r for r in Role if LOCAL.login(r) == kw["user"])
        assert kw["password"] == "simulation-" + role
        assert kw["host"] == "127.0.0.1"
        if role is Role.OWNER:
            assert "default_transaction_read_only=on" in str(kw["options"])
        used.append(role)

    class Adapter(Fixture):
        def __init__(
            self, target: object, authority: object, upgrade: object, connect: Any
        ):
            super().__init__(fault)
            assert target == LOCAL and authority == auth and upgrade == PLAN
            self.row = replace(self.row, target_hash=auth.scope.target_hash)
            self.connection = connect

        async def observe(self, role: Role, until: datetime) -> Observation:
            self.connection(role, until)
            return await super().observe(role, until)

        async def change(
            self, action: str, ticket: UUID, previous: Observation, until: datetime
        ) -> None:
            self.connection(UPGRADE_ROLES[action], until)
            await super().change(action, ticket, previous, until)

    monkeypatch.setattr(psycopg, "connect", driver)
    monkeypatch.setattr("tools.verification.session_upgrade.FixtureAdapter", Adapter)
    with installed_offline_cli_guards():
        if fault:
            with pytest.raises(Denied):
                asyncio.run(session.migrate())
            assert auth.events[-1].action == "reconcile" and used[-1] is Role.OWNER
            assert [e.action for e in auth.events[::2]].count("upgrade") == 1
        else:
            assert asyncio.run(session.migrate()).connections == 10
            assert [e.action for e in auth.events[::2]] == list(UPGRADE_ROLES)[:-1]
    assert used == [e.role for e in auth.events[::2]]
    assert set(used) == set(Role)
    assert local.reads == [vault._name(LOCAL, r) for r in used]
    assert len(local.data) == 7
    session.close()
