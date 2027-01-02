"""SC133 operator loop with the actual name adapter and synthetic transactions."""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy import Connection

from game_market_intel.api.bff_standing_name import Observation, name_fence, owner_pin
from game_market_intel.api.bff_standing_observer import Installation, Trigger
from game_market_intel.api.bff_standing_watch import Watch, Work
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.standing_history import (
    Entry,
    Interval,
    Unsettled,
)

if TYPE_CHECKING:
    import test_standing_name_adapter as fixture
else:
    from tests.unit import test_standing_name_adapter as fixture


def _row(n: int, doc: Observation) -> Entry:
    return Entry(
        cycle=1,
        ordinal=n,
        observation=digest(["prior", n]),
        lane="name",
        repair=False,
        expires=doc.window.starts + timedelta(minutes=2 * n),
        claimed=True,
        registered=True,
        http=7,
        bytes=2376704,
        closed_stage=True,
        igdb_reconciled=True,
        search_settled=True,
        search_failed=False,
        wikidata_permits=0,
    )


class Loop:
    def __init__(self, patch: pytest.MonkeyPatch, root: Path) -> None:
        self.h = fixture.Harness(patch)
        doc = Observation.model_validate_json(self.h.raw)
        w = doc.window
        self.view = Interval(
            cycle=1,
            deadline=w.ends,
            ends=w.ends,
            withdrawn=False,
            stopped=False,
            history=tuple(_row(n, doc) for n in range(1, 5)),
        )
        spec = doc.evidence.manifest
        order = spec.order
        r = spec.clearance
        assert r.joint is not None
        assert r.case.security is not None and r.case.compatibility is not None
        cut = r.observation
        trial = self.h.adapter.trial
        audience = owner_pin(order.deployment, trial, order.owner_id)
        boot = digest(
            [
                "standing-name-boot-v1",
                name_fence(w),
                w.permission,
                audience,
                order.deployment,
                str(trial),
            ]
        )
        self.install = Installation(
            w,
            uuid4(),
            trial,
            order.owner_id,
            order.origin,
            1,
            w.ends,
            order.application,
            order.deployment,
            r.case.security,
            r.case.compatibility,
            r.decision.acceptance,
            r.joint.study,
            r.joint.discovery.accounting,
            boot,
        )
        trigger = Trigger(
            uuid4(),
            "name",
            doc.intent,
            self.view.commitment,
            doc.previous,
            doc.result,
            cut.starts - timedelta(seconds=1),
            order.deadline,
            r.population.key,
            cut.reviewer,
            cut.key,
        )
        self.work = Work(trigger, doc)
        self.issued = 0
        self.reads = 0
        self.fault = ""
        self.active = True
        self.watch = Watch(
            self.install,
            root,
            self.read,
            self.write,
            lambda trigger, view: self.active,
            lambda: self.h.now,
        )

    @contextmanager
    def read(self) -> Iterator[Connection]:
        self.reads += 1
        c = MagicMock(spec=Connection)
        c.in_transaction.return_value = True
        c.exec_driver_sql.return_value.scalar_one.return_value = (
            "on" if self.fault != "writable" else "off"
        )
        c.scalar.return_value = self.view.model_dump(mode="json")
        yield c

    @contextmanager
    def write(self) -> Iterator[Connection]:
        if self.fault == "revoke":
            self.active = False
        c = MagicMock(spec=Connection)
        c.in_transaction.return_value = True
        c.scalar.return_value = True
        yield c
        c.scalar.assert_called_once()
        self.issued += 1
        _, values = c.scalar.call_args.args
        assert values["witness"] == self.h.raw
        assert values["observation"] == self.work.observation
        if self.fault == "lost":
            raise TimeoutError("private observation")
        item = self.work.item
        tail = Entry(
            cycle=self.view.cycle,
            ordinal=item.ordinal,
            lane="name",
            observation=values["observation"],
            expires=item.evidence.manifest.order.deadline,
            repair=False,
            registered=False,
            claimed=False,
            closed_stage=False,
            igdb_reconciled=False,
            http=0,
            bytes=0,
            search_settled=None,
            search_failed=None,
            wikidata_permits=None,
        )
        self.view = self.view.model_copy(update={"history": (*self.view.history, tail)})
        if self.fault == "lost-ack":
            raise TimeoutError("private acknowledgement")

    def closed(self) -> None:
        last = self.view.history[-1]
        row = _row(last.ordinal, self.work.item).model_copy(
            update={"observation": last.observation, "expires": last.expires}
        )
        self.view = self.view.model_copy(
            update={"history": (*self.view.history[:-1], row)}
        )


def test_marker_room_only_before_first_offer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    h = Loop(monkeypatch, tmp_path)
    room = MagicMock(return_value=False)
    h.watch = replace(h.watch, marker_room=room)
    with pytest.raises(Unsettled):
        h.watch.advance(h.work)
    room.assert_called_once_with(h.work.item.evidence.manifest.assignment.ticket.until)
    assert not list(tmp_path.iterdir()) and h.issued == 0 and h.reads == 1
    room.reset_mock()
    room.return_value = True
    h.fault = "lost-ack"
    initial = h.watch.advance(h.work)
    assert h.reads == 3 and h.issued == 1
    room.return_value = False
    assert replace(h.watch).advance(h.work) == initial
    room.assert_called_once()
    assert h.issued == 1


def test_independent_offer_readback_worker_claim_and_restart(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    h = Loop(monkeypatch, tmp_path)
    h.fault = "lost-ack"
    initial = h.watch.advance(h.work)
    assert h.reads == 2 and initial.state == "offered" and initial.charged_http == 28
    assert h.h.now > h.install.window.starts + timedelta(minutes=10)
    assert replace(h.watch).advance(h.work) == initial
    with authorization_scope(h.h.proof):
        lease = h.h.admit()
        with lease.companion() as current:
            assert current()
    assert len(h.h.claims) == 1
    h.closed()
    pending = replace(h.watch).advance(h.work)
    assert (
        pending.state == "verify"
        and pending.charged_http == 35
        and pending.charged_bytes == 5 * 2376704
    )
    assert h.issued == 1
    assert [f.read_text(encoding="ascii") for f in tmp_path.iterdir()] == [
        h.work.proof(h.install)
    ]
    with pytest.raises(Unsettled):
        h.view.next_slot("name", h.h.now)


@pytest.mark.parametrize("fault", ["lost", "revoke", "writable"])
def test_no_reissue_after_unknown_or_revoked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    h = Loop(monkeypatch, tmp_path)
    h.fault = fault
    for _ in range(2):
        with pytest.raises(Unsettled) as e:
            replace(h.watch).advance(h.work)
        assert not e.value.args and e.value.__context__ is None
        h.active = True
    assert h.issued == int(fault == "lost")


@pytest.mark.parametrize("fault", ["", "lost-ack"])
@pytest.mark.parametrize("done", [False, True])
def test_restart_pins_review_and_deployment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str, done: bool
) -> None:
    h = Loop(monkeypatch, tmp_path)
    h.fault = fault
    assert h.watch.advance(h.work).state == "offered"
    if done:
        h.closed()
    wrong = replace(h.install, security=digest("other security review"))
    changed = replace(h.work.trigger, reviewer=digest("another observer"))
    with pytest.raises(Unsettled):
        replace(h.watch, binding=wrong).advance(h.work)
    with pytest.raises(Unsettled):
        replace(h.watch).advance(replace(h.work, trigger=changed))
    assert h.issued == 1


def test_pending_parent_can_settle_after_cleanup(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    h = Loop(monkeypatch, tmp_path)
    assert h.watch.advance(h.work).state == "offered"
    h.closed()
    finished = h.view
    for child in (False, True):
        pending = finished.history[-1].model_copy(
            update={
                "igdb_reconciled": child,
                "search_settled": False,
                "search_failed": None,
            }
        )
        h.view = finished.model_copy(
            update={"history": (*finished.history[:-1], pending)}
        )
        assert replace(h.watch).advance(h.work).state == "settling"
        with pytest.raises(Unsettled):
            h.view.next_slot("identity", h.h.now)
    h.view = finished
    assert replace(h.watch).advance(h.work).state == "verify"
    assert h.issued == 1


@pytest.mark.parametrize(
    "key",
    [
        "boot",
        "security",
        "compatibility",
        "study",
        "gap",
        "acceptance",
        "application",
        "build",
    ],
)
def test_foreign_control_stops_before_write(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, key: str
) -> None:
    h = Loop(monkeypatch, tmp_path)
    install = replace(h.install)
    assert isinstance(getattr(install, key), str)
    object.__setattr__(install, key, digest("unrelated"))
    with pytest.raises(Unsettled):
        replace(h.watch, binding=install).advance(h.work)
    assert not h.issued and not list(tmp_path.iterdir())


def test_race_and_revoked_follow_up(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    h = Loop(monkeypatch, tmp_path)

    def step() -> str:
        try:
            return replace(h.watch).advance(h.work).state
        except Unsettled:
            return "blocked"

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert "offered" in list(pool.map(lambda _: step(), range(4)))
    assert h.issued == 1
    h.view = h.view.model_copy(update={"withdrawn": True})
    assert step() == "stopped"
    h.closed()
    assert step() == "verify"
    with pytest.raises(Unsettled):
        h.view.next_slot("identity", h.h.now)
    assert h.issued == 1


def test_closed_stage_alone_never_earns_continuation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    h = Loop(monkeypatch, tmp_path)
    for key, value in (
        ("igdb_reconciled", False),
        ("search_failed", True),
        ("search_settled", False),
    ):
        broken = h.view.history[-1].model_copy(update={key: value})
        view = h.view.model_copy(update={"history": (*h.view.history[:-1], broken)})
        with pytest.raises(Unsettled):
            view.next_slot("name", h.h.now)
    later = h.view.model_copy(update={"cycle": 2})
    assert later.next_slot("name", h.h.now) == 1
    assert later.reserved == h.view.reserved
