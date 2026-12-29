"""Isolated controller boundary. Synthetic deployment inventory and DB rows."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest

from game_market_intel.api.bff_standing_audit import AuditReceipt
from game_market_intel.api.bff_standing_monitor import Checked, Monitor
from game_market_intel.api.bff_standing_watch import Progress, Work
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from tools.standing_control import Controller, Intent, Verified
from tools.standing_inventory import (
    Evidence,
    Inventory,
    Lane,
    Phase,
    Target,
    Unobserved,
)
from tools.standing_render import Plan, Reader

if TYPE_CHECKING:
    from test_standing_inventory import JOB, KEY, T, provision
    from test_standing_monitor import Shared
    from test_standing_watch import _row
else:
    from tests.unit.test_standing_inventory import JOB, KEY, T, provision
    from tests.unit.test_standing_monitor import Shared
    from tests.unit.test_standing_watch import _row


def test_recover_acknowledgement_without_network_and_refuse_torn_times(
    tmp_path: Path,
) -> None:
    first = provision(tmp_path)
    cut = first.sample(T, "name", JOB, "before")
    fetch = MagicMock()
    offline = replace(first, fetch=fetch, current=lambda *_: False)
    assert offline.recorded(T, "name", JOB, "before") == cut
    assert offline.recorded(T, "name", JOB, "after") is None
    assert offline.recorded(T, "profile", JOB, "before") is None
    assert (
        offline.recorded(replace(T, boot=digest("changed")), "name", JOB, "before")
        is None
    )
    mark = tmp_path / "1.done"
    fields = mark.read_text("ascii").split("|")
    fields[2] = (cut.through + timedelta(seconds=1)).isoformat()
    mark.write_text("|".join(fields), encoding="ascii")
    with pytest.raises(Unobserved):
        offline.recorded(T, "name", JOB, "before")
    fetch.assert_not_called()


@pytest.mark.parametrize("fault", ["ok", "half", "corrupt"])
def test_prior_format_debits_are_preserved_without_imputing_a_time(
    tmp_path: Path, fault: str
) -> None:
    old = provision(tmp_path)
    root = old.identity(T.decision, T.service)
    for phase in ("before", "after"):
        sample = old.sample(T, "name", JOB, phase)
        if fault == "half":
            break
    for n in range(1, sample.sequence + 1):
        event = (tmp_path / f"{n}.start").read_text("ascii")
        mark = tmp_path / f"{n}.done"
        proof = mark.read_text("ascii").split("|")[0]
        tail = (
            digest([root, n, event, proof]) if fault != "corrupt" else digest("other")
        )
        mark.write_text(proof + ":" + tail, encoding="ascii")
    fetch = MagicMock(side_effect=old.fetch)
    offline = replace(old, fetch=fetch)
    with pytest.raises(Unobserved):
        offline.recorded(T, "name", JOB, "before")
    with pytest.raises(Unobserved):
        offline.sample(T, "name", JOB, "before")
    if fault == "ok":
        assert offline.debits() == 2
        assert offline.sample(T, "profile", digest("new"), "before").sequence == 3
        assert fetch.call_count == 2
    else:
        with pytest.raises(Unobserved):
            offline.sample(T, "profile", digest("new"), "before")
        fetch.assert_not_called()


class Rig:
    def __init__(self, patch: pytest.MonkeyPatch, home: Path, cycle: int = 2) -> None:
        self.shared = shared = Shared(patch, home)
        h = shared.loop
        h.view = h.view.model_copy(update={"cycle": cycle})
        b = replace(h.install, cycle=cycle)
        watch = replace(h.watch, binding=b)
        self.monitor = replace(shared.monitor, watch=watch)
        self.clock = h.h.now
        self.active = True
        self.withdraw = False
        self.reads = 0
        self.intent = Intent(
            h.h.parent,
            digest("login"),
            h.work.trigger.intent,
            "name",
            1,
            h.view.commitment,
        )
        self.target = t = Target(
            b.window.authorization,
            T.service,
            cycle,
            b.window.permission,
            T.deployment,
            b.build,
            T.instance,
            self.clock - timedelta(minutes=1),
            b.boot,
            b.window.starts,
            b.window.ends,
        )
        path = home / "inventory"
        path.mkdir()
        (path / "authority").write_bytes(
            Inventory.identity(t.decision, t.service).encode()
        )
        self.plan = Plan(t, path, digest("read-only"), lambda *_: self.active)

    def get(self, path: str) -> bytes:
        self.reads += 1
        t = self.target
        assert isinstance(t.created, datetime)
        if path.endswith("instances"):
            if self.withdraw and self.reads == 4:
                h = self.shared.loop
                h.view = h.view.model_copy(update={"withdrawn": True})
            return json.dumps(
                [
                    dict(
                        id=t.instance,
                        status="RUNNING",
                        createdAt=t.created.isoformat(),
                        ready=True,
                    )
                ]
            ).encode()
        return json.dumps(
            [
                {
                    "deploy": dict(
                        id=t.deployment,
                        status="live",
                        commit=dict(id=t.build),
                        startedAt=t.start.isoformat(),
                        finishedAt=t.created.isoformat(),
                    )
                }
            ]
        ).encode()

    def open(self) -> Controller:
        rig = self

        class Offline(Reader):
            def sample(
                self,
                lane: Lane,
                job: str,
                phase: Phase,
                *,
                start_before: datetime | None = None,
                reserve: Callable[[], None] | None = None,
            ) -> Evidence:
                def check() -> None:
                    if start_before is not None and rig.clock >= start_before:
                        raise Unobserved()
                    if reserve is not None:
                        reserve()

                return replace(self.journal(), fetch=rig.get).sample(
                    rig.target, lane, job, phase, before_claim=check
                )

        reader = Offline(self.plan, KEY, lambda _: self.active, lambda: self.clock)
        return Controller(self.monitor, reader, lambda *_: self.active)

    def compose(self, cut: Evidence) -> Work:
        # This exercises the controller input checks only. The PG rehearsal
        # verifies full signed offers and actual Operator and Owner sessions.
        w = self.shared.loop.work
        m = w.item.evidence.manifest
        r = m.clearance
        pop = r.population.model_copy(
            update={"inventory": cut.proof, "members": r.population.members[:1]}
        )
        o = r.observation.model_copy(
            update={"acknowledgements": r.observation.acknowledgements[1:]}
        )
        m = replace(
            m, clearance=r.model_copy(update={"population": pop, "observation": o})
        )
        doc = w.item.model_copy(
            update={"evidence": w.item.evidence.model_copy(update={"manifest": m})}
        )
        return Work(replace(w.trigger, before=self.intent.ledger), doc)


def test_empty_journal_cannot_restart_consumption_across_scopes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    r = Rig(monkeypatch, tmp_path, 3)
    h = r.shared.loop
    row = _row(1, h.work.item).model_copy(update={"cycle": 2})
    h.view = h.view.model_copy(update={"history": (row,)})
    r.intent = replace(r.intent, ledger=h.view.commitment)
    with pytest.raises(Unobserved):
        r.open().prepare(r.intent, r.compose)
    assert not r.reads and not h.issued


@pytest.mark.parametrize(
    "fault", ["stale", "revoke", "build", "login", "ledger", "prior", "image"]
)
def test_wrong_intent_or_stale_cut_cannot_open_an_offer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    control = r.open()
    job = control.prepare(r.intent, r.compose)
    assert r.open().prepare(r.intent, r.compose) == job and r.reads == 2
    if fault == "stale":
        r.shared.loop.h.now += timedelta(seconds=30)
    elif fault == "revoke":
        r.active = False
    elif fault == "build":
        r.plan = replace(r.plan, target=replace(r.target, build="c" * 40))
    elif fault == "login":
        r.intent = replace(r.intent, login=digest("changed"))
    elif fault == "ledger":
        r.intent = replace(r.intent, ledger=digest("changed"))
    elif fault == "prior":
        r.intent = replace(r.intent, ordinal=2)
    else:
        r.intent = replace(r.intent, lane="web")  # type: ignore[arg-type]
    with pytest.raises(Unobserved):
        r.open().advance(r.intent, job)
    assert r.reads == 2 and not r.shared.loop.issued


@pytest.mark.parametrize("revoke", [False, True])
def test_close_race_and_restart_after_complete_read(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, revoke: bool
) -> None:
    r = Rig(monkeypatch, tmp_path)
    job = r.open().prepare(r.intent, r.compose)
    h = r.shared.loop
    row = _row(1, job.item).model_copy(
        update={"cycle": 2, "observation": job.observation}
    )
    h.view = h.view.model_copy(update={"history": (row,)})
    receipt = AuditReceipt(
        "name",
        1,
        job.observation,
        job.trigger.command,
        digest("result"),
        15,
        4,
        4096,
        948,
        row.http,
        row.bytes,
        r.clock,
        False,
        False,
    )
    state = Checked(
        Progress("verify", job.observation, h.view.commitment, row.http, row.bytes),
        receipt,
        job.proof(r.monitor.watch.binding),
        r.intent.parent,
        None,
    )
    monkeypatch.setattr(Monitor, "advance", lambda *_: state)
    r.withdraw = revoke
    for _ in range(2):
        if revoke:
            with pytest.raises(Unobserved):
                r.open().advance(r.intent, job)
        else:
            verified = r.open().advance(r.intent, job)
            assert isinstance(verified, Verified)
            assert (verified.opening.sequence, verified.closing.sequence) == (1, 2)
    assert r.reads == 4
