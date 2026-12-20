"""Synthetic platform actions on the existing isolated migration fixture."""

from __future__ import annotations

import asyncio
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from tools.database_diagnostics import Denied, Role
from tools.database_hosting import (
    Clients,
    Confirmation,
    Reading,
    Step,
    Transition,
    Verified,
    observe_platform,
    wait_for_release,
)
from tools.database_migration import Coordinator, Observation
from tools.database_plan import Authority, digest

if TYPE_CHECKING:
    from test_database_plan import BUDGET, PLAN, TARGET, Fixture, hosted, scope
else:
    from tests.unit.test_database_plan import (
        BUDGET,
        PLAN,
        TARGET,
        Fixture,
        hosted,
        scope,
    )


HOSTED = hosted(PLAN.before, PLAN.after, PLAN.plan)


def test_wait_for_known_idle_pool_release() -> None:
    rows = [Clients(n, n, 0, 0) for n in (10, 10, 3, 0)]
    waiting = iter(rows)
    pauses: list[float] = []
    assert wait_for_release(
        lambda: next(waiting), lambda: 26 - sum(pauses), pause=pauses.append
    ) == tuple(rows)
    assert pauses == [3, 3, 3]
    # A previously idle pool became active during suspension. A later
    # zero must not erase this observation or reopen the stopped attempt.
    waiting = iter([rows[0]] * 5 + [Clients(10, 9, 1, 0), rows[-1]])
    with pytest.raises(Denied):
        wait_for_release(lambda: next(waiting), lambda: 26, pause=pauses.append)
    assert next(waiting) == rows[-1]
    for bad in (
        Clients(1, 0, 0, 0),
        Clients(1, 1, 1, 0),
        Clients(1, 1, 0, 1),
        Clients(-1, -1, 0, 0),
        Clients(11, 11, 0, 0),
        Clients(False, False, 0, 0),
    ):
        waiting = iter([rows[0], bad, rows[-1]])
        with pytest.raises(Denied):
            wait_for_release(lambda: next(waiting), lambda: 26, pause=pauses.append)
        assert next(waiting) == rows[-1]
    pauses.clear()
    with pytest.raises(Denied):
        wait_for_release(lambda: rows[0], lambda: 26, pause=pauses.append)
    assert len(pauses) == 6
    for remaining in ([0], [3, 0], [4, 3, 3]):
        times = iter(remaining)
        with pytest.raises(Denied):
            wait_for_release(lambda: rows[0], lambda: next(times), pause=pauses.append)
    assert len(pauses) == 6


class Platform:
    def __init__(self, fault: str = "") -> None:
        self.db = Fixture(fault)
        self.fault = fault
        self.replies: list[Verified] = []
        self.posts: list[Confirmation] = []
        self.lookups = 0
        self.primary_reads = 0
        self.offset = 0

    def clock(self) -> datetime:
        return datetime.now(UTC) + timedelta(seconds=self.offset)

    async def observe(self, role: Role, until: datetime) -> Observation:
        return await self.db.observe(role, until)

    async def change(
        self, action: str, ticket: UUID, previous: Observation, until: datetime
    ) -> Verified | None:
        await self.db.change(action, ticket, previous, until)
        if action not in ("suspend", "resume"):
            return None
        if self.fault == "no-ack":
            return None
        step: Step = "resume" if action == "resume" else "suspend"
        tx = Transition(
            ticket,
            step,
            BUDGET.service,
            previous.deployment,
            BUDGET.prior,
            until - timedelta(seconds=BUDGET.seconds(step)),
            self.clock(),
            until,
        )
        proof = await observe_platform(
            tx,
            BUDGET,
            self.detail,
            self.events,
            self.write,
            self.get,
            reads=3,
            clock=self.clock,
            interval=0.001,
        )
        if self.fault == "previous-ticket":
            return replace(
                proof,
                receipt=replace(proof.receipt, target=replace(tx, ticket=UUID(int=1))),
            )
        self.replies.append(proof)
        return proof

    def reading(self, tx: Transition, pin: str) -> Reading:
        live = tx.step == "resume"
        return Reading(
            pin,
            tx.ticket,
            tx.service,
            tx.release,
            digest("next") if live else tx.prior,
            "live" if live else "suspended",
            self.clock(),
            live,
            live,
        )

    async def detail(self, tx: Transition) -> Reading:
        self.primary_reads += 1
        row = self.reading(tx, BUDGET.sources[0])
        if self.fault == "late":
            self.offset = 166
        if self.fault == "failed":
            return replace(row, state="failed")
        if self.fault == "lost-stream":
            raise ConnectionResetError
        if self.fault == "pending" or self.primary_reads == 1:
            return replace(row, state="pending", ready=False, worker=False)
        return row

    async def events(self, tx: Transition) -> Reading:
        row = self.reading(tx, BUDGET.sources[1])
        if self.fault == "stale":
            return replace(row, observed=tx.issued)
        if self.fault == "wrong":
            return replace(row, service=digest("another"))
        if self.fault == "commit":
            return replace(row, release=digest("other"))
        if self.fault == "same-source":
            return replace(row, source=BUDGET.sources[0])
        if self.fault == "disagree":
            return replace(row, state="pending")
        if tx.step == "resume":
            if self.fault == "no-worker":
                return replace(row, worker=False)
            if self.fault == "wrong-deploy":
                return replace(row, deployment=digest("different"))
        return row

    async def write(self, proof: Confirmation) -> None:
        self.posts.append(proof)
        if self.fault in {"reply-lost", "not-stored"}:
            raise ConnectionResetError
        if self.fault in {"slow", "expired-reading"}:
            self.offset = 166 if self.fault == "slow" else 90

    async def get(self, key: UUID) -> Confirmation | None:
        self.lookups += 1
        row = self.posts[-1]
        assert row.target.ticket == key
        if self.fault == "not-stored":
            return None
        if self.fault == "tamper":
            return replace(row, first=row.independent)
        return row


def coordinator(tmp_path: Path, fixture: Platform, seconds: int = 3000) -> Coordinator:
    auth = Authority(
        replace(
            scope(),
            valid_until=datetime.now(UTC) + timedelta(seconds=seconds),
            safety_receipt=digest(asdict(HOSTED)),
        ),
        tmp_path / "plan.jsonl",
    )
    return Coordinator(TARGET, auth, HOSTED, fixture)


@pytest.mark.parametrize("fault", ["", "reply-lost"])
def test_confirmed_by_independent_receipts(tmp_path: Path, fault: str) -> None:
    fixture = Platform(fault)
    result = asyncio.run(coordinator(tmp_path, fixture).run())
    assert fixture.db.writes == ["pause", "suspend", "upgrade", "resume", "restore"]
    assert result.connections == 10 and fixture.primary_reads == 3
    assert len(fixture.posts) == fixture.lookups == 2
    for response in fixture.replies:
        assert response.lost_reply == (fault == "reply-lost")
        assert response.elapsed["left"] >= BUDGET.handoff
        assert sum(response.elapsed.values()) == pytest.approx(
            BUDGET.seconds(response.receipt.target.step)
        )


@pytest.mark.parametrize(
    "fault",
    [
        "wrong",
        "commit",
        "stale",
        "same-source",
        "disagree",
        "pending",
        "late",
        "lost-stream",
        "no-ack",
        "failed",
        "no-worker",
        "wrong-deploy",
        "previous-ticket",
        "not-stored",
        "slow",
        "expired-reading",
        "tamper",
        "peer",
    ],
)
def test_no_replay_on_uncertain_platform(tmp_path: Path, fault: str) -> None:
    fixture = Platform(fault)
    control = coordinator(tmp_path, fixture)
    with pytest.raises(Denied):
        asyncio.run(control.run())
    later = fault in {"no-worker", "wrong-deploy"}
    assert fixture.db.writes == ["pause", "suspend"] + (
        ["upgrade", "resume"] if later else []
    )
    assert len(fixture.posts) <= 1
    assert fixture.db.reads[-1] is Role.OWNER
    if fault == "peer":
        assert control.uncertain is None
    else:
        assert control.uncertain == ("resume" if later else "suspend")
    with pytest.raises(Denied):
        asyncio.run(control.run())


def test_budget_pinned_and_reserved_before_maintenance(tmp_path: Path) -> None:
    fixture = Platform()
    assert BUDGET.reserve == 1640
    with pytest.raises(Denied):
        asyncio.run(coordinator(tmp_path, fixture, 1600).run())
    assert fixture.db.writes == []
    with pytest.raises(Denied):
        HOSTED.validate(Authority(scope()))
    for invalid in (
        replace(BUDGET, suspend=0),
        replace(BUDGET, resume=100_000),
        replace(BUDGET, handoff=0),
        replace(BUDGET, evidence=""),
        replace(BUDGET, sources=(BUDGET.sources[0], BUDGET.sources[0])),
    ):
        with pytest.raises(Denied):
            invalid.check()


@pytest.mark.parametrize("check", HOSTED.lifecycle.checks)
def test_missing_section_blocks_even_with_new_plan(check: str, tmp_path: Path) -> None:
    proof = HOSTED.lifecycle
    less = replace(proof, checks=tuple(v for v in proof.checks if v != check))
    plan = replace(HOSTED, lifecycle=less, compatibility=less.key)
    auth = Authority(
        replace(scope(), safety_receipt=digest(asdict(plan))), tmp_path / "run.jsonl"
    )
    with pytest.raises(Denied):
        Coordinator(TARGET, auth, plan, Platform())
    assert not auth.events


def test_lifecycle_bindings() -> None:
    proof = HOSTED.lifecycle
    for changed in (
        replace(proof, commit="1" * 40),
        replace(proof, commit=digest("unreviewed")[:40]),
        replace(proof, receipts=(proof.receipts[0],) * 2),
        replace(proof, release=digest("other")),
        replace(proof, server=170005),
        replace(proof, configuration=digest("unreviewed")),
        replace(proof, scripts=digest("changed")),
        replace(proof, catalogs=(proof.catalogs[1], proof.catalogs[0])),
    ):
        with pytest.raises(Denied):
            changed.verify(HOSTED.deployment, *proof.catalogs, HOSTED.compatibility)


@pytest.mark.parametrize("index", [0, 1])
def test_cannot_resign_incomplete_startup(index: int) -> None:
    proof = HOSTED.lifecycle
    row = proof.receipts[index]
    for invalid in (
        replace(row, commit=digest("other")[:40]),
        replace(row, scripts=digest("other")),
        replace(row, configuration=digest("other")),
        replace(row, server=180006),
        replace(row, catalog=proof.catalogs[1 - index]),
        replace(row, ready=(503, 503, 503)),
        replace(row, ready=(503, 204, 204)),
        replace(row, released=5),
        replace(row, checks=row.checks[:-1]),
    ):
        original = proof.receipts[1 - index]
        pair = (invalid, original) if index == 0 else (original, invalid)
        changed = replace(proof, receipts=pair)
        with pytest.raises(Denied):
            changed.verify(HOSTED.deployment, *proof.catalogs, changed.key)
