"""Synthetic local checkpoint custody and recovery, no browser or supplier."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.api.bff_standing_monitor import Checked, Pending
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools.standing_checkpoint import restore, save
from tools.standing_control import Intent
from tools.standing_inventory import Unobserved
from tools.standing_session import EventTask

if TYPE_CHECKING:
    from test_standing_monitor import Shared
else:
    from tests.unit.test_standing_monitor import Shared


def _event(s: Shared) -> EventTask:
    h = s.loop
    t = h.work.trigger
    intent = Intent(h.h.parent, digest("login"), t.intent, "name", 1, t.before)
    return EventTask(intent, s.monitor, None, None)


def test_restart_reuses_the_marker_and_rechecks_original_receipt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    s = Shared(monkeypatch, tmp_path)
    e = _event(s)
    h = s.loop
    assert save(e, h.work) == h.work
    s.start()
    job = restore(e.intent, replace(s.monitor))
    assert job.work == h.work and job.work is not h.work
    assert job.previous is None
    checked = job.monitor.advance(job.work)
    assert isinstance(checked, Checked) and checked.receipt.calls == 5
    h.view = h.view.model_copy(update={"withdrawn": True, "stopped": True})
    restart = restore(e.intent, replace(s.monitor))
    assert restart.work is not None
    assert restart.previous is None
    closed = restart.monitor.advance(restart.work)
    assert isinstance(closed, Checked) and closed.receipt.withdrawn
    assert closed.seal == checked.seal and s.seen == 2
    assert h.issued == len(h.h.claims) == 1
    with pytest.raises(Unobserved):
        save(e, h.work)


def test_close_or_revoke_before_first_offer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = Shared(monkeypatch, tmp_path)
    e = _event(s)
    save(e, s.loop.work)
    s.loop.active = False
    job = restore(e.intent, replace(s.monitor))
    assert job.work is not None
    with pytest.raises(Unsettled):
        job.monitor.advance(job.work)
    assert not s.loop.issued and not list(tmp_path.glob("*.offer"))


def test_concurrent_restores_after_missing_acknowledgement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = Shared(monkeypatch, tmp_path)
    e = _event(s)
    h = s.loop

    def attempt(_: int) -> bool:
        try:
            return save(e, h.work) == h.work
        except Unobserved:
            return False

    with ThreadPoolExecutor(max_workers=3) as pool:
        assert sum(pool.map(attempt, range(3))) == 1
    h.fault = "lost-ack"
    first = s.run()
    assert isinstance(first, Pending) and first.phase == "offered"
    for _ in range(2):
        job = restore(e.intent, replace(s.monitor))
        assert job.work is not None and job.monitor.advance(job.work) == first
    assert h.issued == 1 and not h.h.claims


@pytest.mark.parametrize(
    "fault", ["ok", "client", "progress", "phase", "intent", "offer", "link"]
)
def test_reopen_requires_the_preceding_independent_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    from tools.standing_control import Verified
    from tools.standing_inventory import Evidence

    s = Shared(monkeypatch, tmp_path)
    e = _event(s)
    h = s.loop
    save(e, h.work)
    s.start()
    checked = s.run()
    assert isinstance(checked, Checked)
    if fault == "client":
        prior_seal = checked.seal
        checked = replace(
            checked,
            receipt=replace(checked.receipt, client_receipt=digest("client")),
        )
        assert checked.seal != prior_seal
        (tmp_path / (h.work.key + ".settled")).write_bytes(checked.seal.encode())
    r = checked.receipt
    trigger = replace(
        h.work.trigger,
        command=uuid4(),
        before=checked.progress.ledger,
        predecessor=r.request,
        proof=r.proof,
        previous_closed=r.closed,
    )
    job = replace(
        h.work,
        trigger=trigger,
        item=h.work.item.model_copy(
            update={"ordinal": 2, "previous": r.request, "result": r.proof}
        ),
    )
    second = replace(e.intent, ordinal=2, parent=uuid4(), ledger=trigger.before)
    prior = e.intent
    if fault in ("phase", "progress"):
        step = checked.progress
        step = (
            replace(step, observation="synthetic-private")
            if fault == "progress"
            else replace(step, state="settling")
        )
        changed = replace(checked, progress=step)
        assert changed.seal == checked.seal
        checked = changed
    if fault == "intent":
        prior = replace(prior, intent=digest("unrelated"))
    if fault == "offer":
        (tmp_path / (h.work.key + ".offer")).write_bytes(b"x")
    if fault == "link":
        (tmp_path / "duplicate").hardlink_to(tmp_path / (h.work.key + ".settled"))
    start = h.work.trigger.previous_closed
    prev = Verified(
        prior,
        h.work,
        checked,
        Evidence(start, start, 1, digest("entry")),
        Evidence(r.closed, r.closed, 2, digest("exit")),
    )
    next_task = EventTask(second, e.monitor, prev, None)
    if fault not in ("ok", "client"):
        with pytest.raises(Unobserved):
            save(next_task, job)
        assert not (tmp_path / (job.key + ".work")).exists()
        if fault == "link":
            with pytest.raises(Unobserved):
                restore(e.intent, e.monitor)
        return
    assert save(next_task, job) == job
    path = tmp_path / (job.key + ".work")
    original = path.read_bytes()
    assert (b'"client_receipt":' in original) == (fault == "client")
    assert restore(second, e.monitor) == replace(next_task, work=job)
    if fault == "client":
        altered = original.replace(digest("client").encode(), digest("other").encode())
        assert altered != original
        path.write_bytes(altered)
        with pytest.raises(Unobserved):
            restore(second, e.monitor)
    assert h.issued == 1 and s.seen == 1


@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "empty",
        "torn",
        "changed",
        "trailing",
        "large",
        "login",
        "ledger",
        "parent",
        "lane",
        "slot",
        "scope",
        "offer",
        "settled-only",
        "input",
    ],
)
def test_damaged_work_or_wrong_binding_cannot_regenerate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    s = Shared(monkeypatch, tmp_path)
    h = s.loop
    e = _event(s)
    intent, monitor = e.intent, e.monitor
    key = h.work.key
    path = tmp_path / (key + ".work")
    if fault == "input":
        suspect = replace(h.work, trigger=replace(h.work.trigger, reviewer="private"))
        with pytest.raises(Unobserved):
            save(e, suspect)
        assert not path.exists()
    elif fault != "missing":
        save(e, h.work)
        raw = path.read_bytes()
        if fault == "empty":
            path.write_bytes(b"")
        elif fault == "torn":
            path.write_bytes(raw[:-1])
        elif fault == "changed":
            path.write_bytes(raw.replace(intent.login.encode(), b"f" * 64))
        elif fault == "trailing":
            path.write_bytes(raw + b" ")
        elif fault == "large":
            path.write_bytes(b"x" * 262145)
        elif fault == "login":
            intent = replace(intent, login=digest("another login"))
        elif fault == "ledger":
            intent = replace(intent, ledger=digest("another ledger"))
        elif fault == "parent":
            intent = replace(intent, parent=uuid4())
        elif fault == "lane":
            intent = replace(intent, lane="identity")
        elif fault == "slot":
            intent = replace(intent, ordinal=2)
        elif fault == "scope":
            w = monitor.watch
            binding = replace(w.binding, registration=uuid4())
            monitor = replace(monitor, watch=replace(w, binding=binding))
        elif fault == "offer":
            (tmp_path / (key + ".offer")).write_bytes(b"0" * 64)
        elif fault == "settled-only":
            (tmp_path / (key + ".settled")).write_bytes(b"0" * 64)
        with pytest.raises(Unobserved):
            save(e, h.work)
    with pytest.raises(Unobserved) as info:
        restore(intent, monitor)
    assert not info.value.args and info.value.__context__ is None
    assert not h.h.claims and not h.issued


@pytest.mark.parametrize("prepared", [False, True])
def test_replacement_cannot_reuse_abandoned_parent_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, prepared: bool
) -> None:
    s = Shared(monkeypatch, tmp_path)
    event = _event(s)
    watch = s.monitor.watch
    b = replace(
        watch.binding,
        cycle=2,
        intake=(digest("signed intake"), digest("reviewed supplement")),
    )
    monitor = replace(s.monitor, watch=replace(watch, binding=b))
    event = replace(event, monitor=monitor)
    original = replace(s.loop.work, parent=event.intent.parent)
    assert save(event, original) == original
    if prepared:
        (tmp_path / (original.key + ".offer")).write_bytes(original.proof(b).encode())
    kept = {p: p.read_bytes() for p in tmp_path.iterdir()}

    # PostgreSQL separately proves expiry and the absence of any observation.
    # These files convey no authority to replace or dispatch a task.
    other = replace(event, intent=replace(event.intent, parent=uuid4()))
    new = replace(original, parent=other.intent.parent)
    assert original.key != new.key
    with pytest.raises(Unobserved):
        restore(other.intent, monitor)
    with pytest.raises(Unobserved):
        save(other, original)
    assert save(other, new) == new
    assert restore(other.intent, replace(monitor)).work == new
    assert restore(event.intent, replace(monitor)).work == original
    assert all(p.read_bytes() == raw for p, raw in kept.items())
    with pytest.raises(Unobserved):
        save(other, new)
    assert not s.loop.issued and not s.loop.h.claims
