"""Synthetic plans. No URLs, credentials or database connections are needed."""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from game_market_intel.storage.postgresql import (
    coverage_editions_catalog as new,
)
from game_market_intel.storage.postgresql import (
    reading_recovery_catalog as old,
)
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_migration import Catalog, Coordinator, Observation, Upgrade
from tools.database_plan import (
    UPGRADE_ROLES,
    Authority,
    Purpose,
    Scope,
    digest,
    launch,
)
from tools.database_session import Target

TARGET = Target(
    "sandbox",
    "br-test",
    "ep-fake.zone.neon.tech",
    "demo",
    "alterer",
    "control",
    "reader",
)
BEFORE = Catalog(
    old.REVISION,
    old.CONTRACT,
    old.FULL_SHA256,
    old.COMPACT_SHA256,
    digest("old privileges"),
)
AFTER = Catalog(
    new.REVISION,
    new.CONTRACT,
    new.FULL_SHA256,
    new.COMPACT_SHA256,
    digest("new privileges"),
)
PLAN = Upgrade(
    BEFORE,
    AFTER,
    digest("app"),
    digest("recovery"),
    digest("paused"),
    digest("compatibility"),
    digest("plan"),
)
ACTIVE = digest("enabled")
FEES = digest("fees")


def scope() -> Scope:
    now = datetime.now(UTC)
    return Scope(
        "GameMarketLens/Goal-2",
        "isolated",
        digest(vars(TARGET)),
        Purpose.MIGRATE,
        old.REVISION,
        old.CONTRACT,
        tuple(Role),
        digest("mapping"),
        digest(asdict(PLAN)),
        FEES,
        now - timedelta(minutes=1),
        now + timedelta(hours=1),
    )


def manifest() -> dict[str, object]:
    original = scope()
    return {
        "goal": original.goal,
        "environment": "neon-production",
        "purpose": Purpose.READ,
        "revision": new.REVISION,
        "contract": new.CONTRACT,
        "roles": [Role.OWNER],
        "target": vars(TARGET),
        "mutations": 0,
        "provider_calls": 0,
        "from_utc": original.valid_from.isoformat(),
        "until_utc": original.valid_until.isoformat(),
        "mapping_receipt": original.mapping_receipt,
        "safety_receipt": digest("reviewed-readback"),
        "fee_receipt": FEES,
    }


def test_receipt_scope_is_not_an_upgrade_or_generic_read(tmp_path: Path) -> None:
    from tools.database_archive import BATCH, CHECKS

    path = tmp_path / "archive.json"
    plan = {
        **manifest(),
        "goal": "GameMarketLens/Goal-3",
        "purpose": Purpose.ARCHIVE,
        "batch_sha256": BATCH,
    }

    def pin(**changes: object) -> str:
        raw = json.dumps({**plan, **changes}).encode()
        path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    for key, value in (
        ("goal", "GameMarketLens/Goal-2"),
        ("roles", [Role.OPERATOR]),
        ("roles", [Role.OWNER, Role.MIGRATION]),
        ("batch_sha256", digest("wrong pair")),
        ("provider_calls", 1),
        ("mutations", 1),
        ("purpose", Purpose.READ),
    ):
        with pytest.raises(Denied):
            launch(path, pin(**{key: value}))
    with pytest.raises(Denied):
        launch(
            path,
            pin(),
            prior=replace(scope(), goal="GameMarketLens/Goal-3", purpose=Purpose.READ),
        )
    target, auth = launch(path, pin())
    until = auth.scope.valid_until
    for purpose, action in [
        (Purpose.READ, "readback"),
        (Purpose.ARCHIVE, "readback"),
        (Purpose.ARCHIVE, "upgrade"),
        (Purpose.MIGRATE, "final"),
    ]:
        with pytest.raises(Denied):
            auth.issue(target, Role.OWNER, purpose, until, action)
    ticket = auth.issue(target, Role.OWNER, Purpose.ARCHIVE, until, "archive")
    for rows in (None, (), ((True,),), ((False,) * len(CHECKS),) * 2):
        with pytest.raises(Denied):
            auth.finish(ticket, Outcome.OK, inventory=rows)
    auth.finish(ticket, Outcome.OK, inventory=((True,) * len(CHECKS),) * 2)
    with pytest.raises(Denied):
        auth.finish(ticket, Outcome.DENIED)


def test_goal_three_cannot_issue_upgrade_permits(
    tmp_path: Path,
) -> None:
    reviewed = replace(scope(), goal="GameMarketLens/Goal-3")
    auth = Authority(reviewed, tmp_path / "upgrade.jsonl")
    with pytest.raises(Denied):
        auth.claim_upgrade(TARGET, new.REVISION)
    assert not list(tmp_path.glob("*.upgrade"))
    for action, role in UPGRADE_ROLES.items():
        with pytest.raises(Denied):
            auth.issue(TARGET, role, Purpose.MIGRATE, reviewed.valid_until, action)
    assert not auth.events


@pytest.mark.parametrize("goal", ["GameMarketLens/Goal-2", "GameMarketLens/Goal-3"])
def test_launch_scope(tmp_path: Path, goal: str) -> None:
    path = tmp_path / "reviewed.json"
    raw = json.dumps({**manifest(), "goal": goal}).encode()
    path.write_bytes(raw)
    pin = hashlib.sha256(raw).hexdigest()
    with pytest.raises(Denied):
        launch(path, digest("another-plan"))
    target, auth = launch(path, pin)
    assert target == TARGET
    until = datetime.now(UTC) + timedelta(minutes=2)
    for role in (Role.MIGRATION, Role.OPERATOR):
        with pytest.raises(Denied):
            auth.issue(target, role, Purpose.READ, until, "readback")
    for action in ("readback", "arbitrary", "upgrade"):
        with pytest.raises(Denied):
            auth.issue(target, Role.OWNER, Purpose.MIGRATE, until, action)
    with pytest.raises(Denied):
        auth.issue(target, Role.OWNER, Purpose.READ, until, "upgrade")
    ticket = auth.issue(target, Role.OWNER, Purpose.READ, until, "readback")
    auth.finish(ticket, Outcome.OK)
    with pytest.raises(Denied):
        auth.finish(ticket, Outcome.OK)
    auth.revoke()
    with pytest.raises(Denied):
        auth.issue(target, Role.OWNER, Purpose.READ, until, "readback")
    audit = (tmp_path / f"{pin}.audit.jsonl").read_text(encoding="ascii")
    assert audit.count(ticket.hex) == 2
    assert all(s not in audit for s in vars(TARGET).values())


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("goal", "unrelated"),
        ("provider_calls", 1),
        ("mutations", True),
        ("fee_receipt", ""),
        ("safety_receipt", "invalid"),
        ("mapping_receipt", FEES),
        ("environment", "other"),
        ("purpose", Purpose.MIGRATE),
        ("revision", "unreviewed"),
        ("contract", "different"),
        ("roles", []),
        ("unexpected", 1),
        ("until_utc", "2020-01-01T00:00:00Z"),
    ],
)
def test_refuse_unsupported_plans(key: str, bad: object, tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    raw = json.dumps({**manifest(), key: bad}).encode()
    path.write_bytes(raw)
    with pytest.raises(Denied):
        launch(path, hashlib.sha256(raw).hexdigest())
    assert list(tmp_path.iterdir()) == [path]


class Fixture:
    def __init__(self, fault: str = "") -> None:
        self.row = Observation(
            uuid4(),
            scope().target_hash,
            Role.OWNER,
            BEFORE,
            PLAN.deployment,
            ACTIVE,
            digest("data"),
            FEES,
            digest("history"),
            digest("initial"),
            0,
            0,
            0,
            True,
            True,
        )
        self.fault = fault
        self.writes: list[str] = []
        self.reads: list[Role] = []

    async def observe(self, role: Role, until: datetime) -> Observation:
        assert datetime.now(UTC) < until
        self.reads.append(role)
        if self.fault != "reused":
            self.row = replace(self.row, connection=uuid4())
        return replace(self.row, role=role)

    async def change(
        self, action: str, ticket: UUID, previous: Observation, until: datetime
    ) -> None:
        assert previous.connection == self.row.connection and datetime.now(UTC) < until
        self.writes.append(action)
        assert ticket.version == 4
        if action == "pause":
            self.row = replace(
                self.row, controls=PLAN.paused_controls, audit=digest(action)
            )
        elif action in ("suspend", "resume"):
            live = action == "resume"
            self.row = replace(
                self.row,
                online=live,
                worker_ready=live,
                clients=int(self.fault == "peer"),
            )
        elif action == "upgrade":
            self.row = replace(self.row, catalog=AFTER)
            if self.fault == "loss":
                self.row = replace(self.row, protected=digest("loss"))
        else:
            assert action == "restore"
            self.row = replace(self.row, controls=ACTIVE, audit=digest(action))
        if self.fault == action:
            raise ConnectionResetError("lost-ack")


def test_complete_flow(tmp_path: Path) -> None:
    auth = Authority(scope(), tmp_path / "run.jsonl")
    fixture = Fixture()
    controller = Coordinator(TARGET, auth, PLAN, fixture)
    receipt = asyncio.run(controller.run())
    assert fixture.writes == ["pause", "suspend", "upgrade", "resume", "restore"]
    assert (
        fixture.row.online
        and fixture.row.worker_ready
        and fixture.row.controls == ACTIVE
    )
    assert receipt.fees == FEES and receipt.connections == len(fixture.reads) == 10
    requests = auth.events[::2]
    assert [e.action for e in requests] == list(UPGRADE_ROLES)[:-1]
    assert len({e.ticket for e in requests}) == 15
    assert all(e.outcome in (Outcome.OK, Outcome.ACK) for e in auth.events[1::2])
    with pytest.raises(Denied):
        asyncio.run(controller.run())


@pytest.mark.parametrize("step", ["pause", "suspend", "upgrade", "resume", "restore"])
def test_unknown_requires_fresh_observation_and_stays_fenced(
    tmp_path: Path, step: str
) -> None:
    fixture = Fixture(step)
    auth = Authority(scope(), tmp_path / "first.jsonl")
    run = Coordinator(TARGET, auth, PLAN, fixture)
    with pytest.raises(Denied):
        asyncio.run(run.run())
    assert fixture.writes[-1] == step and fixture.writes.count(step) == 1
    assert run.uncertain == step and fixture.reads[-1] is Role.OWNER
    assert (
        auth.events[-1].action == "reconcile"
        and auth.events[-3].outcome is Outcome.UNKNOWN
    )
    assert run.last_read is not None and run.last_read.catalog == fixture.row.catalog
    # Even a new task with a fresh permit and an apparently old preimage
    # cannot reopen a claimed target/revision in the custody directory.
    next_auth = Authority(scope(), tmp_path / "later.jsonl")
    other = Fixture()
    with pytest.raises(Denied):
        asyncio.run(Coordinator(TARGET, next_auth, PLAN, other).run())
    assert not other.writes


@pytest.mark.parametrize(
    "fault",
    [
        "loss",
        "peer",
        "reused",
        "expired",
        "risk",
        "pending",
        "unauthorized",
        "role",
        "wrong_goal",
        "contract",
        "fee",
    ],
)
def test_stop_before_unsafe_action(tmp_path: Path, fault: str) -> None:
    fixture = Fixture(fault)
    selection = scope()
    if fault == "expired":
        selection = replace(
            selection, valid_until=datetime.now(UTC) + timedelta(seconds=200)
        )
    if fault == "unauthorized":
        selection = replace(selection, target_hash=digest("wrong-target"))
    if fault == "role":
        selection = replace(selection, roles=(Role.OWNER,))
    if fault == "wrong_goal":
        selection = replace(selection, goal="other")
    if fault == "risk":
        fixture.row = replace(fixture.row, risk=1)
    if fault == "pending":
        fixture.row = replace(fixture.row, pending=1)
    if fault == "contract":
        fixture.row = replace(fixture.row, catalog=AFTER)
    if fault == "fee":
        fixture.row = replace(fixture.row, fees=digest("drift"))
    with pytest.raises(Denied):
        auth = Authority(selection, tmp_path / "one.jsonl")
        asyncio.run(Coordinator(TARGET, auth, PLAN, fixture).run())
    expected = {"loss": ["pause", "suspend", "upgrade"], "peer": ["pause", "suspend"]}
    assert fixture.writes == expected.get(fault, [])
